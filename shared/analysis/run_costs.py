"""
Costos medidos de una corrida (SPEC-120 FR-002 a FR-005).

Calculo puro sobre el uso por fase de `UsageTracker.phase_snapshot()`: sin red, sin
CSV y sin precios sustitutos. Un costo que no se puede calcular sale como None con su
motivo, nunca como 0.
"""

from typing import Any

from shared.scoring import MetricSummary

from .roi_calculator import ModelPricing, find_model_pricing

_BUCKETS = ("task", "reflection", "judge")


def _tokens(bucket: dict[str, int]) -> int:
    return bucket["prompt_tokens"] + bucket["completion_tokens"]


class _Pricer:
    """Tarifa buckets de uso con el precio del modelo de cada rol."""

    def __init__(self, models: dict[str, str | None], pricing: dict | None):
        self.models = models
        self.prices: dict[str, ModelPricing | None] = {
            name: find_model_pricing(models.get(name), pricing) for name in _BUCKETS
        }

    def cost(self, usage: dict[str, dict[str, int]], *buckets: str) -> tuple[float | None, str]:
        """`(costo, "")` de los buckets, o `(None, motivo)` si a alguno usado le falta precio."""
        total = 0.0
        for name in buckets:
            bucket = usage[name]
            if not _tokens(bucket):
                continue
            price = self.prices[name]
            if price is None:
                return None, f"modelo sin precio: {self.models.get(name) or name}"
            total += price.cost_per_call(bucket["prompt_tokens"], bucket["completion_tokens"])
        return total, ""

    def describe(self) -> dict[str, dict[str, Any] | None]:
        return {
            name: None
            if price is None
            else {
                "modelo": self.models[name],
                "input_usd_1m": price.input_price,
                "output_usd_1m": price.output_price,
            }
            for name, price in self.prices.items()
        }


def _missing_test_reason(test: MetricSummary | None, test_calls: int) -> str:
    """Motivo por el que la fase `test` no permite calcular costos, o ''."""
    if test is None:
        return "la corrida no completo la fase test"
    if test.n_total == 0:
        return "test vacio"
    if test_calls == 0:
        return "sin uso de la tarea medido en test"
    return ""


def compute_run_costs(
    phase_usage: dict[str, dict[str, dict[str, int]]],
    *,
    models: dict[str, str | None],
    test: MetricSummary | None,
    optimization_completed: bool = True,
    pricing: dict | None = None,
) -> dict[str, Any]:
    """
    Costos de una corrida para la clave `costs` de `run.json`.

    Args:
        phase_usage: `UsageTracker.phase_snapshot()`.
        models: Modelo por bucket (`task`, `reflection`, `judge`); None si no se usa.
        test: Resumen del prompt optimizado sobre test; None si la fase no se completo.
        optimization_completed: False si la corrida aborto durante la optimizacion.
        pricing: Tabla de precios (default `DEFAULT_PRICING`).

    Returns:
        Dict con `costo_optimizacion`, `costo_por_caso_test` y `costo_por_resolucion`
        (USD o None), `medicion` (costos ajenos a produccion, FR-003), `motivos` de cada
        None, `test` (datos de la formula), `precios` aplicados y `uso_por_fase`.
    """
    pricer = _Pricer(models, pricing)
    reasons: dict[str, str] = {}

    def keep(name: str, value: float | None, reason: str) -> float | None:
        if value is None:
            reasons[name] = reason
        return value

    if optimization_completed:
        optimization = keep(
            "costo_optimizacion", *pricer.cost(phase_usage["optimizacion"], *_BUCKETS)
        )
    else:
        optimization = keep("costo_optimizacion", None, "la corrida no completo la optimizacion")

    task_cost, price_reason = pricer.cost(phase_usage["test"], "task")
    reason = _missing_test_reason(test, phase_usage["test"]["task"]["calls"]) or price_reason
    cases = test.n_total if test is not None else 0
    repeats = test.repeats if test is not None else 0
    score_sum = test.score_sum if test is not None else 0.0

    per_case = None if reason else task_cost / (repeats * cases)
    resolution_reason = reason
    if not reason and score_sum <= 0:
        resolution_reason = (
            "sin casos evaluados" if test.sin_casos_evaluados else "ningun caso resuelto"
        )
    per_resolution = None if resolution_reason else task_cost / score_sum

    return {
        "costo_optimizacion": optimization,
        "costo_por_caso_test": keep("costo_por_caso_test", per_case, reason),
        "costo_por_resolucion": keep("costo_por_resolucion", per_resolution, resolution_reason),
        "medicion": {
            "juez_test": keep("juez_test", *pricer.cost(phase_usage["test"], "judge")),
            "atribucion": keep("atribucion", *pricer.cost(phase_usage["atribucion"], *_BUCKETS)),
            "referencia": keep("referencia", *pricer.cost(phase_usage["referencia"], *_BUCKETS)),
        },
        "motivos": reasons,
        "test": {
            "costo_tarea": task_cost,
            "suma_scores": score_sum,
            "casos": cases,
            "repeticiones": repeats,
        },
        "precios": pricer.describe(),
        "uso_por_fase": phase_usage,
    }
