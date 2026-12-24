"""
Simple Extractor Adapter for GEPA

Adaptador para usar GEPA en tareas de extraccion estructurada.
Hereda de BaseAdapter.
"""

import json
from typing import Any

from gepa import EvaluationBatch

from gepa_standalone.adapters.base_adapter import BaseAdapter
from gepa_standalone.config import Config
from shared.llm import LLMConfig
from shared.scoring import VALID_FIELD_MODES, score_field


class SimpleExtractorAdapter(BaseAdapter):
    """
    Adaptador GEPA para extracción estructurada.

    Scoring por campo: usa `shared.scoring.score_field`, la misma logica que las
    metricas DSPy. Por defecto (`default_mode="exact"`, sin `field_configs`) el
    comportamiento es strip().lower() + igualdad, equivalente a una metrica
    exacta. Con `field_configs` se puede tolerar listas (set) o variantes (fuzzy)
    por campo, permitiendo igualar las condiciones de los casos DSPy.
    """

    def __init__(
        self,
        required_fields: list[str],
        temperature: float = 0.0,
        max_positive_examples: int | None = None,
        max_response_tokens: int | None = None,
        ignore_fields: list[str] | None = None,
        field_configs: dict[str, dict[str, Any]] | None = None,
        default_mode: str = "exact",
        fuzzy_threshold: float = 0.85,
        list_separators: str = ",;",
        *,
        task_config: LLMConfig,
    ):
        super().__init__(task_config=task_config, temperature=temperature)
        self.required_fields = required_fields
        self.ignore_fields = set(ignore_fields or [])

        # Configuracion de scoring por campo (mismo contrato que metricas DSPy).
        if default_mode not in VALID_FIELD_MODES:
            raise ValueError(
                f"default_mode invalido: '{default_mode}'. Validos: {sorted(VALID_FIELD_MODES)}"
            )
        self.field_configs = field_configs or {}
        for fname, cfg in self.field_configs.items():
            mode = cfg.get("mode", default_mode)
            if mode not in VALID_FIELD_MODES:
                raise ValueError(
                    f"Modo invalido para campo '{fname}': '{mode}'. "
                    f"Validos: {sorted(VALID_FIELD_MODES)}"
                )
        self.default_mode = default_mode
        self.fuzzy_threshold = fuzzy_threshold
        self.list_separators = list_separators

        # Configuración de ejemplos positivos en dataset reflexivo
        # Prioridad: parámetro explícito > Config > default (2)
        if max_positive_examples is not None:
            self.max_positive_examples = max_positive_examples
        elif hasattr(Config, "EXTRACTOR_MAX_POSITIVE_EXAMPLES"):
            self.max_positive_examples = Config.EXTRACTOR_MAX_POSITIVE_EXAMPLES
        else:
            self.max_positive_examples = 2

        if max_response_tokens is not None:
            self.max_response_tokens = max_response_tokens
        elif "max_tokens" in self._config.env_sources:
            self.max_response_tokens = self._config.max_tokens
        else:
            self.max_response_tokens = 4000
        self.task_max_tokens = self.max_response_tokens

    def _task_call(self, system_prompt: str, example: dict[str, Any]) -> str:
        return self.call_model(
            system_prompt=system_prompt,
            user_content=example.get("text", ""),
            max_tokens=self.max_response_tokens,
        )

    def _parse_json(self, text: str) -> dict[str, Any] | None:
        """Objeto JSON de la respuesta, o None si no es parseable (`formato`, FR-010)."""
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return self._find_json_object(text)
        return parsed if isinstance(parsed, dict) else None

    def _score_fields(
        self, expected_fields: dict[str, Any], extracted_fields: dict[str, Any]
    ) -> tuple[float, dict[str, Any]]:
        """Score parcial (promedio de `score_field`) y comparacion por campo."""
        # Filtrar campos ignorados para no contar en el scoring
        eval_fields = {k: v for k, v in expected_fields.items() if k not in self.ignore_fields}
        total_score = 0.0
        field_comparisons = {}

        for field_name, expected_value in eval_fields.items():
            cfg = self.field_configs.get(field_name, {})
            mode = cfg.get("mode", self.default_mode)
            threshold = cfg.get("fuzzy_threshold", self.fuzzy_threshold)
            seps = cfg.get("separators", self.list_separators)

            field_score, diag = score_field(
                expected_value,
                extracted_fields.get(field_name, ""),
                mode,
                threshold,
                seps,
            )
            total_score += field_score

            field_comparisons[field_name] = {
                "expected": expected_value,
                "extracted": extracted_fields.get(field_name),
                "correct": field_score == 1.0,
                "score": field_score,
                "mode": mode,
                "diag": diag,
            }

        score = total_score / len(eval_fields) if eval_fields else 0.0
        return score, field_comparisons

    def evaluate(
        self, batch: list[dict[str, Any]], candidate: dict[str, str], capture_traces: bool = False
    ) -> EvaluationBatch:
        outputs = []
        scores = []
        trajectories = [] if capture_traces else None

        system_prompt = candidate.get("system_prompt", "")

        for example in batch:
            case_id = self._case_id(example)
            user_text = example.get("text", "")
            expected_fields = example.get("extracted", {})

            extracted_text, failure = self._run_task_case(system_prompt, example, case_id)
            extracted_fields: dict[str, Any] = {}
            field_comparisons: dict[str, Any] = {}
            score = 0.0
            if failure is None:
                parsed = self._parse_json(extracted_text)
                if parsed is None:
                    failure = self._record_format_failure(case_id, "json_no_parseable")
                else:
                    extracted_fields = parsed
                    score, field_comparisons = self._score_fields(expected_fields, parsed)

            meta = self._case_meta(case_id, failure)
            outputs.append(
                {
                    "extracted": extracted_fields,
                    "expected": expected_fields,
                    "field_comparisons": field_comparisons,
                    "text": user_text,
                    **meta,
                }
            )
            scores.append(score)

            if capture_traces:
                trajectories.append(
                    {
                        "input": user_text,
                        "expected_fields": expected_fields,
                        "extracted_fields": extracted_fields,
                        "field_comparisons": field_comparisons,
                        "system_prompt": system_prompt,
                        "score": score,
                        **meta,
                    }
                )

        return EvaluationBatch(outputs=outputs, scores=scores, trajectories=trajectories)

    def make_reflective_dataset(
        self,
        candidate: dict[str, str],
        eval_batch: EvaluationBatch,
        components_to_update: list[str],
    ) -> dict[str, list[dict[str, Any]]]:
        reflective_datasets = {component: [] for component in components_to_update}

        if "system_prompt" not in components_to_update:
            return reflective_datasets

        source_data = eval_batch.trajectories if eval_batch.trajectories else eval_batch.outputs

        for i, (data, score) in enumerate(zip(source_data, eval_batch.scores, strict=False)):
            # Un caso NE nunca llega al Profesor (FR-012)
            if not self._case_evaluated(eval_batch, i, data):
                continue
            if score < 1.0:
                field_comparisons = data.get("field_comparisons", {})
                errors = []
                for fname, comp in field_comparisons.items():
                    if not comp.get("correct"):
                        got = comp.get("extracted", "MISSING")
                        exp = comp.get("expected")
                        mode = comp.get("mode", "exact")
                        partial = comp.get("score", 0.0)
                        errors.append(
                            f"'{fname}' [{mode}, score={partial:.2f}]: exp='{exp}', got='{got}'"
                        )

                # Truncar texto según configuración
                cv_text = data.get("input", data.get("text", ""))
                max_len = Config.EXTRACTOR_TEXT_MAX_LENGTH
                if len(cv_text) > max_len:
                    cv_text_truncado = cv_text[:max_len] + "..."
                    print(
                        f"[INFO] CV texto truncado de {len(cv_text)} a {max_len} "
                        f"caracteres para reflexión (Extractor)"
                    )
                else:
                    cv_text_truncado = cv_text

                reflective_record = {
                    "Inputs": {"cv_text": cv_text_truncado},
                    "Generated Outputs": {
                        "extracted_fields": data.get("extracted_fields", data.get("extracted"))
                    },
                    "Feedback": self._failure_feedback(data)
                    or (
                        f"Errores: {'; '.join(errors)}. "
                        f"Revisa el formato JSON y la extracción exacta."
                    ),
                    "Type": "negative_example",
                }
                reflective_datasets["system_prompt"].append(reflective_record)

        # Agregar ejemplos positivos (éxitos) para refuerzo positivo
        if self.max_positive_examples > 0:
            positive_examples = [
                (data, score)
                for data, score in zip(source_data, eval_batch.scores, strict=False)
                if score == 1.0
            ]

            for data, _score in positive_examples[: self.max_positive_examples]:
                cv_text = data.get("input", data.get("text", ""))
                max_len = Config.EXTRACTOR_TEXT_MAX_LENGTH
                cv_text_truncado = cv_text[:max_len] + "..." if len(cv_text) > max_len else cv_text

                # Generar feedback positivo destacando qué funcionó bien
                extracted = data.get("extracted_fields", data.get("extracted", {}))
                expected = data.get("expected", {})

                # Identificar campos correctos
                correct_fields = []
                for field, value in extracted.items():
                    if field in expected and expected[field] == value:
                        correct_fields.append(f"'{field}': '{value}'")

                success_feedback = (
                    f"EJEMPLO EXITOSO: Extracción perfecta. "
                    f"Campos correctos: {', '.join(correct_fields)}."
                )

                reflective_record = {
                    "Inputs": {"cv_text": cv_text_truncado},
                    "Generated Outputs": {"extracted_fields": extracted},
                    "Feedback": success_feedback,
                    "Type": "positive_example",
                }
                reflective_datasets["system_prompt"].append(reflective_record)

        # Log de estadísticas del dataset reflexivo
        num_negativos = len(
            [r for r in reflective_datasets["system_prompt"] if r.get("Type") == "negative_example"]
        )
        num_positivos = len(
            [r for r in reflective_datasets["system_prompt"] if r.get("Type") == "positive_example"]
        )
        if num_negativos > 0 or num_positivos > 0:
            print(
                f"[INFO] Dataset reflexivo (Extractor): "
                f"{num_negativos} negativos, {num_positivos} positivos"
            )

        return reflective_datasets

    def _extract_json_from_text(self, text: str) -> dict[str, str]:
        return self._find_json_object(text) or {}

    @staticmethod
    def _find_json_object(text: str) -> dict[str, Any] | None:
        """Primer objeto JSON balanceado y parseable del texto, o None."""
        start = text.find("{")
        if start == -1:
            return None
        count = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                count += 1
            elif text[i] == "}":
                count -= 1
                if count == 0:
                    try:
                        return json.loads(text[start : i + 1])
                    except Exception:
                        pass
        return None
