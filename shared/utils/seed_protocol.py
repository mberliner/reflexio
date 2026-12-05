"""
Protocolo de N seeds para reconocer mejoras reales (senal vs ruido).

Corre cada config N veces (seed nuevo por corrida, autogenerado por el entry
point) y agrega las filas resultantes de ``metricas_optimizacion.csv`` en
media +/- rango por caso, comparando contra las filas previas (la "referencia
previa").

Por que: una corrida unica no distingue mejora real de suerte. Este protocolo
reporta media, rango y desvio sobre N corridas, y senala el gap val-test
(indicador de sobreajuste) para decidir si una intervencion funciono.

Uso (siempre como modulo desde la raiz del repo):

    python -m shared.utils.seed_protocol \
        --config dspy_gepa_poc/configs/dynamic_cv_profile_v2.yaml \
        --config dspy_gepa_poc/configs/dynamic_cv_triage_v2.yaml \
        --config gepa_standalone/experiments/configs/cv_extraction_v2.yaml \
        --seeds 5

    # Solo agregar lo ya corrido (p. ej. tras run_dspy_total.sh), sin ejecutar:
    python -m shared.utils.seed_protocol --config <yaml> --report-only

    # Regresion de un upgrade de librerias: comparar A PROPOSITO contra la
    # referencia con otras versiones (por defecto se excluye, SPEC-100 FR-009):
    python -m shared.utils.seed_protocol --config <yaml> --seeds 5 --cross-versions

El framework (DSPy vs GEPA) y el CSV de metricas se infieren de la ruta del config.
"""

import argparse
import os
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from shared.llm.failures import EXIT_RATE_LIMIT
from shared.llm.providers import profile_for
from shared.logging.metadata import load_run_json, resolve_run_dir
from shared.paths import get_dspy_paths, get_gepa_paths

# Columnas del CSV compartido (ver shared/logging/csv_writer.py).
COL_RUN_ID = "Run ID"
COL_CASO = "Caso"
COL_MODELO_TASK = "Modelo Tarea"
COL_MODELO_PROF = "Modelo Profesor"
COL_MODELO_JUEZ = "Modelo Juez"
COL_BASE = "Baseline Score"
COL_OPT = "Optimizado Score"
COL_ROB = "Robustez Score"
COL_VERSIONS = "Versiones Librerias"
COL_RUN_DIR = "Run Directory"

# Umbrales del veredicto senal-vs-ruido (escala 0-100). SSOT de su semantica:
# docs/PROTOCOLO_N_SEEDS.md (seccion "Criterio de exito").
GAP_OVERFIT_PTS = 3.0  # gap val-test (Opt - Rob) por encima -> flag SOBREAJUSTE.
CEILING_BASELINE_PTS = 85.0  # baseline saturado: junto con delta plano -> flag TECHO.
NOISE_EPS_PTS = 0.5  # |delta| por debajo se considera plano (sin gradiente).


class ConfigInfo:
    """Metadatos de un config necesarios para correr y agregar su protocolo."""

    def __init__(self, config_path: str):
        self.path = Path(config_path)
        if not self.path.exists():
            raise FileNotFoundError(f"Config no encontrado: {self.path}")

        raw = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        case = raw.get("case", {})
        opt = raw.get("optimization", {})
        data = raw.get("data", {})

        norm = self.path.as_posix()
        # Ambos engines registran el 'title' en la columna Caso del CSV (campo
        # case unificado, ver LECCIONES_APRENDIDAS seccion 4); aceptamos title y
        # name para matchear sin importar cual se haya escrito.
        if "gepa_standalone" in norm:
            self.framework = "gepa"
            self.module = "gepa_standalone.universal_optimizer"
            paths = get_gepa_paths()
        elif "dspy_gepa_poc" in norm:
            self.framework = "dspy"
            self.module = "dspy_gepa_poc.reflexio_declarativa"
            paths = get_dspy_paths()
        else:
            raise ValueError(
                f"No puedo inferir framework desde la ruta: {self.path} "
                "(esperaba 'dspy_gepa_poc' o 'gepa_standalone')."
            )

        self.case_names = {case.get("title"), case.get("name")} - {None}
        self.summary_csv = paths.summary_csv
        self.results_dir = paths.results
        self.adapter_type = str((raw.get("adapter") or {}).get("type") or "")
        self.eval_repeats = int(opt.get("eval_repeats", 1))
        csv_filename = data.get("csv_filename")
        self.dataset_path = (paths.datasets / csv_filename) if csv_filename else None

    def label(self) -> str:
        return " / ".join(sorted(self.case_names)) or self.path.name


def parse_float(value: str | None) -> float | None:
    """Convierte '93,0100' (coma decimal) a float; None si no parsea."""
    if value is None:
        return None
    txt = str(value).strip().replace(",", ".")
    if not txt:
        return None
    try:
        return float(txt)
    except ValueError:
        return None


def read_rows(csv_path: Path, case_names: set[str]) -> list[dict[str, str]]:
    """Filas del CSV que pertenecen al caso (matcheando contra case_names)."""
    if not csv_path.exists():
        return []
    import csv as _csv

    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = _csv.DictReader(fh, delimiter=";")
        return [
            row
            for row in reader
            if row.get(COL_CASO) in case_names and row.get(COL_RUN_ID) not in (None, "", "PROMEDIO")
        ]


def summarize(values: list[float]) -> dict[str, Any]:
    """media, min, max, rango y desvio de una lista de scores."""
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "media": statistics.mean(values),
        "min": min(values),
        "max": max(values),
        "rango": max(values) - min(values),
        "desvio": statistics.pstdev(values) if len(values) > 1 else 0.0,
    }


def aggregate(rows: list[dict[str, str]]) -> dict[str, dict[str, Any]]:
    """Agrega Baseline/Optimizado/Robustez sobre un conjunto de filas."""
    cols = {"baseline": COL_BASE, "optimizado": COL_OPT, "robustez": COL_ROB}
    out: dict[str, dict[str, Any]] = {}
    for key, col in cols.items():
        vals = [v for v in (parse_float(r.get(col)) for r in rows) if v is not None]
        out[key] = summarize(vals)
    return out


@dataclass
class Verdict:
    """Diagnostico del lote nuevo: veredicto primario + flags + razones citadas."""

    primary: str  # MEJORA | REGRESION | RUIDO | SIN REFERENCIA
    flags: list[str]  # subconjunto de {SOBREAJUSTE, TECHO, ESTABILIZA}
    reasons: list[str]  # una linea por veredicto/flag, citando los numeros

    def tag(self) -> str:
        """Etiqueta compacta: 'PRIMARIO [FLAG1] [FLAG2]'."""
        return self.primary + "".join(f" [{f}]" for f in self.flags)


def _scaled(stats: dict[str, Any], key: str, scale: float) -> float | None:
    """Lee una metrica del resumen y la lleva a escala 0-100; None si falta."""
    val = stats.get(key)
    return val * scale if val is not None else None


def _models(row: dict[str, str]) -> tuple[str, str, str]:
    """Terna (tarea, profesor, juez) de una fila, con la cadena cruda.

    SPEC-106 FR-006: sin normalizar, ``azure/gpt-4o`` y ``openai/gpt-4o`` son
    modelos distintos. '' si falta la columna (p. ej. CSV sin migrar).
    """
    return (
        (row.get(COL_MODELO_TASK) or "").strip(),
        (row.get(COL_MODELO_PROF) or "").strip(),
        (row.get(COL_MODELO_JUEZ) or "").strip(),
    )


def filter_reference_by_models(
    before: list[dict[str, str]], new_rows: list[dict[str, str]]
) -> tuple[list[dict[str, str]], int]:
    """Filtra la referencia previa para igualar los modelos del lote nuevo.

    Comparar robustez entre modelos distintos invalida la conclusion (baseline
    confound, leccion 10). Solo son comparables las filas previas que usan el
    misma terna (tarea, profesor, juez) que el lote nuevo. Devuelve la referencia
    filtrada y cuantas filas se excluyeron. Sin lote nuevo, no filtra.
    """
    if not new_rows:
        return before, 0
    new_models = {_models(r) for r in new_rows}
    same = [r for r in before if _models(r) in new_models]
    return same, len(before) - len(same)


# Clave de parametros (SPEC-111 FR-002): ((rol, effort, thinking), ...) por rol
# cuyo proveedor registra effort/thinking (SPEC-125 FR-013). None = desconocida;
# () = sin tales roles.
ParamKey = tuple[tuple[str, str | None, str | None], ...]
ParamResolver = Callable[[dict[str, str]], ParamKey | None]
ROLE_COLUMNS = (
    ("task", COL_MODELO_TASK),
    ("reflection", COL_MODELO_PROF),
    ("judge", COL_MODELO_JUEZ),
)


def param_key(row: dict[str, str], run_json: dict | None) -> ParamKey | None:
    """Clave (effort, thinking) por rol con proveedor que lo registra (funcion pura).

    Solo aportan los roles cuyo perfil registra effort/thinking (columna no vacia). Falta de
    ``run.json``, de ``models.<rol>`` o de la clave ``effort``/``thinking`` ->
    None (desconocida, no se infiere). Un valor ``null`` presente es conocido.
    """
    key: list[tuple[str, str | None, str | None]] = []
    for role, col in ROLE_COLUMNS:
        model = (row.get(col) or "").strip()
        if not model or not profile_for(model).tracks_reasoning:
            continue
        models = run_json.get("models") if run_json else None
        data = models.get(role) if isinstance(models, dict) else None
        if not isinstance(data, dict) or "effort" not in data or "thinking" not in data:
            return None
        key.append((role, data["effort"], data["thinking"]))
    return tuple(key)


def make_param_resolver(results_dir: Path) -> ParamResolver:
    """Resolvedor con I/O: lee el ``run.json`` de ``Run Directory`` (cacheado)."""
    cache: dict[str, dict | None] = {}

    def resolver(row: dict[str, str]) -> ParamKey | None:
        if param_key(row, None) == ():  # sin roles con effort/thinking: nada que leer
            return ()
        value = row.get(COL_RUN_DIR) or ""
        if value not in cache:
            cache[value] = load_run_json(resolve_run_dir(results_dir, value))
        return param_key(row, cache[value])

    return resolver


@dataclass
class ParamFilter:
    """Resultado de igualar la referencia previa a effort/thinking del lote nuevo."""

    rows: list[dict[str, str]]
    excluded: int = 0  # misma terna, otra clave conocida: descartadas
    unknown: int = 0  # conservadas con clave desconocida


def _describe_key(key: ParamKey) -> str:
    """'reflection effort=medium thinking=adaptive'; '' si la clave es vacia."""
    return ", ".join(f"{role} effort={e} thinking={t}" for role, e, t in key)


def filter_reference_by_params(
    before: list[dict[str, str]],
    new_rows: list[dict[str, str]],
    resolver: ParamResolver | None = None,
) -> ParamFilter:
    """Filtra la referencia previa por effort/thinking (SPEC-111 FR-003).

    Se aplica despues de igualar la terna de modelos. Sin resolvedor o sin claves
    conocidas en el lote nuevo no filtra; clave igual se conserva; desconocida se
    conserva y se cuenta; otra clave conocida se excluye. Pura (sin I/O propio).
    """
    if resolver is None:
        return ParamFilter(rows=list(before))
    new_keys = {resolver(r) for r in new_rows} - {None}
    if not new_keys:
        return ParamFilter(rows=list(before))
    out = ParamFilter(rows=[])
    for row in before:
        key = resolver(row)
        if key is None:
            out.rows.append(row)
            out.unknown += 1
        elif key in new_keys:
            out.rows.append(row)
        else:
            out.excluded += 1
    return out


def mixed_param_keys(before: list[dict[str, str]], resolver: ParamResolver | None) -> bool:
    """True si alguna terna de la referencia tiene 2+ claves conocidas no vacias (FR-004)."""
    if resolver is None:
        return False
    seen: dict[tuple[str, str, str], set[ParamKey]] = {}
    for row in before:
        key = resolver(row)
        if key:
            seen.setdefault(_models(row), set()).add(key)
    return any(len(keys) > 1 for keys in seen.values())


def _versions(row: dict[str, str]) -> str:
    """Versiones de librerias de una fila ('' si no se registraron: fila legacy)."""
    return (row.get(COL_VERSIONS) or "").strip()


@dataclass
class VersionFilter:
    """Resultado de igualar la referencia previa a las versiones del lote nuevo."""

    rows: list[dict[str, str]]  # referencia que queda
    excluded: int = 0  # filas con otras versiones, descartadas
    unknown: int = 0  # filas conservadas sin versiones registradas (legacy)
    cross: int = 0  # filas con otras versiones conservadas por cross_versions


def filter_reference_by_versions(
    before: list[dict[str, str]],
    new_rows: list[dict[str, str]],
    cross_versions: bool = False,
) -> VersionFilter:
    """Filtra la referencia previa para igualar las versiones de librerias (FR-009).

    Un cambio de dspy/gepa/litellm/openai cambia el optimizador, la evaluacion o
    el transporte: mezclar filas de versiones distintas atribuiria al cambio
    evaluado un efecto que es de las librerias. Reglas:

    - sin versiones conocidas en el lote nuevo: no filtra (nada contra que igualar);
    - fila previa con las mismas versiones: se conserva;
    - fila previa sin versiones registradas (legacy, anterior a FR-009): se
      conserva y se cuenta como ``unknown`` (comparabilidad no verificable);
    - fila previa con otras versiones: se excluye, salvo ``cross_versions=True``
      (regresion deliberada de un upgrade), en cuyo caso se conserva como ``cross``.
    """
    new_versions = {_versions(r) for r in new_rows} - {""}
    if not new_versions:
        return VersionFilter(rows=list(before))
    out = VersionFilter(rows=[])
    for row in before:
        v = _versions(row)
        if v in new_versions:
            out.rows.append(row)
        elif not v:
            out.rows.append(row)
            out.unknown += 1
        elif cross_versions:
            out.rows.append(row)
            out.cross += 1
        else:
            out.excluded += 1
    return out


def verdict(
    agg_new: dict[str, dict[str, Any]],
    agg_before: dict[str, dict[str, Any]],
    scale: float,
) -> Verdict:
    """Decide MEJORA/REGRESION/RUIDO sobre la robustez vs la referencia previa.

    Funcion pura (sin I/O): codifica el criterio de exito de
    docs/PROTOCOLO_N_SEEDS.md. El primario compara el rango de Robustez del lote
    nuevo contra la referencia previa (no se solapan -> senal; se solapan ->
    ruido). Los flags son independientes y pueden coexistir con cualquier
    primario. Todo en escala 0-100 (via ``scale``).
    """
    flags: list[str] = []
    reasons: list[str] = []

    base = agg_new.get("baseline", {})
    opt = agg_new.get("optimizado", {})
    rob = agg_new.get("robustez", {})

    base_m = _scaled(base, "media", scale)
    opt_m = _scaled(opt, "media", scale)
    rob_m = _scaled(rob, "media", scale)

    # Flag SOBREAJUSTE: el optimizado sube en val pero no generaliza a test.
    if opt_m is not None and rob_m is not None:
        gap = opt_m - rob_m
        if gap > GAP_OVERFIT_PTS:
            flags.append("SOBREAJUSTE")
            reasons.append(
                f"gap val-test {gap:+.2f} > {GAP_OVERFIT_PTS:.0f} pts "
                "(Opt sube en val, no generaliza a test)"
            )

    # Flag TECHO: baseline ya saturado Y la optimizacion no mueve la aguja.
    if base_m is not None and opt_m is not None:
        delta_ob = opt_m - base_m
        if base_m >= CEILING_BASELINE_PTS and delta_ob <= NOISE_EPS_PTS:
            flags.append("TECHO")
            reasons.append(
                f"baseline {base_m:.2f} >= {CEILING_BASELINE_PTS:.0f} y "
                f"Opt-Base {delta_ob:+.2f} <= {NOISE_EPS_PTS} (sin gradiente)"
            )

    # Primario: relacion de la Robustez del lote nuevo con la referencia previa.
    rob_b = agg_before.get("robustez", {}) if agg_before else {}
    if not rob_b.get("n") or rob_m is None:
        reasons.append("sin referencia previa en el CSV; solo aplican flags internos")
        return Verdict(primary="SIN REFERENCIA", flags=flags, reasons=reasons)

    new_min = _scaled(rob, "min", scale)
    new_max = _scaled(rob, "max", scale)
    b_min = _scaled(rob_b, "min", scale)
    b_max = _scaled(rob_b, "max", scale)
    b_m = _scaled(rob_b, "media", scale)
    delta = rob_m - b_m
    overlap = max(new_min, b_min) <= min(new_max, b_max)
    ranges = (
        f"Rob nuevo [{new_min:.1f}..{new_max:.1f}] vs referencia "
        f"[{b_min:.1f}..{b_max:.1f}]; delta {delta:+.2f}"
    )

    if not overlap and delta > 0:
        primary = "MEJORA"
        reasons.append(f"rangos disjuntos y por encima: {ranges}")
    elif not overlap and delta < 0:
        primary = "REGRESION"
        reasons.append(f"rangos disjuntos y por debajo: {ranges}")
    else:
        primary = "RUIDO"
        reasons.append(f"rangos se solapan (delta indistinguible del ruido): {ranges}")

    # Flag ESTABILIZA: cae la varianza entre seeds (cuenta como exito por SSOT).
    new_rng = _scaled(rob, "rango", scale)
    b_rng = _scaled(rob_b, "rango", scale)
    if new_rng is not None and b_rng is not None and new_rng < b_rng:
        flags.append("ESTABILIZA")
        reasons.append(
            f"rango Rob cae {b_rng:.2f} -> {new_rng:.2f} "
            "(la intervencion estabilizo la seleccion del prompt)"
        )

    return Verdict(primary=primary, flags=flags, reasons=reasons)


@dataclass(frozen=True)
class SeedRunResult:
    """Resultado de ``run_seeds`` (SPEC-115 FR-012)."""

    failures: int
    rate_limited: bool
    not_run: int


def run_seeds(
    info: ConfigInfo,
    seeds: int,
    jobs: int,
    *,
    cooldown: int = 0,
    runner: Callable[..., Any] = subprocess.run,
    popen: Callable[..., Any] = subprocess.Popen,
    sleep: Callable[[float], None] = time.sleep,
) -> SeedRunResult:
    """Lanza ``seeds`` invocaciones del entry point.

    Ante ``returncode == 75`` (limite del proveedor, SPEC-115 FR-012) no lanza
    mas seeds: con ``jobs > 1`` los procesos ya en curso se esperan, no se matan.
    ``cooldown`` (segundos) pausa entre seeds solo con ``jobs == 1``.
    """
    cmd_base = [sys.executable, "-m", info.module, "--config", str(info.path)]
    # Forzar UTF-8 en el subprocess: en Windows el entry point imprime caracteres
    # Unicode (p. ej. '->') y stdout heredado en cp1252 crashea con UnicodeEncodeError.
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    failures = 0
    rate_limited = False
    launched = 0
    procs: list[Any] = []

    def drain(pool: list[Any]) -> tuple[int, bool]:
        fails = 0
        limited = False
        for p in pool:
            code = p.wait()
            if code == EXIT_RATE_LIMIT:
                limited = True
            if code != 0:
                fails += 1
        return fails, limited

    for i in range(1, seeds + 1):
        if jobs <= 1 and i > 1 and cooldown > 0:
            print(f"  Pausa BATCH_COOLDOWN={cooldown} s", flush=True)
            sleep(cooldown)
        print(f"  [{info.label()}] seed {i}/{seeds} ...", flush=True)
        launched = i
        if jobs <= 1:
            code = runner(cmd_base, env=env).returncode
            if code != 0:
                failures += 1
            if code == EXIT_RATE_LIMIT:
                rate_limited = True
                break
        else:
            procs.append(popen(cmd_base, env=env))
            if len(procs) >= jobs:
                fails, limited = drain(procs)
                failures += fails
                procs = []
                if limited:
                    rate_limited = True
                    break
    fails, limited = drain(procs)
    failures += fails
    rate_limited = rate_limited or limited
    not_run = seeds - launched if rate_limited else 0
    if rate_limited:
        print(
            f"  [STOP] limite del proveedor (codigo {EXIT_RATE_LIMIT}): "
            f"{not_run} seeds sin ejecutar",
            flush=True,
        )
    return SeedRunResult(failures=failures, rate_limited=rate_limited, not_run=not_run)


def _read_cooldown(parser: argparse.ArgumentParser) -> int:
    """Lee ``BATCH_COOLDOWN`` (entero >= 0, default 0); invalido -> error."""
    raw = os.environ.get("BATCH_COOLDOWN", "0") or "0"
    if not re.fullmatch(r"[0-9]+", raw):
        parser.error(f"BATCH_COOLDOWN invalido: '{raw}' (entero >= 0, segundos entre seeds)")
    return int(raw)


def fmt(stats: dict[str, Any], scale: float) -> str:
    """Formatea un resumen como 'media +/- rango (min..max), n=N'."""
    if not stats.get("n"):
        return "sin datos"
    return (
        f"{stats['media'] * scale:6.2f} +/- {stats['rango'] * scale:5.2f} "
        f"({stats['min'] * scale:6.2f}..{stats['max'] * scale:6.2f})  "
        f"desvio={stats['desvio'] * scale:5.2f}  n={stats['n']}"
    )


def report(
    info: ConfigInfo,
    before: list[dict],
    after: list[dict],
    cross_versions: bool = False,
    resolver: ParamResolver | None = None,
) -> None:
    """Imprime resumen del caso: referencia previa, lote nuevo y veredicto."""
    before_ids = {r[COL_RUN_ID] for r in before}
    new_rows = [r for r in after if r[COL_RUN_ID] not in before_ids]

    # Comparabilidad por modelo: solo es valido comparar contra filas previas que
    # usan los mismos modelos que el lote nuevo (baseline confound, leccion 10).
    before, excluded_ref = filter_reference_by_models(before, new_rows)
    # Comparabilidad por effort/thinking de los roles que lo registran (SPEC-111 FR-003).
    pf = filter_reference_by_params(before, new_rows, resolver)
    before = pf.rows
    # Comparabilidad por versiones de librerias (SPEC-100 FR-009).
    vf = filter_reference_by_versions(before, new_rows, cross_versions)
    before = vf.rows

    # Escala: GEPA guarda 0-1; DSPy guarda 0-100. Normalizamos a 0-100 al mostrar.
    sample = new_rows or after or before
    scale = 100.0
    if sample:
        opt_vals = [parse_float(r.get(COL_OPT)) for r in sample]
        opt_vals = [v for v in opt_vals if v is not None]
        if opt_vals and max(opt_vals) <= 1.0:
            scale = 100.0  # ya viene 0-1 -> *100
        else:
            scale = 1.0  # ya viene 0-100

    print(f"\n=== {info.label()} ({info.framework}, eval_repeats={info.eval_repeats}) ===")

    if excluded_ref:
        nm = ", ".join(
            sorted(
                f"{t or '?'}/{p or '?'}/{j or '-'}" for t, p, j in {_models(r) for r in new_rows}
            )
        )
        print(
            f"  [WARN] referencia previa: {excluded_ref} fila(s) excluidas por usar "
            f"modelos != lote nuevo ({nm}); no son comparables."
        )
    elif not new_rows and before and len({_models(r) for r in before}) > 1:
        print(
            "  [WARN] la referencia previa mezcla modelos distintos; sin lote nuevo "
            "no se filtra. Corre seeds para comparar dentro del mismo modelo."
        )

    if pf.excluded:
        desc = "; ".join(
            sorted({_describe_key(k) for k in {resolver(r) for r in new_rows} - {None} if k})
        )
        print(
            f"  [WARN] referencia previa: {pf.excluded} fila(s) excluidas: misma terna de "
            f"modelos pero otro effort/thinking (lote nuevo: {desc}); no son comparables."
        )
    elif not new_rows and mixed_param_keys(before, resolver):
        print(
            "  [WARN] la referencia previa mezcla effort/thinking distintos con la misma "
            "terna; sin lote nuevo no se filtra."
        )
    if pf.unknown:
        print(
            f"  [WARN] referencia previa: {pf.unknown} fila(s) sin effort/thinking "
            "verificable (sin run.json o anterior a SPEC-103); se conservan."
        )

    new_versions = sorted({_versions(r) for r in new_rows} - {""})
    if new_versions:
        print(f"  Versiones lote nuevo: {' | '.join(new_versions)}")
    if vf.excluded:
        print(
            f"  [WARN] referencia previa: {vf.excluded} fila(s) excluidas por usar "
            "versiones de librerias != lote nuevo; no son comparables. Para medir "
            "a proposito un upgrade, usar --cross-versions."
        )
    if vf.cross:
        print(
            f"  [WARN] --cross-versions: {vf.cross} fila(s) de referencia con otras "
            "versiones de librerias; el veredicto mide el efecto del cambio de librerias."
        )
    if vf.unknown:
        print(
            f"  [WARN] referencia previa: {vf.unknown} fila(s) sin versiones de "
            "librerias registradas (anteriores a FR-009); comparabilidad de "
            "librerias no verificable para esas filas."
        )

    agg_new = aggregate(new_rows) if new_rows else {}
    agg_b = aggregate(before) if before else {}

    if new_rows:
        print(f"  Lote nuevo (N={len(new_rows)}):")
        print(f"    Baseline   : {fmt(agg_new['baseline'], scale)}")
        print(f"    Optimizado : {fmt(agg_new['optimizado'], scale)}")
        print(f"    Robustez   : {fmt(agg_new['robustez'], scale)}")
        om = agg_new["optimizado"].get("media")
        rm = agg_new["robustez"].get("media")
        if om is not None and rm is not None:
            gap = (om - rm) * scale
            flag = "  <- posible sobreajuste" if gap > GAP_OVERFIT_PTS else ""
            print(f"    Gap val-test (opt-rob): {gap:+.2f} pts{flag}")

    if before:
        print(f"  Referencia previa (N={len(before)}):")
        print(f"    Optimizado : {fmt(agg_b['optimizado'], scale)}")
        print(f"    Robustez   : {fmt(agg_b['robustez'], scale)}")
        if new_rows:
            d_rob = (agg_new["robustez"]["media"] - agg_b["robustez"]["media"]) * scale
            print(f"    Delta robustez vs referencia previa: {d_rob:+.2f} pts (media)")

    if new_rows:
        v = verdict(agg_new, agg_b, scale)
        print(f"  Veredicto: {v.tag()}")
        for reason in v.reasons:
            print(f"    -> {reason}")

    if not new_rows and not before:
        print("  Sin filas en el CSV todavia.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Protocolo de N seeds: corre y agrega media +/- rango por caso."
    )
    parser.add_argument(
        "--config",
        action="append",
        required=True,
        dest="configs",
        help="Ruta a config YAML (repetible).",
    )
    parser.add_argument(
        "-n", "--seeds", type=int, default=5, help="Corridas por config (default 5)."
    )
    parser.add_argument(
        "-j", "--jobs", type=int, default=1, help="Corridas en paralelo (default 1)."
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="No ejecuta; solo agrega las filas ya presentes en el CSV.",
    )
    parser.add_argument(
        "--cross-versions",
        action="store_true",
        help=(
            "Conserva en la referencia las filas con otras versiones de librerias "
            "(por defecto se excluyen). Para la regresion de un upgrade (D-018)."
        ),
    )
    args = parser.parse_args()

    if args.seeds < 1:
        parser.error("--seeds debe ser >= 1")

    cooldown = 0 if args.report_only else _read_cooldown(parser)
    jobs = max(1, args.jobs)
    if cooldown > 0 and jobs > 1:
        print("[WARN] BATCH_COOLDOWN solo aplica con --jobs 1; se ignora.", file=sys.stderr)
        cooldown = 0

    infos = [ConfigInfo(c) for c in args.configs]
    ran_any = False

    for idx, info in enumerate(infos):
        before = read_rows(info.summary_csv, info.case_names)
        resolver = make_param_resolver(info.results_dir)

        if not args.report_only:
            if info.dataset_path is not None and not info.dataset_path.exists():
                print(
                    f"\n[SKIP] {info.label()}: falta el dataset {info.dataset_path}. "
                    "Es un PREREQUISITO (curar datos reales). No se ejecuta este caso.",
                    file=sys.stderr,
                )
                report(info, before, before, args.cross_versions, resolver)
                continue
            if ran_any and cooldown > 0:
                print(f"\n  Pausa BATCH_COOLDOWN={cooldown} s entre configs", flush=True)
                time.sleep(cooldown)
            print(f"\n>>> Corriendo {args.seeds} seeds: {info.label()}")
            result = run_seeds(info, args.seeds, jobs, cooldown=cooldown)
            ran_any = True
            if result.failures:
                print(
                    f"  [WARN] {result.failures}/{args.seeds} corridas fallaron.",
                    file=sys.stderr,
                )
            if result.rate_limited:
                after = read_rows(info.summary_csv, info.case_names)
                report(info, before, after, args.cross_versions, resolver)
                for rest in infos[idx + 1 :]:
                    print(
                        f"\n[SKIP] {rest.label()}: limite del proveedor "
                        f"(codigo {EXIT_RATE_LIMIT}); no se ejecuta este caso.",
                        file=sys.stderr,
                    )
                return EXIT_RATE_LIMIT

        after = read_rows(info.summary_csv, info.case_names)
        report(info, before, after, args.cross_versions, resolver)

    print(
        "\nReconocer exito: el rango del lote nuevo NO debe solaparse con la "
        "referencia previa (veredicto MEJORA), y el gap val-test debe ser "
        f"<= {GAP_OVERFIT_PTS:.0f} pts. Una sola mejor corrida no cuenta."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
