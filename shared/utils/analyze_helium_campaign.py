"""Analisis reproducible de la campana de caracterizacion de `gemini-helium`.

Uso (desde la raiz del repo):
    python -m shared.utils.analyze_helium_campaign
    python -m shared.utils.analyze_helium_campaign --bootstrap-reps 10000 --seed 42
    python -m shared.utils.analyze_helium_campaign --build-extract \\
        docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json

Solo lectura sobre resultados crudos; no hace llamadas LLM ni modifica `.env` ni
archivos en `**/results/`. Por defecto analiza el extracto compacto versionado en
`docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json`, de modo que
todos los indicadores, IC 95% por bootstrap, p50/p95 sobre el pool de llamadas,
bootstrap jerarquico pareado (`casos x corridas`) y tests de permutacion exactos
del control simultaneo contra `gemini-4-hydrogen` son reproducibles desde el repo
sin depender de `**/results/` (gitignored).
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

DEFAULT_EXTRACT = Path("docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json")
DEFAULT_SMOKE_JSON = Path("docs/experiments/evidencia/smoke_helium_2026-12-19.json")
DEFAULT_REPS = 10_000
DEFAULT_SEED = 42
FACTIBILIDAD_BASE_PROMPT_CHARS = 1122
HELIUM_MODEL_ID = "gemini/gemini-helium"
STUDENT_MODEL_ID = "azure/gpt-4.1-mini"
CAMPAIGN_COMMIT = "dbdeba7"


def percentile(sorted_vals: list[float], p: float) -> float | None:
    """Percentil lineal (interpolacion tipo numpy/pandas) sobre lista ordenada."""
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * p / 100.0
    lo, hi = math.floor(pos), math.ceil(pos)
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo))


def bootstrap_mean_ci(
    vals: list[float],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> list[float]:
    """IC 95% percentil por bootstrap para la media de una muestra 1D."""
    if not vals:
        return [0.0, 0.0]
    if len(vals) == 1 or min(vals) == max(vals):
        v = round(float(vals[0]), 4)
        return [v, v]
    rng = random.Random(seed)
    n = len(vals)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    lo = percentile(means, 2.5)
    hi = percentile(means, 97.5)
    return [round(lo if lo is not None else 0.0, 4), round(hi if hi is not None else 0.0, 4)]


def _runs_to_case_matrix(runs: list[dict[str, Any]]) -> tuple[list[str], list[list[float]]]:
    """Construye matriz `casos x corridas` de latencias alineadas por `case_id`."""
    by_case: dict[str, list[float]] = defaultdict(list)
    for run in runs:
        for case in run["cases"]:
            by_case[case["case_id"]].append(float(case["latency_s"]))
    cids = sorted(by_case.keys())
    expected_runs = len(runs)
    for cid in cids:
        if len(by_case[cid]) != expected_runs:
            raise ValueError(
                f"Caso {cid!r} tiene {len(by_case[cid])} corridas, se esperaban {expected_runs}."
            )
    return cids, [by_case[cid] for cid in cids]


def bootstrap_hierarchical_mean_ci(
    runs: list[dict[str, Any]],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> list[float]:
    """IC 95% por bootstrap jerarquico (`casos x corridas`) para latencia media."""
    _, mat = _runs_to_case_matrix(runs)
    nc = len(mat)
    nr = len(mat[0]) if nc else 0
    if nc == 0 or nr == 0:
        return [0.0, 0.0]
    rng = random.Random(seed)
    denom = nc * nr
    means: list[float] = []
    for _ in range(reps):
        sampled_runs = [rng.randrange(nr) for _ in range(nr)]
        row_sums = [sum(row[r] for r in sampled_runs) for row in mat]
        means.append(sum(row_sums[rng.randrange(nc)] for _ in range(nc)) / denom)
    means.sort()
    lo = percentile(means, 2.5)
    hi = percentile(means, 97.5)
    return [round(lo if lo is not None else 0.0, 4), round(hi if hi is not None else 0.0, 4)]


def bootstrap_hierarchical_paired_diff(
    hel_runs: list[dict[str, Any]],
    ctrl_runs: list[dict[str, Any]],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Bootstrap jerarquico pareado por caso (`casos x corridas`) para latencia."""
    hel_cids, hel_mat = _runs_to_case_matrix(hel_runs)
    ctrl_cids, ctrl_mat = _runs_to_case_matrix(ctrl_runs)
    if hel_cids != ctrl_cids:
        raise ValueError("Los brazos del control simultaneo no comparten exactamente los casos.")
    nc = len(hel_cids)
    nh = len(hel_runs)
    nc4 = len(ctrl_runs)
    obs_h = sum(val for row in hel_mat for val in row) / (nc * nh)
    obs_c = sum(val for row in ctrl_mat for val in row) / (nc * nc4)
    obs_diff = obs_h - obs_c
    obs_pct = (obs_h / obs_c - 1.0) * 100.0 if obs_c else 0.0

    rng = random.Random(seed)
    diffs: list[float] = []
    pcts: list[float] = []
    denom_h = nc * nh
    denom_c = nc * nc4
    for _ in range(reps):
        sc = [rng.randrange(nc) for _ in range(nc)]
        sh = [rng.randrange(nh) for _ in range(nh)]
        s4 = [rng.randrange(nc4) for _ in range(nc4)]
        h_rows = [sum(row[r] for r in sh) for row in hel_mat]
        c_rows = [sum(row[r] for r in s4) for row in ctrl_mat]
        mh = sum(h_rows[i] for i in sc) / denom_h
        mc = sum(c_rows[i] for i in sc) / denom_c
        diffs.append(mh - mc)
        pcts.append((mh / mc - 1.0) * 100.0 if mc else 0.0)
    diffs.sort()
    pcts.sort()
    p_le = sum(1 for x in diffs if x <= 0.0) / reps
    p_ge = sum(1 for x in diffs if x >= 0.0) / reps
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return {
        "unit": "cases_x_runs_paired",
        "n_cases": nc,
        "n_runs_helium": nh,
        "n_runs_ctrl": nc4,
        "mean_helium": round(obs_h, 3),
        "mean_4hyd": round(obs_c, 3),
        "diff": round(obs_diff, 3),
        "diff_ci95": [
            round(percentile(diffs, 2.5) or 0.0, 3),
            round(percentile(diffs, 97.5) or 0.0, 3),
        ],
        "pct_change": round(obs_pct, 2),
        "pct_change_ci95": [
            round(percentile(pcts, 2.5) or 0.0, 2),
            round(percentile(pcts, 97.5) or 0.0, 2),
        ],
        "p_two_sided": round(p_two, 4),
    }


def exact_permutation_p_two_sided(a: list[float], b: list[float]) -> tuple[float, int]:
    """Test de permutacion exacto bilateral conservador (`2 * min(p_le, p_ge)`)."""
    na, nb = len(a), len(b)
    combined = [float(x) for x in a] + [float(x) for x in b]
    total_sum = sum(combined)
    obs = statistics.mean(a) - statistics.mean(b)
    eps = 1e-12
    n_perm = 0
    le = 0
    ge = 0
    for subset in itertools.combinations(combined, na):
        n_perm += 1
        sum_a = sum(subset)
        diff = sum_a / na - (total_sum - sum_a) / nb
        if diff <= obs + eps:
            le += 1
        if diff >= obs - eps:
            ge += 1
    p_two = min(1.0, 2.0 * min(le / n_perm, ge / n_perm))
    return p_two, n_perm


def bootstrap_run_ratio_diff(
    a: list[float],
    b: list[float],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
    digits: int = 2,
) -> dict[str, Any]:
    """Bootstrap por corrida + test de permutacion exacto bilateral para metricas agregadas."""
    obs_a = statistics.mean(a)
    obs_b = statistics.mean(b)
    obs_diff = obs_a - obs_b
    obs_pct = (obs_a / obs_b - 1.0) * 100.0 if obs_b else 0.0

    rng = random.Random(seed)
    na, nb = len(a), len(b)
    diffs: list[float] = []
    pcts: list[float] = []
    for _ in range(reps):
        ma = sum(a[rng.randrange(na)] for _ in range(na)) / na
        mb = sum(b[rng.randrange(nb)] for _ in range(nb)) / nb
        diffs.append(ma - mb)
        pcts.append((ma / mb - 1.0) * 100.0 if mb else 0.0)
    diffs.sort()
    pcts.sort()
    p_perm, n_perm = exact_permutation_p_two_sided(a, b)
    return {
        "unit": "run_aggregate",
        "n_runs_helium": na,
        "n_runs_ctrl": nb,
        "mean_helium": round(obs_a, digits),
        "mean_4hyd": round(obs_b, digits),
        "range_helium": [round(min(a), digits), round(max(a), digits)],
        "range_4hyd": [round(min(b), digits), round(max(b), digits)],
        "diff": round(obs_diff, digits),
        "diff_ci95": [
            round(percentile(diffs, 2.5) or 0.0, digits),
            round(percentile(diffs, 97.5) or 0.0, digits),
        ],
        "pct_change": round(obs_pct, 2),
        "pct_change_ci95": [
            round(percentile(pcts, 2.5) or 0.0, 2),
            round(percentile(pcts, 97.5) or 0.0, 2),
        ],
        "p_perm_exact": round(p_perm, 4),
        "n_permutations": n_perm,
        "min_possible_p_perm": round(2.0 / n_perm, 4) if n_perm else 1.0,
    }


def latency_variance_diagnostic(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Descompone varianza de latencia entre casos vs dentro de cada caso (proxy D-051)."""
    cids, mat = _runs_to_case_matrix(runs)
    all_vals = [val for row in mat for val in row]
    grand_mean = statistics.mean(all_vals)
    between = statistics.mean((statistics.mean(row) - grand_mean) ** 2 for row in mat)
    within = statistics.mean(statistics.pvariance(row) for row in mat)
    ratio = between / within if within > 0 else float("inf")
    ranked = sorted(
        (
            round(statistics.median(row), 2),
            round(min(row), 2),
            round(max(row), 2),
            cid,
        )
        for cid, row in zip(cids, mat, strict=True)
    )
    return {
        "n_cases": len(cids),
        "n_runs": len(runs),
        "between_case_var": round(between, 3),
        "within_case_var": round(within, 3),
        "between_to_within_ratio": round(ratio, 2),
        "fastest_5": [
            {"case_id": cid, "median_s": med, "min_s": mn, "max_s": mx}
            for med, mn, mx, cid in ranked[:5]
        ],
        "slowest_5": [
            {"case_id": cid, "median_s": med, "min_s": mn, "max_s": mx}
            for med, mn, mx, cid in ranked[-5:]
        ],
    }


def _extract_case_entry(
    case: dict[str, Any],
    latency_s: float,
    *,
    engine: str,
) -> dict[str, Any]:
    if engine == "gepa":
        cid = str(case.get("output", {}).get("case_id", ""))
    else:
        cid = str(case.get("case_id", ""))
    return {
        "case_id": cid,
        "score": round(float(case["score"]), 4),
        "latency_s": round(float(latency_s), 4),
    }


def _extract_misses(
    cases: list[dict[str, Any]],
    *,
    engine: str,
    fast_gate: bool,
    blind36: bool,
) -> list[dict[str, Any]]:
    misses: list[dict[str, Any]] = []
    for case in cases:
        score = float(case["score"])
        if score >= 1.0:
            continue
        if engine == "gepa":
            out = case.get("output", {})
            gold = case.get("example", {}).get("extracted", {}).get("fit_label")
            misses.append(
                {
                    "case_id": str(out.get("case_id", "")),
                    "score": round(score, 4),
                    "gold": gold,
                    "pred": out.get("predicted_class"),
                }
            )
        elif fast_gate:
            misses.append(
                {
                    "case_id": str(case.get("case_id", "")),
                    "score": round(score, 4),
                    "gold": case.get("gold", {}).get("clasificacion"),
                    "pred": case.get("pred", {}).get("clasificacion"),
                    "gold_alto_impacto": case.get("gold", {}).get("alto_impacto"),
                    "pred_alto_impacto": case.get("pred", {}).get("alto_impacto"),
                }
            )
        elif blind36:
            if case.get("grupo") == "ambiguo":
                continue
            misses.append(
                {
                    "case_id": str(case.get("case_id", "")),
                    "grupo": case.get("grupo"),
                    "score": round(score, 4),
                    "gold": case.get("gold", {}).get("factibilidad"),
                    "pred": case.get("pred", {}).get("factibilidad"),
                }
            )
    return misses


def load_baseline_run(
    json_path: Path,
    *,
    engine: str = "dspy",
    blind36: bool = False,
    fast_gate: bool = False,
) -> dict[str, Any]:
    """Lee un JSON de `baseline_only` (solo lectura) en formato compacto versionable."""
    data = json.loads(json_path.read_text(encoding="utf-8"))
    log_path = json_path.with_suffix(".log")
    log_txt = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    usage = data["usage"]["task"]
    telem = data["telemetry"]["task"]
    cases = data["splits"]["test"]["cases"]
    latencies = telem["latencies_s"]
    if len(cases) != len(latencies):
        raise ValueError(
            f"{json_path.name}: {len(cases)} casos vs {len(latencies)} latencias; "
            "el alineamiento 1:1 exige num_threads=1 y 0 llamadas extra."
        )

    if blind36:
        eval_cases = [c for c in cases if c.get("grupo") != "ambiguo"]
        score = sum(1 for c in eval_cases if float(c["score"]) == 1.0) / len(eval_cases) * 100.0
        front = [c for c in eval_cases if "frontera" in (c.get("grupo") or "")]
        front_score: float | None = (
            sum(1 for c in front if float(c["score"]) == 1.0) / len(front) * 100.0
        )
    else:
        score = float(str(data["splits"]["test"]["score"]).rstrip("%"))
        front_score = None

    color_acc: float | None = None
    n_to_r: int | None = None
    if fast_gate:
        color_ok = sum(
            1
            for c in cases
            if str(c["gold"]["clasificacion"]).strip().lower()
            == str(c["pred"]["clasificacion"]).strip().lower()
        )
        color_acc = round(color_ok / len(cases) * 100.0, 2)
        n_to_r = sum(
            1
            for c in cases
            if str(c["gold"]["clasificacion"]).strip().lower() == "negro"
            and str(c["pred"]["clasificacion"]).strip().lower() != "negro"
        )

    ne = (
        sum(1 for c in cases if not c.get("evaluated", True))
        if engine == "dspy"
        else sum(1 for c in cases if not c.get("output", {}).get("evaluated", True))
    )
    params = data.get("task_params") if engine == "dspy" else data.get("models", {}).get("task", {})
    calls = int(usage["calls"])
    return {
        "file": json_path.name,
        "score": round(score, 4),
        "front_score": round(front_score, 4) if front_score is not None else None,
        "color_acc": color_acc,
        "n_to_r": n_to_r,
        "n_cases": len(cases),
        "calls": calls,
        "extra_calls": calls - len(cases),
        "json_adapter_hits": log_txt.count("JSONAdapter"),
        "ne": ne,
        "prompt_tokens": int(usage["prompt_tokens"]),
        "completion_tokens": int(usage["completion_tokens"]),
        "reasoning_tokens": int(telem["reasoning_tokens"]),
        "reasoning_zero_calls": int(telem["reasoning_zero_calls"]),
        "retries": int(telem["retries"]),
        "temperature_omitted": bool(params.get("temperature_omitted", False)),
        "cost_usd": round(float(data["cost_usd"]), 6),
        "prod_per_1k": round(float(data["cost_usd"]) * 1000.0 / len(cases), 4),
        "misses": _extract_misses(cases, engine=engine, fast_gate=fast_gate, blind36=blind36),
        "cases": [
            _extract_case_entry(case, lat, engine=engine)
            for case, lat in zip(cases, latencies, strict=True)
        ],
    }


def load_professor_runs(
    repo_root: Path,
    subproject: str,
    caso: str,
    *,
    scale: float,
    runs_subdir: str = "",
    blind_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Lee las corridas de profesor (`H4` o `H3`) desde CSV + `run.json`."""
    csv_path = repo_root / subproject / "results/experiments/metricas_optimizacion.csv"
    runs_base = (
        repo_root / subproject / "results/runs" / runs_subdir
        if runs_subdir
        else repo_root / subproject / "results/runs"
    )
    out: list[dict[str, Any]] = []
    with open(csv_path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            if (
                row["Caso"] != caso
                or row["Modelo Tarea"] != STUDENT_MODEL_ID
                or row["Modelo Profesor"] != HELIUM_MODEL_ID
            ):
                continue
            rname = Path(row["Run Directory"].replace("\\", "/")).name
            rdir = runs_base / rname
            rj = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
            ru = rj["usage"]["reflection"]
            rt = rj["telemetry"]["reflection"]
            rparams = rj.get("models", {}).get("reflection", {})
            counts = rj.get("failures", {}).get("counts", {})
            truncations = sum(
                int(v)
                for k, v in counts.items()
                if "presupuesto" in str(k).lower() or "trunc" in str(k).lower()
            )
            entry: dict[str, Any] = {
                "run_id": row["Run ID"],
                "run_dir": str(rdir.relative_to(repo_root)),
                "base": round(float(row["Baseline Score"].replace(",", ".")) * scale, 2),
                "opt": round(float(row["Optimizado Score"].replace(",", ".")) * scale, 2),
                "rob": round(float(row["Robustez Score"].replace(",", ".")) * scale, 2),
                "cost_usd": round(float(row["Costo Real USD"].replace(",", ".")), 6),
                "r_calls": int(ru["calls"]),
                "r_in": int(ru["prompt_tokens"]),
                "r_out": int(ru["completion_tokens"]),
                "r_reason": int(rt["reasoning_tokens"]),
                "r_zero_calls": int(rt["reasoning_zero_calls"]),
                "r_retries": int(rt["retries"]),
                "r_latencies_s": [round(float(x), 4) for x in rt["latencies_s"]],
                "temperature_omitted": bool(rparams.get("temperature_omitted", False)),
                "failures_counts": counts,
                "truncations": truncations,
            }
            if blind_dir is not None:
                blind_json = blind_dir / f"prog_helium_{rname}.json"
                bdata = json.loads(blind_json.read_text(encoding="utf-8"))
                bcases = [
                    c for c in bdata["splits"]["test"]["cases"] if c.get("grupo") != "ambiguo"
                ]
                bscore = sum(1 for c in bcases if float(c["score"]) == 1.0) / len(bcases) * 100.0
                prog_path = rdir / "optimized_program.json"
                pdata = json.loads(prog_path.read_text(encoding="utf-8"))
                inst = (
                    pdata.get("predictor.predict", {}).get("signature", {}).get("instructions", "")
                )
                entry["blind_score"] = round(bscore, 4)
                entry["blind_eval_cost_usd"] = round(float(bdata["cost_usd"]), 6)
                entry["prompt_chars"] = len(inst)
                entry["prompt_changed"] = len(inst) != FACTIBILIDAD_BASE_PROMPT_CHARS
            out.append(entry)
    return out


def build_extract(repo_root: Path) -> dict[str, Any]:
    """Construye el extracto compacto versionable a partir de `**/results/` locales."""
    h1_dir = repo_root / "dspy_gepa_poc/results/baselines/helium_phase2/h1"
    h2_dir = repo_root / "dspy_gepa_poc/results/baselines/helium_phase2/h2_blind_v1"
    h5_dir = repo_root / "dspy_gepa_poc/results/baselines/helium_phase2/h5"
    h6_dir = repo_root / "gepa_standalone/results/baselines/helium_phase2/h6"

    smoke_path = repo_root / DEFAULT_SMOKE_JSON
    smoke_cost = 0.0569
    if smoke_path.is_file():
        sdata = json.loads(smoke_path.read_text(encoding="utf-8"))
        if "total_cost_usd" in sdata:
            smoke_cost = round(float(sdata["total_cost_usd"]), 4)

    task_arms = {
        "H1_helium_low": [
            load_baseline_run(h1_dir / f"h1_low_r{i}.json", fast_gate=True) for i in range(1, 6)
        ],
        "H1_helium_high": [
            load_baseline_run(h1_dir / f"h1_high_r{i}.json", fast_gate=True) for i in range(1, 6)
        ],
        "H1_ctrl_4hyd_low": [
            load_baseline_run(h1_dir / f"h1_ctrl_4hyd_r{i}.json", fast_gate=True)
            for i in range(1, 4)
        ],
        "H2_helium_low": [
            load_baseline_run(h2_dir / f"baseline_helium_low_r{i}.json", blind36=True)
            for i in range(1, 6)
        ],
        "H2_helium_high": [
            load_baseline_run(h2_dir / f"baseline_helium_high_r{i}.json", blind36=True)
            for i in range(1, 6)
        ],
        "H2_ctrl_4hyd_low": [
            load_baseline_run(h2_dir / f"baseline_4hydrogen_low_r{i}.json", blind36=True)
            for i in range(1, 4)
        ],
        "H5_seed": [load_baseline_run(h5_dir / f"h5_seed_r{i}.json") for i in range(1, 4)],
        "H5_prog_38flash": [
            load_baseline_run(h5_dir / f"h5_prog_38flash_54955875_r{i}.json") for i in range(1, 4)
        ],
        "H5_prog_flashlite": [
            load_baseline_run(h5_dir / f"h5_prog_flashlite_e7dec25c_r{i}.json") for i in range(1, 4)
        ],
        "H6_seed": [
            load_baseline_run(h6_dir / f"h6_seed_r{i}.json", engine="gepa") for i in range(1, 4)
        ],
        "H6_prompt_flashlite": [
            load_baseline_run(h6_dir / f"h6_prompt_flashlite_7f48202f_r{i}.json", engine="gepa")
            for i in range(1, 4)
        ],
        "H6_prompt_4neon": [
            load_baseline_run(h6_dir / f"h6_prompt_4neon_5d68bf9c_r{i}.json", engine="gepa")
            for i in range(1, 4)
        ],
    }

    professor_arms = {
        "H4_triage_factibilidad": load_professor_runs(
            repo_root,
            "dspy_gepa_poc",
            "flujo-intents | Etapa 3: Triage de factibilidad",
            scale=1.0,
            blind_dir=h2_dir,
        ),
        "H3_fast_gate_v1_gepa": load_professor_runs(
            repo_root,
            "gepa_standalone",
            "Fast Gate v1",
            scale=100.0,
            runs_subdir="fast_gate_v1",
        ),
    }

    return {
        "schema_version": 1,
        "campaign": "gemini-helium-2026-12-19",
        "commit": CAMPAIGN_COMMIT,
        "smoke_cost_usd": smoke_cost,
        "h1_interleaved_start_index": 2,
        "task_arms": task_arms,
        "professor_arms": professor_arms,
    }


def summarize_task_arm(
    label: str,
    runs: list[dict[str, Any]],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Resumen descriptivo de un brazo `TASK` con latencias pooled e IC jerarquico."""
    scores = [float(r["score"]) for r in runs]
    ins = [r["prompt_tokens"] / r["calls"] for r in runs]
    outs = [r["completion_tokens"] / r["calls"] for r in runs]
    reasons = [r["reasoning_tokens"] / r["calls"] for r in runs]
    texts = [(r["completion_tokens"] - r["reasoning_tokens"]) / r["calls"] for r in runs]
    prods = [float(r["prod_per_1k"]) for r in runs]
    all_lats = sorted(float(c["latency_s"]) for r in runs for c in r["cases"])
    total_calls = sum(int(r["calls"]) for r in runs)
    zero_calls = sum(int(r["reasoning_zero_calls"]) for r in runs)

    summary: dict[str, Any] = {
        "arm": label,
        "n_runs": len(runs),
        "n_calls": total_calls,
        "score_mean": round(statistics.mean(scores), 2),
        "score_sd": round(statistics.stdev(scores), 2) if len(scores) > 1 else 0.0,
        "score_ci95": [round(v, 2) for v in bootstrap_mean_ci(scores, reps=reps, seed=seed)],
        "score_range": [round(min(scores), 2), round(max(scores), 2)],
        "in_per_call": round(statistics.mean(ins), 1),
        "out_per_call": round(statistics.mean(outs), 1),
        "out_ci95": [round(v, 1) for v in bootstrap_mean_ci(outs, reps=reps, seed=seed)],
        "reason_per_call": round(statistics.mean(reasons), 1),
        "reason_ci95": [round(v, 1) for v in bootstrap_mean_ci(reasons, reps=reps, seed=seed)],
        "text_per_call": round(statistics.mean(texts), 1),
        "zero_calls": zero_calls,
        "zero_calls_pct": round(zero_calls / total_calls * 100.0, 1) if total_calls else 0.0,
        "temperature_omitted_all": all(bool(r["temperature_omitted"]) for r in runs),
        "retries": sum(int(r["retries"]) for r in runs),
        "ne": sum(int(r["ne"]) for r in runs),
        "extra_calls": sum(int(r["extra_calls"]) for r in runs),
        "json_adapter_hits": sum(int(r["json_adapter_hits"]) for r in runs),
        "lat_mean": round(statistics.mean(all_lats), 3),
        "lat_mean_ci95_hier": [
            round(v, 3) for v in bootstrap_hierarchical_mean_ci(runs, reps=reps, seed=seed)
        ],
        "lat_p50": round(percentile(all_lats, 50.0) or 0.0, 3),
        "lat_p95": round(percentile(all_lats, 95.0) or 0.0, 3),
        "prod_per_1k": round(statistics.mean(prods), 2),
        "prod_ci95": [round(v, 2) for v in bootstrap_mean_ci(prods, reps=reps, seed=seed)],
        "total_cost_usd": round(sum(float(r["cost_usd"]) for r in runs), 4),
    }
    if runs and runs[0].get("color_acc") is not None:
        summary["color_acc_mean"] = round(statistics.mean(float(r["color_acc"]) for r in runs), 2)
        summary["n_to_r_total"] = sum(int(r["n_to_r"]) for r in runs)
    if runs and runs[0].get("front_score") is not None:
        summary["front_score_mean"] = round(
            statistics.mean(float(r["front_score"]) for r in runs), 2
        )
    return summary


def summarize_control_comparisons(
    task_arms: dict[str, list[dict[str, Any]]],
    *,
    h1_interleaved_start: int = 2,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> list[dict[str, Any]]:
    """Inferencia formal del control simultaneo (`helium low` vs `4-hydrogen low`)."""
    specs = [
        (
            "H1_interleaved3_vs_ctrl3",
            task_arms["H1_helium_low"][h1_interleaved_start:],
            task_arms["H1_ctrl_4hyd_low"],
        ),
        (
            "H1_all5_vs_ctrl3",
            task_arms["H1_helium_low"],
            task_arms["H1_ctrl_4hyd_low"],
        ),
        (
            "H2_all5_vs_ctrl3",
            task_arms["H2_helium_low"],
            task_arms["H2_ctrl_4hyd_low"],
        ),
    ]
    results: list[dict[str, Any]] = []
    for label, h_runs, c_runs in specs:
        h_out = [r["completion_tokens"] / r["calls"] for r in h_runs]
        c_out = [r["completion_tokens"] / r["calls"] for r in c_runs]
        h_rea = [r["reasoning_tokens"] / r["calls"] for r in h_runs]
        c_rea = [r["reasoning_tokens"] / r["calls"] for r in c_runs]
        h_txt = [(r["completion_tokens"] - r["reasoning_tokens"]) / r["calls"] for r in h_runs]
        c_txt = [(r["completion_tokens"] - r["reasoning_tokens"]) / r["calls"] for r in c_runs]
        h_prd = [float(r["prod_per_1k"]) for r in h_runs]
        c_prd = [float(r["prod_per_1k"]) for r in c_runs]
        results.append(
            {
                "comparison": label,
                "out_per_call": bootstrap_run_ratio_diff(h_out, c_out, reps=reps, seed=seed),
                "reason_per_call": bootstrap_run_ratio_diff(h_rea, c_rea, reps=reps, seed=seed),
                "text_per_call": bootstrap_run_ratio_diff(h_txt, c_txt, reps=reps, seed=seed),
                "prod_per_1k": bootstrap_run_ratio_diff(h_prd, c_prd, reps=reps, seed=seed),
                "latency_hier_paired": bootstrap_hierarchical_paired_diff(
                    h_runs, c_runs, reps=reps, seed=seed
                ),
            }
        )
    return results


def summarize_professor_arm(
    label: str,
    runs: list[dict[str, Any]],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Resumen descriptivo de un brazo de profesor (`H4` o `H3`)."""
    robs = [float(r["rob"]) for r in runs]
    costs = [float(r["cost_usd"]) for r in runs]
    all_lats = sorted(float(x) for r in runs for x in r["r_latencies_s"])
    tot_calls = sum(int(r["r_calls"]) for r in runs)
    tot_in = sum(int(r["r_in"]) for r in runs)
    tot_out = sum(int(r["r_out"]) for r in runs)
    tot_reason = sum(int(r["r_reason"]) for r in runs)
    out: dict[str, Any] = {
        "arm": label,
        "n_runs": len(runs),
        "rob_mean": round(statistics.mean(robs), 2),
        "rob_sd": round(statistics.stdev(robs), 2) if len(robs) > 1 else 0.0,
        "rob_ci95": [round(v, 2) for v in bootstrap_mean_ci(robs, reps=reps, seed=seed)],
        "rob_range": [round(min(robs), 2), round(max(robs), 2)],
        "gap_mean": round(statistics.mean(float(r["opt"]) - float(r["rob"]) for r in runs), 2),
        "r_calls_total": tot_calls,
        "r_calls_per_run": round(tot_calls / len(runs), 2) if runs else 0.0,
        "r_in_per_call": round(tot_in / tot_calls, 1) if tot_calls else 0.0,
        "r_out_per_call": round(tot_out / tot_calls, 1) if tot_calls else 0.0,
        "r_reason_per_call": round(tot_reason / tot_calls, 1) if tot_calls else 0.0,
        "r_text_per_call": round((tot_out - tot_reason) / tot_calls, 1) if tot_calls else 0.0,
        "r_zero_calls": sum(int(r["r_zero_calls"]) for r in runs),
        "r_retries": sum(int(r["r_retries"]) for r in runs),
        "truncations": sum(int(r["truncations"]) for r in runs),
        "temperature_omitted_all": all(bool(r["temperature_omitted"]) for r in runs),
        "r_lat_mean": round(statistics.mean(all_lats), 3) if all_lats else 0.0,
        "r_lat_p50": round(percentile(all_lats, 50.0) or 0.0, 3),
        "r_lat_p95": round(percentile(all_lats, 95.0) or 0.0, 3),
        "cost_per_run_mean": round(statistics.mean(costs), 4),
        "cost_total_usd": round(sum(costs), 4),
        "runs": [(r["run_id"], r["run_dir"]) for r in runs],
    }
    if runs and "blind_score" in runs[0]:
        bscores = [float(r["blind_score"]) for r in runs]
        out["blind_mean"] = round(statistics.mean(bscores), 2)
        out["blind_sd"] = round(statistics.stdev(bscores), 2) if len(bscores) > 1 else 0.0
        out["blind_ci95"] = [round(v, 2) for v in bootstrap_mean_ci(bscores, reps=reps, seed=seed)]
        out["blind_range"] = [round(min(bscores), 2), round(max(bscores), 2)]
        out["prompt_changed_count"] = sum(1 for r in runs if r.get("prompt_changed"))
        out["blind_eval_cost_total_usd"] = round(
            sum(float(r.get("blind_eval_cost_usd", 0.0)) for r in runs), 4
        )
    return out


def analyze_extract(
    extract: dict[str, Any],
    *,
    reps: int = DEFAULT_REPS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Ejecuta el analisis completo sobre el extracto compacto versionado."""
    task_arms = extract["task_arms"]
    prof_arms = extract["professor_arms"]
    task_summary = [
        summarize_task_arm(label, runs, reps=reps, seed=seed) for label, runs in task_arms.items()
    ]
    controls = summarize_control_comparisons(
        task_arms,
        h1_interleaved_start=int(extract.get("h1_interleaved_start_index", 2)),
        reps=reps,
        seed=seed,
    )
    prof_summary = [
        summarize_professor_arm(label, runs, reps=reps, seed=seed)
        for label, runs in prof_arms.items()
    ]
    zero_diagnostics = {
        label: latency_variance_diagnostic(runs)
        for label, runs in task_arms.items()
        if sum(int(r["reasoning_zero_calls"]) for r in runs) > 0
    }
    task_cost = sum(float(r["cost_usd"]) for runs in task_arms.values() for r in runs)
    prof_cost = sum(float(r["cost_usd"]) for runs in prof_arms.values() for r in runs)
    blind_eval_cost = sum(
        float(r.get("blind_eval_cost_usd", 0.0)) for runs in prof_arms.values() for r in runs
    )
    smoke_cost = float(extract.get("smoke_cost_usd", 0.0))
    return {
        "campaign": extract.get("campaign"),
        "commit": extract.get("commit"),
        "bootstrap_reps": reps,
        "seed": seed,
        "total_cost_usd": round(smoke_cost + task_cost + prof_cost + blind_eval_cost, 4),
        "task_arms": task_summary,
        "simultaneous_controls": controls,
        "professor_arms": prof_summary,
        "zero_thinking_latency_diagnostics": zero_diagnostics,
    }


def format_report(report: dict[str, Any]) -> str:
    """Formatea el reporte consolidado para consola (sin emoticones)."""
    lines = [
        f"=== Campana {report['campaign']} (commit {report['commit']}) ===",
        f"Bootstrap reps={report['bootstrap_reps']} seed={report['seed']} | "
        f"Costo total (incl. smoke): ${report['total_cost_usd']:.4f} USD",
        "",
        "--- 1. Brazos TASK (baseline_only, latencias pooled, IC95 latencia jerarquico) ---",
    ]
    for arm in report["task_arms"]:
        lines.append(
            f"  {arm['arm']:22s} n={arm['n_runs']} ({arm['n_calls']:3d}c) | "
            f"score={arm['score_mean']:6.2f}% SD={arm['score_sd']:4.2f} {arm['score_ci95']} | "
            f"out={arm['out_per_call']:6.1f} (rea={arm['reason_per_call']:6.1f} "
            f"txt={arm['text_per_call']:5.1f}) zero={arm['zero_calls']:2d} "
            f"({arm['zero_calls_pct']:4.1f}%) | "
            f"lat={arm['lat_mean']:5.2f}s {arm['lat_mean_ci95_hier']} "
            f"p50={arm['lat_p50']:5.2f}s p95={arm['lat_p95']:5.2f}s | "
            f"${arm['prod_per_1k']:5.2f}/1k {arm['prod_ci95']} | "
            f"temp_omit={arm['temperature_omitted_all']} json_fb={arm['json_adapter_hits']}"
        )

    lines.extend(
        [
            "",
            "--- 2. Control simultaneo (helium low vs 4-hydrogen low) ---",
            "  Nota: tokens/costo agregados por corrida (permutacion exacta); "
            "latencia con bootstrap jerarquico pareado (casos x corridas).",
        ]
    )
    for cmp_item in report["simultaneous_controls"]:
        lines.append(f"  [{cmp_item['comparison']}]")
        for key in ("out_per_call", "reason_per_call", "text_per_call", "prod_per_1k"):
            m = cmp_item[key]
            lines.append(
                f"    {key:16s}: hel={m['mean_helium']} vs 4hyd={m['mean_4hyd']} | "
                f"pct={m['pct_change']:+6.2f}% {m['pct_change_ci95']} | "
                f"p_perm={m['p_perm_exact']:.4f} (min={m['min_possible_p_perm']:.4f}, "
                f"C={m['n_permutations']})"
            )
        lm = cmp_item["latency_hier_paired"]
        lines.append(
            f"    {'latency_paired':16s}: hel={lm['mean_helium']}s vs 4hyd={lm['mean_4hyd']}s | "
            f"diff={lm['diff']:+.3f}s {lm['diff_ci95']} | "
            f"pct={lm['pct_change']:+6.2f}% {lm['pct_change_ci95']} | "
            f"p_hier={lm['p_two_sided']:.4f}"
        )

    lines.extend(["", "--- 3. Brazos REFLECTION (profesores H4 y H3) ---"])
    for arm in report["professor_arms"]:
        blind_txt = ""
        if "blind_mean" in arm:
            blind_txt = (
                f" | blind36={arm['blind_mean']:.2f}% SD={arm['blind_sd']:.2f} "
                f"{arm['blind_range']} chg={arm['prompt_changed_count']}/{arm['n_runs']}"
            )
        lines.append(
            f"  {arm['arm']:24s} n={arm['n_runs']} | rob={arm['rob_mean']:.2f}% "
            f"SD={arm['rob_sd']:.2f} {arm['rob_range']} gap={arm['gap_mean']:+.2f}{blind_txt} | "
            f"R={arm['r_calls_per_run']}/run ({arm['r_calls_total']}c) "
            f"out={arm['r_out_per_call']} (rea={arm['r_reason_per_call']} "
            f"txt={arm['r_text_per_call']}) zero={arm['r_zero_calls']} "
            f"trunc={arm['truncations']} | "
            f"lat p50={arm['r_lat_p50']:.2f}s p95={arm['r_lat_p95']:.2f}s | "
            f"${arm['cost_per_run_mean']:.3f}/run"
        )

    lines.extend(["", "--- 4. Diagnostico proxy de latencia por caso (brazos con zero_calls) ---"])
    for label, diag in report["zero_thinking_latency_diagnostics"].items():
        fast = ", ".join(
            f"{x['case_id']}({x['median_s']}s [{x['min_s']}..{x['max_s']}])"
            for x in diag["fastest_5"][:3]
        )
        lines.append(
            f"  {label:22s}: between={diag['between_case_var']:.2f} "
            f"within={diag['within_case_var']:.2f} ratio={diag['between_to_within_ratio']:.2f} | "
            f"top3 fast: {fast}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analisis reproducible de la campana de caracterizacion de gemini-helium."
    )
    parser.add_argument(
        "--extract",
        type=Path,
        default=DEFAULT_EXTRACT,
        help="Ruta al JSON de extracto compacto versionado.",
    )
    parser.add_argument(
        "--build-extract",
        type=Path,
        default=None,
        help="Construye el extracto compacto leyendo resultados locales en **/results/.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path.cwd(),
        help="Raiz del repositorio (por defecto directorio actual).",
    )
    parser.add_argument(
        "--bootstrap-reps",
        type=int,
        default=DEFAULT_REPS,
        help="Cantidad de replicas bootstrap (default: 10000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Semilla del PRNG para bootstrap (default: 42).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Opcional: guarda el reporte numerico completo en JSON.",
    )
    args = parser.parse_args(argv)

    if args.build_extract is not None:
        extract = build_extract(args.repo_root)
        args.build_extract.parent.mkdir(parents=True, exist_ok=True)
        args.build_extract.write_text(
            json.dumps(extract, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"[OK] Extracto escrito en {args.build_extract}")
    else:
        extract_path = args.extract
        if not extract_path.is_absolute():
            extract_path = args.repo_root / extract_path
        extract = json.loads(extract_path.read_text(encoding="utf-8"))

    report = analyze_extract(extract, reps=args.bootstrap_reps, seed=args.seed)
    print(format_report(report))

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
