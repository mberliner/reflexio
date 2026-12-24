"""
Costos medidos en los reportes (SPEC-120 FR-007 y FR-008).

Lee las columnas de costo medido del CSV maestro, agrupa por caso y terna de modelos
y resume cada grupo. Lo comparten el leaderboard y el ROI. No estima nada: una corrida
sin medicion no aporta al promedio y se informa como tal.
"""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean
from typing import Any

from shared.logging.csv_writer import STANDARD_COLUMN_MAPPING
from shared.logging.metadata import ParamKey, ParamResolver, make_param_resolver, param_key

from .base import format_currency

NOT_COMPUTABLE = "N/A"
NOT_MEASURED = "sin medicion"

COL_OPTIMIZATION = STANDARD_COLUMN_MAPPING["cost_optimization_usd"]
COL_TEST_CASE = STANDARD_COLUMN_MAPPING["cost_per_test_case_usd"]
COL_RESOLUTION = STANDARD_COLUMN_MAPPING["cost_per_resolution_usd"]

# (columna del CSV, encabezado del reporte, factor). Los costos por caso y por
# resolucion se muestran cada 1000 para que sean legibles.
REPORTED_COSTS = (
    (COL_OPTIMIZATION, "Optimizacion USD (medido)", 1),
    (COL_TEST_CASE, "Caso USD/1k (medido)", 1000),
    (COL_RESOLUTION, "Resolucion USD/1k (medido)", 1000),
)

MEASURED_HEADERS = [header for _, header, _ in REPORTED_COSTS] + ["Medidas", "Effort/thinking"]

MEASURED_NOTES = (
    "Costos medidos: promedio de las corridas con valor; (n/m) indica que solo n de las m "
    "corridas medidas lo tienen.",
    "Medidas: corridas con costo medido / corridas del grupo.",
    "Costo por resolucion: solo comparable dentro del mismo caso y metrica.",
    "mixto: las corridas medidas difieren en effort o thinking de algun rol.",
    "(estimado): usa tokens estimados por caso, no los costos medidos por caso.",
)

GroupKey = tuple[str, str, str, str]


def parse_measured_cost(row: dict[str, Any], column: str) -> float | str | None:
    """Costo medido de una fila: numero, ``NOT_COMPUTABLE`` o None (sin medicion).

    Un texto que no es un costo valido (negativo, infinito, no numerico) cuenta como no
    calculable: nunca entra al promedio ni pasa por 0.
    """
    raw = str(row.get(column) or "").strip()
    if not raw:
        return None
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return NOT_COMPUTABLE
    return value if math.isfinite(value) and value >= 0 else NOT_COMPUTABLE


def group_by_combination(data: list[dict[str, Any]]) -> dict[GroupKey, list[dict[str, Any]]]:
    """Agrupa por caso y terna (tarea, profesor, juez), con los nombres crudos (FR-008).

    El juez vacio (casos sin juez, o corridas RAG que no lo registraron) es un valor mas.
    """
    groups: dict[GroupKey, list[dict[str, Any]]] = defaultdict(list)
    for row in data:
        key = (
            row.get("Caso", "Unknown"),
            row.get("Modelo Tarea", "Unknown"),
            row.get("Modelo Profesor", "Unknown"),
            (row.get("Modelo Juez") or "").strip(),
        )
        groups[key].append(row)
    return dict(groups)


@dataclass
class GroupCosts:
    """Costos medidos de un grupo de corridas de la misma combinacion."""

    runs: int
    measured: int = 0  # corridas con medicion (numero o N/A en algun costo)
    values: dict[str, list[float]] = field(default_factory=dict)  # columna -> costos validos
    mixed: bool = False  # 2+ claves effort/thinking conocidas y distintas
    unverifiable: int = 0  # medidas cuyo run.json no permite conocer la clave

    def average(self, column: str) -> float | None:
        values = self.values.get(column)
        return mean(values) if values else None

    def cell(self, column: str, factor: int = 1) -> str:
        """Texto de un costo; `(n/m)` si no todas las corridas medidas lo tienen."""
        if not self.measured:
            return NOT_MEASURED
        average = self.average(column)
        n = len(self.values.get(column, []))
        text = NOT_COMPUTABLE if average is None else format_currency(average * factor)
        return text if n == self.measured else f"{text} ({n}/{self.measured})"

    def params_label(self) -> str:
        """`mixto` y/o corridas medidas sin verificar; '-' si no hay nada que avisar."""
        parts = ["mixto"] if self.mixed else []
        if self.unverifiable:
            parts.append(f"{self.unverifiable} sin verificar")
        return ", ".join(parts) or "-"

    def cells(self) -> list[str]:
        """Celdas en el orden de ``MEASURED_HEADERS``."""
        return [
            *(self.cell(column, factor) for column, _, factor in REPORTED_COSTS),
            f"{self.measured}/{self.runs}",
            self.params_label(),
        ]


class CostSummarizer:
    """Resume grupos leyendo cada ``run.json`` a lo sumo una vez por corrida medida."""

    def __init__(self) -> None:
        self._resolvers: dict[Path, ParamResolver] = {}

    def _param_key(self, row: dict[str, Any]) -> ParamKey | None:
        results_dir = row.get("results_dir")
        if results_dir is None:  # sin run.json: conocida solo si ningun rol registra effort
            return param_key(row, None)
        if results_dir not in self._resolvers:
            self._resolvers[results_dir] = make_param_resolver(results_dir)
        return self._resolvers[results_dir](row)

    def summarize(self, rows: list[dict[str, Any]]) -> GroupCosts:
        out = GroupCosts(runs=len(rows), values={column: [] for column, _, _ in REPORTED_COSTS})
        known = set()
        for row in rows:
            costs = {column: parse_measured_cost(row, column) for column in out.values}
            if all(cost is None for cost in costs.values()):
                continue
            out.measured += 1
            for column, cost in costs.items():
                if isinstance(cost, float):
                    out.values[column].append(cost)
            key = self._param_key(row)
            if key is None:
                out.unverifiable += 1
            else:
                known.add(key)
        out.mixed = len(known) > 1
        return out
