"""SPEC-120 FR-007 y FR-008: costos medidos en el leaderboard y el ROI."""

from __future__ import annotations

import csv
import json

import pytest

from shared.analysis import leaderboard, roi_calculator
from shared.analysis.base import format_currency, load_metrics
from shared.analysis.measured_costs import (
    COL_OPTIMIZATION,
    COL_RESOLUTION,
    COL_TEST_CASE,
    NOT_COMPUTABLE,
    CostSummarizer,
    group_by_combination,
    parse_measured_cost,
)
from shared.logging.csv_writer import STANDARD_COLUMN_MAPPING

HEADERS = list(STANDARD_COLUMN_MAPPING.values())
CLAUDE = "anthropic/claude-sonnet-5-5"


def _row(run_id, *, task="gpt-4o-mini", prof="gpt-4o", judge="", costs=("", "", ""), run_dir=""):
    return {
        "Run ID": run_id,
        "Fecha": "2026-12-24 10:00:00",
        "Caso": "Email Urgency",
        "Modelo Tarea": task,
        "Modelo Profesor": prof,
        "Modelo Juez": judge,
        "Baseline Score": "0,5",
        "Optimizado Score": "0,9",
        "Robustez Score": "0,8",
        "Run Directory": run_dir,
        "Budget": "30",
        COL_OPTIMIZATION: costs[0],
        COL_TEST_CASE: costs[1],
        COL_RESOLUTION: costs[2],
    }


MEASURED = ("0,0200000000", "0,0000100000", "0,0000125000")


@pytest.fixture
def write_csv(tmp_path):
    """Escribe el CSV en la ubicacion real, para que `Run Directory` se resuelva."""

    def _write(*rows):
        path = tmp_path / "proyecto" / "results" / "experiments" / "metricas_optimizacion.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, HEADERS, delimiter=";", restval="")
            writer.writeheader()
            writer.writerows(rows)
        return path

    return _write


@pytest.fixture
def write_run(tmp_path):
    """Crea un `run.json` con el effort del profesor y devuelve su `Run Directory`."""

    def _write(name, effort):
        run_dir = tmp_path / "proyecto" / "results" / "runs" / name
        run_dir.mkdir(parents=True)
        models = {"reflection": {"effort": effort, "thinking": "adaptive"}}
        (run_dir / "run.json").write_text(json.dumps({"models": models}), encoding="utf-8")
        return f"runs/{name}"

    return _write


def _leaderboard(csv_path, out_dir):
    leaderboard.run(csv_path=csv_path, output_dir=out_dir)
    with (out_dir / "leaderboard.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", None),
        ("  ", None),
        (None, None),
        ("N/A", NOT_COMPUTABLE),
        ("0,0000123000", 0.0000123),
        ("0,0000000000", 0.0),
        ("-1", NOT_COMPUTABLE),
        ("nan", NOT_COMPUTABLE),
        ("texto", NOT_COMPUTABLE),
    ],
)
def test_parser_distinguishes_three_states(raw, expected):
    assert parse_measured_cost({COL_OPTIMIZATION: raw}, COL_OPTIMIZATION) == expected


def test_parser_missing_column_is_not_measured():
    assert parse_measured_cost({}, COL_RESOLUTION) is None


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (0, "$0.00"),
        (0.5, "$0.50"),
        (0.0125, "$0.0125"),
        (0.00012345, "$0.000123"),
        (-0.004, "$-0.004"),
        (0.99999, "$1.00"),
        (1.234567, "$1.23"),
        (1234.5, "$1,234.50"),
    ],
)
def test_currency_never_hides_a_nonzero_cost(amount, expected):
    assert format_currency(amount) == expected


def test_groups_by_judge():
    rows = [_row("a", judge="j1"), _row("b", judge="j2"), _row("c"), _row("d", judge="j1")]
    groups = group_by_combination(rows)
    assert {key[3]: len(group) for key, group in groups.items()} == {"j1": 2, "j2": 1, "": 1}


def test_average_counts_each_cost_and_flags_old_runs():
    """3 medidas, una sin costo por resolucion, y 2 antiguas."""
    costs = CostSummarizer().summarize(
        [
            _row("a", costs=("0,01", "0,001", "0,002")),
            _row("b", costs=("0,02", "0,002", "0,004")),
            _row("c", costs=("0,03", "0,003", "N/A")),
            _row("d"),
            _row("e"),
        ]
    )
    assert costs.cells() == ["$0.02", "$2.00", "$3.00 (2/3)", "3/5", "-"]


def test_unmeasured_and_not_computable_are_different():
    old = CostSummarizer().summarize([_row("a")])
    assert old.cells() == ["sin medicion"] * 3 + ["0/1", "-"]
    failed = CostSummarizer().summarize([_row("a", costs=("0,01", "N/A", "N/A"))])
    assert failed.cells() == ["$0.01", "N/A (0/1)", "N/A (0/1)", "1/1", "-"]


class TestMixed:
    def _summary(self, path):
        (rows,) = group_by_combination(load_metrics(csv_path=path)).values()
        return CostSummarizer().summarize(rows)

    def test_two_known_efforts(self, write_csv, write_run):
        path = write_csv(
            _row("a", prof=CLAUDE, costs=MEASURED, run_dir=write_run("a", "medium")),
            _row("b", prof=CLAUDE, costs=MEASURED, run_dir=write_run("b", "high")),
        )
        assert self._summary(path).params_label() == "mixto"

    def test_same_effort(self, write_csv, write_run):
        path = write_csv(
            _row("a", prof=CLAUDE, costs=MEASURED, run_dir=write_run("a", "high")),
            _row("b", prof=CLAUDE, costs=MEASURED, run_dir=write_run("b", "high")),
        )
        assert self._summary(path).params_label() == "-"

    def test_unreadable_run_is_reported_not_mixed(self, write_csv, write_run):
        path = write_csv(
            _row("a", prof=CLAUDE, costs=MEASURED, run_dir=write_run("a", "high")),
            _row("b", prof=CLAUDE, costs=MEASURED, run_dir="runs/no_existe"),
        )
        assert self._summary(path).params_label() == "1 sin verificar"

    def test_old_runs_do_not_count(self, write_csv, write_run):
        """Una corrida sin medicion no aporta costo: su effort no mezcla el grupo."""
        path = write_csv(
            _row("a", prof=CLAUDE, costs=MEASURED, run_dir=write_run("a", "high")),
            _row("b", prof=CLAUDE, run_dir=write_run("b", "medium")),
        )
        assert self._summary(path).params_label() == "-"

    def test_models_without_effort_need_no_run_json(self, write_csv):
        assert self._summary(write_csv(_row("a", costs=MEASURED))).params_label() == "-"


def test_leaderboard_separates_judges_and_shows_measured_costs(write_csv, tmp_path, capsys):
    path = write_csv(
        _row("a", judge="gpt-5", costs=MEASURED),
        _row("b", judge="gpt-5.4"),
        _row("c", judge="gpt-5.4"),
    )
    rows = {r["Juez"]: r for r in _leaderboard(path, tmp_path / "out")}
    assert set(rows) == {"gpt-5", "gpt-5.4"}
    assert rows["gpt-5"]["Optimizacion USD (medido)"] == "$0.02"
    assert rows["gpt-5"]["Caso USD/1k (medido)"] == "$0.01"
    assert rows["gpt-5"]["Resolucion USD/1k (medido)"] == "$0.0125"
    assert rows["gpt-5.4"]["Resolucion USD/1k (medido)"] == "sin medicion"
    assert rows["gpt-5.4"]["Medidas"] == "0/2"
    # El ahorro es una estimacion: no depende de que haya costos medidos.
    saving = "Ahorro/1k (estimado)"
    assert rows["gpt-5"][saving] == rows["gpt-5.4"][saving] != "N/A"
    assert "solo comparable dentro del mismo caso y metrica" in capsys.readouterr().out


def test_roi_shows_measured_costs_apart_from_the_estimate(write_csv, capsys):
    """Los costos medidos no cambian ninguna cifra del ROI (FR-007)."""

    def _roi(costs):
        roi_calculator.run(csv_path=write_csv(_row("a", judge="gpt-5", costs=costs)))
        out = capsys.readouterr().out
        return out, out[out.index("COSTO DE OPTIMIZACION") :]

    old, old_roi = _roi(("", "", ""))
    new, new_roi = _roi(MEASURED)
    assert "Modelo Juez: gpt-5" in new
    assert "Resolucion USD/1k (medido): sin medicion" in old
    assert "Resolucion USD/1k (medido): $0.0125" in new
    assert "ROI EN PRODUCCION (estimado, volumen: 1,000 llamadas):" in new
    assert "PUNTO DE EQUILIBRIO (estimado):" in new
    assert new_roi == old_roi


def test_roi_same_model_group_keeps_its_measured_costs(write_csv, capsys):
    path = write_csv(_row("a", task="gpt-4o", prof="gpt-4o", costs=MEASURED))
    roi_calculator.run(csv_path=path)
    out = capsys.readouterr().out
    assert "Resolucion USD/1k (medido): $0.0125" in out
    assert "ROI EN PRODUCCION (estimado): N/A (Tarea == Profesor" in out


def test_chart_labels_do_not_collapse_judges(write_csv, tmp_path, monkeypatch):
    plt = pytest.importorskip("matplotlib.pyplot")
    plt.switch_backend("Agg")
    labels = []
    original = plt.Axes.barh

    def _spy(self, y, *args, **kwargs):
        labels.extend(y)
        return original(self, y, *args, **kwargs)

    monkeypatch.setattr(plt.Axes, "barh", _spy)
    path = write_csv(_row("a", judge="gpt-5"), _row("b", judge="gpt-5.4"))
    leaderboard.run(csv_path=path, output_dir=tmp_path / "out", graphs=True)
    assert len(labels) == len(set(labels)) == 2
