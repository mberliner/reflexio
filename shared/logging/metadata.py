"""
Metadata management for experiment reproducibility.

Provides 3-level metadata tracking:
- Level 1 (Global): Framework versions (environment.json)
- Level 2 (Experiment): Dataset hash, run counter (experiment_name.meta.json)
- Level 3 (Run): Seed, models, framework versions, overrides (run.json)
"""

import hashlib
import json
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from shared.llm.providers import profile_for

from .csv_writer import STANDARD_COLUMN_MAPPING

logger = logging.getLogger(__name__)

_MAX_SEED = 2**31 - 1
RUN_STATUSES = ("completed", "aborted")


def resolve_run_dir(results_dir: Path, run_dir_value: str | None) -> Path | None:
    """Directorio de un run a partir de la columna `Run Directory` (SPEC-111 FR-001).

    None si el valor es vacio, solo espacios o `N/A`. Normaliza `\\` a `/`
    (ver docs/analisis/METADATA_REPRODUCIBILIDAD.md, nota de portabilidad).
    """
    if not run_dir_value or run_dir_value.strip() in ("", "N/A"):
        return None
    return results_dir / run_dir_value.strip().replace("\\", "/")


def load_run_json(run_dir: Path | None) -> dict | None:
    """Carga `run.json` de un run; None si no esta disponible (SPEC-111 FR-001).

    None si el directorio es None, falta el archivo, no se puede leer o parsear,
    o no es un objeto JSON. Nunca lanza por un archivo ausente o corrupto.
    """
    if run_dir is None:
        return None
    try:
        data = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


# Clave de parametros (SPEC-111 FR-002): ((rol, effort, thinking), ...) por rol
# cuyo proveedor registra effort/thinking (SPEC-125 FR-013). None = desconocida;
# () = sin tales roles.
ParamKey = tuple[tuple[str, str | None, str | None], ...]
ParamResolver = Callable[[dict[str, str]], ParamKey | None]
ROLE_COLUMNS = (
    ("task", STANDARD_COLUMN_MAPPING["task_model"]),
    ("reflection", STANDARD_COLUMN_MAPPING["reflection_model"]),
    ("judge", STANDARD_COLUMN_MAPPING["judge_model"]),
)


def param_key(row: dict[str, str], run_json: dict | None) -> ParamKey | None:
    """Clave (effort, thinking) por rol con proveedor que lo registra (funcion pura).

    Solo aportan los roles cuyo perfil registra effort/thinking (columna no vacia). Falta de
    ``run.json``, de ``models.<rol>`` o de la clave ``effort``/``thinking`` ->
    None (desconocida, no se infiere). Un valor ``null`` presente es conocido.
    """
    key: list[tuple[str, str | None, str | None]] = []
    for role, col in ROLE_COLUMNS:
        model = (row.get(col) or "").strip()
        if not model or not profile_for(model).tracks_reasoning:
            continue
        models = run_json.get("models") if run_json else None
        data = models.get(role) if isinstance(models, dict) else None
        if not isinstance(data, dict) or "effort" not in data or "thinking" not in data:
            return None
        key.append((role, data["effort"], data["thinking"]))
    return tuple(key)


def make_param_resolver(results_dir: Path) -> ParamResolver:
    """Resolvedor con I/O: lee el ``run.json`` de ``Run Directory`` (cacheado)."""
    cache: dict[str, dict | None] = {}

    def resolver(row: dict[str, str]) -> ParamKey | None:
        if param_key(row, None) == ():  # sin roles con effort/thinking: nada que leer
            return ()
        value = row.get(STANDARD_COLUMN_MAPPING["run_dir"]) or ""
        if value not in cache:
            cache[value] = load_run_json(resolve_run_dir(results_dir, value))
        return param_key(row, cache[value])

    return resolver


def metrics_coverage(summaries: dict[str, Any]) -> dict[str, dict[str, int]]:
    """`n_evaluados / n_total` per metric from MetricSummary-like objects (FR-008)."""
    return {
        name: {"n_evaluados": m.n_evaluados, "n_total": m.n_total} for name, m in summaries.items()
    }


def generate_seed() -> int:
    """Generate a random seed for reproducibility tracking."""
    return random.randint(0, _MAX_SEED)


def collect_model_info(
    task_config,
    reflection_config,
    judge_config=None,
    task_max_tokens: int | None = None,
    judge_max_tokens: int | None = None,
) -> dict[str, Any]:
    """
    Collect effective model parameters from LLMConfig instances (SPEC-103 FR-012).

    Each role stores `LLMConfig.effective_params()`: what is really sent (temperature
    omitted, effort, reasoning mode, final max_tokens), so a run.json is comparable
    across providers.

    Args:
        task_config: LLMConfig for the task model.
        reflection_config: LLMConfig for the reflection model; omitted if None.
        judge_config: LLMConfig of the judge (RAG adapter); omitted if None.
        task_max_tokens: max_tokens fixed per call by the adapter (None = config).
        judge_max_tokens: max_tokens fixed per call for the judge (None = config).

    Returns:
        Dictionary with "task" and, if given, "reflection" and "judge" entries.
    """
    info = {"task": task_config.effective_params(task_max_tokens)}
    if reflection_config is not None:
        info["reflection"] = reflection_config.effective_params()
    if judge_config is not None:
        info["judge"] = judge_config.effective_params(judge_max_tokens)
    return info


COMPARED_PARAM_FIELDS = (
    "model",
    "provider",
    "endpoint_host",
    "temperature",
    "effort",
    "thinking",
    "max_tokens",
)


@dataclass(frozen=True)
class ParamDiff:
    """Resultado de `compare_role_params` (SPEC-111 FR-010)."""

    missing: bool
    differences: tuple[tuple[str, Any, Any], ...] = ()  # (campo, registrado, vigente)
    unverifiable: tuple[str, ...] = ()

    @property
    def clean(self) -> bool:
        return not (self.missing or self.differences or self.unverifiable)


def compare_role_params(current: dict, recorded: dict | None) -> ParamDiff:
    """Compara `effective_params()` vigente contra `run.json["models"][rol]` (FR-010).

    Clave ausente en `recorded` es no verificable, no `null` (misma regla que FR-002).
    Sin `temperature_requested` (run.json anterior a SPEC-103) se comparan los
    valores pedidos y el `[WARN]` muestra el pedido vigente.
    """
    if not isinstance(recorded, dict):
        return ParamDiff(missing=True)
    # Un run.json anterior a SPEC-103 guarda temperatura y max_tokens pedidos, no
    # los enviados: se comparan contra el valor pedido vigente.
    legacy = "temperature_requested" not in recorded
    requested = {"temperature": "temperature_requested", "max_tokens": "max_tokens_requested"}
    differences = []
    unverifiable = []
    for name in COMPARED_PARAM_FIELDS:
        if name not in recorded:
            unverifiable.append(name)
            continue
        key = requested[name] if legacy and name in requested else name
        if recorded[name] != current.get(key):
            differences.append((name, recorded[name], current.get(key)))
    return ParamDiff(
        missing=False, differences=tuple(differences), unverifiable=tuple(unverifiable)
    )


def format_param_diff(diff: ParamDiff, role: str = "task") -> list[str]:
    """Lineas `[WARN]` de un `ParamDiff`; lista vacia si esta limpio (FR-011)."""
    if diff.missing:
        return [f"[WARN] {role}: run.json sin models.{role}; configuracion no verificable"]
    lines = [
        f"[WARN] {role}.{name}: run={recorded!r} vigente={current!r}"
        for name, recorded, current in diff.differences
    ]
    if diff.unverifiable:
        fields = ", ".join(diff.unverifiable)
        lines.append(
            f"[WARN] {role}: campos no verificables en run.json (anterior a SPEC-103/106): {fields}"
        )
    return lines


def _hash_file(path: Path) -> str:
    """Compute SHA-256 hash of a file. Returns empty string if file not found."""
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()
    except FileNotFoundError:
        logger.warning("File not found for hashing: %s", path)
        return ""


# Librerias cuya version decide si dos corridas son comparables (SPEC-100 FR-009):
# optimizador/evaluacion (dspy, gepa) y transporte (litellm, openai; ver D-023).
FRAMEWORK_PACKAGES = ("dspy", "gepa", "litellm", "openai")


def collect_framework_versions() -> dict[str, str | None]:
    """Installed version of each package in FRAMEWORK_PACKAGES (None if missing)."""
    from importlib.metadata import PackageNotFoundError, version

    versions: dict[str, str | None] = {}
    for pkg in FRAMEWORK_PACKAGES:
        try:
            versions[pkg] = version(pkg)
        except PackageNotFoundError:
            versions[pkg] = None
    return versions


def format_framework_versions(versions: dict[str, str | None]) -> str:
    """Canonical one-line form for the CSV, e.g. 'dspy=3.2.1 gepa=0.0.27 ...'.

    Sorted by package and space-separated (the CSV delimiter is ';'), so two runs
    with the same libraries always produce the same string. A missing package is
    written as 'pkg=-' to keep the key stable.
    """
    return " ".join(f"{pkg}={versions[pkg] or '-'}" for pkg in sorted(versions))


class MetadataManager:
    """
    Manages reproducibility metadata at 3 levels.

    Args:
        results_dir: Base results directory for the project.
    """

    def __init__(self, results_dir: Path):
        self.results_dir = Path(results_dir)

    # ==================== Level 1: Environment ====================

    def ensure_environment(self) -> Path:
        """
        Create or update environment.json with framework versions.

        Only writes if the file is missing or versions changed. Idempotent.

        Returns:
            Path to environment.json.
        """
        meta_dir = self.results_dir / ".metadata"
        meta_dir.mkdir(parents=True, exist_ok=True)
        env_path = meta_dir / "environment.json"

        current_versions = collect_framework_versions()

        if env_path.exists():
            existing = json.loads(env_path.read_text(encoding="utf-8"))
            if existing.get("frameworks") == current_versions:
                logger.debug("environment.json unchanged, skipping write")
                return env_path

        data = {
            "frameworks": current_versions,
            "updated_at": datetime.now().isoformat(),
        }
        env_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info("environment.json written: %s", env_path)
        return env_path

    # ==================== Level 2: Experiment ====================

    def ensure_experiment(
        self,
        experiment_name: str,
        dataset_path: Path,
        base_config: dict[str, Any],
    ) -> Path:
        """
        Create or update experiment metadata.

        Increments total_runs. Detects dataset hash changes.

        Args:
            experiment_name: Name of the experiment (e.g. "email_urgency").
            dataset_path: Path to the dataset CSV file.
            base_config: Subset of config relevant for comparison.

        Returns:
            Path to the experiment meta file.
        """
        experiments_dir = self.results_dir / "experiments"
        experiments_dir.mkdir(parents=True, exist_ok=True)
        meta_path = experiments_dir / f"{experiment_name}.meta.json"

        current_hash = _hash_file(dataset_path)

        if meta_path.exists():
            existing = json.loads(meta_path.read_text(encoding="utf-8"))
            existing["total_runs"] = existing.get("total_runs", 0) + 1
            existing["last_run_at"] = datetime.now().isoformat()

            prev_hash = existing.get("dataset_hash", "")
            if prev_hash and prev_hash != current_hash:
                existing["dataset_hash_changed"] = True
                existing["previous_dataset_hash"] = prev_hash
                logger.warning(
                    "Dataset hash changed for experiment '%s': %s -> %s",
                    experiment_name,
                    prev_hash[:12],
                    current_hash[:12],
                )
            existing["dataset_hash"] = current_hash
            existing["dataset_path"] = str(dataset_path)
            data = existing
        else:
            data = {
                "experiment_name": experiment_name,
                "dataset_hash": current_hash,
                "dataset_path": str(dataset_path),
                "base_config": base_config,
                "total_runs": 1,
                "created_at": datetime.now().isoformat(),
                "last_run_at": datetime.now().isoformat(),
            }

        meta_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.info("Experiment metadata written: %s", meta_path)
        return meta_path

    # ==================== Level 3: Run ====================

    def create_run(
        self,
        run_dir: Path,
        experiment_name: str,
        seed: int,
        models: dict[str, Any],
        usage: dict[str, Any] | None = None,
        status: str = "completed",
        failures: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
        paired_delta: dict[str, Any] | None = None,
        telemetry: dict[str, Any] | None = None,
        costs: dict[str, Any] | None = None,
    ) -> Path:
        """
        Write run-level metadata (run.json) to the run directory.

        Args:
            run_dir: Directory for this specific run.
            experiment_name: Name of the parent experiment.
            seed: Random seed used for this run.
            models: Model info from collect_model_info().
            usage: Optional real token-usage block (task/reflection buckets,
                total_tokens and cost_usd) from shared.llm.usage. Omitted from
                run.json when None.
            status: "completed" or "aborted" (SPEC-104 FR-008).
            failures: FailureTracker.snapshot(): counts per (class, role), attempts,
                `entrada_dato` cases and abort detail. When given, run.json gains
                `failures` and `abort` (class, role, count, cause; None if completed).
            metrics: `n_evaluados / n_total` per metric, e.g.
                {"baseline": {"n_evaluados": 9, "n_total": 10}}. Omitted when None.
            paired_delta: PairedDelta.to_dict() over val cases evaluated with both
                prompts (FR-003 / FR-008). Omitted when None (e.g. aborted runs).
            costs: compute_run_costs() (SPEC-120 FR-006). Omitted when None.

        Returns:
            Path to run.json.

        Raises:
            ValueError: If status is not "completed" or "aborted".
        """
        if status not in RUN_STATUSES:
            raise ValueError(f"status debe ser uno de {RUN_STATUSES}: {status!r}")
        run_dir = Path(run_dir)
        run_path = run_dir / "run.json"

        data = {
            "experiment_name": experiment_name,
            "seed": seed,
            "models": models,
            "frameworks": collect_framework_versions(),
            "status": status,
            "created_at": datetime.now().isoformat(),
        }
        if failures is not None:
            abort = failures.get("abort")
            data["abort"] = (
                {k: abort[k] for k in ("clase", "rol", "conteo", "causa")} if abort else None
            )
            data["failures"] = failures
        if metrics is not None:
            data["metrics"] = metrics
        if paired_delta is not None:
            data["paired_delta"] = paired_delta
        if usage is not None:
            data["usage"] = usage
        if telemetry is not None:
            data["telemetry"] = telemetry
        if costs is not None:
            data["costs"] = costs

        payload = json.dumps(data, indent=2)
        run_dir.mkdir(parents=True, exist_ok=True)
        run_path.write_text(payload, encoding="utf-8")
        logger.info("Run metadata written: %s", run_path)
        return run_path
