"""Tests unitarios para `dspy_gepa_poc.scripts.analyze_factibilidad_blind`."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from dspy_gepa_poc.scripts.analyze_factibilidad_blind import (
    accuracy_pct,
    analyze_directory,
    classify_result_file,
    format_report,
    hierarchical_paired_bootstrap,
    macro_f1_pct,
    main,
    parse_spanish_float,
)


def _write_synthetic_dataset(path: Path) -> None:
    rows = [
        (
            "BLD-01",
            "avanza_fast_gate",
            "A-core",
            "si",
            "p1",
            "Tipo de intent: Operativo\nDatos requeridos: operativos\nPlataforma homologada.",
        ),
        (
            "BLD-02",
            "avanza_con_redisenio",
            "B-frontera",
            "no",
            "p1",
            "Tipo de intent: Negocio\nDatos requeridos: personales\nCatalogo disponible.",
        ),
        (
            "BLD-03",
            "no_avanza",
            "C-b-frontera",
            "no",
            "p1",
            "Tipo de intent: Negocio\nDatos requeridos: personales\nAlto impacto.",
        ),
        (
            "BLD-04",
            "no_avanza",
            "ambiguo",
            "no",
            "",
            "Tipo de intent: Negocio\nDatos requeridos: personales\nCaso ambiguo.",
        ),
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "case_id",
                "split",
                "ficha",
                "factibilidad",
                "razonamiento",
                "grupo",
                "humano",
                "par_id",
                "gold_verificado",
            ]
        )
        for cid, gold, grupo, hum, par, ficha in rows:
            w.writerow([cid, "test", ficha, gold, "justificacion", grupo, hum, par, "si"])


def _write_eval_json(
    path: Path,
    preds: dict[str, str],
    golds: dict[str, str],
    grupos: dict[str, str],
    cost: float = 0.02,
) -> None:
    cases = []
    for cid, gold in golds.items():
        pred = preds[cid]
        cases.append(
            {
                "case_id": cid,
                "score": 1.0 if pred == gold else 0.0,
                "evaluated": True,
                "gold": {"factibilidad": gold, "razonamiento": ""},
                "pred": {"factibilidad": pred, "razonamiento": "ok"},
                "grupo": grupos[cid],
            }
        )
    payload = {"cost_usd": cost, "splits": {"test": {"cases": cases}}}
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_classify_result_file_handles_baselines_repeats_and_controls():
    assert classify_result_file("baseline_gpt41mini.json") == (
        "baseline",
        "baseline:gpt41mini",
        "baseline_gpt41mini",
    )
    assert classify_result_file("baseline_gpt41mini_r4.json") == (
        "baseline",
        "baseline:gpt41mini",
        "baseline_gpt41mini_r4",
    )
    assert classify_result_file("baseline_flashlite_low_r2.json") == (
        "baseline",
        "baseline:flashlite_low",
        "baseline_flashlite_low_r2",
    )
    assert classify_result_file("prog_sonnet-high_flujo_intents_20261218_180000.json") == (
        "teacher",
        "teacher:sonnet-high",
        "flujo_intents_20261218_180000",
    )
    assert classify_result_file("sanity_orig_flujo_intents_20261216_101920.json") == (
        "sanity",
        "sanity",
        "flujo_intents_20261216_101920",
    )


def test_parse_spanish_float_and_metrics():
    assert parse_spanish_float("95,8300") == pytest.approx(95.83)
    assert parse_spanish_float("0.2408") == pytest.approx(0.2408)
    assert parse_spanish_float("") is None
    assert parse_spanish_float("invalido") is None

    cases = [
        {
            "score": 1.0,
            "gold": {"factibilidad": "avanza_fast_gate"},
            "pred": {"factibilidad": "avanza_fast_gate"},
        },
        {
            "score": 1.0,
            "gold": {"factibilidad": "avanza_con_redisenio"},
            "pred": {"factibilidad": "avanza_con_redisenio"},
        },
        {
            "score": 0.0,
            "gold": {"factibilidad": "no_avanza"},
            "pred": {"factibilidad": "avanza_con_redisenio"},
        },
    ]
    assert accuracy_pct(cases) == pytest.approx(66.6666, rel=1e-3)
    # F1: A=1.0, B=2/3, C=0.0 -> macro-F1 = 55.5556%
    assert macro_f1_pct(cases) == pytest.approx(55.5556, rel=1e-3)


def test_hierarchical_paired_bootstrap_detects_clear_shift_and_bounds_p():
    cids = [f"C{i}" for i in range(12)]
    runs_a = [dict.fromkeys(cids, 0.0) for _ in range(5)]
    runs_b = [dict.fromkeys(cids, 1.0) for _ in range(5)]
    res = hierarchical_paired_bootstrap(runs_a, runs_b, cids, n_reps=500, seed=7)
    assert res["diff_pp"] == pytest.approx(100.0)
    assert res["wins_b"] == 12
    assert res["hierarchical"]["ci_low"] == pytest.approx(100.0)
    assert res["hierarchical"]["p_value"] == pytest.approx(0.0)

    # Identical distributions -> diff 0, p_value bounded at <= 1.0
    tie = hierarchical_paired_bootstrap(runs_a, runs_a, cids, n_reps=500, seed=7)
    assert tie["diff_pp"] == pytest.approx(0.0)
    assert 0.9 <= tie["hierarchical"]["p_value"] <= 1.0


def test_analyze_directory_end_to_end_excludes_ambiguo_and_renders_report(tmp_path: Path):
    ds = tmp_path / "blind.csv"
    _write_synthetic_dataset(ds)

    res_dir = tmp_path / "results"
    res_dir.mkdir()
    runs_dir = tmp_path / "runs"
    run_name = "flujo_intents_triage_factibilidad_20261218_100000"
    (runs_dir / run_name).mkdir(parents=True)
    instr = "Sin datos personales; revision humana previa; presupuesto acotado."
    (runs_dir / run_name / "optimized_program.json").write_text(
        json.dumps({"predict": {"signature": {"instructions": instr}}}),
        encoding="utf-8",
    )
    (runs_dir / run_name / "run.json").write_text(
        json.dumps(
            {
                "models": {"reflection": {"effort": "high", "thinking": "adaptive"}},
                "usage": {"reflection": {"calls": 2, "completion_tokens": 4000}},
            }
        ),
        encoding="utf-8",
    )

    metrics_csv = tmp_path / "metricas.csv"
    metrics_csv.write_text(
        "Run ID;Run Directory;Optimizado Score;Robustez Score;Costo Real USD\n"
        f"abc123;results/runs/{run_name};95,00;100,00;0,25\n",
        encoding="utf-8",
    )

    golds = {
        "BLD-01": "avanza_fast_gate",
        "BLD-02": "avanza_con_redisenio",
        "BLD-03": "no_avanza",
        "BLD-04": "no_avanza",
    }
    grupos = {
        "BLD-01": "A-core",
        "BLD-02": "B-frontera",
        "BLD-03": "C-b-frontera",
        "BLD-04": "ambiguo",
    }

    # Baseline gpt41mini (2 repeticiones): falla C-b y ambiguo
    base_preds = {
        "BLD-01": "avanza_fast_gate",
        "BLD-02": "avanza_con_redisenio",
        "BLD-03": "avanza_con_redisenio",
        "BLD-04": "avanza_con_redisenio",
    }
    _write_eval_json(res_dir / "baseline_gpt41mini.json", base_preds, golds, grupos)
    _write_eval_json(res_dir / "baseline_gpt41mini_r2.json", base_preds, golds, grupos)

    # Teacher sonnet-high: acierta los 3 principales y ambiguo
    _write_eval_json(res_dir / f"prog_sonnet-high_{run_name}.json", golds, golds, grupos)

    # Sanity check
    _write_eval_json(res_dir / f"sanity_orig_{run_name}.json", golds, golds, grupos)

    report = analyze_directory(
        res_dir,
        ds,
        runs_dir=runs_dir,
        metrics_csv=metrics_csv,
        bootstrap_reps=200,
        seed=1,
    )
    assert report["audit"]["n_json_files"] == 4
    assert report["audit"]["total_not_evaluated"] == 0
    assert report["groups"]["baseline:gpt41mini"]["n"] == 2
    assert report["groups"]["baseline:gpt41mini"]["main36"]["mean"] == pytest.approx(
        66.6666, rel=1e-3
    )
    assert report["groups"]["teacher:sonnet-high"]["main36"]["mean"] == pytest.approx(100.0)
    assert report["groups"]["teacher:sonnet-high"]["template_leak_count"] == 1
    assert report["groups"]["teacher:sonnet-high"]["refl_out_per_call_mean"] == pytest.approx(
        2000.0
    )
    assert report["minimal_pairs"]["p1"]["joint"]["teacher:sonnet-high"]["hits"] == 1
    assert report["minimal_pairs"]["p1"]["joint"]["baseline:gpt41mini"]["hits"] == 0

    text = format_report(report)
    assert "teacher:sonnet-high" in text
    assert "BLD-FAC-05" in text

    # CLI end-to-end con --json-out
    out_json = tmp_path / "summary.json"
    rc = main(
        [
            "--results-dir",
            str(res_dir),
            "--dataset",
            str(ds),
            "--runs-dir",
            str(runs_dir),
            "--metrics-csv",
            str(metrics_csv),
            "--bootstrap-reps",
            "200",
            "--json-out",
            str(out_json),
        ]
    )
    assert rc == 0
    assert out_json.is_file()
