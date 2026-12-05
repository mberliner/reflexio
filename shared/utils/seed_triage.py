"""
Triaje de casos para el protocolo de N seeds: que vale la pena re-correr.

A diferencia de los runners que listan YAML a ciegas, este modulo MIRA los
resultados previos del CSV y clasifica cada caso en RESUELTO / DUDOSO / SIN DATOS,
verifica los prerequisitos manuales (dataset, gold, modelo) y propone para
seleccion solo los casos "con dudas". Reusa las primitivas de
``shared.utils.seed_protocol`` (ConfigInfo, read_rows, aggregate, _models).

Uso (siempre como modulo desde la raiz del repo):

    python -m shared.utils.seed_triage            # tablero + seleccion interactiva
    python -m shared.utils.seed_triage --list      # solo tablero, no pregunta

Capacidad: SPEC-101-triaje-casos-nseeds. Criterios de "duda" y prerequisitos:
docs/PROTOCOLO_N_SEEDS.md (seccion "Triaje de casos").
"""

import argparse
import csv as _csv
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from shared.llm.config import effective_reasoning
from shared.llm.errors import LLMConfigError
from shared.llm.providers import profile_for
from shared.utils.seed_protocol import (
    CEILING_BASELINE_PTS,
    COL_OPT,
    NOISE_EPS_PTS,
    ConfigInfo,
    ParamKey,
    ParamResolver,
    _models,
    aggregate,
    make_param_resolver,
    parse_float,
    read_rows,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

# Directorios de configs por engine (cross-engine: el triaje cubre ambos).
CONFIG_DIRS = {
    "dspy": REPO_ROOT / "dspy_gepa_poc" / "configs",
    "gepa": REPO_ROOT / "gepa_standalone" / "experiments" / "configs",
}

# Umbrales del triaje (escala 0-100). SSOT: docs/PROTOCOLO_N_SEEDS.md.
TRIAGE_VARIANCE_RANGE_PTS = 5.0  # rango de Robustez por encima -> medicion poco fiable.
TRIAGE_MIN_REFERENCE_ROWS = 3  # menos filas comparables -> poca evidencia.


@dataclass
class Diagnosis:
    """Estado de un caso de cara a decidir si re-correr N seeds."""

    name: str
    framework: str
    config_path: str
    status: str  # RESUELTO | DUDOSO | SIN DATOS
    n_comparable: int
    target: tuple[str, str, str] = ("", "", "")  # (tarea, profesor, juez) de una corrida nueva
    reasons: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)  # impiden correr (dataset)
    warnings: list[str] = field(default_factory=list)  # gold, etc. (no bloquean)
    # rol con effort/thinking registrado -> (effort, thinking) objetivo; None = desconocido
    # (SPEC-111, SPEC-125 FR-013)
    target_params: dict = field(default_factory=dict)

    @property
    def selectable(self) -> bool:
        """Solo se puede correr si no hay bloqueantes duros (dataset ausente)."""
        return not self.blockers


def _matches(row_models: tuple[str, str, str], target: tuple[str, str, str]) -> bool:
    """Una fila es comparable si su terna (tarea, profesor, juez) iguala al objetivo.

    Un componente vacio en el objetivo actua como comodin (p. ej. si el .env no
    declara el modelo de reflexion, no se filtra por el).
    """
    return all(not t or r == t for r, t in zip(row_models, target, strict=True))


def _params_match(
    row_key: ParamKey, target_key: dict[str, tuple[str | None, str | None] | None]
) -> bool:
    """La clave de la fila iguala el objetivo en cada rol con objetivo conocido.

    Un rol objetivo ausente en la clave de la fila (comodin de modelo) no se exige.
    """
    row_by_role = {role: (e, t) for role, e, t in row_key}
    return all(
        pair is None or role not in row_by_role or row_by_role[role] == pair
        for role, pair in target_key.items()
    )


def _describe_params(target_key: dict[str, tuple[str | None, str | None] | None]) -> str:
    """' | rol: effort=e thinking=t' por rol con objetivo ('(desconocido)' si None)."""
    out = ""
    for role, pair in target_key.items():
        out += (
            f" | {role}: (desconocido)"
            if pair is None
            else (f" | {role}: effort={pair[0]} thinking={pair[1]}")
        )
    return out


def _scale_for(rows: list[dict[str, str]]) -> float:
    """100 si los scores vienen 0-1 (GEPA), 1 si vienen 0-100 (DSPy)."""
    opt = [parse_float(r.get(COL_OPT)) for r in rows]
    opt = [v for v in opt if v is not None]
    return 100.0 if (opt and max(opt) <= 1.0) else 1.0


def _env_lookup(framework: str) -> Callable[[str], str]:
    """Lector de variables: entorno > .env del subproyecto (sin load_dotenv); '' si falta."""
    from dotenv import dotenv_values

    sub = "gepa_standalone" if framework == "gepa" else "dspy_gepa_poc"
    env_path = REPO_ROOT / sub / ".env"
    vals = dotenv_values(env_path) if env_path.exists() else {}

    def lookup(name: str) -> str:
        return (os.environ.get(name) or vals.get(name) or "").strip()

    return lookup


def target_models(framework: str, adapter_type: str = "") -> tuple[str, str, str]:
    """(tarea, profesor, juez) que usaria una corrida nueva (SPEC-106 D11).

    El juez solo cuenta en casos RAG: ``LLM_MODEL_JUDGE`` o, si falta, el
    profesor (FR-004). Fuera de RAG es '' (comodin).

    Precedencia: variable de entorno gana sobre el .env del subproyecto (igual
    que dotenv con override=False). Componente ausente -> '' (comodin al matchear).
    """
    get = _env_lookup(framework)
    task, refl = get("LLM_MODEL_TASK"), get("LLM_MODEL_REFLECTION")
    judge = ""
    if adapter_type == "rag":
        judge = get("LLM_MODEL_JUDGE") or refl
    return (task, refl, judge)


@dataclass
class ParamTarget:
    """Par (effort, thinking) objetivo por rol con effort/thinking registrado (SPEC-111 FR-005)."""

    key: dict[str, tuple[str | None, str | None] | None]  # None = desconocido
    warnings: list[str]


def target_params(framework: str, adapter_type: str = "") -> ParamTarget:
    """Parametros objetivo de una corrida nueva, por rol cuyo proveedor registra effort/thinking.

    Mismos valores crudos y precedencia que ``target_models``. El juez (solo RAG)
    usa ``LLM_*_JUDGE`` si hay ``LLM_MODEL_JUDGE``; si no, hereda modelo y
    variables del profesor (SPEC-106 D13). Un valor invalido deja el rol
    desconocido (comodin) con una advertencia.
    """
    get = _env_lookup(framework)
    roles = [
        ("task", "TASK", "LLM_MODEL_TASK"),
        ("reflection", "REFLECTION", "LLM_MODEL_REFLECTION"),
    ]
    if adapter_type == "rag":
        if get("LLM_MODEL_JUDGE"):
            roles.append(("judge", "JUDGE", "LLM_MODEL_JUDGE"))
        else:
            roles.append(("judge", "REFLECTION", "LLM_MODEL_REFLECTION"))
    key: dict[str, tuple[str | None, str | None] | None] = {}
    warnings: list[str] = []
    for role, suffix, model_var in roles:
        model = get(model_var)
        if not model or not profile_for(model).tracks_reasoning:
            continue
        try:
            key[role] = effective_reasoning(
                model,
                get(f"LLM_EFFORT_{suffix}"),
                get(f"LLM_THINKING_{suffix}"),
                suffix.lower(),
            )
        except LLMConfigError as exc:
            key[role] = None
            msg = getattr(exc, "message", None) or str(exc)
            warnings.append(f"objetivo {role}: {msg}; effort/thinking no se filtra para ese rol")
    return ParamTarget(key=key, warnings=warnings)


def gold_is_unverified(dataset_path: Path | None) -> bool:
    """True si el dataset trae columna gold_verificado con algun valor 'no'."""
    if dataset_path is None or not dataset_path.exists():
        return False
    text = dataset_path.read_text(encoding="utf-8", errors="replace")
    first = text.splitlines()[0] if text else ""
    delim = ";" if first.count(";") >= first.count(",") else ","
    reader = _csv.DictReader(text.splitlines(), delimiter=delim)
    if "gold_verificado" not in (reader.fieldnames or []):
        return False
    return any((row.get("gold_verificado") or "").strip().lower() == "no" for row in reader)


def diagnose(
    name: str,
    framework: str,
    config_path: str,
    rows: list[dict[str, str]],
    target: tuple[str, str, str],
    dataset_exists: bool,
    gold_unverified: bool,
    target_params: ParamTarget | None = None,
    row_key: Callable[[dict[str, str]], ParamKey | None] | None = None,
) -> Diagnosis:
    """Clasifica un caso (funcion pura). Status y razones segun los criterios.

    DUDOSO si: (a) hay mejora sin confirmar (rob < techo y Opt-Base > eps),
    (b) alta varianza o pocas filas comparables, o (c) no hay referencia
    comparable (filas previas con otro modelo). RESUELTO si esta en techo y
    estable. SIN DATOS si el caso nunca se corrio.
    """
    reasons: list[str] = []
    blockers: list[str] = []
    warnings: list[str] = []
    tp_key = dict(target_params.key) if target_params is not None else {}

    if not dataset_exists:
        blockers.append("dataset ausente: la corrida haria [SKIP]")
    if gold_unverified:
        warnings.append("gold_verificado=no (D-001): conclusion no confiable hasta revisar")

    use_params = target_params is not None and row_key is not None and bool(target_params.key)
    comparable: list[dict[str, str]] = []
    n_other = n_other_params = n_unknown = 0
    for r in rows:
        if not _matches(_models(r), target):
            n_other += 1
        elif not use_params:
            comparable.append(r)
        else:
            key = row_key(r)
            if key is None:
                n_unknown += 1
                comparable.append(r)
            elif _params_match(key, target_params.key):
                comparable.append(r)
            else:
                n_other_params += 1
    n_comp = len(comparable)
    if target_params is not None:
        warnings.extend(target_params.warnings)

    if not rows:
        return Diagnosis(
            name,
            framework,
            config_path,
            "SIN DATOS",
            0,
            target=target,
            target_params=tp_key,
            reasons=["nunca corrido (sin filas en el CSV)"],
            blockers=blockers,
            warnings=warnings,
        )

    if n_comp == 0:
        goal = f"{target[0] or '?'}/{target[1] or '?'}/{target[2] or '-'}"
        if n_other_params:
            reasons.append(
                f"sin referencia comparable: {n_other} fila(s) con otro modelo y "
                f"{n_other_params} con el mismo modelo pero otro effort/thinking "
                f"(objetivo {goal}{_describe_params(target_params.key)})"
            )
        else:
            reasons.append(
                f"sin referencia comparable: {n_other} fila(s) previa(s) usan otro modelo "
                f"(objetivo {goal})"
            )
        if target[2] and any(not _models(r)[2] for r in rows):
            reasons.append(
                "hay filas sin Modelo Juez (CSV sin migrar): correr "
                "python -m shared.utils.migrate_metrics_csv"
            )
        return Diagnosis(
            name,
            framework,
            config_path,
            "DUDOSO",
            0,
            target=target,
            target_params=tp_key,
            reasons=reasons,
            blockers=blockers,
            warnings=warnings,
        )

    scale = _scale_for(comparable)
    agg = aggregate(comparable)
    base_m = (agg["baseline"].get("media") or 0.0) * scale
    opt_m = (agg["optimizado"].get("media") or 0.0) * scale
    rob = agg["robustez"]
    rob_m = (rob.get("media") or 0.0) * scale
    rob_rng = (rob.get("rango") or 0.0) * scale
    delta_ob = opt_m - base_m

    dudoso = False
    if n_other:
        warnings.append(f"{n_other} fila(s) previa(s) de otro modelo se ignoran")
    if n_other_params:
        warnings.append(f"{n_other_params} fila(s) previa(s) con otro effort/thinking se ignoran")
    if n_unknown:
        warnings.append(
            f"{n_unknown} fila(s) sin effort/thinking verificable se cuentan como comparables"
        )
    if rob_rng > TRIAGE_VARIANCE_RANGE_PTS:
        reasons.append(
            f"alta varianza: rango Rob {rob_rng:.1f} > {TRIAGE_VARIANCE_RANGE_PTS:.0f} pts"
        )
        dudoso = True
    if n_comp < TRIAGE_MIN_REFERENCE_ROWS:
        reasons.append(f"poca evidencia: n={n_comp} < {TRIAGE_MIN_REFERENCE_ROWS}")
        dudoso = True

    at_ceiling = rob_m >= CEILING_BASELINE_PTS and delta_ob <= NOISE_EPS_PTS
    if at_ceiling and not dudoso:
        reasons.append(
            f"techo: Rob {rob_m:.1f} >= {CEILING_BASELINE_PTS:.0f} y Opt-Base {delta_ob:+.1f} plano"
        )
        return Diagnosis(
            name,
            framework,
            config_path,
            "RESUELTO",
            n_comp,
            target=target,
            target_params=tp_key,
            reasons=reasons,
            blockers=blockers,
            warnings=warnings,
        )

    if not at_ceiling and delta_ob > NOISE_EPS_PTS:
        reasons.append(f"mejora sin confirmar: Opt-Base {delta_ob:+.1f}, Rob {rob_m:.1f} < techo")
        dudoso = True

    status = "DUDOSO" if dudoso else "RESUELTO"
    if status == "RESUELTO" and not reasons:
        reasons.append(f"estable: Rob {rob_m:.1f}, rango {rob_rng:.1f}, sin margen aparente")
    return Diagnosis(
        name,
        framework,
        config_path,
        status,
        n_comp,
        target=target,
        target_params=tp_key,
        reasons=reasons,
        blockers=blockers,
        warnings=warnings,
    )


def collect_diagnoses() -> list[Diagnosis]:
    """Recorre los configs de ambos engines y diagnostica cada caso."""
    out: list[Diagnosis] = []
    resolvers: dict[Path, ParamResolver] = {}
    for cfg_dir in CONFIG_DIRS.values():
        if not cfg_dir.exists():
            continue
        for path in sorted(cfg_dir.glob("*.yaml")):
            try:
                info = ConfigInfo(str(path))
            except Exception as exc:  # config invalido: lo saltamos sin romper el tablero
                print(f"  [WARN] {path.name}: no se pudo leer ({exc})", file=sys.stderr)
                continue
            rows = read_rows(info.summary_csv, info.case_names)
            target = target_models(info.framework, info.adapter_type)
            tparams = target_params(info.framework, info.adapter_type)
            if info.results_dir not in resolvers:
                resolvers[info.results_dir] = make_param_resolver(info.results_dir)
            resolver = resolvers[info.results_dir]
            dataset_exists = info.dataset_path is None or info.dataset_path.exists()
            gold_unv = gold_is_unverified(info.dataset_path)
            out.append(
                diagnose(
                    name=path.stem,
                    framework=info.framework,
                    config_path=str(path),
                    rows=rows,
                    target=target,
                    dataset_exists=dataset_exists,
                    gold_unverified=gold_unv,
                    target_params=tparams,
                    row_key=resolver,
                )
            )
    return out


_STATUS_ORDER = {"DUDOSO": 0, "SIN DATOS": 1, "RESUELTO": 2}


def print_legend() -> None:
    """Glosario de estados y anotaciones, para leer el tablero sin abrir el doc.

    Los umbrales se interpolan desde las constantes reales (TRIAGE_* y las de
    seed_protocol) para que la leyenda nunca se desincronice del comportamiento.
    SSOT del criterio: docs/PROTOCOLO_N_SEEDS.md (seccion "Triaje de casos").
    """
    print("Estados (clasificacion segun resultados previos COMPARABLES del CSV):")
    print(
        f"  DUDOSO    candidato a re-correr. Alguna de: mejora sin confirmar "
        f"(Rob < {CEILING_BASELINE_PTS:.0f} y Opt-Base > {NOISE_EPS_PTS:.1f});"
    )
    print(
        f"            alta varianza (rango Rob > {TRIAGE_VARIANCE_RANGE_PTS:.0f} pts); "
        f"poca evidencia (n < {TRIAGE_MIN_REFERENCE_ROWS}); o sin referencia comparable."
    )
    print(
        f"  RESUELTO  no re-correr. En techo (Rob >= {CEILING_BASELINE_PTS:.0f}) y estable "
        f"(rango Rob <= {TRIAGE_VARIANCE_RANGE_PTS:.0f}, sin margen Opt-Base)."
    )
    print("  SIN DATOS nunca corrido. Curar/decidir antes de gastar tokens.")
    print()
    print("Anotaciones por caso (el porque puntual, citando los numeros):")
    print("  -  razon del estado asignado")
    print("  !  advertencia: no bloquea pero exige confirmar (p.ej. gold_verificado=no, D-001)")
    print("  x  bloqueante: impide correr (dataset ausente -> la corrida haria [SKIP])")
    print()
    print("Columna N = nro de filas previas COMPARABLES (misma terna Modelo Tarea/Profesor/Juez")
    print("que usaria una corrida nueva y, en roles con effort/thinking, el mismo); las de")
    print("otro modelo u otro effort/thinking no cuentan como referencia.")
    print()


def print_targets(diags: list[Diagnosis]) -> None:
    """Muestra la terna de modelos objetivo por engine (Tarea / Profesor / Juez).

    Es el contexto imprescindible para leer el tablero: cuando un caso sale
    'sin referencia comparable', es respecto a ESTE par (de .env o env var). Sin
    el par, 'no hay pruebas' no se sabe contra que modelo se afirma.
    """
    seen: dict[str, list[tuple[tuple[str, str, str], dict]]] = {}
    for d in diags:
        pair = (d.target, d.target_params)
        if pair not in seen.setdefault(d.framework, []):
            seen[d.framework].append(pair)
    print("Modelo objetivo de una corrida nueva (de .env / env var), por engine:")
    for eng, pairs in sorted(seen.items()):
        for (task, refl, judge), params in pairs:
            t = task or "(sin definir)"
            r = refl or "(sin definir)"
            j = judge or "(no aplica)"
            print(
                f"  {eng:<5} Tarea: {t}  |  Profesor: {r}  |  Juez (RAG): {j}"
                f"{_describe_params(params)}"
            )
    print()


def print_board(diags: list[Diagnosis]) -> list[Diagnosis]:
    """Imprime el tablero ordenado (dudosos primero). Devuelve el orden mostrado."""
    ordered = sorted(diags, key=lambda d: (_STATUS_ORDER.get(d.status, 9), d.name))
    print("\n=== Triaje de casos (N seeds) ===\n")
    print_targets(ordered)
    print_legend()
    print(f"  {'#':>2}  {'ESTADO':<10} {'ENGINE':<5} {'N':>3}  CASO")
    print("  " + "-" * 60)
    for i, d in enumerate(ordered, 1):
        mark = "" if d.selectable else " (BLOQUEADO)"
        print(f"  {i:>2}  {d.status:<10} {d.framework:<5} {d.n_comparable:>3}  {d.name}{mark}")
        for r in d.reasons:
            print(f"        - {r}")
        for w in d.warnings:
            print(f"        ! {w}")
        for b in d.blockers:
            print(f"        x {b}")
    print()
    return ordered


def _prompt(text: str) -> str:
    """input() tolerante: sin terminal (EOF) o Ctrl-C devuelve '' (= sin seleccion)."""
    try:
        return input(text).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Triaje de casos N seeds: clasifica por resultados previos y prerequisitos."
    )
    parser.add_argument(
        "--list", action="store_true", help="Solo muestra el tablero; no pregunta ni corre."
    )
    parser.add_argument(
        "-n", "--seeds", type=int, default=5, help="Seeds por caso al lanzar (default 5)."
    )
    parser.add_argument(
        "-j", "--jobs", type=int, default=1, help="Corridas en paralelo al lanzar (default 1)."
    )
    args = parser.parse_args()

    diags = collect_diagnoses()
    if not diags:
        print("No se encontraron configs.", file=sys.stderr)
        return 1
    ordered = print_board(diags)

    if args.list:
        return 0

    dudosos = [d for d in ordered if d.status == "DUDOSO" and d.selectable]
    if not dudosos:
        print("No hay casos DUDOSOS seleccionables. Nada que re-correr.")
        return 0

    print("Casos DUDOSOS seleccionables:")
    for i, d in enumerate(dudosos, 1):
        print(f"  [{i}] {d.name} ({d.framework})")
    raw = _prompt("\nSeleccion (numeros separados por espacio/coma, 'all' o vacio para ninguno): ")
    if not raw:
        print("Sin seleccion. Fin.")
        return 0

    if raw.lower() in {"all", "todos"}:
        chosen = dudosos
    else:
        chosen = []
        for tok in raw.replace(",", " ").split():
            if not tok.isdigit() or not (1 <= int(tok) <= len(dudosos)):
                print(f"ERROR: seleccion invalida: '{tok}'", file=sys.stderr)
                return 1
            chosen.append(dudosos[int(tok) - 1])

    # Confirmacion extra si algun elegido tiene gold sin verificar.
    if any(d.warnings for d in chosen):
        print("\n[ATENCION] casos elegidos con advertencias:")
        for d in chosen:
            for w in d.warnings:
                print(f"  - {d.name}: {w}")
        if _prompt("Continuar igual? [s/N]: ").lower() not in {"s", "si", "y", "yes"}:
            print("Cancelado.")
            return 0

    cmd = [
        sys.executable,
        "-m",
        "shared.utils.seed_protocol",
        "-n",
        str(args.seeds),
        "-j",
        str(args.jobs),
    ]
    for d in chosen:
        cmd += ["--config", d.config_path]
    print(f"\n>>> Lanzando: {' '.join(cmd)}\n")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(cmd, env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())
