"""Evalua el prompt inicial (sin optimizar con GEPA) sobre val y test.

Uso (desde la raiz del repo):
    python -m gepa_standalone.scripts.baseline_only --config <ruta_yaml>
    (opcional: --split val|test, --output <ruta_json>)

Equivalente de `dspy_gepa_poc.scripts.baseline_only` para este motor. Repite cada
conjunto `optimization.eval_repeats` veces y no escribe en el CSV de metricas.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from gepa_standalone.config import Config
from gepa_standalone.universal_optimizer import UniversalOptimizer
from shared.analysis.roi_calculator import cost_from_usage
from shared.display import log_error, log_info, log_warn, print_header, print_kv, print_section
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
# SPEC-106 FR-005: sin optimizacion no hay profesor; el juez existe solo en RAG.
ROLES = ("task", "judge")


def _setup(config_path: Path) -> tuple[UniversalOptimizer, dict[str, str]]:
    """Optimizador listo para evaluar, con los mismos pasos que `UniversalOptimizer.run`."""
    optimizer = UniversalOptimizer(str(config_path))
    optimizer.config = optimizer.load_config()
    Config.apply_yaml_config(optimizer.config)
    optimizer.validate_config()
    optimizer.build_llm_configs()
    optimizer.configure_failure_tracker()
    optimizer.load_data()
    optimizer.initialize_adapter()
    prompt = optimizer.load_prompt()
    optimizer.adapter.set_baseline(prompt.get("system_prompt", ""))
    return optimizer, prompt


def _evaluate(
    adapter: Any, data: list[dict], prompt: dict[str, str], repeats: int
) -> tuple[MetricSummary, float, list[dict]]:
    """`(resumen, rango entre repeticiones en puntos, filas por caso y repeticion)`."""
    batches: list[list[tuple[Any, float, bool]]] = []
    rows: list[dict] = []
    for repeat in range(1, repeats + 1):
        result = adapter.evaluate(data, prompt)
        # SPEC-104 FR-006: tras cada paso se consulta el estado del contador.
        get_failure_tracker().check_abort()
        scored = list(zip(data, result.outputs, result.scores, strict=True))
        batches.append([(o["case_id"], s, o.get("evaluated", True)) for _, o, s in scored])
        rows.extend(
            {"repeat": repeat, "score": s, "example": example, "output": o}
            for example, o, s in scored
        )
    means = [
        sum(values) / len(values)
        for batch in batches
        if (values := [score for _, score, evaluated in batch if evaluated])
    ]
    spread = (max(means) - min(means)) * 100 if len(means) > 1 else 0.0
    return summarize(batches), spread, rows


def _write_output(
    optimizer: UniversalOptimizer, path: Path, repeats: int, splits: dict[str, dict]
) -> None:
    """Escribe modelos, uso, costo y respuestas por caso en un JSON."""
    usage = {k: v for k, v in get_tracker().snapshot().items() if k != "reflection"}
    task, judge = optimizer.task_config, optimizer.judge_config
    adapter = optimizer.adapter
    models = {"task": task.effective_params(adapter.task_max_tokens)}
    if judge is not None:
        models["judge"] = judge.effective_params(adapter.judge_max_tokens)
    payload = {
        "case": optimizer.config["case"]["name"],
        "models": models,
        "eval_repeats": repeats,
        "usage": usage,
        # Sin tokens de reflexion que costear: su modelo no interviene.
        "cost_usd": cost_from_usage(
            usage, task.model, task.model, judge_model=judge.model if judge is not None else None
        ),
        "splits": splits,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    log_info(f"Costo: ${payload['cost_usd']:.4f}. Respuestas por caso en: {path}")


def run_baseline(
    config_path: Path, splits: tuple[str, ...] = SPLITS, output: Path | None = None
) -> int:
    optimizer, prompt = _setup(config_path)
    try:
        optimizer.validate_llm_connections(ROLES)
        # La sonda de conexion no cuenta en el costo del baseline.
        get_tracker().reset()
        return _run_splits(optimizer, prompt, splits, output)
    except LLMConnectionError as e:
        print(str(e), file=sys.stderr)
        return exit_code_for(e)
    except RunAborted as e:
        get_failure_tracker().flush_abort()
        log_error(optimizer.abort_message(e))
        return exit_code_for(e)


def _run_splits(
    optimizer: UniversalOptimizer,
    prompt: dict[str, str],
    splits: tuple[str, ...],
    output: Path | None,
) -> int:
    repeats = max(1, int(optimizer.config["optimization"].get("eval_repeats", 1)))
    datasets = {"val": optimizer.val_data, "test": optimizer.test_data}
    print_header(f"[GEPA-STANDALONE / BASELINE-ONLY] {optimizer.config['case']['name']}")

    report: dict[str, dict] = {}
    for name in splits:
        print_section(f"BASELINE EN {name.upper()} SET")
        if not datasets[name]:
            log_warn(f"{name.capitalize()} set vacio, salteando.")
            continue
        log_info(f"Evaluando {len(datasets[name])} casos (k={repeats} repeticiones)...")
        summary, spread, rows = _evaluate(optimizer.adapter, datasets[name], prompt, repeats)
        print_kv(f"Baseline {name.upper()}", format_metric_line(summary, spread))
        report[name] = {
            "score": summary.format_score(),
            "ratio": summary.ratio_label(),
            "spread_pts": spread,
            "cases": rows,
        }

    if output is not None:
        _write_output(optimizer, output, repeats, report)
    log_info("Sin fila en el CSV de metricas (modo baseline-only).")
    return 0


def main() -> None:
    enable_rate_limit_console()
    parser = argparse.ArgumentParser(description="Evaluar baseline sin GEPA.")
    parser.add_argument("--config", required=True, type=Path, help="Ruta al YAML")
    parser.add_argument(
        "--split",
        choices=("all", *SPLITS),
        default="all",
        help="Conjunto a evaluar (default: all = val y test)",
    )
    parser.add_argument("--output", type=Path, help="JSON con score, costo y respuestas por caso")
    args = parser.parse_args()

    config_path = args.config.resolve()
    if not config_path.exists():
        log_error(f"config no existe: {config_path}")
        sys.exit(1)
    splits = SPLITS if args.split == "all" else (args.split,)
    sys.exit(run_baseline(config_path, splits, args.output))


if __name__ == "__main__":
    main()
