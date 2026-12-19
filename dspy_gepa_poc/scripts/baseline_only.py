"""Evalua el prompt baseline o un programa guardado sobre val/test/train sin correr GEPA.

Uso (desde la raiz del repo):
    python -m dspy_gepa_poc.scripts.baseline_only --config <ruta_yaml>
    (opcional: --split train|val|test, --output <ruta_json>,
     --program <optimized_program.json de un run>, --dataset <csv de datasets/>)

Util para medir el punto de partida antes de invertir tokens en GEPA o para
evaluar programas ya congelados sobre un set nuevo sin reoptimizar. Reutiliza
ReflexioDeclarativa.setup_models / load_data / create_module_and_metric y luego
ejecuta solo dspy.evaluate.Evaluate (sin optimizacion).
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

SPLITS = ("train", "val", "test")
DEFAULT_SPLITS = ("val", "test")
_CASE_META_FIELDS = ("grupo", "humano", "par_id")


class InputError(ValueError):
    """Config, programa o dataset invalido, detectado antes de la primera llamada."""


def _validate_program_file(path: Path) -> None:
    """Valida que el archivo de programa exista y sea un objeto JSON valido."""
    if not path.is_file():
        raise InputError(f"programa no existe: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise InputError(f"programa con JSON invalido: {path} ({e})") from e
    if not isinstance(data, dict) or not data:
        raise InputError(f"programa vacio o invalido: {path}")


def _evaluate(evaluator, student) -> tuple[MetricSummary, list[tuple]]:
    """
    Evalua sobre sus casos evaluados, con `n_evaluados/n_total` (SPEC-104 FR-003).

    Devuelve tambien los `(example, prediction, score)` que produjeron el score.
    """
    result = run_evaluate(evaluator, student)
    summary = summarize([ReflexioDeclarativa.case_results(result)])
    # FR-006: tras cada paso se consulta el estado del contador.
    get_failure_tracker().check_abort()
    return summary, result.results


def _case_rows(results: list[tuple], fields: list[str]) -> list[dict]:
    """Gold, prediccion y metadata opcional por caso para auditar fallos sin re-llamar."""
    rows: list[dict] = []
    for example, pred, score in results:
        row: dict = {
            "case_id": getattr(example, "case_id", None),
            "score": float(score),
            "evaluated": getattr(pred, "evaluated", True),
            "gold": {f: str(getattr(example, f, "")) for f in fields},
            "pred": {f: str(getattr(pred, f, "")) for f in fields},
        }
        for meta_key in _CASE_META_FIELDS:
            val = getattr(example, meta_key, None)
            if val is not None and str(val).strip():
                row[meta_key] = str(val).strip()
        rows.append(row)
    return rows


def _write_output(
    orchestrator: ReflexioDeclarativa,
    path: Path,
    summaries: dict,
    results: dict,
    program_path: Path | None = None,
) -> None:
    """Escribe resumen, dataset, programa, uso, costo y respuestas por caso en un JSON."""
    outputs = orchestrator.config.raw_config.get("signature", {}).get("outputs", [])
    fields = [o["name"] for o in outputs]
    model = orchestrator.task_config.model
    usage = get_tracker().snapshot()
    telemetry = get_tracker().telemetry_snapshot()
    payload = {
        "case": orchestrator.config.raw_config["case"]["name"],
        "dataset": orchestrator.config.raw_config.get("data", {}).get("csv_filename", ""),
        "program": str(program_path) if program_path is not None else "baseline",
        "task_model": model,
        "task_params": orchestrator.task_config.effective_params(),
        "usage": usage,
        "telemetry": telemetry,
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
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    log_info(f"Respuestas por caso guardadas en: {path}")


def run_baseline(
    config_path: Path,
    splits: tuple[str, ...] = DEFAULT_SPLITS,
    output: Path | None = None,
    program_path: Path | None = None,
    dataset: str | None = None,
) -> int:
    if program_path is not None:
        _validate_program_file(program_path)
    orchestrator = ReflexioDeclarativa(str(config_path))
    if dataset is not None:
        orchestrator.config.raw_config.setdefault("data", {})["csv_filename"] = dataset
        if not Path(orchestrator.config.dataset_path).is_file():
            raise InputError(f"dataset no existe: {orchestrator.config.dataset_path}")
    try:
        return _run_baseline(orchestrator, splits, output, program_path)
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
    splits: tuple[str, ...] = DEFAULT_SPLITS,
    output: Path | None = None,
    program_path: Path | None = None,
) -> int:
    # SPEC-106 D6: el baseline usa solo la tarea; la reflexion no se valida.
    orchestrator.setup_models(roles=("task",))
    orchestrator.load_data()
    opt_cfg = orchestrator.config.raw_config.get("optimization", {})
    if (
        program_path is not None
        and not getattr(orchestrator, "trainset", None)
        and opt_cfg.get("use_few_shot", False)
    ):
        # Un programa guardado ya contiene sus demos; un CSV solo-test no tiene train.
        opt_cfg["use_few_shot"] = False
    orchestrator.create_module_and_metric()
    if program_path is not None:
        orchestrator.student.load(str(program_path))
        log_info(f"Programa guardado cargado desde: {program_path}")

    case_name = orchestrator.config.raw_config["case"]["name"]
    dataset_name = orchestrator.config.raw_config.get("data", {}).get("csv_filename", "")
    print_header(f"[DSPY+GEPA / BASELINE-ONLY] {case_name}")
    if dataset_name:
        print_kv("Dataset", dataset_name)
    print_kv("Programa", str(program_path) if program_path is not None else "baseline")
    log_info(f"Command: {' '.join(sys.argv)}")

    num_threads = orchestrator.config.raw_config.get("optimization", {}).get("num_threads", 1)
    datasets = {
        "train": getattr(orchestrator, "trainset", []),
        "val": orchestrator.valset,
        "test": orchestrator.testset,
    }
    summaries: dict[str, MetricSummary] = {}
    results: dict[str, list[tuple]] = {}

    for name in splits:
        print_section(f"BASELINE EN {name.upper()} SET")
        dataset = datasets[name]
        if not dataset:
            log_warn(f"{name.capitalize()} set vacio, salteando.")
            continue
        label = "programa guardado" if program_path is not None else "prompt inicial"
        log_info(f"Evaluando {label} sobre {len(dataset)} ejemplos de {name}...")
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
        _write_output(orchestrator, output, summaries, results, program_path)
    log_info("Resultados NO se guardan en results/ (modo baseline-only).")
    return 0


def main():
    enable_rate_limit_console()
    parser = argparse.ArgumentParser(description="Evaluar baseline o programa guardado sin GEPA.")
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
    parser.add_argument(
        "--program",
        type=Path,
        help="Programa guardado (optimized_program.json) a evaluar en lugar del prompt inicial",
    )
    parser.add_argument(
        "--dataset",
        help="CSV dentro de dspy_gepa_poc/datasets/ a usar en lugar del definido en la config",
    )
    args = parser.parse_args()

    config_path = Path(args.config).resolve()
    if not config_path.exists():
        log_error(f"config no existe: {config_path}")
        sys.exit(1)
    if args.program is not None and not args.program.is_file():
        log_error(f"programa no existe: {args.program}")
        sys.exit(1)

    splits = DEFAULT_SPLITS if args.split == "all" else (args.split,)
    try:
        code = run_baseline(config_path, splits, args.output, args.program, args.dataset)
    except InputError as e:
        log_error(str(e))
        code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
