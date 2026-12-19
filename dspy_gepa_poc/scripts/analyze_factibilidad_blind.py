"""Analiza resultados de evaluacion ciega en `flujo_intents_triage_factibilidad_blind_v1`.

Uso (desde la raiz del repo):
    python -m dspy_gepa_poc.scripts.analyze_factibilidad_blind
    python -m dspy_gepa_poc.scripts.analyze_factibilidad_blind --results-dir <dir> --json-out <file>

Agrupa corridas de baselines (n repeticiones) y programas congelados por profesor
(incluidos controles por effort como `sonnet-high`), separa los 36 casos principales
del grupo `ambiguo` (`BLD-FAC-05`), calcula exactitud, macro-F1, recall por clase y
subgrupo, pares minimos, diagnostico de atajos, auditoria de prompts y bootstrap
jerarquico pareado por caso y corrida.

No hace llamadas LLM ni modifica `.env` ni archivos de resultados.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

VALID_LABELS: tuple[str, ...] = (
    "avanza_fast_gate",
    "avanza_con_redisenio",
    "no_avanza",
)
SHORT_LABELS: dict[str, str] = {
    "avanza_fast_gate": "A(fast)",
    "avanza_con_redisenio": "B(redi)",
    "no_avanza": "C(noav)",
}
SUBGROUPS: tuple[str, ...] = (
    "A-core",
    "A-frontera",
    "B-core",
    "B-frontera",
    "C-a-core",
    "C-a-frontera",
    "C-b-core",
    "C-b-frontera",
    "ambiguo",
)
BASE_PROMPT_CHARS = 1122
DEFAULT_RESULTS_DIR = Path("dspy_gepa_poc/results/baselines/factibilidad_blind_v1")
DEFAULT_DATASET = Path("dspy_gepa_poc/datasets/flujo_intents_triage_factibilidad_blind_v1.csv")
DEFAULT_RUNS_DIR = Path("dspy_gepa_poc/results/runs")
DEFAULT_METRICS_CSV = Path("dspy_gepa_poc/results/experiments/metricas_optimizacion.csv")


@dataclass(frozen=True)
class CaseMeta:
    """Metadata externa al input del set ciego de factibilidad."""

    case_id: str
    gold: str
    grupo: str
    humano: str
    par_id: str
    gold_verificado: str
    tipo_intent: str
    datos_req: str
    has_homologado: bool
    has_catalogo: bool
    ficha_len: int


def parse_spanish_float(value: str | float | None) -> float | None:
    """Parsea numeros con coma o punto decimal del CSV de metricas."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def load_blind_meta(csv_path: Path) -> dict[str, CaseMeta]:
    """Carga metadata y rasgos de diagnostico del CSV ciego."""
    meta: dict[str, CaseMeta] = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ficha = row["ficha"]
            m_tipo = re.search(r"Tipo de intent:\s*(.+)", ficha)
            m_datos = re.search(r"Datos requeridos:\s*(.+)", ficha)
            lower = ficha.lower()
            cid = row["case_id"].strip()
            meta[cid] = CaseMeta(
                case_id=cid,
                gold=row["factibilidad"].strip(),
                grupo=row["grupo"].strip(),
                humano=row["humano"].strip(),
                par_id=row.get("par_id", "").strip(),
                gold_verificado=row.get("gold_verificado", "").strip(),
                tipo_intent=m_tipo.group(1).strip() if m_tipo else "",
                datos_req=m_datos.group(1).strip() if m_datos else "",
                has_homologado="homologad" in lower,
                has_catalogo=("catalogo" in lower or "catálogo" in lower),
                ficha_len=len(ficha),
            )
    return meta


def load_metrics_csv(csv_path: Path) -> dict[str, dict[str, str]]:
    """Indexa `metricas_optimizacion.csv` (delimitado por `;`) por nombre de carpeta."""
    if not csv_path.is_file():
        return {}
    by_run: dict[str, dict[str, str]] = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter=";"):
            run_dir = (row.get("Run Directory") or "").strip()
            if run_dir:
                by_run[Path(run_dir).name] = row
    return by_run


def load_run_artifacts(runs_dir: Path, run_name: str) -> dict[str, Any]:
    """Lee instrucciones del programa guardado y telemetria de `run.json` si existen."""
    info: dict[str, Any] = {
        "prompt_chars": None,
        "prompt_changed": None,
        "mentions_train_template": False,
        "mentions_privacidad": False,
        "mentions_ley_25326": False,
        "mentions_tst_fac": False,
        "effort": None,
        "thinking": None,
        "refl_calls": None,
        "refl_out_tokens": None,
        "refl_out_per_call": None,
        "frameworks": None,
    }
    run_path = runs_dir / run_name
    prog_path = run_path / "optimized_program.json"
    if prog_path.is_file():
        prog = json.loads(prog_path.read_text(encoding="utf-8"))
        instr = ""
        for val in prog.values():
            if isinstance(val, dict) and isinstance(val.get("signature"), dict):
                instr = str(val["signature"].get("instructions", ""))
                break
        if instr:
            lo = instr.lower()
            info["prompt_chars"] = len(instr)
            info["prompt_changed"] = len(instr) != BASE_PROMPT_CHARS
            info["mentions_train_template"] = any(
                frag in lo
                for frag in (
                    "sin datos personales; revisi",
                    "sin datos personales; revision",
                    "texto generico repetido",
                    "texto genérico repetido",
                )
            )
            info["mentions_privacidad"] = "privac" in lo
            info["mentions_ley_25326"] = ("ley 25" in lo) or ("ley de protecc" in lo)
            info["mentions_tst_fac"] = "tst-fac" in lo

    rj_path = run_path / "run.json"
    if rj_path.is_file():
        rj = json.loads(rj_path.read_text(encoding="utf-8"))
        refl = (rj.get("models") or {}).get("reflection") or {}
        usage = (rj.get("usage") or {}).get("reflection") or {}
        calls = usage.get("calls")
        out_tok = usage.get("completion_tokens", usage.get("output_tokens"))
        info["effort"] = refl.get("effort")
        info["thinking"] = refl.get("thinking")
        info["refl_calls"] = calls
        info["refl_out_tokens"] = out_tok
        if isinstance(calls, int) and calls > 0 and isinstance(out_tok, int):
            info["refl_out_per_call"] = out_tok / calls
        info["frameworks"] = rj.get("frameworks")
    return info


def classify_result_file(filename: str) -> tuple[str, str, str]:
    """Clasifica un JSON del directorio de resultados como `(kind, group_key, run_id)`.

    Convenciones soportadas:
    - `sanity_orig_<run_name>.json` -> `("sanity", "sanity", run_name)`
    - `baseline_gpt41mini[_rN].json` -> `("baseline", "baseline:gpt41mini", stem)`
    - `baseline_flashlite_low[_rN].json` -> `("baseline", "baseline:flashlite_low", stem)`
    - `prog_<slug>_flujo_<rest>.json` -> `("teacher", f"teacher:{slug}", f"flujo_{rest}")`
    """
    stem = filename[:-5] if filename.endswith(".json") else filename
    if stem.startswith("sanity_orig_"):
        return "sanity", "sanity", stem[len("sanity_orig_") :]
    if stem.startswith("baseline_"):
        base_group = re.sub(r"_r\d+$", "", stem[len("baseline_") :])
        return "baseline", f"baseline:{base_group}", stem
    if stem.startswith("prog_"):
        rest = stem[len("prog_") :]
        if "_flujo_" in rest:
            slug, run_tail = rest.split("_flujo_", 1)
            return "teacher", f"teacher:{slug}", f"flujo_{run_tail}"
        slug, _, run_tail = rest.partition("_")
        return "teacher", f"teacher:{slug}", run_tail or rest
    return "other", stem, stem


def accuracy_pct(cases: list[dict[str, Any]]) -> float:
    """Porcentaje de aciertos (`score == 1.0`) sobre la lista de casos."""
    if not cases:
        return 0.0
    hits = sum(1 for c in cases if float(c.get("score", 0.0)) == 1.0)
    return hits / len(cases) * 100.0


def macro_f1_pct(cases: list[dict[str, Any]], labels: tuple[str, ...] = VALID_LABELS) -> float:
    """Macro-F1 en porcentaje (0..100) sobre el conjunto de etiquetas dado."""
    if not cases:
        return 0.0
    f1s: list[float] = []
    for lbl in labels:
        tp = sum(
            1
            for c in cases
            if (c.get("gold") or {}).get("factibilidad") == lbl
            and (c.get("pred") or {}).get("factibilidad") == lbl
        )
        fp = sum(
            1
            for c in cases
            if (c.get("gold") or {}).get("factibilidad") != lbl
            and (c.get("pred") or {}).get("factibilidad") == lbl
        )
        fn = sum(
            1
            for c in cases
            if (c.get("gold") or {}).get("factibilidad") == lbl
            and (c.get("pred") or {}).get("factibilidad") != lbl
        )
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        f1s.append(f1)
    return (sum(f1s) / len(f1s)) * 100.0


def _stats(vals: list[float]) -> dict[str, float]:
    return {
        "n": len(vals),
        "mean": statistics.mean(vals),
        "sd": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        "min": min(vals),
        "max": max(vals),
    }


def hierarchical_paired_bootstrap(
    runs_a: list[dict[str, float]],
    runs_b: list[dict[str, float]],
    case_ids: list[str],
    *,
    n_reps: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Bootstrap pareado por caso (fijo y jerarquico `casos x corridas`) para `B - A`.

    Devuelve la diferencia observada en puntos porcentuales (`B - A`), los conteos de
    casos ganados/perdidos/empatados por `B` y los IC95% + p-values bilaterales para:
    - `case_only`: remuestrea solo los casos (trata las corridas observadas como fijas).
    - `hierarchical`: remuestrea casos y corridas dentro de cada brazo (captura ambas
      fuentes de varianza).
    """
    if not runs_a or not runs_b or not case_ids:
        raise ValueError("runs_a, runs_b y case_ids deben ser no vacios")

    na, nb, nc = len(runs_a), len(runs_b), len(case_ids)
    pa = [[float(r[cid]) for cid in case_ids] for r in runs_a]
    pb = [[float(r[cid]) for cid in case_ids] for r in runs_b]
    mean_a = [sum(pa[k][i] for k in range(na)) / na for i in range(nc)]
    mean_b = [sum(pb[k][i] for k in range(nb)) / nb for i in range(nc)]
    obs_pp = (sum(mean_b) - sum(mean_a)) / nc * 100.0

    wins_b = sum(1 for i in range(nc) if mean_b[i] > mean_a[i])
    wins_a = sum(1 for i in range(nc) if mean_a[i] > mean_b[i])
    ties = nc - wins_b - wins_a

    # Remuestreo estadistico determinista (no criptografico).
    rng = random.Random(seed)  # nosec B311
    diffs_case: list[float] = []
    diffs_hier: list[float] = []
    for _ in range(n_reps):
        idx_c = [rng.randrange(nc) for _ in range(nc)]
        diffs_case.append(sum(mean_b[i] - mean_a[i] for i in idx_c) / nc * 100.0)

        idx_a = [rng.randrange(na) for _ in range(na)]
        idx_b = [rng.randrange(nb) for _ in range(nb)]
        ma = sum(pa[k][i] for k in idx_a for i in idx_c) / (na * nc)
        mb = sum(pb[k][i] for k in idx_b for i in idx_c) / (nb * nc)
        diffs_hier.append((mb - ma) * 100.0)

    def _summarize(diffs: list[float]) -> dict[str, float]:
        ordered = sorted(diffs)
        lo = ordered[int(0.025 * n_reps)]
        hi = ordered[min(n_reps - 1, int(0.975 * n_reps))]
        lt = sum(1 for d in ordered if d < 0.0)
        eq = sum(1 for d in ordered if d == 0.0)
        p_neg = (lt + 0.5 * eq) / n_reps
        p_two = min(1.0, 2.0 * min(p_neg, 1.0 - p_neg))
        return {"ci_low": lo, "ci_high": hi, "p_value": p_two}

    return {
        "diff_pp": obs_pp,
        "wins_b": wins_b,
        "wins_a": wins_a,
        "ties": ties,
        "case_only": _summarize(diffs_case),
        "hierarchical": _summarize(diffs_hier),
    }


def _group_order(keys: list[str]) -> list[str]:
    preferred = [
        "baseline:gpt41mini",
        "teacher:sonnet",
        "teacher:sonnet-high",
        "teacher:4-neon",
        "teacher:4-carbon",
        "teacher:fable",
        "baseline:flashlite_low",
    ]
    rank = {k: i for i, k in enumerate(preferred)}
    return sorted(keys, key=lambda k: (rank.get(k, 999), k))


def analyze_directory(
    results_dir: Path,
    dataset_path: Path,
    *,
    runs_dir: Path = DEFAULT_RUNS_DIR,
    metrics_csv: Path = DEFAULT_METRICS_CSV,
    bootstrap_reps: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Ejecuta el analisis completo sobre un directorio de JSONs de `baseline_only`."""
    meta = load_blind_meta(dataset_path)
    orig_metrics = load_metrics_csv(metrics_csv)
    json_files = sorted(results_dir.glob("*.json"))
    if not json_files:
        raise FileNotFoundError(f"No se encontraron JSONs en {results_dir}")

    sanity_runs: list[dict[str, Any]] = []
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    total_cost = 0.0
    total_not_eval = 0
    total_bad_label = 0

    for path in json_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        split_data = (payload.get("splits") or {}).get("test") or {}
        cases: list[dict[str, Any]] = split_data.get("cases") or []
        cost = float(payload.get("cost_usd", 0.0) or 0.0)
        not_eval = sum(1 for c in cases if not c.get("evaluated", False))
        bad_label = sum(
            1 for c in cases if (c.get("pred") or {}).get("factibilidad") not in VALID_LABELS
        )
        total_cost += cost
        total_not_eval += not_eval
        total_bad_label += bad_label

        kind, gkey, run_id = classify_result_file(path.name)
        if kind == "sanity":
            orig = orig_metrics.get(run_id, {})
            sanity_runs.append(
                {
                    "file": path.name,
                    "run_id": run_id,
                    "n_cases": len(cases),
                    "accuracy": accuracy_pct(cases),
                    "cost_usd": cost,
                    "orig_robustez": parse_spanish_float(orig.get("Robustez Score")),
                    "orig_opt": parse_spanish_float(orig.get("Optimizado Score")),
                    "orig_run_id": orig.get("Run ID"),
                }
            )
            continue

        cases_main = [c for c in cases if meta[c["case_id"]].grupo != "ambiguo"]
        cases_core = [c for c in cases_main if meta[c["case_id"]].grupo.endswith("-core")]
        cases_front = [c for c in cases_main if meta[c["case_id"]].grupo.endswith("-frontera")]
        cases_amb = [c for c in cases if meta[c["case_id"]].grupo == "ambiguo"]

        artifacts = load_run_artifacts(runs_dir, run_id) if kind == "teacher" else {}
        orig = orig_metrics.get(run_id, {}) if kind == "teacher" else {}

        groups[gkey].append(
            {
                "file": path.name,
                "kind": kind,
                "run_id": run_id,
                "cost_usd": cost,
                "not_evaluated": not_eval,
                "bad_label": bad_label,
                "main36": accuracy_pct(cases_main),
                "macro_f1": macro_f1_pct(cases_main),
                "core": accuracy_pct(cases_core),
                "frontera": accuracy_pct(cases_front),
                "ambiguo": accuracy_pct(cases_amb) if cases_amb else None,
                "ambiguo_pred": (
                    (cases_amb[0].get("pred") or {}).get("factibilidad") if cases_amb else None
                ),
                "scores_by_case": {c["case_id"]: float(c.get("score", 0.0)) for c in cases},
                "cases": cases,
                "artifacts": artifacts,
                "orig_train_cost": parse_spanish_float(orig.get("Costo Real USD")),
                "orig_opt": parse_spanish_float(orig.get("Optimizado Score")),
                "orig_rob": parse_spanish_float(orig.get("Robustez Score")),
            }
        )

    ordered_keys = _group_order(list(groups.keys()))
    cids_main = sorted(cid for cid, m in meta.items() if m.grupo != "ambiguo")
    cids_front = sorted(cid for cid in cids_main if meta[cid].grupo.endswith("-frontera"))
    cids_b = sorted(cid for cid in cids_main if meta[cid].gold == "avanza_con_redisenio")
    cids_c = sorted(cid for cid in cids_main if meta[cid].gold == "no_avanza")

    group_summaries: dict[str, dict[str, Any]] = {}
    for gkey in ordered_keys:
        runs = groups[gkey]
        train_costs = [r["orig_train_cost"] for r in runs if r["orig_train_cost"] is not None]
        refl_per_call = [
            r["artifacts"]["refl_out_per_call"]
            for r in runs
            if r["artifacts"].get("refl_out_per_call") is not None
        ]
        prompt_chars = [
            r["artifacts"]["prompt_chars"]
            for r in runs
            if r["artifacts"].get("prompt_chars") is not None
        ]
        changed = [
            r["artifacts"]["prompt_changed"]
            for r in runs
            if r["artifacts"].get("prompt_changed") is not None
        ]

        # Recall por clase y subgrupo
        recall_by_class: dict[str, float] = {}
        for cls in VALID_LABELS:
            vals = [
                accuracy_pct(
                    [
                        c
                        for c in r["cases"]
                        if meta[c["case_id"]].grupo != "ambiguo" and meta[c["case_id"]].gold == cls
                    ]
                )
                for r in runs
            ]
            recall_by_class[cls] = statistics.mean(vals)

        acc_by_subgroup: dict[str, float] = {}
        for sg in SUBGROUPS:
            vals = [
                accuracy_pct([c for c in r["cases"] if meta[c["case_id"]].grupo == sg])
                for r in runs
            ]
            acc_by_subgroup[sg] = statistics.mean(vals)

        # Matriz de confusion acumulada sobre 36 principales
        cm: dict[str, dict[str, int]] = {g: dict.fromkeys(VALID_LABELS, 0) for g in VALID_LABELS}
        for r in runs:
            for c in r["cases"]:
                if meta[c["case_id"]].grupo == "ambiguo":
                    continue
                gold_l = (c.get("gold") or {}).get("factibilidad")
                pred_l = (c.get("pred") or {}).get("factibilidad")
                if gold_l in cm and pred_l in cm[gold_l]:
                    cm[gold_l][pred_l] += 1

        amb_counts = Counter(r["ambiguo_pred"] for r in runs if r["ambiguo_pred"])
        group_summaries[gkey] = {
            "n": len(runs),
            "main36": _stats([r["main36"] for r in runs]),
            "macro_f1": _stats([r["macro_f1"] for r in runs]),
            "core": _stats([r["core"] for r in runs]),
            "frontera": _stats([r["frontera"] for r in runs]),
            "eval_cost_sum": sum(r["cost_usd"] for r in runs),
            "train_cost_mean": statistics.mean(train_costs) if train_costs else None,
            "prompt_changed_count": sum(1 for x in changed if x) if changed else None,
            "prompt_chars_mean": statistics.mean(prompt_chars) if prompt_chars else None,
            "refl_out_per_call_mean": statistics.mean(refl_per_call) if refl_per_call else None,
            "efforts": sorted(
                {str(r["artifacts"].get("effort")) for r in runs if r["artifacts"].get("effort")}
            ),
            "thinkings": sorted(
                {
                    str(r["artifacts"].get("thinking"))
                    for r in runs
                    if r["artifacts"].get("thinking")
                }
            ),
            "template_leak_count": sum(
                1 for r in runs if r["artifacts"].get("mentions_train_template")
            ),
            "privacidad_rule_count": sum(
                1 for r in runs if r["artifacts"].get("mentions_privacidad")
            ),
            "ley_25326_rule_count": sum(
                1 for r in runs if r["artifacts"].get("mentions_ley_25326")
            ),
            "recall_by_class": recall_by_class,
            "acc_by_subgroup": acc_by_subgroup,
            "confusion_matrix": cm,
            "ambiguo_preds": dict(amb_counts),
            "runs": [
                {
                    "run_id": r["run_id"],
                    "main36": r["main36"],
                    "macro_f1": r["macro_f1"],
                    "core": r["core"],
                    "frontera": r["frontera"],
                    "prompt_chars": r["artifacts"].get("prompt_chars"),
                    "orig_rob": r["orig_rob"],
                    "orig_train_cost": r["orig_train_cost"],
                    "ambiguo_pred": r["ambiguo_pred"],
                }
                for r in runs
            ],
        }

    # Pares minimos
    pairs_by_id: dict[str, list[str]] = defaultdict(list)
    for cid, m in sorted(meta.items()):
        if m.par_id:
            pairs_by_id[m.par_id].append(cid)

    minimal_pairs: dict[str, dict[str, Any]] = {}
    for pid, pcids in sorted(pairs_by_id.items()):
        joint: dict[str, dict[str, Any]] = {}
        for gkey in ordered_keys:
            runs = groups[gkey]
            hits = sum(1 for r in runs if all(r["scores_by_case"][c] == 1.0 for c in pcids))
            joint[gkey] = {"hits": hits, "n": len(runs), "pct": hits / len(runs) * 100.0}
        minimal_pairs[pid] = {"case_ids": pcids, "joint": joint}

    # Bootstrap pareado jerarquico: todos los pares de profesores + cada grupo vs baseline gpt41mini
    teacher_keys = [k for k in ordered_keys if k.startswith("teacher:")]
    comparisons: dict[str, list[dict[str, Any]]] = {}
    slices = [
        ("main36", cids_main),
        ("frontera", cids_front),
        ("class_B", cids_b),
        ("class_C", cids_c),
    ]
    pair_specs: list[tuple[str, str]] = []
    if "baseline:gpt41mini" in groups:
        for tk in teacher_keys:
            pair_specs.append(("baseline:gpt41mini", tk))
        if "baseline:flashlite_low" in groups:
            pair_specs.append(("baseline:gpt41mini", "baseline:flashlite_low"))
    for i in range(len(teacher_keys)):
        for j in range(i + 1, len(teacher_keys)):
            pair_specs.append((teacher_keys[i], teacher_keys[j]))

    for sname, scids in slices:
        if not scids:
            continue
        rows_cmp: list[dict[str, Any]] = []
        for a, b in pair_specs:
            res = hierarchical_paired_bootstrap(
                [r["scores_by_case"] for r in groups[a]],
                [r["scores_by_case"] for r in groups[b]],
                scids,
                n_reps=bootstrap_reps,
                seed=seed,
            )
            rows_cmp.append({"a": a, "b": b, **res})
        comparisons[sname] = rows_cmp

    return {
        "audit": {
            "n_json_files": len(json_files),
            "total_cost_usd": total_cost,
            "total_not_evaluated": total_not_eval,
            "total_bad_label": total_bad_label,
        },
        "sanity": sanity_runs,
        "group_order": ordered_keys,
        "groups": group_summaries,
        "minimal_pairs": minimal_pairs,
        "paired_bootstrap": comparisons,
    }


def format_report(report: dict[str, Any]) -> str:
    """Formatea un reporte legible de texto plano (sin emoticones)."""
    lines: list[str] = []
    aud = report["audit"]
    lines.append(
        f"=== AUDIT GENERAL ({aud['n_json_files']} JSONs) ===\n"
        f"Costo total eval: ${aud['total_cost_usd']:.4f} | "
        f"not_evaluated: {aud['total_not_evaluated']} | bad_label: {aud['total_bad_label']}"
    )

    if report["sanity"]:
        lines.append("\n=== 1. SANITY CHECK (test=24 original) ===")
        for s in report["sanity"]:
            lines.append(
                f"  {s['run_id']}: re-eval={s['accuracy']:.2f}% (n={s['n_cases']}) | "
                f"CSV orig_rob={s['orig_robustez']} | Run ID={s['orig_run_id']}"
            )

    lines.append("\n=== 2. RESULTADOS PRINCIPALES (36 casos = 12/12/12, sin ambiguo) ===")
    lines.append(
        f"{'Grupo':<24} {'n':>2} {'Acc':>7} {'SD':>5} {'Min..Max':>14} "
        f"{'MacF1':>7} {'Core':>7} {'Front':>7} {'Chg':>5} {'Tr$':>6}"
    )
    for gkey in report["group_order"]:
        g = report["groups"][gkey]
        m = g["main36"]
        mf = g["macro_f1"]
        co = g["core"]
        fr = g["frontera"]
        rng = f"{m['min']:.2f}..{m['max']:.2f}"
        chg = (
            f"{g['prompt_changed_count']}/{g['n']}"
            if g["prompt_changed_count"] is not None
            else "-"
        )
        trc = f"${g['train_cost_mean']:.2f}" if g["train_cost_mean"] is not None else "-"
        lines.append(
            f"{gkey:<24} {g['n']:>2} {m['mean']:>6.2f}% {m['sd']:>5.2f} {rng:>14} "
            f"{mf['mean']:>6.2f}% {co['mean']:>6.2f}% {fr['mean']:>6.2f}% {chg:>5} {trc:>6}"
        )

    lines.append("\n=== 3. RECALL POR CLASE Y SUBGRUPO (36 principales + ambiguo) ===")
    gkeys = report["group_order"]
    hdr = f"{'Segmento':<22} " + " ".join(f"{k.split(':', 1)[-1][:9]:>9}" for k in gkeys)
    lines.append(hdr)
    for cls in VALID_LABELS:
        vals = " ".join(f"{report['groups'][k]['recall_by_class'][cls]:>8.1f}%" for k in gkeys)
        lines.append(f"{cls:<22} {vals}")
    lines.append("-" * len(hdr))
    for sg in SUBGROUPS:
        vals = " ".join(f"{report['groups'][k]['acc_by_subgroup'][sg]:>8.1f}%" for k in gkeys)
        lines.append(f"{sg:<22} {vals}")

    lines.append("\n=== 4. PARES MINIMOS (acierto conjunto del par) ===")
    for pid, pinfo in report["minimal_pairs"].items():
        parts = [
            f"{k.split(':', 1)[-1]}={pinfo['joint'][k]['hits']}/{pinfo['joint'][k]['n']}"
            for k in gkeys
        ]
        lines.append(f"  {pid:<10} ({','.join(pinfo['case_ids'])}): " + " | ".join(parts))

    lines.append("\n=== 5. BOOTSTRAP PAREADO JERARQUICO (casos x corridas) ===")
    for sname, rows in report["paired_bootstrap"].items():
        lines.append(f"\n--- {sname} ---")
        for r in rows:
            hb = r["hierarchical"]
            cb = r["case_only"]
            a_lbl = r["a"].split(":", 1)[-1]
            b_lbl = r["b"].split(":", 1)[-1]
            lines.append(
                f"  {b_lbl:<14} - {a_lbl:<14}: {r['diff_pp']:+6.2f} pp "
                f"(W/L/T {r['wins_b']}/{r['wins_a']}/{r['ties']}) | "
                f"hier IC95=[{hb['ci_low']:+6.2f}, {hb['ci_high']:+6.2f}] p={hb['p_value']:.3f} | "
                f"casos IC95=[{cb['ci_low']:+6.2f}, {cb['ci_high']:+6.2f}] p={cb['p_value']:.3f}"
            )

    lines.append("\n=== 6. AUDITORIA DE PROMPTS Y TELEMETRIA (profesores) ===")
    for gkey in gkeys:
        if not gkey.startswith("teacher:"):
            continue
        g = report["groups"][gkey]
        tok = f"{g['refl_out_per_call_mean']:.0f}" if g["refl_out_per_call_mean"] else "-"
        pch = f"{g['prompt_chars_mean']:.0f}" if g["prompt_chars_mean"] else "-"
        lines.append(
            f"  {gkey:<20} effort={','.join(g['efforts']) or '-'} "
            f"thinking={','.join(g['thinkings']) or '-'} | "
            f"refl_out/call={tok} | prompt_chars={pch} | "
            f"plantilla_train={g['template_leak_count']}/{g['n']} | "
            f"regla_priv={g['privacidad_rule_count']}/{g['n']} "
            f"regla_ley25326={g['ley_25326_rule_count']}/{g['n']}"
        )

    lines.append("\n=== 7. CASO AMBIGUO (BLD-FAC-05, fuera del score principal) ===")
    for gkey in gkeys:
        lines.append(f"  {gkey:<24}: {report['groups'][gkey]['ambiguo_preds']}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analisis reproducible de evaluacion ciega en triage de factibilidad."
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=DEFAULT_RESULTS_DIR,
        help="Directorio con JSONs generados por baseline_only.py.",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET,
        help="CSV del set ciego con columnas de metadata.",
    )
    parser.add_argument(
        "--runs-dir",
        type=Path,
        default=DEFAULT_RUNS_DIR,
        help="Directorio de runs de DSPy para auditar prompts y run.json.",
    )
    parser.add_argument(
        "--metrics-csv",
        type=Path,
        default=DEFAULT_METRICS_CSV,
        help="CSV de metricas historicas para cruzar costo y robustez original.",
    )
    parser.add_argument(
        "--bootstrap-reps",
        type=int,
        default=10000,
        help="Numero de replicas del bootstrap pareado (default: 10000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Semilla del bootstrap pareado (default: 42).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Ruta opcional para guardar el resumen completo en JSON.",
    )
    args = parser.parse_args(argv)

    if args.bootstrap_reps < 100:
        print("[ERROR] --bootstrap-reps debe ser >= 100", file=sys.stderr)
        return 2
    if not args.dataset.is_file():
        print(f"[ERROR] No existe el dataset: {args.dataset}", file=sys.stderr)
        return 1
    if not args.results_dir.is_dir():
        print(f"[ERROR] No existe el directorio de resultados: {args.results_dir}", file=sys.stderr)
        return 1

    report = analyze_directory(
        args.results_dir,
        args.dataset,
        runs_dir=args.runs_dir,
        metrics_csv=args.metrics_csv,
        bootstrap_reps=args.bootstrap_reps,
        seed=args.seed,
    )
    print(format_report(report))

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
