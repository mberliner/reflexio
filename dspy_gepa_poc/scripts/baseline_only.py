"""Evalua el prompt baseline (sin optimizar con GEPA) sobre val y test.

Uso (desde la raiz del repo):
    python -m dspy_gepa_poc.scripts.baseline_only --config <ruta_yaml>
    (opcional: --split val|test, --output <ruta_json>)

Util para medir el punto de partida antes de invertir tokens en GEPA.
Reutiliza ReflexioDeclarativa.setup_models / load_data / create_module_and_metric
y luego ejecuta solo dspy.evaluate.Evaluate (sin optimizacion).
"""

import argparse
import json
import sys
from pathlib import Path

from dspy.evaluate import Evaluate

from dspy_gepa_poc.call_failures import run_evaluate
from dspy_gepa_poc.reflexio_declarativa import ReflexioDeclarativa
from shared.analysis.roi_calculator import cost_from_usage
from shared.display import (
    log_error,
    log_info,
    log_warn,
    print_header,
    print_kv,
    print_section,
)
from shared.display.formatting import format_metric_line
from shared.llm import (
    LLMConnectionError,
    RunAborted,
    enable_rate_limit_console,
    exit_code_for,
    get_failure_tracker,
)
from shared.llm.usage import get_tracker
from shared.scoring import MetricSummary, summarize

SPLITS = ("val", "test")


def _evaluate(evaluator, student) -> tuple[MetricSummary, list[tuple]]:
    """
    Baseline sobre sus casos evaluados, con `n_evaluados/n_total` (SPEC-104 FR-003).

    Devuelve tambien los `(example, prediction, score)` que produjeron el score.
    """
    result = run_evaluate(evaluator, student)
    summary = summarize([ReflexioDeclarativa.case_results(result)])
    # FR-006: tras cada paso se consulta el estado del contador.
    get_failure_tracker().check_abort()
    return summary, result.results


def _case_rows(results: list[tuple], fields: list[str]) -> list[dict]:
    """Gold y prediccion por caso, para revisar los fallos sin volver a llamar al modelo."""
    return [
        {
            "case_id": getattr(example, "case_id", None),
            "score": float(score),
            "evaluated": getattr(pred, "evaluated", True),
            "gold": {f: str(getattr(example, f, "")) for f in fields},
            "pred": {f: str(getattr(pred, f, "")) for f in fields},
        }
        for example, pred, score in results
    ]


def _write_output(orchestrator, path: Path, summaries: dict, results: dict) -> None:
    """Escribe resumen, uso de tokens, costo y respuestas por caso en un JSON."""
    outputs = orchestrator.config.raw_config.get("signature", {}).get("outputs", [])
    fields = [o["name"] for o in outputs]
    model = orchestrator.task_config.model
    usage = get_tracker().snapshot()
    payload = {
        "case": orchestrator.config.raw_config["case"]["name"],
        "task_model": model,
        "task_params": orchestrator.task_config.effective_params(),
        "usage": usage,
        # Solo corre la tarea: los demas roles no tienen tokens que costear.
        "cost_usd": cost_from_usage(usage, model, model),
        "splits": {
            name: {
                "score": summary.format_score(),
                "ratio": summary.ratio_label(),
                "cases": _case_rows(results[name], fields),
            }
            for name, summary in summaries.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log_info(f"Respuestas por caso guardadas en: {path}")


def run_baseline(
    config_path: Path, splits: tuple[str, ...] = SPLITS, output: Path | None = None
) -> int:
    orchestrator = ReflexioDeclarativa(str(config_path))
    try:
        return _run_baseline(orchestrator, splits, output)
    except LLMConnectionError as e:
        # SPEC-115 FR-010/FR-011: sonda fallida; 75 si fue el limite de tasa.
        print(str(e), file=sys.stderr)
        return exit_code_for(e)
    except RunAborted as e:
        # SPEC-104 FR-006: corrida abortada por el contador de fallas.
        get_failure_tracker().flush_abort()
        log_error(orchestrator.abort_message(e))
        return exit_code_for(e)


def _run_baseline(
    orchestrator: ReflexioDeclarativa,
    splits: tuple[str, ...] = SPLITS,
    output: Path | None = None,
) -> int:
    # SPEC-106 D6: el baseline usa solo la tarea; la reflexion no se valida.
    orchestrator.setup_models(roles=("task",))
    orchestrator.load_data()
    orchestrator.create_module_and_metric()

    case_name = orchestrator.config.raw_config["case"]["name"]
    print_header(f"[DSPY+GEPA / BASELINE-ONLY] {case_name}")
    log_info(f"Command: {' '.join(sys.argv)}")

    num_threads = orchestrator.config.raw_config.get("optimization", {}).get("num_threads", 1)
    datasets = {"val": orchestrator.valset, "test": orchestrator.testset}
    summaries: dict[str, MetricSummary] = {}
    results: dict[str, list[tuple]] = {}

    for name in splits:
        print_section(f"BASELINE EN {name.upper()} SET")
        dataset = datasets[name]
        if not dataset:
            log_warn(f"{name.capitalize()} set vacio, salteando.")
            continue
        log_info(f"Evaluando prompt inicial sobre {len(dataset)} ejemplos de {name}...")
        evaluator = Evaluate(
            devset=dataset,
            metric=orchestrator.metric,
            num_threads=num_threads,
            display_progress=True,
        )
        summaries[name], results[name] = _evaluate(evaluator, orchestrator.student)
        print_kv(f"Baseline {name.upper()}", format_metric_line(summaries[name], 0.0))

    print_section("RESUMEN")
    for name, summary in summaries.items():
        print_kv(name.capitalize(), f"{summary.format_score()} ({summary.ratio_label()})")
    if output is not None:
        _write_output(orchestrator, output, summaries, results)
    log_info("Resultados NO se guardan en results/ (modo baseline-only).")
    return 0


def main():
    enable_rate_limit_console()
    parser = argparse.ArgumentParser(description="Evaluar baseline sin GEPA.")
    parser.add_argument("--config", required=True, help="Ruta al YAML de configuracion")
    parser.add_argument(
        "--split",
        choices=("all", *SPLITS),
        default="all",
        help="Conjunto a evaluar (default: all = val y test)",
    )
    parser.add_argument(
        "--output", type=Path, help="JSON donde guardar score, costo y respuestas por caso"
    )
    args = parser.parse_args()

    config_path = Path(args.config).resolve()
    if not config_path.exists():
        log_error(f"config no existe: {config_path}")
        sys.exit(1)

    splits = SPLITS if args.split == "all" else (args.split,)
    sys.exit(run_baseline(config_path, splits, args.output))


if __name__ == "__main__":
    main()
