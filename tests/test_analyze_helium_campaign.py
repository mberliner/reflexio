"""Tests sin red para el analisis reproducible de la campana `gemini-helium`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.utils.analyze_helium_campaign import (
    DEFAULT_EXTRACT,
    analyze_extract,
    bootstrap_hierarchical_paired_diff,
    bootstrap_mean_ci,
    bootstrap_run_ratio_diff,
    exact_permutation_p_two_sided,
    format_report,
    latency_variance_diagnostic,
    main,
    percentile,
    summarize_task_arm,
)

REPO = Path(__file__).resolve().parents[1]


def _make_run(
    file: str,
    case_lats: list[tuple[str, float]],
    *,
    score: float = 100.0,
    out_tok: int = 300,
    reason_tok: int = 150,
    zero_calls: int = 0,
    cost_usd: float = 0.05,
) -> dict:
    n = len(case_lats)
    return {
        "file": file,
        "score": score,
        "front_score": None,
        "color_acc": None,
        "n_to_r": None,
        "n_cases": n,
        "calls": n,
        "extra_calls": 0,
        "json_adapter_hits": 0,
        "ne": 0,
        "prompt_tokens": n * 1000,
        "completion_tokens": n * out_tok,
        "reasoning_tokens": n * reason_tok,
        "reasoning_zero_calls": zero_calls,
        "retries": 0,
        "temperature_omitted": True,
        "cost_usd": cost_usd,
        "prod_per_1k": cost_usd * 1000.0 / n,
        "misses": [],
        "cases": [{"case_id": cid, "score": 1.0, "latency_s": lat} for cid, lat in case_lats],
    }


class TestStatisticalPrimitives:
    def test_percentile_edges_and_interpolation(self) -> None:
        assert percentile([], 50.0) is None
        assert percentile([4.2], 95.0) == 4.2
        assert percentile([1.0, 2.0, 3.0, 4.0], 50.0) == pytest.approx(2.5)
        assert percentile([1.0, 2.0, 3.0, 4.0], 95.0) == pytest.approx(3.85)

    def test_bootstrap_mean_ci_constant_and_deterministic(self) -> None:
        assert bootstrap_mean_ci([95.0, 95.0, 95.0], reps=200, seed=42) == [95.0, 95.0]
        assert bootstrap_mean_ci([], reps=200, seed=42) == [0.0, 0.0]
        ci1 = bootstrap_mean_ci([1.0, 2.0, 3.0, 4.0], reps=500, seed=42)
        ci2 = bootstrap_mean_ci([1.0, 2.0, 3.0, 4.0], reps=500, seed=42)
        assert ci1 == ci2
        assert ci1[0] < 2.5 < ci1[1]

    def test_exact_permutation_asymmetric_groups_is_conservative(self) -> None:
        # 5 vs 3 completamente separados: C(8,3)=56, p bilateral conservador = 2/56.
        p_val, n_perm = exact_permutation_p_two_sided(
            [341.0, 353.0, 376.0, 383.0, 408.0],
            [528.0, 530.0, 536.0],
        )
        assert n_perm == 56
        assert p_val == pytest.approx(2.0 / 56.0)

    def test_exact_permutation_equal_groups(self) -> None:
        p_sep, n_perm = exact_permutation_p_two_sided([1.0, 2.0, 3.0], [10.0, 11.0, 12.0])
        assert n_perm == 20
        assert p_sep == pytest.approx(2.0 / 20.0)

        p_tie, _ = exact_permutation_p_two_sided([1.0, 5.0, 9.0], [1.0, 5.0, 9.0])
        assert p_tie == pytest.approx(1.0)

    def test_bootstrap_run_ratio_diff_reports_ranges_and_perm(self) -> None:
        res = bootstrap_run_ratio_diff(
            [350.0, 370.0, 380.0, 390.0, 410.0],
            [528.0, 530.0, 536.0],
            reps=300,
            seed=42,
        )
        assert res["unit"] == "run_aggregate"
        assert res["n_permutations"] == 56
        assert res["p_perm_exact"] == pytest.approx(round(2.0 / 56.0, 4))
        assert res["min_possible_p_perm"] == pytest.approx(round(2.0 / 56.0, 4))
        assert res["range_helium"] == [350.0, 410.0]
        assert res["range_4hyd"] == [528.0, 536.0]
        assert res["pct_change"] < -25.0


class TestHierarchicalBootstrapAndPooling:
    def test_pooled_p95_differs_from_mean_of_run_p95s(self) -> None:
        # Run 1 tiene un pico de 20s; Run 2 y 3 son chatas en 2s.
        # El promedio de p95 por corrida sobre-pondera el unico pico frente al pool.
        r1 = _make_run("r1.json", [(f"c{i}", 20.0 if i == 9 else 2.0) for i in range(10)])
        r2 = _make_run("r2.json", [(f"c{i}", 2.0) for i in range(10)])
        r3 = _make_run("r3.json", [(f"c{i}", 2.0) for i in range(10)])
        summary = summarize_task_arm("test_arm", [r1, r2, r3], reps=200, seed=42)
        per_run_p95_mean = (
            percentile([2.0] * 9 + [20.0], 95.0)
            + percentile([2.0] * 10, 95.0)
            + percentile([2.0] * 10, 95.0)
        ) / 3.0
        pooled_expected = percentile([2.0] * 29 + [20.0], 95.0)
        assert summary["lat_p95"] == pytest.approx(round(pooled_expected, 3))
        assert summary["lat_p95"] < per_run_p95_mean

    def test_hierarchical_paired_bootstrap_cancels_between_case_heterogeneity(self) -> None:
        # Casos con enorme heterogeneidad (1s a 50s), pero helium es exactamente 1s mas rapido.
        base = [1.0, 5.0, 15.0, 30.0, 50.0]
        hel = [
            _make_run(f"h{k}.json", [(f"c{i}", v) for i, v in enumerate(base)]) for k in range(3)
        ]
        ctrl = [
            _make_run(f"c{k}.json", [(f"c{i}", v + 1.0) for i, v in enumerate(base)])
            for k in range(3)
        ]
        res = bootstrap_hierarchical_paired_diff(hel, ctrl, reps=500, seed=42)
        assert res["unit"] == "cases_x_runs_paired"
        assert res["diff"] == pytest.approx(-1.0)
        assert res["diff_ci95"] == [-1.0, -1.0]
        assert res["p_two_sided"] == 0.0

    def test_hierarchical_paired_bootstrap_rejects_mismatched_cases(self) -> None:
        hel = [_make_run("h1.json", [("c1", 2.0), ("c2", 3.0)])]
        ctrl = [_make_run("c1.json", [("c1", 2.0), ("c3", 3.0)])]
        with pytest.raises(ValueError, match="no comparten exactamente"):
            bootstrap_hierarchical_paired_diff(hel, ctrl, reps=100, seed=42)

    def test_latency_variance_diagnostic_separates_between_and_within(self) -> None:
        # Caso c0 siempre 1s, caso c1 siempre 5s -> varianza 100% entre casos.
        runs = [_make_run(f"r{k}.json", [("c0", 1.0), ("c1", 5.0)], zero_calls=1) for k in range(3)]
        diag = latency_variance_diagnostic(runs)
        assert diag["between_case_var"] == pytest.approx(4.0)
        assert diag["within_case_var"] == pytest.approx(0.0)
        assert diag["fastest_5"][0]["case_id"] == "c0"
        assert diag["slowest_5"][-1]["case_id"] == "c1"


class TestVersionedExtractReproducibility:
    def test_committed_extract_reproduces_campaign_cleanly(self, tmp_path: Path) -> None:
        extract_path = REPO / DEFAULT_EXTRACT
        assert extract_path.is_file(), f"Falta el extracto versionado: {extract_path}"

        extract = json.loads(extract_path.read_text(encoding="utf-8"))
        assert extract["schema_version"] == 1
        assert extract["commit"] == "dbdeba7"
        assert len(extract["task_arms"]) == 12
        assert len(extract["professor_arms"]) == 2

        report = analyze_extract(extract, reps=300, seed=42)
        assert report["total_cost_usd"] == pytest.approx(11.3075, abs=0.001)
        for arm in report["task_arms"]:
            assert arm["temperature_omitted_all"] is True
            assert arm["retries"] == 0
            assert arm["ne"] == 0
            assert arm["extra_calls"] == 0
            assert arm["json_adapter_hits"] == 0
        for prof in report["professor_arms"]:
            assert prof["temperature_omitted_all"] is True
            assert prof["r_zero_calls"] == 0
            assert prof["r_retries"] == 0
            assert prof["truncations"] == 0

        text = format_report(report)
        assert "H1_interleaved3_vs_ctrl3" in text
        assert "H2_all5_vs_ctrl3" in text
        assert "H4_triage_factibilidad" in text

        out_json = tmp_path / "report.json"
        rc = main(
            [
                "--extract",
                str(extract_path),
                "--bootstrap-reps",
                "200",
                "--seed",
                "42",
                "--json-out",
                str(out_json),
            ]
        )
        assert rc == 0
        saved = json.loads(out_json.read_text(encoding="utf-8"))
        assert len(saved["task_arms"]) == 12
        assert len(saved["simultaneous_controls"]) == 3
