"""
Configuration module for DSPy + GEPA POC.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from shared.llm import LLMConfig, LLMConnectionError  # noqa: F401
from shared.logging.metadata import compare_role_params, format_param_diff, load_run_json
from shared.paths import get_dspy_paths

from .config_schema import ConfigValidator

# Load environment variables from project .env
_PROJECT_DIR = Path(__file__).parent
_ENV_FILE = _PROJECT_DIR / ".env"
if _ENV_FILE.exists():
    load_dotenv(_ENV_FILE)


MODEL_OVERRIDE_KEYS = ("temperature", "max_tokens", "cache")


def models_overrides(raw_config: dict) -> dict:
    """Overrides de `models:` admitidos, solo los presentes (SPEC-111 FR-009).

    Devuelve un dict nuevo. `effort` y `thinking` no se admiten: viven en `.env`.
    """
    models = raw_config.get("models") or {}
    return {key: models[key] for key in MODEL_OVERRIDE_KEYS if key in models}


def verify_task_config(task_config: LLMConfig, run_dir: Path, strict: bool) -> bool:
    """Valida la config de `task` y la compara con `run.json` (SPEC-111 FR-011, FR-012).

    `validate()` deja propagar sus errores. Devuelve False si hay que abortar:
    con `strict`, cualquier diferencia, campo no verificable o `run.json` faltante.
    """
    task_config.validate()
    print(f"Conexion: {task_config.connection_summary()}")

    run_json = load_run_json(run_dir)
    models = run_json.get("models") if run_json else None
    recorded = models.get("task") if isinstance(models, dict) else None
    diff = compare_role_params(task_config.effective_params(), recorded)
    if run_json is None:
        lines = [f"[WARN] task: run.json ausente en {run_dir}; configuracion no verificable"]
    else:
        lines = format_param_diff(diff)
    for line in lines:
        print(line)

    if strict and not diff.clean:
        print(
            "[ERROR] --strict: la configuracion vigente no coincide o no se puede "
            f"verificar contra {run_dir}/run.json"
        )
        return False
    return True


@dataclass
class GEPAConfig:
    """Configuration for GEPA optimizer."""

    # Budget configuration
    auto_budget: str = "medium"  # 'light', 'medium', or 'heavy'
    max_metric_calls: int | None = None  # Manual override for budget

    # Reflection settings
    reflection_minibatch_size: int = 3
    skip_perfect_score: bool = True

    # Candidate selection strategy
    candidate_selection_strategy: str = "pareto"  # 'pareto' or 'current_best'

    # Merge configuration
    use_merge: bool = True
    max_merge_invocations: int = 5

    # Advanced features
    enable_tool_optimization: bool = False
    track_stats: bool = True
    track_best_outputs: bool = False


class AppConfig:
    """
    Main application configuration that can load from YAML.
    Mirroring the 'Universal Optimizer' approach from gepa_standalone.
    """

    # Centralized path configuration via shared paths
    _dspy_paths = get_dspy_paths()
    DATASETS_DIR = str(_dspy_paths.datasets)
    RESULTS_DIR = str(_dspy_paths.runs)
    EXPERIMENTS_DIR = str(_dspy_paths.experiments_log)

    def __init__(self, yaml_path: str | None = None):
        self.gepa = GEPAConfig()
        self.raw_config: dict[str, Any] = {}

        if yaml_path:
            self.load_from_yaml(yaml_path)

    def load_from_yaml(self, path: str):
        """Load and validate configuration from a YAML file."""
        if not os.path.exists(path):
            raise FileNotFoundError(f"Config file not found: {path}")

        with open(path, encoding="utf-8") as f:
            self.raw_config = yaml.safe_load(f)

        # Validate using our schema validator
        errors = ConfigValidator.validate(self.raw_config, self.DATASETS_DIR)
        if errors:
            error_msg = "\n".join(errors)
            raise ValueError(f"Configuration errors in {path}:\n{error_msg}")

        # Map YAML values to dataclasses
        if "optimization" in self.raw_config:
            opt = self.raw_config["optimization"]
            if "auto_budget" in opt:
                self.gepa.auto_budget = opt["auto_budget"]
            if "max_metric_calls" in opt:
                self.gepa.max_metric_calls = opt["max_metric_calls"]

        # Module and data settings are stored in raw_config for the optimizer/adapter to use
        print(f"Successfully loaded configuration from {path}")

    @property
    def dataset_path(self) -> str:
        """Get the absolute path to the dataset CSV."""
        if "data" not in self.raw_config:
            return ""
        return str(get_dspy_paths().dataset(self.raw_config["data"]["csv_filename"]))
