"""Evalua un prompt, por defecto el inicial, sobre val y test sin correr GEPA.

Uso (desde la raiz del repo):
    python -m gepa_standalone.scripts.baseline_only --config <ruta_yaml>
    (opcional: --split train|val|test, --output <ruta_json>,
     --prompt <final_prompt.txt de un run, o .json>, --dataset <csv de datasets/>)

Equivalente de `dspy_gepa_poc.scripts.baseline_only` para este motor. Repite cada
conjunto `optimization.eval_repeats` veces y no escribe en el CSV de metricas. El JSON
se actualiza tras cada repeticion: si la corrida se corta, queda con `completed: false`.
"""

import argparse
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass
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

SPLITS = ("train", "val", "test")
DEFAULT_SPLITS = ("val", "test")
# SPEC-106 FR-005: sin optimizacion no hay profesor; el juez existe solo en RAG.
ROLES = ("task", "judge")


class InputError(ValueError):
    """Config, prompt o dataset invalido, detectado antes de la primera llamada."""


@dataclass(frozen=True)
class _Prompt:
    source: str
    system_prompt: str

    @property
    def candidate(self) -> dict[str, str]:
        return {"system_prompt": self.system_prompt}


def _read_prompt(path: Path) -> str:
    """Prompt de un `.json` con `system_prompt` o de un archivo de texto plano."""
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"Prompt con JSON invalido: {path} ({e})") from e
        text = data.get("system_prompt") if isinstance(data, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"Prompt vacio o sin 'system_prompt': {path}")
    return text


def _setup(
    config_path: Path, prompt_path: Path | None, dataset: str | None
) -> tuple[UniversalOptimizer, _Prompt]:
    """Optimizador listo para evaluar, con los mismos pasos que `UniversalOptimizer.run`."""
    optimizer = UniversalOptimizer(str(config_path))
    config = optimizer.load_config()
    if dataset is not None:
        config = {**config, "data": {**config["data"], "csv_filename": dataset}}
    optimizer.config = config
    Config.apply_yaml_config(config)
    optimizer.validate_config()
    optimizer.build_llm_configs()
    optimizer.configure_failure_tracker()
    optimizer.load_data()
    optimizer.initialize_adapter()
    if prompt_path is not None:
        prompt = _Prompt(str(prompt_path), _read_prompt(prompt_path))
    else:
        prompt = _Prompt(config["prompt"]["filename"], optimizer.load_prompt()["system_prompt"])
    optimizer.adapter.set_baseline(prompt.system_prompt)
    return optimizer, prompt


def _evaluate(
    adapter: Any, data: list[dict], prompt: _Prompt, repeats: int
) -> Iterator[tuple[MetricSummary, float, list[dict]]]:
    """
    Tras cada repeticion, lo acumulado hasta ahi:
    `(resumen, rango entre repeticiones en puntos, filas por caso y repeticion)`.
    """
    batches: list[list[tuple[Any, float, bool]]] = []
    rows: list[dict] = []
    for repeat in range(1, repeats + 1):
        result = adapter.evaluate(data, prompt.candidate)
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
        yield summarize(batches), spread, list(rows)


def _write_output(
    optimizer: UniversalOptimizer,
    prompt: _Prompt,
    path: Path,
    repeats: int,
    splits: dict[str, dict],
    completed: bool,
) -> float:
    """Escribe modelos, prompt, uso, costo y respuestas por caso; devuelve el costo."""
    usage = {k: v for k, v in get_tracker().snapshot().items() if k != "reflection"}
    telemetry = {k: v for k, v in get_tracker().telemetry_snapshot().items() if k != "reflection"}
    task, judge = optimizer.task_config, optimizer.judge_config
    adapter = optimizer.adapter
    models = {"task": task.effective_params(adapter.task_max_tokens)}
    if judge is not None:
        models["judge"] = judge.effective_params(adapter.judge_max_tokens)
    # Sin tokens de reflexion que costear: su modelo no interviene.
    cost = cost_from_usage(
        usage, task.model, task.model, judge_model=judge.model if judge is not None else None
    )
    payload = {
        "case": optimizer.config["case"]["name"],
        "dataset": optimizer.config["data"]["csv_filename"],
        "prompt": {"source": prompt.source, "system_prompt": prompt.system_prompt},
        "models": models,
        "eval_repeats": repeats,
        "completed": completed,
        "usage": usage,
        "telemetry": telemetry,
        "cost_usd": cost,
        "splits": splits,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    # Reemplazo atomico: un corte al escribir no arruina el parcial anterior.
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)
    return cost


def run_baseline(
    config_path: Path,
    splits: tuple[str, ...] = DEFAULT_SPLITS,
    output: Path | None = None,
    prompt_path: Path | None = None,
    dataset: str | None = None,
) -> int:
    try:
        optimizer, prompt = _setup(config_path, prompt_path, dataset)
    except ValueError as e:
        raise InputError(str(e)) from e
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
    prompt: _Prompt,
    splits: tuple[str, ...],
    output: Path | None,
) -> int:
    repeats = max(1, int(optimizer.config["optimization"].get("eval_repeats", 1)))
    datasets = {
        "train": optimizer.train_data,
        "val": optimizer.val_data,
        "test": optimizer.test_data,
    }
    print_header(f"[GEPA-STANDALONE / BASELINE-ONLY] {optimizer.config['case']['name']}")
    print_kv("Dataset", optimizer.config["data"]["csv_filename"])
    print_kv("Prompt", prompt.source)

    report: dict[str, dict] = {}
    for name in splits:
        print_section(f"BASELINE EN {name.upper()} SET")
        if not datasets[name]:
            log_warn(f"{name.capitalize()} set vacio, salteando.")
            continue
        log_info(f"Evaluando {len(datasets[name])} casos (k={repeats} repeticiones)...")
        partials = _evaluate(optimizer.adapter, datasets[name], prompt, repeats)
        for done, (summary, spread, rows) in enumerate(partials, start=1):
            report[name] = {
                "score": summary.format_score(),
                "ratio": summary.ratio_label(),
                "spread_pts": spread,
                "repeats_done": done,
                "cases": rows,
            }
            if output is not None:
                _write_output(optimizer, prompt, output, repeats, report, completed=False)
        print_kv(f"Baseline {name.upper()}", format_metric_line(summary, spread))

    if output is not None:
        cost = _write_output(optimizer, prompt, output, repeats, report, completed=True)
        log_info(f"Costo: ${cost:.4f}. Respuestas por caso en: {output}")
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
    parser.add_argument(
        "--prompt",
        type=Path,
        help="Prompt a evaluar en lugar del inicial: final_prompt.txt de un run, o .json",
    )
    parser.add_argument(
        "--dataset", help="CSV de experiments/datasets/ a usar en lugar del de la config"
    )
    args = parser.parse_args()

    config_path = args.config.resolve()
    if not config_path.exists():
        log_error(f"config no existe: {config_path}")
        sys.exit(1)
    if args.prompt is not None and not args.prompt.is_file():
        log_error(f"prompt no existe: {args.prompt}")
        sys.exit(1)
    splits = DEFAULT_SPLITS if args.split == "all" else (args.split,)
    try:
        code = run_baseline(config_path, splits, args.output, args.prompt, args.dataset)
    except InputError as e:
        log_error(str(e))
        code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
