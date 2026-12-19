"""Analisis reproducible de profesores en `gepa_standalone` (`cv_triage_v3`).

Uso (desde la raiz del repo):
    python -m gepa_standalone.scripts.analyze_cv_triage_teachers
    python -m gepa_standalone.scripts.analyze_cv_triage_teachers --json-out <file>

Combina:
1. Resumen historico completo desde `metricas_optimizacion.csv` + `run.json` para
   `Caso == "CV Triage v3"`, `T == "azure/gpt-4.1-mini"` y `gepa == "0.1.4"`
   (excluyendo symlinks `latest`), agrupado por `(Modelo Profesor, effort)`.
2. Analisis caso a caso sobre los JSONs de `baseline_only` en
   `gepa_standalone/results/baselines/cv_triage_v3_fase2/`: exactitud, macro-F1,
   recall por clase (`fit_alto`, `fit_medio`, `no_fit`), casos mas dificiles y
   bootstrap jerarquico pareado (`casos x corridas`) con p nominal y ajuste Holm.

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
from pathlib import Path
from typing import Any

VALID_LABELS: tuple[str, ...] = ("fit_alto", "fit_medio", "no_fit")
DEFAULT_EVAL_DIR = Path("gepa_standalone/results/baselines/cv_triage_v3_fase2")
DEFAULT_RUNS_DIR = Path("gepa_standalone/results/runs/cv_triage_v3")
DEFAULT_METRICS_CSV = Path("gepa_standalone/results/experiments/metricas_optimizacion.csv")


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


def classify_eval_file(filename: str) -> tuple[str, str]:
    """Clasifica un JSON de `cv_triage_v3_fase2` en `(group_key, run_id)`."""
    stem = filename[:-5] if filename.endswith(".json") else filename
    if stem.startswith("baseline_"):
        base_group = re.sub(r"_r\d+$", "", stem[len("baseline_") :])
        return f"baseline:{base_group}", stem
    if stem.startswith("prog_"):
        rest = stem[len("prog_") :]
        slug, _, run_id = rest.partition("_")
        return f"teacher:{slug}", run_id or rest
    return stem, stem


def accuracy_pct(cases: list[dict[str, Any]]) -> float:
    """Exactitud porcentual (`score == 1.0`) sobre la lista de casos."""
    if not cases:
        return 0.0
    hits = sum(1 for c in cases if float(c.get("score", 0.0)) == 1.0)
    return hits / len(cases) * 100.0


def extract_case_labels(case: dict[str, Any]) -> tuple[str, str, str, bool]:
    """Extrae `(case_id, gold, pred, evaluated)` de un caso JSON de `gepa_standalone`."""
    ex = case.get("example") or {}
    out = case.get("output") or {}
    cid = str(ex.get("case_id") or out.get("case_id") or "")
    gold = str((ex.get("extracted") or {}).get("fit_label", "")).strip()
    pred = str((out.get("extracted") or {}).get("fit_label", "")).strip()
    evaluated = bool(out.get("evaluated", True))
    return cid, gold, pred, evaluated


def macro_f1_pct(cases: list[dict[str, Any]], labels: tuple[str, ...] = VALID_LABELS) -> float:
    """Macro-F1 en porcentaje (0..100) para las etiquetas de `fit_label`."""
    if not cases:
        return 0.0
    pairs = [extract_case_labels(c) for c in cases]
    f1s: list[float] = []
    for lbl in labels:
        tp = sum(1 for _, g, p, _ in pairs if g == lbl and p == lbl)
        fp = sum(1 for _, g, p, _ in pairs if g != lbl and p == lbl)
        fn = sum(1 for _, g, p, _ in pairs if g == lbl and p != lbl)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        f1s.append(f1)
    return (sum(f1s) / len(f1s)) * 100.0


def holm_adjust(p_values: list[float]) -> list[float]:
    """Correccion paso a paso de Holm-Bonferroni conservando el orden original."""
    m = len(p_values)
    if m == 0:
        return []
    indexed = sorted(enumerate(p_values), key=lambda x: x[1])
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        val = min(1.0, (m - rank) * p)
        running_max = max(running_max, val)
        adjusted[orig_idx] = running_max
    return adjusted


def hierarchical_paired_bootstrap(
    runs_a: list[dict[str, float]],
    runs_b: list[dict[str, float]],
    case_ids: list[str],
    *,
    n_reps: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Bootstrap jerarquico pareado (`casos x corridas`) para `B - A` en pp."""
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
    diffs_hier: list[float] = []
    for _ in range(n_reps):
        idx_c = [rng.randrange(nc) for _ in range(nc)]
        idx_a = [rng.randrange(na) for _ in range(na)]
        idx_b = [rng.randrange(nb) for _ in range(nb)]
        ma = sum(pa[k][i] for k in idx_a for i in idx_c) / (na * nc)
        mb = sum(pb[k][i] for k in idx_b for i in idx_c) / (nb * nc)
        diffs_hier.append((mb - ma) * 100.0)

    diffs_hier.sort()
    lo = diffs_hier[int(0.025 * n_reps)]
    hi = diffs_hier[min(n_reps - 1, int(0.975 * n_reps))]
    lt = sum(1 for d in diffs_hier if d < 0.0)
    eq = sum(1 for d in diffs_hier if d == 0.0)
    p_neg = (lt + 0.5 * eq) / n_reps
    p_two = min(1.0, 2.0 * min(p_neg, 1.0 - p_neg))
    return {
        "diff_pp": obs_pp,
        "wins_b": wins_b,
        "wins_a": wins_a,
        "ties": ties,
        "ci_low": lo,
        "ci_high": hi,
        "p_value": p_two,
    }


def _stats(vals: list[float]) -> dict[str, float]:
    return {
        "n": len(vals),
        "mean": statistics.mean(vals),
        "sd": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        "min": min(vals),
        "max": max(vals),
    }


def summarize_csv_runs(
    runs_dir: Path,
    metrics_csv: Path,
    *,
    task_model: str = "azure/gpt-4.1-mini",
    gepa_version: str = "0.1.4",
) -> dict[str, dict[str, Any]]:
    """Agrega todas las corridas completadas de `cv_triage_v3` desde CSV + `run.json`."""
    csv_by_folder: dict[str, dict[str, str]] = {}
    if metrics_csv.is_file():
        with open(metrics_csv, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f, delimiter=";"):
                if row.get("Caso") != "CV Triage v3":
                    continue
                if row.get("Modelo Tarea") != task_model:
                    continue
                rd = (row.get("Run Directory") or "").strip().replace("\\", "/").rstrip("/")
                if rd:
                    csv_by_folder[Path(rd).name] = row

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if runs_dir.is_dir():
        for run_path in sorted(runs_dir.iterdir()):
            if run_path.is_symlink() or run_path.name == "latest" or not run_path.is_dir():
                continue
            rj_path = run_path / "run.json"
            res_path = run_path / "results.json"
            if not rj_path.is_file() or not res_path.is_file():
                continue
            rj = json.loads(rj_path.read_text(encoding="utf-8"))
            if rj.get("status") != "completed":
                continue
            models = rj.get("models") or {}
            task = models.get("task") or {}
            refl = models.get("reflection") or {}
            fw = rj.get("frameworks") or {}
            if task.get("model") != task_model:
                continue
            if gepa_version and fw.get("gepa") != gepa_version:
                continue
            res = json.loads(res_path.read_text(encoding="utf-8"))
            row = csv_by_folder.get(run_path.name, {})
            usage_r = (rj.get("usage") or {}).get("reflection") or {}
            calls = usage_r.get("calls") or 0
            out_tok = usage_r.get("completion_tokens", usage_r.get("output_tokens")) or 0
            prompt_txt = (run_path / "final_prompt.txt").read_text(encoding="utf-8")
            key = f"{refl.get('model')} ({refl.get('effort') or 'default'})"
            grouped[key].append(
                {
                    "run_dir": run_path.name,
                    "run_id": row.get("Run ID", run_path.name.split("_")[-1]),
                    "base": float(res.get("baseline_score", 0.0)) * 100.0,
                    "opt": float(res.get("optimized_score", 0.0)) * 100.0,
                    "rob": float(res.get("test_score", 0.0)) * 100.0,
                    "prompt_changed": bool(res.get("prompt_changed", False)),
                    "prompt_chars": len(prompt_txt),
                    "cost_usd": parse_spanish_float(row.get("Costo Real USD")),
                    "refl_out_per_call": (out_tok / calls) if calls else None,
                    "thinking": refl.get("thinking"),
                }
            )

    out: dict[str, dict[str, Any]] = {}
    for key in sorted(grouped):
        rows = grouped[key]
        costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
        toks = [r["refl_out_per_call"] for r in rows if r["refl_out_per_call"] is not None]
        opt_s = _stats([r["opt"] for r in rows])
        rob_s = _stats([r["rob"] for r in rows])
        out[key] = {
            "n": len(rows),
            "base": _stats([r["base"] for r in rows]),
            "opt": opt_s,
            "rob": rob_s,
            "gap_val_test": opt_s["mean"] - rob_s["mean"],
            "changed_count": sum(1 for r in rows if r["prompt_changed"]),
            "perfect_24_count": sum(1 for r in rows if r["rob"] >= 99.99),
            "prompt_chars_mean": statistics.mean(r["prompt_chars"] for r in rows),
            "cost_mean": statistics.mean(costs) if costs else None,
            "cost_sum": sum(costs) if costs else None,
            "refl_out_per_call_mean": statistics.mean(toks) if toks else None,
            "thinkings": sorted({str(r["thinking"]) for r in rows if r["thinking"]}),
            "run_ids": [r["run_id"] for r in rows],
        }
    return out


def _group_order(keys: list[str]) -> list[str]:
    preferred = [
        "baseline:gpt41mini",
        "teacher:sonnet-med",
        "teacher:sonnet-high",
        "teacher:4-neon",
        "teacher:4-carbon",
        "teacher:fable",
    ]
    rank = {k: i for i, k in enumerate(preferred)}
    return sorted(keys, key=lambda k: (rank.get(k, 999), k))


def analyze_fase2(
    eval_dir: Path = DEFAULT_EVAL_DIR,
    *,
    runs_dir: Path = DEFAULT_RUNS_DIR,
    metrics_csv: Path = DEFAULT_METRICS_CSV,
    bootstrap_reps: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Ejecuta el analisis completo de Fase 2 (`cv_triage_v3`)."""
    csv_summary = summarize_csv_runs(runs_dir, metrics_csv)

    json_files = sorted(eval_dir.glob("*.json"))
    if not json_files:
        raise FileNotFoundError(f"No se encontraron JSONs en {eval_dir}")

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    total_eval_cost = 0.0
    total_not_eval = 0
    total_bad_label = 0
    gold_by_case: dict[str, str] = {}

    for path in json_files:
        if "_latest" in path.stem:
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        cases: list[dict[str, Any]] = ((payload.get("splits") or {}).get("test") or {}).get(
            "cases"
        ) or []
        cost = float(payload.get("cost_usd", 0.0) or 0.0)
        total_eval_cost += cost
        scores_by_case: dict[str, float] = {}
        for c in cases:
            cid, gold, pred, ev = extract_case_labels(c)
            if not ev:
                total_not_eval += 1
            if pred not in VALID_LABELS:
                total_bad_label += 1
            gold_by_case[cid] = gold
            scores_by_case[cid] = float(c.get("score", 0.0))

        gkey, run_id = classify_eval_file(path.name)
        groups[gkey].append(
            {
                "file": path.name,
                "run_id": run_id,
                "cost_usd": cost,
                "acc": accuracy_pct(cases),
                "macro_f1": macro_f1_pct(cases),
                "scores_by_case": scores_by_case,
                "cases": cases,
            }
        )

    ordered = _group_order(list(groups.keys()))
    all_cids = sorted(gold_by_case.keys(), key=lambda x: int(x.split(":")[-1]) if ":" in x else 0)

    eval_summaries: dict[str, dict[str, Any]] = {}
    for gkey in ordered:
        runs = groups[gkey]
        rec_cls: dict[str, float] = {}
        for lbl in VALID_LABELS:
            vals = [
                accuracy_pct([c for c in r["cases"] if extract_case_labels(c)[1] == lbl])
                for r in runs
            ]
            rec_cls[lbl] = statistics.mean(vals)
        cm = {g: dict.fromkeys(VALID_LABELS, 0) for g in VALID_LABELS}
        for r in runs:
            for c in r["cases"]:
                _, g, p, _ = extract_case_labels(c)
                if g in cm and p in cm[g]:
                    cm[g][p] += 1
        eval_summaries[gkey] = {
            "n": len(runs),
            "acc": _stats([r["acc"] for r in runs]),
            "macro_f1": _stats([r["macro_f1"] for r in runs]),
            "recall_by_class": rec_cls,
            "confusion_matrix": cm,
            "eval_cost_sum": sum(r["cost_usd"] for r in runs),
        }

    # Bootstrap pareado jerarquico + Holm (separando vs-baseline y pares entre profesores)
    teacher_keys = [k for k in ordered if k.startswith("teacher:")]
    vs_base: list[dict[str, Any]] = []
    if "baseline:gpt41mini" in groups:
        for tk in teacher_keys:
            res = hierarchical_paired_bootstrap(
                [r["scores_by_case"] for r in groups["baseline:gpt41mini"]],
                [r["scores_by_case"] for r in groups[tk]],
                all_cids,
                n_reps=bootstrap_reps,
                seed=seed,
            )
            vs_base.append({"a": "baseline:gpt41mini", "b": tk, **res})
        adj = holm_adjust([r["p_value"] for r in vs_base])
        for row, pa in zip(vs_base, adj, strict=True):
            row["p_holm"] = pa

    pairwise: list[dict[str, Any]] = []
    for i in range(len(teacher_keys)):
        for j in range(i + 1, len(teacher_keys)):
            a, b = teacher_keys[i], teacher_keys[j]
            res = hierarchical_paired_bootstrap(
                [r["scores_by_case"] for r in groups[a]],
                [r["scores_by_case"] for r in groups[b]],
                all_cids,
                n_reps=bootstrap_reps,
                seed=seed,
            )
            pairwise.append({"a": a, "b": b, **res})
    adj_pw = holm_adjust([r["p_value"] for r in pairwise])
    for row, pa in zip(pairwise, adj_pw, strict=True):
        row["p_holm"] = pa

    # Casos mas dificiles sobre las corridas de profesores
    hard_cases: list[dict[str, Any]] = []
    teacher_runs = [r for k in teacher_keys for r in groups[k]]
    if teacher_runs:
        for cid in all_cids:
            hits = sum(1 for r in teacher_runs if r["scores_by_case"].get(cid, 0.0) == 1.0)
            if hits < len(teacher_runs):
                errs: Counter[str] = Counter()
                for r in teacher_runs:
                    for c in r["cases"]:
                        c_id, _, pred, _ = extract_case_labels(c)
                        if c_id == cid and float(c.get("score", 0.0)) < 1.0:
                            errs[pred] += 1
                hard_cases.append(
                    {
                        "case_id": cid,
                        "gold": gold_by_case[cid],
                        "hits": hits,
                        "total": len(teacher_runs),
                        "errors": dict(errs.most_common()),
                    }
                )
        hard_cases.sort(key=lambda x: (x["hits"], x["case_id"]))

    return {
        "audit": {
            "n_eval_jsons": sum(len(v) for v in groups.values()),
            "total_eval_cost_usd": total_eval_cost,
            "total_not_evaluated": total_not_eval,
            "total_bad_label": total_bad_label,
        },
        "csv_summary": csv_summary,
        "group_order": ordered,
        "eval_summary": eval_summaries,
        "paired_vs_baseline": vs_base,
        "paired_teachers": pairwise,
        "hard_cases": hard_cases,
    }


def format_report(report: dict[str, Any]) -> str:
    """Formatea reporte de texto plano (sin emoticones)."""
    lines: list[str] = []
    aud = report["audit"]
    lines.append(
        f"=== AUDIT FASE 2 (`cv_triage_v3`, {aud['n_eval_jsons']} JSONs) ===\n"
        f"Costo eval: ${aud['total_eval_cost_usd']:.4f} | "
        f"not_evaluated: {aud['total_not_evaluated']} | bad_label: {aud['total_bad_label']}"
    )

    lines.append("\n=== 1. RESUMEN COMPLETO EN CSV/RUNS (gepa=0.1.4, T=gpt-4.1-mini) ===")
    lines.append(
        f"{'Profesor (effort)':<38} {'n':>2} {'Base':>6} {'OptV':>6} {'RobT':>6} {'SD':>5} "
        f"{'Min..Max':>13} {'Gap':>6} {'24/24':>5} {'Chg':>5} {'Tok/c':>6} {'$/run':>6}"
    )
    for k, s in report["csv_summary"].items():
        r = s["rob"]
        rng = f"{r['min']:.1f}..{r['max']:.1f}"
        tok = f"{s['refl_out_per_call_mean']:.0f}" if s["refl_out_per_call_mean"] else "-"
        cost = f"${s['cost_mean']:.3f}" if s["cost_mean"] is not None else "-"
        lines.append(
            f"{k:<38} {s['n']:>2} {s['base']['mean']:>5.1f}% {s['opt']['mean']:>5.1f}% "
            f"{r['mean']:>5.1f}% {r['sd']:>5.2f} {rng:>13} {s['gap_val_test']:>+5.1f} "
            f"{s['perfect_24_count']:>2}/{s['n']:<2} {s['changed_count']:>2}/{s['n']:<2} "
            f"{tok:>6} {cost:>6}"
        )

    lines.append("\n=== 2. RE-EVALUACION UNIFORME CASO A CASO EN TEST=24 ===")
    lines.append(
        f"{'Grupo':<22} {'n':>2} {'Acc':>7} {'SD':>5} {'Min..Max':>13} {'MacF1':>7} "
        f"{'fit_alto':>9} {'fit_medio':>10} {'no_fit':>8}"
    )
    for gkey in report["group_order"]:
        g = report["eval_summary"][gkey]
        a = g["acc"]
        rc = g["recall_by_class"]
        rng = f"{a['min']:.1f}..{a['max']:.1f}"
        lines.append(
            f"{gkey:<22} {g['n']:>2} {a['mean']:>6.2f}% {a['sd']:>5.2f} {rng:>13} "
            f"{g['macro_f1']['mean']:>6.2f}% {rc['fit_alto']:>8.1f}% "
            f"{rc['fit_medio']:>9.1f}% {rc['no_fit']:>7.1f}%"
        )

    lines.append("\n=== 3. BOOTSTRAP PAREADO JERARQUICO (vs baseline:gpt41mini) ===")
    for r in report["paired_vs_baseline"]:
        b = r["b"].split(":", 1)[-1]
        wlt = f"{r['wins_b']}/{r['wins_a']}/{r['ties']}"
        lines.append(
            f"  {b:<14} - baseline: {r['diff_pp']:+6.2f} pp (W/L/T {wlt}) | "
            f"IC95=[{r['ci_low']:+6.2f}, {r['ci_high']:+6.2f}] "
            f"p={r['p_value']:.3f} p_holm={r['p_holm']:.3f}"
        )

    lines.append("\n=== 4. BOOTSTRAP PAREADO JERARQUICO (entre profesores) ===")
    for r in report["paired_teachers"]:
        a = r["a"].split(":", 1)[-1]
        b = r["b"].split(":", 1)[-1]
        wlt = f"{r['wins_b']}/{r['wins_a']}/{r['ties']}"
        lines.append(
            f"  {b:<14} - {a:<14}: {r['diff_pp']:+6.2f} pp (W/L/T {wlt}) | "
            f"IC95=[{r['ci_low']:+6.2f}, {r['ci_high']:+6.2f}] "
            f"p={r['p_value']:.3f} p_holm={r['p_holm']:.3f}"
        )

    lines.append("\n=== 5. CASOS MAS DIFICILES EN TEST=24 ===")
    for hc in report["hard_cases"][:10]:
        lines.append(
            f"  {hc['case_id']:<8} gold={hc['gold']:<10} "
            f"hits={hc['hits']}/{hc['total']} errs={hc['errors']}"
        )

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analisis reproducible de comparacion de profesores en cv_triage_v3."
    )
    parser.add_argument("--eval-dir", type=Path, default=DEFAULT_EVAL_DIR)
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR)
    parser.add_argument("--metrics-csv", type=Path, default=DEFAULT_METRICS_CSV)
    parser.add_argument("--bootstrap-reps", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.bootstrap_reps < 100:
        print("[ERROR] --bootstrap-reps debe ser >= 100", file=sys.stderr)
        return 2
    if not args.eval_dir.is_dir():
        print(f"[ERROR] No existe --eval-dir: {args.eval_dir}", file=sys.stderr)
        return 1

    report = analyze_fase2(
        args.eval_dir,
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
