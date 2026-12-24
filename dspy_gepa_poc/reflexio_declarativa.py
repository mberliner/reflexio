import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from dspy.evaluate import Evaluate

from dspy_gepa_poc import AppConfig, CSVDataLoader, GEPAOptimizer, LLMConfig, LLMConnectionError
from dspy_gepa_poc.call_failures import (
    FailedCallPrediction,
    guard_program_and_metric,
    run_evaluate,
)
from dspy_gepa_poc.config import models_overrides
from dspy_gepa_poc.dynamic_factory import DynamicModuleFactory
from dspy_gepa_poc.metrics import (
    create_dynamic_metric,
    create_dynamic_metric_with_feedback,
    create_pipeline_metric_with_feedback,
    create_rule_derived_metric_with_feedback,
)
from dspy_gepa_poc.results_logger import ResultsLogger
from shared.analysis.roi_calculator import cost_from_usage
from shared.analysis.run_costs import compute_run_costs, csv_cost_fields
from shared.display import (
    configure_stdio,
    log_error,
    log_info,
    log_ok,
    log_warn,
    print_gepa_evolution,
    print_gepa_search_stats,
    print_header,
    print_kv,
    print_prompt,
    print_step,
    print_summary,
)
from shared.display.formatting import format_abort_error, format_metric_line
from shared.llm import (
    RunAborted,
    enable_rate_limit_console,
    exit_code_for,
    failure_to_dict,
    get_failure_tracker,
    task_responded,
)
from shared.llm.dspy_lm import configure_dspy
from shared.llm.usage import get_tracker, reflection_tokens_for_csv
from shared.logging.metadata import (
    MetadataManager,
    collect_model_info,
    generate_seed,
    metrics_coverage,
)
from shared.paths import get_dspy_paths
from shared.scoring import MetricSummary, paired_delta, summarize

# Total de pasos del pipeline canonico (compartido con gepa_standalone).
TOTAL_STEPS = 7
# Identificador del motor que aparece en el header del run.
ENGINE = "DSPY+GEPA"

# Scores <= 1.0 are normalized (0.0-1.0), > 1.0 are raw percentages
NORMALIZED_SCORE_MAX = 1.0
# `Evaluate` reporta en porcentaje (score de la metrica x 100, 2 decimales): el CSV y
# run.json conservan esa unidad (SC-006).
_PERCENT = 100


def _percent(score: float | None) -> float | None:
    """Score normalizado a la unidad de `Evaluate` (porcentaje); None se conserva."""
    return None if score is None else round(score * _PERCENT, 2)


def _csv_score(score: float | None) -> float | str:
    """Una metrica sin casos evaluados va al CSV como "N/A", nunca como 0.0 (FR-003)."""
    return "N/A" if score is None else score


def _coerce_candidate(candidate: object) -> dict[str, str]:
    """Normaliza un candidato GEPA a un dict JSON-serializable (componente -> texto)."""
    if isinstance(candidate, dict):
        return {str(k): str(v) for k, v in candidate.items()}
    return {"_repr": str(candidate)}


def build_candidates_payload(
    candidates: list,
    val_scores: list,
    *,
    best_idx: int | None = None,
    total_metric_calls: int = 0,
    discovery_eval_counts: list | None = None,
) -> dict:
    """Arma el payload de candidatos GEPA para persistir, incluidos los rechazados.

    Marca `is_improvement` (supero el mejor score visto hasta el momento = lo que la
    metrica adopto en su cadena de mejora) para distinguir, por contraste, las
    propuestas que la metrica NO tomo (las que quedan en False y no son `is_best`).
    """
    n = min(len(candidates), len(val_scores))
    running_max = float("-inf")
    items: list[dict] = []
    for i in range(n):
        score = val_scores[i]
        is_improvement = i == 0 or score > running_max
        running_max = max(running_max, score)
        item: dict = {
            "idx": i,
            "val_score": score,
            "is_best": best_idx is not None and i == best_idx,
            "is_improvement": is_improvement,
            "instructions": _coerce_candidate(candidates[i]),
        }
        if discovery_eval_counts and i < len(discovery_eval_counts):
            item["metric_calls"] = discovery_eval_counts[i]
        items.append(item)
    return {
        "num_candidates": n,
        "best_idx": best_idx,
        "total_metric_calls": total_metric_calls,
        "candidates": items,
    }


class ConfigurationError(Exception):
    """Error de configuracion con mensaje claro para el usuario."""

    pass


class ReflexioDeclarativa:
    """
    Orquestador principal para experimentos DSPy + GEPA.
    Replica la funcionalidad del optimizador universal pero adaptado a la
    arquitectura de Reflexio Nexus.
    """

    def __init__(self, config_path: str):
        log_info(f"Loading config from: {config_path}")
        self.config = AppConfig(yaml_path=config_path)
        run_ts = datetime.now()
        self.run_id = run_ts.strftime("%Y%m%d_%H%M%S")
        # Se crea en `save_results`: abrirlo puede reescribir el CSV maestro, y un entry
        # point que no registra corridas (`baseline_only`) no debe tocarlo.
        self.logger: ResultsLogger | None = None
        self._optimization_completed = False

        self.results_dir = get_dspy_paths().run_dir(
            case_name=self.config.raw_config["case"]["name"],
            timestamp=run_ts,
            create=False,
        )
        self.metadata_mgr = MetadataManager(get_dspy_paths().results)
        _case = self.config.raw_config["case"]
        log_ok(f"Config loaded: {_case.get('title', _case['name'])}")
        log_info(f"Results dir: {self.results_dir}")

    def abort_message(self, exc: RunAborted) -> str:
        """Mensaje de una corrida abortada (FR-006), con el modelo del rol que fallo."""
        configs = {
            "task": getattr(self, "task_config", None),
            "reflection": getattr(self, "reflection_config", None),
        }
        config = configs.get(exc.failure.rol)
        return format_abort_error(
            exc,
            config.model if config is not None else None,
            rate_limited=get_failure_tracker().is_rate_limit_abort(),
        )

    def configure_failure_tracker(self) -> None:
        """Reinicia el contador de fallas y aplica la seccion `failures` del YAML (D7)."""
        tracker = get_failure_tracker()
        tracker.reset()
        section = self.config.raw_config.get("failures") or {}
        tracker.configure(
            thresholds=section.get("thresholds"),
            min_attempts=section.get("min_attempts"),
            infra_retries=section.get("infra_retries"),
            rate_limit_retries=section.get("rate_limit_retries"),
            rate_limit_max_wait=section.get("rate_limit_max_wait"),
        )

    def _measured_costs(
        self, test: MetricSummary | None, *, optimization_completed: bool
    ) -> dict[str, Any]:
        """Costos medidos de la corrida (SPEC-120 FR-002); `test` None si no se completo."""
        reflection = self.reflection_config
        costs = compute_run_costs(
            get_tracker().phase_snapshot(),
            models={
                "task": self.task_config.model,
                "reflection": reflection.model if reflection is not None else None,
                "judge": None,
            },
            test=test,
            optimization_completed=optimization_completed,
        )
        if costs["llamadas_sin_tokens"]:
            log_warn(
                f"{costs['llamadas_sin_tokens']} llamadas sin tokens informados por el "
                "proveedor: los costos medidos las subestiman."
            )
        return costs

    def save_aborted_run(self) -> Path:
        """
        Escribe solo `run.json` (estado `aborted`) de una corrida abortada (FR-008).

        No escribe fila de CSV ni presenta metricas como validas; los artefactos que
        la corrida ya haya dejado (p. ej. `candidates.json`) quedan en el directorio.
        """
        usage = get_tracker().snapshot()
        # Sin profesor (rol no usado) no hay tokens de reflexion que costear (D-032).
        reflection = self.reflection_config or self.task_config
        usage["cost_usd"] = cost_from_usage(usage, self.task_config.model, reflection.model)
        return self.metadata_mgr.create_run(
            run_dir=self.results_dir,
            experiment_name=self.config.raw_config["case"]["name"],
            seed=self.seed,
            models=collect_model_info(self.task_config, self.reflection_config),
            usage=usage,
            status="aborted",
            failures=get_failure_tracker().snapshot(),
            telemetry=get_tracker().telemetry_snapshot(),
            costs=self._measured_costs(
                None, optimization_completed=getattr(self, "_optimization_completed", False)
            ),
        )

    def setup_models(self, roles: tuple[str, ...] = ("task", "reflection")):
        """
        Configure the LMs of the roles this run uses, with connection validation.

        SPEC-106 D6: solo se construyen, validan y sondean los `roles` pedidos. Con
        `roles=("task",)` (baseline_only) la reflexion no se construye
        (`reflection_config` y `reflection_lm` quedan en None). Primero la validacion
        local de todos los roles (sin red) y despues la sonda de cada uno, asi un
        error local sale sin ninguna llamada.
        """
        # SPEC-104: contador de fallas limpio por corrida y configurado desde la
        # seccion opcional `failures` del YAML (FR-006). Lo usan `run()` y
        # `scripts/baseline_only.py`.
        self.configure_failure_tracker()
        # SPEC-105 FR-004: el uso de tokens se registra en cada llamada; se cuenta
        # desde aca (la sonda de `validate_connection` no registra uso).
        get_tracker().reset()
        self.task_config = LLMConfig.from_env("task")
        self.reflection_config = None
        self.reflection_lm = None
        if "reflection" in roles:
            self.reflection_config = LLMConfig.from_env("reflection")
        used = [c for c in (self.task_config, self.reflection_config) if c is not None]

        overrides = models_overrides(self.config.raw_config)
        for cfg in used:
            for key, value in overrides.items():
                if key == "max_tokens" and "max_tokens" in cfg.env_sources:
                    continue
                setattr(cfg, key, value)

        self.seed = generate_seed()

        for cfg in used:
            cfg.validate()

        for cfg in used:
            print_kv(f"{cfg.role} LM", cfg.connection_summary())

        print_kv("Task LM", self.task_config.describe())
        lm = self.task_config.get_dspy_lm()
        # Keep a reference to read real token usage from its history after the run.
        self.task_lm = lm

        log_info("Validando conexion con Task LM...")
        self.task_config.validate_connection()
        log_ok("Task LM conectado")

        configure_dspy(lm)

        if self.reflection_config is not None:
            print_kv("Reflection LM", self.reflection_config.describe())
            self.reflection_lm = self.reflection_config.get_dspy_lm()

            log_info("Validando conexion con Reflection LM...")
            self.reflection_config.validate_connection()
            log_ok("Reflection LM conectado")

    def load_data(self):
        """Load datasets based on config."""
        log_info(f"Loading dataset: {self.config.dataset_path}")
        loader = CSVDataLoader()

        # Determine input keys: acepta 'input_column' (string, legacy)
        # o 'input_columns' (lista, multi-input).
        data_cfg = self.config.raw_config["data"]
        if "input_columns" in data_cfg:
            input_keys = data_cfg["input_columns"]
            if not isinstance(input_keys, list):
                input_keys = [input_keys]
        else:
            input_keys = [data_cfg["input_column"]]

        # Load the CSV
        self.trainset, self.valset, self.testset = loader.load_dataset(
            filename=data_cfg["csv_filename"], input_keys=input_keys
        )
        log_ok(
            f"Loaded: {len(self.trainset)} train, {len(self.valset)} val, {len(self.testset)} test"
        )

    def create_module_and_metric(self):
        """Factory method to instantiate the correct Module and Metric.

        El programa y la metrica quedan envueltos para las fallas clasificadas de
        la tarea (SPEC-104 D6, `dspy_gepa_poc/call_failures.py`), con el probe del
        baseline tomado del programa sin envolver (D5): asi la usan `dspy.GEPA`,
        los `Evaluate` de `run()` y `scripts/baseline_only.py`.
        """
        self._build_module_and_metric()
        self.student, self.metric = guard_program_and_metric(self.student, self.metric)

    def _build_module_and_metric(self):
        module_type = self.config.raw_config["module"]["type"]
        log_info(f"Creating module for type: {module_type}")

        if module_type == "dynamic":
            # 1. Create Module from YAML
            sig_config = self.config.raw_config.get("signature")
            if not sig_config:
                raise ValueError(
                    "Module type is 'dynamic' but no 'signature' section found in config."
                )

            predictor_type = self.config.raw_config.get("optimization", {}).get(
                "predictor_type", "cot"
            )
            self.student = DynamicModuleFactory.create_module(
                sig_config, predictor_type=predictor_type
            )

            # 2. Create Dynamic Metric
            # Allows ignoring certain fields (like 'reasoning') during strict evaluation
            sig_config = self.config.raw_config.get("signature", {})
            output_fields = [out["name"] for out in sig_config.get("outputs", [])]

            # Get fields to ignore from config (modular)
            opt_config = self.config.raw_config.get("optimization", {})
            ignore_fields = opt_config.get("ignore_in_metric", [])
            eval_fields = [f for f in output_fields if f not in ignore_fields]

            # Match mode configuration
            match_mode = opt_config.get("match_mode", "exact")
            fuzzy_threshold = opt_config.get("fuzzy_threshold", 0.85)
            field_configs = opt_config.get("field_configs")
            use_feedback = opt_config.get("metric_feedback", bool(field_configs))

            log_info(
                f"Evaluating fields: {eval_fields} (Ignored: {ignore_fields}, "
                f"Match: {match_mode}, Feedback: {use_feedback})"
            )

            if use_feedback:
                self.metric = create_dynamic_metric_with_feedback(
                    eval_fields,
                    field_configs=field_configs,
                    default_mode=match_mode if match_mode != "exact" else "normalized",
                    fuzzy_threshold=fuzzy_threshold,
                )
            else:
                self.metric = create_dynamic_metric(
                    eval_fields, match_mode=match_mode, fuzzy_threshold=fuzzy_threshold
                )

            # 2.5 Validate metric fields against module outputs
            self._validate_metric_fields(eval_fields, output_fields)

            log_ok(f"Dynamic module created with outputs: {output_fields}")

            # 3. Modular Few-Shot Injection
            # If enabled, injects K examples from the trainset into the prompt
            opt_config = self.config.raw_config.get("optimization", {})
            if opt_config.get("use_few_shot", False):
                k = opt_config.get("few_shot_count", 3)
                log_info(f"Injecting {k} few-shot examples from trainset into the student.")
                from dspy.teleprompt import LabeledFewShot

                teleprompter = LabeledFewShot(k=k)
                self.student = teleprompter.compile(self.student, trainset=self.trainset)

        elif module_type in ("rule_derived", "rule_derived_alto"):
            # rule_derived: el LLM emite p1..p5 + alto_impacto; el color se DERIVA (D-013).
            # rule_derived_alto: el LLM emite p1..p5 + SUB-HECHOS; alto_impacto Y el color se
            # derivan (D-015a, un nivel mas profundo). Ambos fieles al Marco y auditables.
            sig_config = self.config.raw_config.get("signature")
            if not sig_config:
                raise ValueError(
                    f"Module type is '{module_type}' but no 'signature' section found."
                )

            opt_config = self.config.raw_config.get("optimization", {})
            predictor_type = opt_config.get("predictor_type", "cot")
            if module_type == "rule_derived_alto":
                self.student = DynamicModuleFactory.create_rule_derived_alto_impacto_module(
                    sig_config, predictor_type=predictor_type
                )
            else:
                self.student = DynamicModuleFactory.create_rule_derived_module(
                    sig_config, predictor_type=predictor_type
                )

            output_fields = [out["name"] for out in sig_config.get("outputs", [])]
            ignore_fields = opt_config.get("ignore_in_metric", [])
            eval_fields = [f for f in output_fields if f not in ignore_fields]

            match_mode = opt_config.get("match_mode", "exact")
            fuzzy_threshold = opt_config.get("fuzzy_threshold", 0.85)
            field_configs = opt_config.get("field_configs")
            use_feedback = opt_config.get("metric_feedback", bool(field_configs))

            log_info(
                f"rule_derived: eval={eval_fields} (Ignored: {ignore_fields}, "
                f"Match: {match_mode}, Feedback: {use_feedback})"
            )

            if use_feedback:
                # Feedback consciente de la regla: traduce el error del color DERIVADO
                # al juicio responsable (p1..p5/alto_impacto), que es lo unico que el
                # reflection_lm puede corregir. _is_true se inyecta para no acoplar
                # metrics.py con flujo_intents.
                from dspy_gepa_poc.flujo_intents.ficha import _is_true

                self.metric = create_rule_derived_metric_with_feedback(
                    eval_fields,
                    is_true_fn=_is_true,
                    field_configs=field_configs,
                    default_mode=match_mode if match_mode != "exact" else "normalized",
                    fuzzy_threshold=fuzzy_threshold,
                )
            else:
                self.metric = create_dynamic_metric(
                    eval_fields, match_mode=match_mode, fuzzy_threshold=fuzzy_threshold
                )

            self._validate_metric_fields(eval_fields, output_fields)
            log_ok(f"rule_derived module created with outputs: {output_fields}")

            if opt_config.get("use_few_shot", False):
                few_shot_ids = opt_config.get("few_shot_ids")
                if few_shot_ids:
                    # Few-shot FIJOS curados: en vez de samplear k del train con
                    # LabeledFewShot (Random(0), dieta sesgada por azar), se pinan demos
                    # explicitos por case_id. Garantiza cobertura de clases y de las
                    # distinciones del cuello (p2 sutil, p5 acotado/reversible,
                    # alto_impacto). Mismo orden que la lista. Ver D-017 (few-shot fijos).
                    by_id = {getattr(ex, "case_id", None): ex for ex in self.trainset}
                    missing = [cid for cid in few_shot_ids if cid not in by_id]
                    if missing:
                        raise ConfigurationError(
                            f"few_shot_ids no encontrados en el trainset (split=train): {missing}"
                        )
                    demos = [by_id[cid] for cid in few_shot_ids]
                    self.student = self.student.reset_copy()
                    for predictor in self.student.predictors():
                        predictor.demos = demos
                    log_info(
                        f"Injecting {len(demos)} FIXED few-shot demos (few_shot_ids): "
                        f"{', '.join(few_shot_ids)}"
                    )
                else:
                    k = opt_config.get("few_shot_count", 3)
                    log_info(f"Injecting {k} few-shot examples from trainset into the student.")
                    from dspy.teleprompt import LabeledFewShot

                    teleprompter = LabeledFewShot(k=k)
                    self.student = teleprompter.compile(self.student, trainset=self.trainset)

        elif module_type == "pipeline":
            stages = self.config.raw_config.get("stages")
            routing = self.config.raw_config.get("routing")
            if not stages or not routing:
                raise ConfigurationError(
                    "Module type 'pipeline' requires 'stages' and 'routing' sections in config."
                )

            self.student = DynamicModuleFactory.create_pipeline_module(stages, routing)

            # Outputs por etapa
            triage_outputs = [o["name"] for o in stages[0]["signature"]["outputs"]]
            fastgate_outputs = [o["name"] for o in stages[1]["signature"]["outputs"]]
            all_outputs = triage_outputs + fastgate_outputs

            opt_config = self.config.raw_config.get("optimization", {})
            ignore_fields = opt_config.get("ignore_in_metric", [])
            eval_fields = [f for f in all_outputs if f not in ignore_fields]

            triage_eval = [f for f in triage_outputs if f in eval_fields]
            fastgate_eval = [f for f in fastgate_outputs if f in eval_fields]

            match_mode = opt_config.get("match_mode", "normalized")
            fuzzy_threshold = opt_config.get("fuzzy_threshold", 0.85)
            field_configs = opt_config.get("field_configs", {})

            log_info(
                f"Pipeline metric: triage={triage_eval}, fast_gate={fastgate_eval}, "
                f"ignored={ignore_fields}, default_mode={match_mode}"
            )

            self.metric = create_pipeline_metric_with_feedback(
                gate_field=routing["gate_field"],
                gate_value=routing["gate_value"],
                triage_fields=triage_eval,
                fastgate_fields=fastgate_eval,
                field_configs=field_configs,
                default_mode=match_mode if match_mode != "exact" else "normalized",
                fuzzy_threshold=fuzzy_threshold,
            )

            self._validate_metric_fields(eval_fields, all_outputs)
            log_ok(f"Pipeline module created: {len(stages)} stages, outputs={all_outputs}")

            # Few-shot opcional (consistente con rama dinamica)
            if opt_config.get("use_few_shot", False):
                k = opt_config.get("few_shot_count", 3)
                log_info(f"Injecting {k} few-shot examples from trainset into the pipeline.")
                from dspy.teleprompt import LabeledFewShot

                teleprompter = LabeledFewShot(k=k)
                self.student = teleprompter.compile(self.student, trainset=self.trainset)

        else:
            raise ValueError(
                f"Unsupported module type: {module_type}. "
                "Supported: 'dynamic', 'rule_derived', 'rule_derived_alto', 'pipeline'."
            )

    def _validate_metric_fields(self, eval_fields: list, output_fields: list) -> None:
        """
        Valida que los campos de evaluacion existan en los outputs del modulo.

        Args:
            eval_fields: Campos que la metrica evaluara
            output_fields: Campos de salida definidos en la signature

        Raises:
            ConfigurationError: Si hay campos invalidos
        """
        invalid_fields = set(eval_fields) - set(output_fields)
        if invalid_fields:
            raise ConfigurationError(
                f"\n{'=' * 60}\n"
                f"ERROR DE CONFIGURACION: Campos de metrica invalidos\n"
                f"{'=' * 60}\n\n"
                f"Los siguientes campos en 'ignore_in_metric' o eval no existen "
                f"en outputs:\n"
                f"  Campos invalidos: {sorted(invalid_fields)}\n"
                f"  Campos disponibles: {sorted(output_fields)}\n\n"
                f"Acciones sugeridas:\n"
                f"  1. Verificar nombres en seccion 'signature.outputs' del YAML\n"
                f"  2. Corregir typos en 'optimization.ignore_in_metric'\n"
                f"{'=' * 60}"
            )

        if not eval_fields:
            log_warn("No hay campos para evaluar. Todos los outputs estan en ignore_in_metric.")

    def _cleanup_empty_results_dir(self) -> None:
        """Elimina `self.results_dir` solo si existe y quedo vacio (sin artefactos)."""
        results_dir = getattr(self, "results_dir", None)
        if results_dir is not None and results_dir.is_dir():
            try:
                results_dir.rmdir()
            except OSError:
                pass

    def run(self):
        """Execute the optimization pipeline; an aborted run leaves `run.json` (FR-008)."""
        try:
            self._run_pipeline()
        except RunAborted:
            try:
                self.save_aborted_run()
            except Exception as e:  # noqa: BLE001 - no debe tapar el motivo del aborto
                log_error(f"No se pudo escribir run.json de la corrida abortada: {e}")
            self._cleanup_empty_results_dir()
            raise
        except BaseException:
            self._cleanup_empty_results_dir()
            raise

    def _run_pipeline(self):
        """Pasos 1 a 7 del pipeline."""
        case = self.config.raw_config["case"]
        print_header(f"[{ENGINE}] {case.get('title', case['name'])}")
        log_info(f"Command: {' '.join(sys.argv)}")

        # STEP 1: Config (ya validado en __init__, anunciamos el step)
        print_step(1, TOTAL_STEPS, "CONFIG")
        log_ok(f"Case: {case.get('title', case['name'])}")

        # STEP 2: LLM check
        print_step(2, TOTAL_STEPS, "LLM CONNECTION CHECK")
        self.setup_models()

        # STEP 3: Data
        print_step(3, TOTAL_STEPS, "DATA")
        self.load_data()

        # STEP 4: Module/metric
        print_step(4, TOTAL_STEPS, "MODULE & METRIC")
        self.create_module_and_metric()

        num_threads = self.config.raw_config.get("optimization", {}).get("num_threads", 1)
        self.eval_repeats = int(
            self.config.raw_config.get("optimization", {}).get("eval_repeats", 1)
        )

        # Snapshot de instructions iniciales (por predictor) para detectar si
        # GEPA realmente modifico el prompt al final.
        self._initial_instructions = self._snapshot_instructions(self.student)
        print_prompt("PROMPT INICIAL", self._initial_instructions)

        # STEP 5: Baseline
        print_step(5, TOTAL_STEPS, "BASELINE PERFORMANCE")
        log_info(f"Evaluando prompt inicial en validacion (k={self.eval_repeats} repeticiones)...")
        evaluator_val = Evaluate(
            devset=self.valset, metric=self.metric, num_threads=num_threads, display_progress=True
        )
        baseline, baseline_range = self._eval_repeated(evaluator_val, self.student)
        print_kv("Baseline accuracy", format_metric_line(baseline, baseline_range))
        get_failure_tracker().check_abort()

        # STEP 6: Optimization
        print_step(6, TOTAL_STEPS, "GEPA OPTIMIZATION")
        optimizer = GEPAOptimizer(
            metric=self.metric, reflection_lm=self.reflection_lm, config=self.config.gepa
        )

        self.optimized_student = optimizer.compile(
            student=self.student, trainset=self.trainset, valset=self.valset
        )
        # FR-006: GEPA atrapa las excepciones de la tarea y de la reflexion; el corte es
        # por estado, consultado tras cada paso.
        get_failure_tracker().check_abort()

        # Evolucion (mejor de cada etapa) y estadisticas de busqueda, leidas del
        # detailed_results de GEPA. Unifica la vision con gepa_standalone.
        detailed = optimizer.get_detailed_results()
        if detailed is not None:
            candidates = getattr(detailed, "candidates", None)
            val_scores = getattr(detailed, "val_aggregate_scores", None)
            best_idx = getattr(detailed, "best_idx", None)
            if candidates and val_scores:
                print_gepa_evolution(
                    candidates,
                    val_scores,
                    best_idx=best_idx,
                    discovery_eval_counts=getattr(detailed, "discovery_eval_counts", None),
                )
                best_val = (
                    val_scores[best_idx]
                    if best_idx is not None and best_idx < len(val_scores)
                    else None
                )
                print_gepa_search_stats(
                    num_candidates=len(candidates),
                    total_metric_calls=getattr(detailed, "total_metric_calls", 0),
                    best_idx=best_idx,
                    best_score=best_val,
                    num_full_val_evals=getattr(detailed, "num_full_val_evals", None),
                )
                # Persistir TODOS los candidatos (incl. los que la metrica no adopto),
                # que de otro modo solo viven en la consola y se pierden al cerrar.
                self._save_candidates(
                    build_candidates_payload(
                        candidates,
                        val_scores,
                        best_idx=best_idx,
                        total_metric_calls=getattr(detailed, "total_metric_calls", 0),
                        discovery_eval_counts=getattr(detailed, "discovery_eval_counts", None),
                    )
                )
        else:
            log_warn("GEPA no expuso detailed_results: se omite evolucion y stats de busqueda.")

        # STEP 7: Test + Summary
        print_step(7, TOTAL_STEPS, "TEST + SUMMARY")
        final_instructions = self._snapshot_instructions(self.optimized_student)
        prompt_changed = final_instructions != self._initial_instructions
        if not prompt_changed:
            log_warn(
                "GEPA no modifico las instructions del modulo: el delta "
                "baseline/optimized se interpretara como ruido del LLM."
            )

        print_prompt("PROMPT ORIGINAL", self._initial_instructions)
        print_prompt("PROMPT OPTIMIZADO", final_instructions)

        log_info(f"Midiendo desempeno del mejor prompt en val (k={self.eval_repeats})...")
        optimized, optimized_range = self._eval_repeated(evaluator_val, self.optimized_student)
        # Predicciones REALES del eval optimizado de val (para el dump fiel, sin re-llamar).
        self._val_predictions = self._last_eval_results
        print_kv("Optimized (val)", format_metric_line(optimized, optimized_range))
        get_failure_tracker().check_abort()

        self._optimization_completed = True
        get_tracker().set_phase("test")
        if len(self.testset) > 0:
            log_info(f"Verificando generalizacion en test (k={self.eval_repeats})...")
            evaluator_test = Evaluate(
                devset=self.testset,
                metric=self.metric,
                num_threads=num_threads,
                display_progress=True,
            )
            test, test_range = self._eval_repeated(evaluator_test, self.optimized_student)
            # Predicciones REALES del eval de test (para el dump fiel, sin re-llamar).
            self._test_predictions = self._last_eval_results
            print_kv("Test accuracy", format_metric_line(test, test_range))
            get_failure_tracker().check_abort()
        else:
            log_warn("No test set available. Skipping robustness test.")
            test = summarize([])

        # FR-003: delta pareado sobre los casos de val evaluados con ambos prompts.
        delta = paired_delta(baseline, optimized)
        self.metric_summaries = {"baseline": baseline, "optimized": optimized, "test": test}
        self.paired_delta = delta
        self.prompt_changed = prompt_changed
        self.effective_delta = _percent(delta.delta) if prompt_changed else 0.0

        # FR-006: una corrida abortada no llega a save_results (ni al CSV).
        get_failure_tracker().check_abort()
        self.save_results(_percent(baseline.score), _percent(optimized.score), _percent(test.score))

        # Resumen final unificado (mismo formato que gepa_standalone).
        print_summary(
            metrics={"Baseline": baseline, "Optimized": optimized, "Test": test},
            delta=delta,
            config={
                "Task LM": self.task_config.model,
                "Reflection LM": self.reflection_config.model,
                "Budget": f"{self.config.gepa.max_metric_calls} metric calls",
                "Eval repeats": str(self.eval_repeats),
                "Prompt changed": "Si" if prompt_changed else "No (delta=ruido)",
            },
        )

    def _save_predictions(self) -> None:
        """Vuelca las predicciones REALES del eval (gold vs pred por ejemplo) a CSV.

        Usa las predicciones capturadas durante la evaluacion de test/val del programa
        optimizado (`_eval_repeated` -> `EvaluationResult.results`, lista de
        (example, prediction, score)); NO re-ejecuta el modelo. Asi el dump es FIEL al
        score reportado (mismas predicciones que lo produjeron) y no agrega llamadas LLM
        -- antes re-ejecutaba, lo que daba predicciones distintas (LLM no determinista) y
        con reasoning models colgaba esta fase (D-016). Generico para modulos con
        `signature` (dynamic / rule_derived); el pipeline se omite (outputs por etapa).
        """
        import csv as _csv

        sig = self.config.raw_config.get("signature", {})
        out_fields = [o["name"] for o in sig.get("outputs", [])]
        if not out_fields:
            log_warn("save_predictions: sin signature.outputs (pipeline?); se omite.")
            return
        data_cfg = self.config.raw_config["data"]
        input_keys = data_cfg.get("input_columns") or [data_cfg.get("input_column")]
        if not isinstance(input_keys, list):
            input_keys = [input_keys]

        splits = (
            ("test", getattr(self, "_test_predictions", None)),
            ("val", getattr(self, "_val_predictions", None)),
        )
        for split_name, captured in splits:
            if not captured:
                continue
            cols = [
                "case_id",
                *[f"gold_{f}" for f in out_fields],
                *[f"pred_{f}" for f in out_fields],
                *input_keys,
            ]
            self.results_dir.mkdir(parents=True, exist_ok=True)
            path = self.results_dir / f"predictions_{split_name}.csv"
            with open(path, "w", encoding="utf-8", newline="") as f:
                writer = _csv.DictWriter(f, fieldnames=cols)
                writer.writeheader()
                for ex, pred, _score in captured:
                    row = {"case_id": getattr(ex, "case_id", "")}
                    for field in out_fields:
                        row[f"gold_{field}"] = str(getattr(ex, field, "")).strip()
                        row[f"pred_{field}"] = str(getattr(pred, field, "")).strip()
                    for k in input_keys:
                        row[k] = getattr(ex, k, "")
                    writer.writerow({c: row.get(c, "") for c in cols})
            log_ok(f"Predictions saved: {path} ({len(captured)} {split_name})")

    def _save_candidates(self, payload: dict) -> None:
        """Vuelca el payload de candidatos GEPA a `candidates.json` en el run dir."""
        import json

        self.results_dir.mkdir(parents=True, exist_ok=True)
        path = self.results_dir / "candidates.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        log_ok(f"GEPA candidates saved: {path} ({payload['num_candidates']} candidatos)")

    def save_results(
        self,
        baseline_score: float | None,
        optimized_score: float | None,
        test_score: float | None,
    ):
        """Save the optimized module and config."""
        log_info(f"Saving results to {self.results_dir}...")
        self.results_dir.mkdir(parents=True, exist_ok=True)

        model_path = self.results_dir / "optimized_program.json"
        self.optimized_student.save(str(model_path))
        log_ok(f"Model saved: {model_path}")

        import yaml

        config_out = self.results_dir / "config_snapshot.yaml"
        with open(config_out, "w", encoding="utf-8") as f:
            yaml.safe_dump(self.config.raw_config, f, allow_unicode=True)
        log_ok(f"Config snapshot saved: {config_out}")

        # Prepare notes (free-form metadata, budget goes in dedicated column)
        opt_config = self.config.raw_config.get("optimization", {})
        few_shot_info = f"Few-Shot: {'Yes' if opt_config.get('use_few_shot') else 'No'}"
        if opt_config.get("use_few_shot"):
            few_shot_info += f" (k={opt_config.get('few_shot_count', 3)})"

        # Write reproducibility metadata (3 levels)
        self.metadata_mgr.ensure_environment()
        self.metadata_mgr.ensure_experiment(
            experiment_name=self.config.raw_config["case"]["name"],
            dataset_path=Path(self.config.dataset_path),
            base_config={
                "module_type": self.config.raw_config["module"]["type"],
                "optimization": opt_config,
            },
        )
        # Uso real de tokens: lo registra el punto de llamada (SPEC-105 FR-004)
        # en el tracker compartido, reiniciado en `setup_models`.
        tracker = get_tracker()
        usage = tracker.snapshot()
        cost = cost_from_usage(usage, self.task_config.model, self.reflection_config.model)
        usage["cost_usd"] = cost
        costs = self._measured_costs(
            getattr(self, "metric_summaries", {}).get("test"), optimization_completed=True
        )

        delta = getattr(self, "paired_delta", None)
        self.metadata_mgr.create_run(
            run_dir=self.results_dir,
            experiment_name=self.config.raw_config["case"]["name"],
            seed=self.seed,
            models=collect_model_info(self.task_config, self.reflection_config),
            usage=usage,
            status="completed",
            failures=get_failure_tracker().snapshot(),
            metrics=metrics_coverage(getattr(self, "metric_summaries", {})),
            paired_delta=delta.to_dict() if delta is not None else None,
            telemetry=tracker.telemetry_snapshot(),
            costs=costs,
        )

        # Log to master CSV
        _case = self.config.raw_config["case"]
        if self.logger is None:
            self.logger = ResultsLogger()
        self.logger.log_run(
            {
                "case_name": _case.get("title", _case["name"]),
                "module_type": self.config.raw_config["module"]["type"],
                "task_model": self.task_config.model,
                "reflection_model": self.reflection_config.model,
                "budget_type": self.config.gepa.auto_budget,
                "max_calls": self.config.gepa.max_metric_calls,
                "budget": self.config.gepa.max_metric_calls,
                "baseline_score": _csv_score(baseline_score),
                "optimized_score": _csv_score(optimized_score),  # Best Validation Score
                "test_score": _csv_score(test_score),  # Held-out Test Score
                "run_dir": str(self.results_dir),
                "tokens_task": usage["task"]["prompt_tokens"] + usage["task"]["completion_tokens"],
                "tokens_reflection": reflection_tokens_for_csv(usage),
                "cost_real_usd": f"{cost:.6f}".replace(".", ","),
                **csv_cost_fields(costs),
                "notes": (
                    f"Strategy: {self.config.gepa.auto_budget}, {few_shot_info}, "
                    f"prompt_changed={'yes' if getattr(self, 'prompt_changed', False) else 'no'}, "
                    f"k={getattr(self, 'eval_repeats', 1)}"
                ),
            }
        )

        log_ok("Run logged successfully.")

        # Opt-in: volcar las predicciones REALES del eval (capturadas en _eval_repeated,
        # sin re-llamar al modelo) para auditoria (clave en module rule_derived). Va AL
        # FINAL y es BEST-EFFORT por defensa: aunque ya no hace I/O de red, si algo fallara
        # la corrida YA quedo registrada (run.json + CSV) y no se pierde nada (D-016).
        if self.config.raw_config.get("optimization", {}).get("save_predictions"):
            try:
                self._save_predictions()
            except Exception as e:  # noqa: BLE001 - dump no critico; no debe tumbar la corrida
                log_warn(
                    f"save_predictions fallo (no critico; la corrida ya quedo registrada): {e}"
                )

    @staticmethod
    def _snapshot_instructions(module) -> dict[str, str]:
        """
        Captura el campo .signature.instructions de cada predictor del modulo.
        Permite detectar despues si GEPA modifico el prompt.
        """
        snapshot: dict[str, str] = {}
        try:
            for name, predictor in module.named_predictors():
                sig = getattr(predictor, "signature", None)
                instr = getattr(sig, "instructions", "") if sig is not None else ""
                snapshot[name] = instr or ""
        except Exception:
            # Si el modulo no expone predictors estandar, snapshot vacio
            return {}
        return snapshot

    @staticmethod
    def case_results(result) -> list[tuple]:
        """
        `(case_id, score, evaluated)` por caso de un `EvaluationResult` (D6).

        `EvaluationResult.results` es una lista de `(example, prediction, score)`. El
        caso es NE si su prediccion es una `FailedCallPrediction` no evaluada; su
        score 0.0 es solo el valor tecnico para GEPA y no entra a las metricas.
        """
        return [
            (getattr(example, "case_id", None), float(score), getattr(pred, "evaluated", True))
            for example, pred, score in result.results
        ]

    def _eval_repeated(self, evaluator, student) -> tuple[MetricSummary, float]:
        """
        Ejecuta evaluator(student) k veces y devuelve `(resumen, rango)`.

        El resumen (SPEC-104 FR-003) promedia solo los casos evaluados y trae
        `n_evaluados/n_total`. El rango (puntos porcentuales) es la dispersion entre
        repeticiones de la media de sus casos evaluados; con k=1 es 0.
        """
        k = max(1, int(getattr(self, "eval_repeats", 1)))
        repeats: list[list[tuple]] = []
        means: list[float] = []
        responses = 0
        self._last_eval_results = None
        for _ in range(k):
            result = run_evaluate(evaluator, student)
            # dspy 3.x: Evaluate devuelve EvaluationResult (.score + .results, lista de
            # (example, prediction, score)). Guardamos los results de la ultima pasada para
            # poder volcar las predicciones REALES del eval (las que dieron el score) sin
            # re-llamar al modelo. Con k>1 corresponden a una de las pasadas (no a la media).
            self._last_eval_results = getattr(result, "results", None)
            cases = self.case_results(result)
            repeats.append(cases)
            for _, prediction, _ in result.results:
                failed = isinstance(prediction, FailedCallPrediction)
                responses += task_responded(failure_to_dict(prediction.failure) if failed else None)
            scored = [score for _, score, evaluated in cases if evaluated]
            if scored:
                means.append(sum(scored) / len(scored))
        rng = (max(means) - min(means)) * _PERCENT if len(means) > 1 else 0.0
        return summarize(repeats, responses), rng

    @staticmethod
    def _to_float_score(score_value) -> float:
        if hasattr(score_value, "score"):
            score_value = score_value.score
        elif isinstance(score_value, dict):
            score_value = score_value.get("score", 0.0)

        try:
            return float(score_value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _format_score(score_value: float) -> str:
        return f"{score_value:.2f}%" if score_value > NORMALIZED_SCORE_MAX else f"{score_value:.2%}"


def main():
    configure_stdio()
    enable_rate_limit_console()
    parser = argparse.ArgumentParser(
        description="Ejecutar optimización GEPA para DSPy (Reflexio Declarativa)"
    )
    parser.add_argument("--config", help="Ruta al archivo de configuración YAML", required=True)
    args = parser.parse_args()

    try:
        optimizer = ReflexioDeclarativa(args.config)
        optimizer.run()
    except ConfigurationError as e:
        # Error de configuracion con mensaje claro
        print(str(e), file=sys.stderr)
        sys.exit(1)
    except LLMConnectionError as e:
        # Error ya formateado, solo imprimir y salir
        print(str(e), file=sys.stderr)
        sys.exit(exit_code_for(e))
    except RunAborted as e:
        # SPEC-104 FR-006: corrida abortada por el contador de fallas.
        log_error(optimizer.abort_message(e))
        sys.exit(exit_code_for(e))
    except KeyboardInterrupt:
        print("\n\nOptimizacion cancelada por el usuario.")
        sys.exit(130)
    except Exception as e:
        log_error(f"Run failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
