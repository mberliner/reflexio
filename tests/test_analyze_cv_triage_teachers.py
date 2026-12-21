"""Tests unitarios para `gepa_standalone.scripts.analyze_cv_triage_teachers`."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from gepa_standalone.scripts.analyze_cv_triage_teachers import (
    analyze_fase2,
    classify_eval_file,
    format_report,
    holm_adjust,
    macro_f1_pct,
    main,
    summarize_csv_runs,
)


def _write_eval_json(path: Path, preds: dict[str, str], golds: dict[str, str]) -> None:
    cases = []
    for cid, gold in golds.items():
        pred = preds[cid]
        cases.append(
            {
                "repeat": 1,
                "score": 1.0 if pred == gold else 0.0,
                "example": {"case_id": cid, "extracted": {"fit_label": gold}},
                "output": {
                    "case_id": cid,
                    "extracted": {"fit_label": pred},
                    "evaluated": True,
                },
            }
        )
    payload = {"cost_usd": 0.01, "splits": {"test": {"cases": cases}}}
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_classify_eval_file_and_holm_adjust():
    assert classify_eval_file("baseline_gpt41mini_r3.json") == (
        "baseline:gpt41mini",
        "baseline_gpt41mini_r3",
    )
    assert classify_eval_file("prog_4-neon_2026-12-18_192015_e79c6eb8.json") == (
        "teacher:4-neon",
        "2026-12-18_192015_e79c6eb8",
    )
    adj = holm_adjust([0.012, 0.019, 0.036, 0.036])
    assert adj[0] == pytest.approx(0.048)
    assert adj[1] == pytest.approx(0.057)
    assert adj[2] == pytest.approx(0.072)
    assert adj[3] == pytest.approx(0.072)


def test_macro_f1_and_summarize_skips_latest_symlink(tmp_path: Path, monkeypatch):
    runs_dir = tmp_path / "runs"
    real_run = runs_dir / "2026-12-18_190000_abcd1234"
    real_run.mkdir(parents=True)
    (real_run / "run.json").write_text(
        json.dumps(
            {
                "status": "completed",
                "frameworks": {"gepa": "0.1.4"},
                "models": {
                    "task": {"model": "azure/gpt-4.1-mini"},
                    "reflection": {
                        "model": "gemini/gemini-4-neon",
                        "effort": "medium",
                        "thinking": "adaptive",
                    },
                },
                "usage": {"reflection": {"calls": 2, "completion_tokens": 3000}},
            }
        ),
        encoding="utf-8",
    )
    (real_run / "results.json").write_text(
        json.dumps(
            {
                "baseline_score": 0.8,
                "optimized_score": 1.0,
                "test_score": 1.0,
                "prompt_changed": True,
            }
        ),
        encoding="utf-8",
    )
    (real_run / "final_prompt.txt").write_text("Prompt optimizado", encoding="utf-8")
    # `latest` MUST be skipped to avoid double counting (symlink when the OS
    # permits it; copied directory fallback on Windows without symlink privilege).
    latest = runs_dir / "latest"
    try:
        latest.symlink_to(real_run, target_is_directory=True)
    except (OSError, NotImplementedError):
        shutil.copytree(real_run, latest)

    # Any symlinked run directory MUST also be skipped via `is_symlink()`,
    # verified OS-agnostically without requiring Windows symlink privileges.
    symlink_alias = runs_dir / "2026-12-18_190001_alias"
    shutil.copytree(real_run, symlink_alias)
    orig_is_symlink = Path.is_symlink
    monkeypatch.setattr(
        Path,
        "is_symlink",
        lambda self: self == symlink_alias or orig_is_symlink(self),
    )

    csv_path = tmp_path / "metricas.csv"
    csv_path.write_text(
        "Run ID;Caso;Modelo Tarea;Run Directory;Costo Real USD\n"
        f"abcd1234;CV Triage v3;azure/gpt-4.1-mini;runs\\cv_triage_v3\\{real_run.name};0,12\n",
        encoding="utf-8",
    )

    summary = summarize_csv_runs(runs_dir, csv_path)
    key = "gemini/gemini-4-neon (medium)"
    assert summary[key]["n"] == 1
    assert summary[key]["rob"]["mean"] == pytest.approx(100.0)
    assert summary[key]["cost_mean"] == pytest.approx(0.12)
    assert summary[key]["refl_out_per_call_mean"] == pytest.approx(1500.0)

    cases = [
        {
            "score": 1.0,
            "example": {"case_id": "test:0", "extracted": {"fit_label": "fit_alto"}},
            "output": {"extracted": {"fit_label": "fit_alto"}, "evaluated": True},
        },
        {
            "score": 1.0,
            "example": {"case_id": "test:1", "extracted": {"fit_label": "fit_medio"}},
            "output": {"extracted": {"fit_label": "fit_medio"}, "evaluated": True},
        },
        {
            "score": 0.0,
            "example": {"case_id": "test:2", "extracted": {"fit_label": "no_fit"}},
            "output": {"extracted": {"fit_label": "fit_medio"}, "evaluated": True},
        },
    ]
    assert macro_f1_pct(cases) == pytest.approx(55.5556, rel=1e-3)


def test_analyze_fase2_end_to_end_and_cli(tmp_path: Path):
    eval_dir = tmp_path / "evals"
    eval_dir.mkdir()
    golds = {"test:0": "fit_alto", "test:1": "fit_medio", "test:2": "no_fit"}
    base_preds = {"test:0": "fit_alto", "test:1": "fit_medio", "test:2": "fit_medio"}

    _write_eval_json(eval_dir / "baseline_gpt41mini_r1.json", base_preds, golds)
    _write_eval_json(eval_dir / "baseline_gpt41mini_r2.json", base_preds, golds)
    _write_eval_json(eval_dir / "prog_4-neon_2026-12-18_001.json", golds, golds)
    _write_eval_json(eval_dir / "prog_4-neon_2026-12-18_002.json", golds, golds)
    _write_eval_json(eval_dir / "prog_fable_2026-12-18_001.json", base_preds, golds)
    # Duplicate latest JSON must be ignored
    _write_eval_json(eval_dir / "prog_fable_latest.json", base_preds, golds)

    report = analyze_fase2(
        eval_dir,
        runs_dir=tmp_path / "missing_runs",
        metrics_csv=tmp_path / "missing.csv",
        bootstrap_reps=200,
        seed=7,
    )
    assert report["audit"]["n_eval_jsons"] == 5
    assert report["eval_summary"]["teacher:4-neon"]["acc"]["mean"] == pytest.approx(100.0)
    assert report["eval_summary"]["teacher:fable"]["n"] == 1
    assert len(report["paired_vs_baseline"]) == 2
    assert len(report["paired_teachers"]) == 1
    assert "p_holm" in report["paired_teachers"][0]

    text = format_report(report)
    assert "teacher:4-neon" in text

    out_json = tmp_path / "out.json"
    rc = main(
        [
            "--eval-dir",
            str(eval_dir),
            "--runs-dir",
            str(tmp_path / "missing_runs"),
            "--metrics-csv",
            str(tmp_path / "missing.csv"),
            "--bootstrap-reps",
            "200",
            "--json-out",
            str(out_json),
        ]
    )
    assert rc == 0
    assert out_json.is_file()
