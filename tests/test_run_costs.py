"""SPEC-120 FR-002 a FR-005: costos por corrida desde el uso por fase."""

from __future__ import annotations

import logging

import pytest

from shared.analysis.roi_calculator import ModelPricing, cost_from_usage, find_model_pricing
from shared.analysis.run_costs import compute_run_costs
from shared.llm.usage import UsageTracker
from shared.scoring import summarize

PRICING = {
    "estudiante": ModelPricing("estudiante", 1.0, 10.0),
    "profesor": ModelPricing("profesor", 5.0, 50.0),
    "juez": ModelPricing("juez", 2.0, 20.0),
    "gpt-4o-mini": ModelPricing("gpt-4o-mini", 0.15, 0.6),
}
MODELS = {"task": "estudiante", "reflection": "profesor", "judge": "juez"}


def _repeat(scores, evaluated=None):
    evaluated = evaluated or [True] * len(scores)
    return [(f"c{i}", s, e) for i, (s, e) in enumerate(zip(scores, evaluated, strict=True))]


def _usage(repeats=1, cases=4, *, judge=False, probe=False):
    """Optimizacion fija y `test` con 1000/100 tokens por caso y repeticion."""
    tracker = UsageTracker()
    tracker.record("task", 100_000, 10_000)
    tracker.record("reflection", 20_000, 4_000)
    tracker.set_phase("test")
    for _ in range(repeats * cases):
        tracker.record("task", 1000, 100)
        if judge:
            tracker.record("judge", 500, 50)
    if probe:
        tracker.set_phase("atribucion")
        tracker.record("task", 9000, 900)
    return tracker


def _costs(tracker, test, **kwargs):
    kwargs.setdefault("models", MODELS)
    return compute_run_costs(tracker.phase_snapshot(), test=test, pricing=PRICING, **kwargs)


def test_three_costs_by_hand():
    costs = _costs(_usage(), summarize([_repeat([1.0, 1.0, 0.0, 0.0])]))

    # optimizacion: tarea 0.1*1 + 0.01*10 = 0.2; profesor 0.02*5 + 0.004*50 = 0.3
    assert costs["costo_optimizacion"] == pytest.approx(0.5)
    # por caso: 0.001*1 + 0.0001*10 = 0.002; total 0.008 para 2 resueltos
    assert costs["costo_por_caso_test"] == pytest.approx(0.002)
    assert costs["costo_por_resolucion"] == pytest.approx(0.004)
    assert costs["motivos"] == {}
    assert costs["test"] == {
        "costo_tarea": pytest.approx(0.008),
        "suma_scores": pytest.approx(2.0),
        "casos": 4,
        "repeticiones": 1,
    }
    assert costs["precios"]["task"] == {
        "modelo": "estudiante",
        "input_usd_1m": 1.0,
        "output_usd_1m": 10.0,
    }


def test_continuous_metric_counts_equivalent_cases():
    costs = _costs(_usage(), summarize([_repeat([0.5, 0.25, 0.75, 0.5])]))
    assert costs["costo_por_resolucion"] == pytest.approx(0.008 / 2.0)


def test_repeats_cancel_out():
    """SC-003."""
    scores = [1.0, 0.5, 0.0, 1.0]
    once = _costs(_usage(1), summarize([_repeat(scores)]))
    thrice = _costs(_usage(3), summarize([_repeat(scores)] * 3))
    for key in ("costo_por_caso_test", "costo_por_resolucion"):
        assert thrice[key] == pytest.approx(once[key])


def test_partial_ne_repeat_adds_cost_but_not_score():
    """La suma es sobre (caso, repeticion) evaluados: no sirve el promedio por caso."""
    test = summarize([_repeat([1.0, 1.0]), _repeat([1.0, 0.0], [True, False])])
    assert test.score_sum == pytest.approx(3.0)
    costs = _costs(_usage(repeats=2, cases=2), test)
    assert costs["costo_por_resolucion"] == pytest.approx(0.008 / 3.0)
    assert costs["costo_por_caso_test"] == pytest.approx(0.002)


def test_judge_and_probe_are_measurement_costs():
    """FR-003 y SC-004: no entran en los costos del estudiante."""
    test = summarize([_repeat([1.0, 1.0, 0.0, 0.0])])
    plain = _costs(_usage(), test)
    measured = _costs(_usage(judge=True, probe=True), test)

    for key in ("costo_optimizacion", "costo_por_caso_test", "costo_por_resolucion"):
        assert measured[key] == pytest.approx(plain[key])
    assert measured["medicion"] == {
        "juez_test": pytest.approx(4 * 0.002),
        "atribucion": pytest.approx(0.018),
        "referencia": 0.0,
    }


def test_phases_add_up_to_the_run_total():
    """SC-005: mismo total que `Costo Real USD`."""
    tracker = _usage(3, judge=True, probe=True)
    costs = _costs(tracker, summarize([_repeat([1.0, 1.0, 0.0, 0.0])] * 3))
    total = (
        costs["costo_optimizacion"] + costs["test"]["costo_tarea"] + sum(costs["medicion"].values())
    )
    assert total == pytest.approx(
        cost_from_usage(tracker.snapshot(), "estudiante", "profesor", PRICING, "juez")
    )


@pytest.mark.parametrize(
    ("test", "reason"),
    [
        (summarize([_repeat([0.0] * 4)]), "ningun caso resuelto"),
        (summarize([_repeat([0.0] * 4, [False] * 4)]), "sin casos evaluados"),
    ],
)
def test_without_resolved_cases_only_the_resolution_cost_is_missing(test, reason):
    costs = _costs(_usage(), test)
    assert costs["costo_por_resolucion"] is None
    assert costs["motivos"] == {"costo_por_resolucion": reason}
    assert costs["costo_por_caso_test"] == pytest.approx(0.002)


@pytest.mark.parametrize(
    ("test", "reason"),
    [(summarize([]), "test vacio"), (None, "la corrida no completo la fase test")],
)
def test_without_test_phase(test, reason):
    costs = _costs(_usage(cases=0), test)
    assert costs["costo_optimizacion"] == pytest.approx(0.5)
    assert costs["costo_por_caso_test"] is None
    assert costs["costo_por_resolucion"] is None
    assert set(costs["motivos"].values()) == {reason}


def test_cases_without_any_recorded_call_are_not_free():
    costs = _costs(_usage(cases=0), summarize([_repeat([0.0, 0.0], [False, False])]))
    assert costs["costo_por_caso_test"] is None
    assert costs["motivos"]["costo_por_caso_test"] == "sin uso de la tarea medido en test"


def test_aborted_optimization_has_no_optimization_cost():
    costs = _costs(_usage(cases=0), None, optimization_completed=False)
    assert costs["costo_optimizacion"] is None
    assert costs["motivos"]["costo_optimizacion"] == "la corrida no completo la optimizacion"


def test_model_without_price_only_affects_its_costs(caplog):
    test = summarize([_repeat([1.0, 1.0, 0.0, 0.0])])
    with caplog.at_level(logging.WARNING):
        teacher = _costs(_usage(), test, models={**MODELS, "reflection": "nuevo"})
        student = _costs(_usage(), test, models={**MODELS, "task": "nuevo"})

    assert teacher["costo_optimizacion"] is None
    assert teacher["motivos"] == {"costo_optimizacion": "modelo sin precio: nuevo"}
    assert teacher["precios"]["reflection"] is None
    assert teacher["costo_por_resolucion"] == pytest.approx(0.004)
    assert student["costo_por_caso_test"] is None and student["costo_por_resolucion"] is None
    assert student["test"]["costo_tarea"] is None
    assert not caplog.records


def test_unused_role_without_price_or_model_does_not_matter():
    test = summarize([_repeat([1.0, 1.0, 0.0, 0.0])])
    costs = _costs(_usage(), test, models={"task": "estudiante", "reflection": "profesor"})
    assert costs["motivos"] == {}
    assert costs["precios"]["judge"] is None


def test_find_model_pricing_never_guesses():
    assert find_model_pricing("nuevo", PRICING) is None
    assert find_model_pricing(None, PRICING) is None
    assert find_model_pricing("azure/gpt-4o-mini") is not None
