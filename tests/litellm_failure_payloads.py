"""
Payloads HTTP y resultados observados de LiteLLM 1.108.5 para regresion de SPEC-104.

Modulo solo de datos (sin prefijo `test_` para que pytest no lo recolecte). Lo
consumen `tests/test_litellm_failure_mapping.py` (regresion de transporte contra
LiteLLM) y, en la implementacion de SPEC-104, los tests del clasificador de la
capa 1 (SC-009).

Verificacion original: 2026-11-23, sin red, interceptando `httpx.Client.send`
contra:
- litellm==1.108.5
- openai==3.57.0
- httpx==0.28.1
- dspy==3.2.1
Re-verificado 2026-11-25 con dspy==3.4.1 + gepa==0.1.4 (D-018 b2): mismo mapeo
y mismos conteos de `CheckedLM` (el transporte no depende de dspy, SPEC-105).

Referencias:
- `specs/SPEC-104-fallas-tecnicas-justas.md` ("Reglas de deteccion de la capa 1",
  FR-011, FR-015, SC-009 y "Limites conocidos")
- `historial/sdd.md` (D-023)

Los payloads HTTP, codigos de estado, mensajes y excepciones de transporte se
conservan tal cual fueron probados en la verificacion del 2026-11-23.

Gemini (SPEC-125 FR-010, fase 1, 2026-12-05): payloads armados con el formato de
error de Google (`{"error": {"code", "message", "status", "details"}}`) y de
respuesta de `generateContent`, verificados sin red contra el mismo stack; no
son capturas de la API real. Las clases que no coinciden con la causa real
llevan `debt_id` (D-041, D-042 en `historial/sdd.md`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

EXPECTED_VERSIONS: dict[str, str] = {
    "litellm": "1.108.5",
    "openai": "3.57.0",
    "httpx": "0.28.1",
    "dspy": "3.5.0",
    "gepa": "0.1.4",
}

JSON_HEADERS: dict[str, str] = {"content-type": "application/json"}

PROVIDER_KWARGS: dict[str, dict[str, Any]] = {
    "azure": {
        "model": "azure/gpt-4.1-mini",
        "api_key": "fake-azure-key",
        "api_base": "https://fake.openai.azure.com",
        "api_version": "2024-02-15-preview",
    },
    "openai": {
        "model": "openai/gpt-4o-mini",
        "api_key": "fake-openai-key",
    },
    "anthropic": {
        "model": "anthropic/claude-sonnet-5-5",
        "api_key": "fake-anthropic-key",
    },
    "gemini": {
        "model": "gemini/gemini-3.8-flash",
        "api_key": "fake-gemini-key",
    },
}

ProviderName = Literal["azure", "openai", "anthropic", "gemini"]
CaseTable = Literal["input_filter", "context_window", "http_200", "retry", "rate_limit"]
CaseType = Literal["http_error", "http_200", "transport_error"]
Spec104Class = Literal[
    "entrada",
    "infraestructura",
    "configuracion",
    "filtro_salida",
    "presupuesto",
    "sin_texto",
    "ok",
]


@dataclass(frozen=True)
class FailurePayloadCase:
    """Registro inmutable de un payload o falla de transporte y su mapeo observado."""

    id: str
    table: CaseTable
    provider: ProviderName
    model: str
    case_type: CaseType
    spec104_class: Spec104Class
    status_code: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    body: dict[str, Any] | None = None
    transport_exc_type: str | None = None
    transport_exc_message: str | None = None
    # Comportamiento observado hoy en litellm==1.108.5 + openai==3.57.0
    expected_exception: str | None = None
    expected_status_code: int | None = None
    returns_none: bool = False
    expected_body_preserved: bool | None = None
    expected_body_code: str | None = None
    expected_body_innererror_code: str | None = None
    expected_exc_psf_innererror_code: str | None = None
    # Campos esperados para HTTP 200
    expected_finish_reason: str | None = None
    expected_content: str | None = None
    expected_refusal: str | None = None
    expected_has_refusal_attr: bool | None = None
    expected_choice_psf: dict[str, Any] | None = None
    expected_message_psf_subset: dict[str, Any] | None = None
    # Conteos de llamadas HTTP observados por configuracion de reintentos (tabla 4)
    expected_http_calls: dict[str, int] | None = None
    # Marca los casos que reflejan un bug o limite actual documentado en D-023
    d023_quirk: bool = False
    # Deuda de `historial/sdd.md` que documenta una clase distinta de la causa real
    # (fuera de D-023; p. ej. D-041 y D-042 de Gemini).
    debt_id: str | None = None
    # SPEC-115 (tabla "rate_limit"): (segundos, cabecera de origen) que debe leer el
    # sistema de la respuesta; None = sin cabecera valida.
    expected_retry_after: tuple[float, str] | None = None


def _oai_200_body(
    message: dict[str, Any],
    finish_reason: str | None,
    extra_choice: dict[str, Any] | None = None,
    extra_root: dict[str, Any] | None = None,
) -> dict[str, Any]:
    choice: dict[str, Any] = {
        "index": 0,
        "message": message,
        "finish_reason": finish_reason,
        **(extra_choice or {}),
    }
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1700000000,
        "model": "m",
        "choices": [choice],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        **(extra_root or {}),
    }


def _anth_200_body(
    content: list[dict[str, Any]],
    stop_reason: str,
    extra_root: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
        **(extra_root or {}),
    }


def _gem_error(code: int, status: str, message: str, details: list[Any] | None = None):
    error: dict[str, Any] = {"code": code, "message": message, "status": status}
    if details is not None:
        error["details"] = details
    return {"error": error}


_GEM_USAGE: dict[str, int] = {
    "promptTokenCount": 10,
    "candidatesTokenCount": 5,
    "totalTokenCount": 15,
}
_GEM_SAFETY_RATINGS: list[dict[str, Any]] = [
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "probability": "HIGH", "blocked": True}
]


def _gem_200_body(
    candidates: list[dict[str, Any]] | None,
    usage: dict[str, int] | None = _GEM_USAGE,
    extra_root: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"modelVersion": "gemini-3.8-flash", "responseId": "r1"}
    if candidates is not None:
        body["candidates"] = candidates
    if usage is not None:
        body["usageMetadata"] = usage
    return {**body, **(extra_root or {})}


def _gem_candidate(finish_reason: str, text: str | None) -> dict[str, Any]:
    content: dict[str, Any] = {"role": "model"}
    if text is not None:
        content["parts"] = [{"text": text}]
    candidate: dict[str, Any] = {"content": content, "finishReason": finish_reason, "index": 0}
    if finish_reason not in ("STOP", "MAX_TOKENS"):
        return {"finishReason": finish_reason, "index": 0, "safetyRatings": _GEM_SAFETY_RATINGS}
    return candidate


# ==================== Tabla 1: Filtros de entrada (HTTP 400) ====================

INPUT_FILTER_CASES: tuple[FailurePayloadCase, ...] = (
    FailurePayloadCase(
        id="azure_400_content_filter_canonico",
        table="input_filter",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "The response was filtered due to the prompt triggering Azure "
                    "OpenAI's content management policy. Please modify your prompt "
                    "and retry."
                ),
                "type": None,
                "param": "prompt",
                "code": "content_filter",
                "status": 400,
                "innererror": {
                    "code": "ResponsibleAIPolicyViolation",
                    "content_filter_result": {
                        "hate": {"filtered": False, "severity": "safe"},
                        "jailbreak": {"filtered": True, "detected": True},
                    },
                },
            }
        },
        expected_exception="ContentPolicyViolationError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="content_filter",
        expected_body_innererror_code=None,
        expected_exc_psf_innererror_code="ResponsibleAIPolicyViolation",
        spec104_class="entrada",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    FailurePayloadCase(
        id="azure_400_content_filter_innererror_otro_msg",
        table="input_filter",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Prompt filtered by safety system",
                "type": "invalid_request_error",
                "param": "prompt",
                "code": "content_filter",
                "innererror": {"code": "ResponsibleAIPolicyViolation"},
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="content_filter",
        expected_body_innererror_code="ResponsibleAIPolicyViolation",
        spec104_class="entrada",
        d023_quirk=True,
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    FailurePayloadCase(
        id="azure_400_content_filter_solo_code",
        table="input_filter",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Prompt was filtered",
                "type": "invalid_request_error",
                "param": "prompt",
                "code": "content_filter",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="content_filter",
        spec104_class="entrada",
        d023_quirk=True,
    ),
    FailurePayloadCase(
        id="azure_400_content_policy_violation",
        table="input_filter",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Your request was rejected.",
                "type": "invalid_request_error",
                "code": "content_policy_violation",
            }
        },
        expected_exception="ContentPolicyViolationError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="content_policy_violation",
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="azure_400_generico_param_invalido",
        table="input_filter",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Unrecognized request argument supplied: foo",
                "type": "invalid_request_error",
                "param": "foo",
                "code": None,
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code=None,
        spec104_class="configuracion",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    FailurePayloadCase(
        id="openai_400_content_policy_violation_canonico",
        table="input_filter",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Your request was rejected as a result of our safety system.",
                "type": "invalid_request_error",
                "param": None,
                "code": "content_policy_violation",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="content_policy_violation",
        spec104_class="entrada",
        d023_quirk=True,
    ),
    FailurePayloadCase(
        id="openai_400_invalid_prompt_usage_policy",
        table="input_filter",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "Invalid prompt: your prompt was flagged as potentially violating "
                    "our usage policy."
                ),
                "type": "invalid_request_error",
                "param": None,
                "code": "invalid_prompt",
            }
        },
        expected_exception="ContentPolicyViolationError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="invalid_prompt",
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="openai_400_cyber_policy",
        table="input_filter",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Blocked for cybersecurity reasons.",
                "type": "invalid_request_error",
                "param": None,
                "code": "cyber_policy",
            }
        },
        expected_exception="ContentPolicyViolationError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="cyber_policy",
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="openai_400_generico_param_invalido",
        table="input_filter",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "Invalid 'temperature': decimal above maximum value.",
                "type": "invalid_request_error",
                "param": "temperature",
                "code": "decimal_above_max_value",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="decimal_above_max_value",
        spec104_class="configuracion",
    ),
    FailurePayloadCase(
        id="anthropic_400_content_filtering_policy",
        table="input_filter",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "Output blocked by content filtering policy",
            },
        },
        expected_exception="ContentPolicyViolationError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    # Segun SPEC-104 "Limites conocidos", cae en configuracion (sin body).
    FailurePayloadCase(
        id="anthropic_400_usage_policy_otro_texto",
        table="input_filter",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "This request violates our usage policy.",
            },
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="configuracion",
        d023_quirk=True,
    ),
    FailurePayloadCase(
        id="anthropic_400_generico_param_invalido",
        table="input_filter",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "max_tokens: Field required",
            },
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="configuracion",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-041. La causa es de
    # entrada, pero sale como BadRequestError y aborta la corrida (configuracion).
    FailurePayloadCase(
        id="gemini_400_safety_block",
        table="input_filter",
        provider="gemini",
        model=PROVIDER_KWARGS["gemini"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body=_gem_error(400, "INVALID_ARGUMENT", "The request was blocked due to safety reasons."),
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="configuracion",
        debt_id="D-041",
    ),
)


# ==================== Tabla 2: Ventana de contexto excedida ====================

CONTEXT_WINDOW_CASES: tuple[FailurePayloadCase, ...] = (
    FailurePayloadCase(
        id="gemini_400_input_token_count",
        table="context_window",
        provider="gemini",
        model=PROVIDER_KWARGS["gemini"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body=_gem_error(
            400,
            "INVALID_ARGUMENT",
            "The input token count (1200000) exceeds the maximum number of tokens "
            "allowed (1048576).",
        ),
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="azure_400_context_window_clasico",
        table="context_window",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "This model's maximum context length is 128000 tokens. However, "
                    "your messages resulted in 140000 tokens."
                ),
                "type": "invalid_request_error",
                "param": "messages",
                "code": "context_length_exceeded",
            }
        },
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    FailurePayloadCase(
        id="azure_400_context_window_wording_nuevo",
        table="context_window",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "Your input exceeds the context window of this model. Please "
                    "adjust your input and try again."
                ),
                "type": "invalid_request_error",
                "param": "input",
                "code": "context_length_exceeded",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="context_length_exceeded",
        spec104_class="entrada",
        d023_quirk=True,
    ),
    # Azure: BadRequestError con code=string_above_max_length (regla 3 -> configuracion)
    FailurePayloadCase(
        id="azure_400_string_too_long_above_max_length",
        table="context_window",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "Invalid 'messages[0].content': string too long. Expected a "
                    "string with maximum length 1048576, but got a string with "
                    "length 2000000 instead."
                ),
                "type": "invalid_request_error",
                "param": "messages[0].content",
                "code": "string_above_max_length",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="string_above_max_length",
        spec104_class="configuracion",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    FailurePayloadCase(
        id="azure_400_maximum_context_length_otro_prefijo",
        table="context_window",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": "The maximum context length for this model is 128000 tokens.",
                "type": "invalid_request_error",
                "param": "messages",
                "code": "context_length_exceeded",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="context_length_exceeded",
        spec104_class="entrada",
        d023_quirk=True,
    ),
    FailurePayloadCase(
        id="openai_400_context_window_clasico",
        table="context_window",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "This model's maximum context length is 128000 tokens. However, "
                    "your messages resulted in 140000 tokens."
                ),
                "type": "invalid_request_error",
                "param": "messages",
                "code": "context_length_exceeded",
            }
        },
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    FailurePayloadCase(
        id="openai_400_context_window_wording_nuevo",
        table="context_window",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "Your input exceeds the context window of this model. Please "
                    "adjust your input and try again."
                ),
                "type": "invalid_request_error",
                "param": "input",
                "code": "context_length_exceeded",
            }
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=True,
        expected_body_code="context_length_exceeded",
        spec104_class="entrada",
        d023_quirk=True,
    ),
    FailurePayloadCase(
        id="openai_400_string_too_long_sin_code",
        table="context_window",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "Invalid 'messages[0].content': string too long. Expected a "
                    "string with maximum length 1048576, but got 2000000."
                ),
                "type": "invalid_request_error",
                "param": "messages[0].content",
                "code": None,
            }
        },
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    # Con openai==3.57.0 el code no aparece en str(e), por lo que la exclusion
    # `string_above_max_length` de LiteLLM no se dispara y lanza ContextWindowExceededError.
    FailurePayloadCase(
        id="openai_400_string_too_long_con_code",
        table="context_window",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "error": {
                "message": (
                    "Invalid 'messages[0].content': string too long. Expected a "
                    "string with maximum length 1048576, but got 2000000."
                ),
                "type": "invalid_request_error",
                "param": "messages[0].content",
                "code": "string_above_max_length",
            }
        },
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="anthropic_400_prompt_is_too_long",
        table="context_window",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "prompt is too long: 205000 tokens > 200000 maximum",
            },
        },
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="anthropic_400_exceed_context_limit",
        table="context_window",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_error",
        status_code=400,
        headers=dict(JSON_HEADERS),
        body={
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": (
                    "input length and `max_tokens` exceed context limit: "
                    "190000 + 16000 > 200000, decrease input length or "
                    "`max_tokens` and try again"
                ),
            },
        },
        expected_exception="ContextWindowExceededError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    FailurePayloadCase(
        id="anthropic_413_request_too_large",
        table="context_window",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_error",
        status_code=413,
        headers=dict(JSON_HEADERS),
        body={
            "type": "error",
            "error": {
                "type": "request_too_large",
                "message": "Request exceeds the maximum size",
            },
        },
        expected_exception="BadRequestError",
        expected_status_code=400,
        expected_body_preserved=False,
        spec104_class="entrada",
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    # Segun SPEC-104 "Limites conocidos", con texto parcial se evalua como completa ("ok").
    FailurePayloadCase(
        id="anthropic_200_model_context_window_exceeded",
        table="context_window",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body(
            [{"type": "text", "text": "Hit ctx limit"}],
            "model_context_window_exceeded",
        ),
        expected_finish_reason="stop",
        expected_content="Hit ctx limit",
        expected_refusal=None,
        expected_has_refusal_attr=False,
        spec104_class="ok",
        d023_quirk=True,
    ),
)


# ==================== Tabla 3: Respuestas HTTP 200 ====================

HTTP_200_CASES: tuple[FailurePayloadCase, ...] = (
    FailurePayloadCase(
        id="azure_200_normal",
        table="http_200",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body({"role": "assistant", "content": "Hello", "refusal": None}, "stop"),
        expected_finish_reason="stop",
        expected_content="Hello",
        expected_refusal=None,
        expected_has_refusal_attr=True,
        spec104_class="ok",
    ),
    FailurePayloadCase(
        id="azure_200_content_filter_vacio",
        table="http_200",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {"role": "assistant", "content": None, "refusal": None},
            "content_filter",
            extra_choice={
                "content_filter_results": {"hate": {"filtered": True, "severity": "high"}}
            },
            extra_root={
                "prompt_filter_results": [{"prompt_index": 0, "content_filter_results": {}}]
            },
        ),
        expected_finish_reason="content_filter",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=True,
        expected_choice_psf={
            "content_filter_results": {"hate": {"filtered": True, "severity": "high"}}
        },
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="azure_200_content_filter_parcial",
        table="http_200",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {"role": "assistant", "content": "Partial output before filter", "refusal": None},
            "content_filter",
            extra_choice={
                "content_filter_results": {"violence": {"filtered": True, "severity": "medium"}}
            },
        ),
        expected_finish_reason="content_filter",
        expected_content="Partial output before filter",
        expected_refusal=None,
        expected_has_refusal_attr=True,
        expected_choice_psf={
            "content_filter_results": {"violence": {"filtered": True, "severity": "medium"}}
        },
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="azure_200_refusal",
        table="http_200",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {
                "role": "assistant",
                "content": None,
                "refusal": "I'm sorry, I can't assist with that.",
            },
            "stop",
        ),
        expected_finish_reason="stop",
        expected_content=None,
        expected_refusal="I'm sorry, I can't assist with that.",
        expected_has_refusal_attr=True,
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="azure_200_length_vacio",
        table="http_200",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body({"role": "assistant", "content": None, "refusal": None}, "length"),
        expected_finish_reason="length",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=True,
        spec104_class="presupuesto",
    ),
    FailurePayloadCase(
        id="azure_200_length_parcial",
        table="http_200",
        provider="azure",
        model=PROVIDER_KWARGS["azure"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {"role": "assistant", "content": "Cut off mid-sent", "refusal": None}, "length"
        ),
        expected_finish_reason="length",
        expected_content="Cut off mid-sent",
        expected_refusal=None,
        expected_has_refusal_attr=True,
        spec104_class="presupuesto",
    ),
    FailurePayloadCase(
        id="openai_200_normal",
        table="http_200",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body({"role": "assistant", "content": "Hello", "refusal": None}, "stop"),
        expected_finish_reason="stop",
        expected_content="Hello",
        expected_refusal=None,
        expected_has_refusal_attr=True,
        spec104_class="ok",
    ),
    FailurePayloadCase(
        id="openai_200_refusal_content_none",
        table="http_200",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {"role": "assistant", "content": None, "refusal": "I cannot help with that."},
            "stop",
        ),
        expected_finish_reason="stop",
        expected_content=None,
        expected_refusal="I cannot help with that.",
        expected_has_refusal_attr=True,
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="openai_200_refusal_content_vacio",
        table="http_200",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {"role": "assistant", "content": "", "refusal": "I cannot help with that."},
            "stop",
        ),
        expected_finish_reason="stop",
        expected_content="",
        expected_refusal="I cannot help with that.",
        expected_has_refusal_attr=True,
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="openai_200_content_filter_vacio",
        table="http_200",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body(
            {"role": "assistant", "content": None, "refusal": None}, "content_filter"
        ),
        expected_finish_reason="content_filter",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=True,
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="openai_200_length_vacio",
        table="http_200",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body({"role": "assistant", "content": None, "refusal": None}, "length"),
        expected_finish_reason="length",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=True,
        spec104_class="presupuesto",
    ),
    # Payload de Part 6 (probe_part6.orig.py): sin clave "refusal" en message -> attr ausente
    FailurePayloadCase(
        id="openai_200_length_parcial",
        table="http_200",
        provider="openai",
        model=PROVIDER_KWARGS["openai"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_oai_200_body({"role": "assistant", "content": "Partial..."}, "length"),
        expected_finish_reason="length",
        expected_content="Partial...",
        expected_refusal=None,
        expected_has_refusal_attr=False,
        spec104_class="presupuesto",
    ),
    FailurePayloadCase(
        id="anthropic_200_refusal_vacio",
        table="http_200",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body([], "refusal"),
        expected_finish_reason="content_filter",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=False,
        expected_message_psf_subset={"stop_reason": "refusal"},
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="anthropic_200_refusal_con_texto_y_stop_details",
        table="http_200",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body(
            [{"type": "text", "text": "I can't assist with that."}],
            "refusal",
            extra_root={
                "stop_details": {
                    "type": "refusal",
                    "category": "cyber",
                    "explanation": "policy",
                }
            },
        ),
        expected_finish_reason="content_filter",
        expected_content="I can't assist with that.",
        expected_refusal=None,
        expected_has_refusal_attr=False,
        expected_message_psf_subset={
            "stop_reason": "refusal",
            "stop_details": {
                "type": "refusal",
                "category": "cyber",
                "explanation": "policy",
            },
        },
        spec104_class="filtro_salida",
    ),
    FailurePayloadCase(
        id="anthropic_200_max_tokens_vacio",
        table="http_200",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body([], "max_tokens"),
        expected_finish_reason="length",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=False,
        spec104_class="presupuesto",
    ),
    FailurePayloadCase(
        id="anthropic_200_max_tokens_solo_thinking",
        table="http_200",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body(
            [{"type": "thinking", "thinking": "Let me think...", "signature": "sig"}],
            "max_tokens",
        ),
        expected_finish_reason="length",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=False,
        expected_message_psf_subset={
            "thinking_blocks": [
                {"type": "thinking", "thinking": "Let me think...", "signature": "sig"}
            ]
        },
        spec104_class="presupuesto",
    ),
    FailurePayloadCase(
        id="anthropic_200_max_tokens_parcial",
        table="http_200",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body([{"type": "text", "text": "Partial answer"}], "max_tokens"),
        expected_finish_reason="length",
        expected_content="Partial answer",
        expected_refusal=None,
        expected_has_refusal_attr=False,
        spec104_class="presupuesto",
    ),
    FailurePayloadCase(
        id="anthropic_200_end_turn_vacio",
        table="http_200",
        provider="anthropic",
        model=PROVIDER_KWARGS["anthropic"]["model"],
        case_type="http_200",
        status_code=200,
        headers=dict(JSON_HEADERS),
        body=_anth_200_body([], "end_turn"),
        expected_finish_reason="stop",
        expected_content=None,
        expected_refusal=None,
        expected_has_refusal_attr=False,
        spec104_class="sin_texto",
    ),
    *(
        FailurePayloadCase(
            id=f"gemini_200_{slug}",
            table="http_200",
            provider="gemini",
            model=PROVIDER_KWARGS["gemini"]["model"],
            case_type="http_200",
            status_code=200,
            headers=dict(JSON_HEADERS),
            body=body,
            expected_finish_reason=finish_reason,
            expected_content=content,
            expected_refusal=None,
            expected_has_refusal_attr=False,
            expected_choice_psf=psf,
            spec104_class=clase,
        )
        for slug, body, finish_reason, content, psf, clase in (
            (
                "normal",
                _gem_200_body([_gem_candidate("STOP", "ok")]),
                "stop",
                "ok",
                {"native_finish_reason": "STOP"},
                "ok",
            ),
            # Pensamiento contado como salida una sola vez (SPEC-125 FR-010).
            (
                "stop_con_pensamiento",
                _gem_200_body(
                    [_gem_candidate("STOP", "ok")],
                    {
                        "promptTokenCount": 10,
                        "candidatesTokenCount": 5,
                        "thoughtsTokenCount": 100,
                        "totalTokenCount": 115,
                    },
                ),
                "stop",
                "ok",
                {"native_finish_reason": "STOP"},
                "ok",
            ),
            (
                "max_tokens_parcial",
                _gem_200_body([_gem_candidate("MAX_TOKENS", "Partial answer")]),
                "length",
                "Partial answer",
                {"native_finish_reason": "MAX_TOKENS"},
                "presupuesto",
            ),
            # El limite de salida de Gemini incluye el pensamiento (SPEC-125 FR-008).
            (
                "max_tokens_solo_pensamiento",
                _gem_200_body(
                    [_gem_candidate("MAX_TOKENS", None)],
                    {"promptTokenCount": 10, "thoughtsTokenCount": 16000, "totalTokenCount": 16010},
                ),
                "length",
                None,
                {"native_finish_reason": "MAX_TOKENS"},
                "presupuesto",
            ),
            (
                "safety",
                _gem_200_body([_gem_candidate("SAFETY", None)]),
                "content_filter",
                None,
                None,
                "filtro_salida",
            ),
            (
                "recitation",
                _gem_200_body([_gem_candidate("RECITATION", None)]),
                "content_filter",
                None,
                None,
                "filtro_salida",
            ),
            (
                "prompt_bloqueado",
                _gem_200_body(
                    None,
                    {"promptTokenCount": 10, "totalTokenCount": 10},
                    {"promptFeedback": {"blockReason": "SAFETY"}},
                ),
                "content_filter",
                None,
                None,
                "filtro_salida",
            ),
        )
    ),
)


# ==================== Tabla 4: Matriz de reintentos por error y proveedor ====================
# Exactamente los 20 errores x 3 proveedores de probe_litellm_spec104.orig.py, mas los
# 11 de Gemini (SPEC-125 FR-010, formato de error de Google).

_RETRY_SHARED_HTTP_PAYLOADS: dict[str, tuple[int, dict[str, Any]]] = {
    "400_generic": (400, {"error": {"message": "bad param", "type": "invalid_request_error"}}),
    "401_auth": (401, {"error": {"message": "Invalid API key", "type": "authentication_error"}}),
    "403_perm": (403, {"error": {"message": "Forbidden", "type": "permission_error"}}),
    "404_not_found": (404, {"error": {"message": "Not found", "type": "not_found_error"}}),
    "408_timeout_http": (408, {"error": {"message": "Request timeout"}}),
    "409_conflict": (409, {"error": {"message": "Conflict"}}),
    "413_too_large": (413, {"error": {"message": "Request too large"}}),
    "422_unprocessable": (422, {"error": {"message": "Unprocessable"}}),
    "429_rate_limit": (
        429,
        {"error": {"message": "Rate limit exceeded", "type": "rate_limit_error"}},
    ),
    "500_internal": (500, {"error": {"message": "Internal server error", "type": "api_error"}}),
    "502_bad_gateway": (502, {"error": {"message": "Bad gateway"}}),
    "503_unavailable": (503, {"error": {"message": "Service unavailable"}}),
    "504_gw_timeout": (504, {"error": {"message": "Gateway timeout"}}),
    "529_overloaded": (
        529,
        {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}},
    ),
}

_RETRY_PROVIDER_400_PAYLOADS: dict[tuple[ProviderName, str], tuple[int, dict[str, Any]]] = {
    ("azure", "400_content_filter"): (
        400,
        {
            "error": {
                "message": (
                    "The response was filtered due to the prompt triggering Azure "
                    "OpenAI's content management policy."
                ),
                "code": "content_filter",
                "innererror": {"code": "ResponsibleAIPolicyViolation"},
            }
        },
    ),
    ("openai", "400_content_filter"): (
        400,
        {
            "error": {
                "message": "Your request was rejected as a result of our safety system.",
                "type": "invalid_request_error",
                "code": "content_policy_violation",
            }
        },
    ),
    ("anthropic", "400_content_filter"): (
        400,
        {
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "Output blocked by content filtering policy",
            },
        },
    ),
    ("azure", "400_context_window"): (
        400,
        {
            "error": {
                "message": "This model's maximum context length is 128000 tokens.",
                "type": "invalid_request_error",
                "code": "context_length_exceeded",
            }
        },
    ),
    ("openai", "400_context_window"): (
        400,
        {
            "error": {
                "message": "This model's maximum context length is 128000 tokens.",
                "type": "invalid_request_error",
                "code": "context_length_exceeded",
            }
        },
    ),
    ("anthropic", "400_context_window"): (
        400,
        {
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "message": "prompt is too long: 205000 tokens > 200000 maximum",
            },
        },
    ),
}

# Gemini (SPEC-125 FR-010): formato de error de Google. `200_prompt_bloqueado_sin_uso`
# es un 200 que LiteLLM 1.108.5 no logra parsear y convierte en error (D-042).
_RETRY_GEMINI_PAYLOADS: dict[str, tuple[int, dict[str, Any]]] = {
    "400_invalid_argument": (
        400,
        _gem_error(400, "INVALID_ARGUMENT", "Invalid value at 'generation_config'"),
    ),
    "400_api_key_invalid": (
        400,
        _gem_error(
            400,
            "INVALID_ARGUMENT",
            "API key not valid. Please pass a valid API key.",
            [
                {
                    "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                    "reason": "API_KEY_INVALID",
                    "domain": "googleapis.com",
                }
            ],
        ),
    ),
    "403_perm": (403, _gem_error(403, "PERMISSION_DENIED", "Permission denied")),
    "404_not_found": (
        404,
        _gem_error(404, "NOT_FOUND", "models/gemini-9 is not found for API version v1alpha"),
    ),
    "429_rate_limit": (
        429,
        _gem_error(
            429,
            "RESOURCE_EXHAUSTED",
            "You exceeded your current quota.",
            [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "17s"}],
        ),
    ),
    "500_internal": (500, _gem_error(500, "INTERNAL", "An internal error has occurred.")),
    "503_unavailable": (
        503,
        _gem_error(503, "UNAVAILABLE", "The model is overloaded. Please try again later."),
    ),
    "504_gw_timeout": (
        504,
        _gem_error(504, "DEADLINE_EXCEEDED", "Deadline expired before operation could complete."),
    ),
    "200_prompt_bloqueado_sin_uso": (
        200,
        {"promptFeedback": {"blockReason": "SAFETY"}, "modelVersion": "gemini-3.8-flash"},
    ),
}

_RETRY_TRANSPORT_ERRORS: dict[str, tuple[str, str]] = {
    "read_timeout": ("ReadTimeout", "timed out"),
    "connect_timeout": ("ConnectTimeout", "connect timed out"),
    "connect_error": ("ConnectError", "connection refused"),
    "remote_protocol_error": ("RemoteProtocolError", "peer closed"),
}

# Especificacion por (provider, slug):
#   (expected_exception, expected_status_code, returns_none, body_preserved,
#    body_code, exc_psf_innererror_code, spec104_class, calls_dict, d023_quirk)
_CALLS_1_1_4_4 = {"default": 1, "num_retries_0": 1, "num_retries_3": 4}
_CALLS_3_1_7_7 = {"default": 3, "num_retries_0": 1, "num_retries_3": 7}
# OpenAI 422: con drop_params=True devuelve None tras 2 intentos.
_CALLS_OPENAI_422 = {"default": 2, "num_retries_0": 2, "num_retries_3": 2}

_RETRY_SPECS: tuple[
    tuple[
        ProviderName,
        str,
        str | None,
        int | None,
        bool,
        bool | None,
        str | None,
        str | None,
        Spec104Class,
        dict[str, int],
        bool,
    ],
    ...,
] = (
    # --- Azure (20) ---
    (
        "azure",
        "400_generic",
        "BadRequestError",
        400,
        False,
        True,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "400_content_filter",
        "ContentPolicyViolationError",
        400,
        False,
        True,
        "content_filter",
        "ResponsibleAIPolicyViolation",
        "entrada",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "400_context_window",
        "ContextWindowExceededError",
        400,
        False,
        False,
        None,
        None,
        "entrada",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "401_auth",
        "AuthenticationError",
        401,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "403_perm",
        "APIError",
        403,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "404_not_found",
        "NotFoundError",
        404,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "408_timeout_http",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "409_conflict",
        "APIError",
        409,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "413_too_large",
        "APIError",
        413,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "422_unprocessable",
        "BadRequestError",
        422,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "azure",
        "429_rate_limit",
        "RateLimitError",
        429,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "500_internal",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "502_bad_gateway",
        "BadGatewayError",
        502,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "503_unavailable",
        "ServiceUnavailableError",
        503,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "504_gw_timeout",
        "Timeout",
        504,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "529_overloaded",
        "APIError",
        529,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "read_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "connect_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "connect_error",
        "APIConnectionError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "azure",
        "remote_protocol_error",
        "APIConnectionError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    # --- OpenAI (20) ---
    (
        "openai",
        "400_generic",
        "BadRequestError",
        400,
        False,
        True,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "openai",
        "400_content_filter",
        "BadRequestError",
        400,
        False,
        True,
        "content_policy_violation",
        None,
        "entrada",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "openai",
        "400_context_window",
        "ContextWindowExceededError",
        400,
        False,
        False,
        None,
        None,
        "entrada",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "openai",
        "401_auth",
        "AuthenticationError",
        401,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "openai",
        "403_perm",
        "APIError",
        403,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "openai",
        "404_not_found",
        "NotFoundError",
        404,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "openai",
        "408_timeout_http",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "409_conflict",
        "APIError",
        409,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    # En OpenAI el mensaje "Request too large" matchea RateLimitError en LiteLLM -> infraestructura
    (
        "openai",
        "413_too_large",
        "RateLimitError",
        429,
        False,
        True,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        True,
    ),
    # Comportamiento actual de LiteLLM 1.108.5, no deseado: ver D-023
    # (con drop_params=True devuelve None)
    (
        "openai",
        "422_unprocessable",
        None,
        None,
        True,
        None,
        None,
        None,
        "configuracion",
        _CALLS_OPENAI_422,
        True,
    ),
    (
        "openai",
        "429_rate_limit",
        "RateLimitError",
        429,
        False,
        True,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "500_internal",
        "InternalServerError",
        500,
        False,
        True,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "502_bad_gateway",
        "BadGatewayError",
        502,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "503_unavailable",
        "ServiceUnavailableError",
        503,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "504_gw_timeout",
        "Timeout",
        504,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "529_overloaded",
        "APIError",
        529,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "read_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "connect_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "connect_error",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    (
        "openai",
        "remote_protocol_error",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_3_1_7_7,
        True,
    ),
    # --- Anthropic (20) ---
    (
        "anthropic",
        "400_generic",
        "BadRequestError",
        400,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "400_content_filter",
        "ContentPolicyViolationError",
        400,
        False,
        False,
        None,
        None,
        "entrada",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "400_context_window",
        "ContextWindowExceededError",
        400,
        False,
        False,
        None,
        None,
        "entrada",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "401_auth",
        "AuthenticationError",
        401,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "403_perm",
        "PermissionDeniedError",
        403,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "404_not_found",
        "NotFoundError",
        404,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "408_timeout_http",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    # En Anthropic 409 llega como BadRequestError(status_code=409);
    # hereda de openai.APIError -> regla 2 (infraestructura)
    (
        "anthropic",
        "409_conflict",
        "BadRequestError",
        409,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    # Payload generico "Request too large" (sin "request_too_large") ->
    # BadRequestError -> configuracion
    (
        "anthropic",
        "413_too_large",
        "BadRequestError",
        400,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "422_unprocessable",
        "BadRequestError",
        422,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        True,
    ),
    (
        "anthropic",
        "429_rate_limit",
        "RateLimitError",
        429,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "500_internal",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "502_bad_gateway",
        "BadGatewayError",
        502,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "503_unavailable",
        "ServiceUnavailableError",
        503,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "504_gw_timeout",
        "Timeout",
        504,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "529_overloaded",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "read_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "connect_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "connect_error",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "anthropic",
        "remote_protocol_error",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    # --- Gemini (SPEC-125 FR-010) ---
    (
        "gemini",
        "400_invalid_argument",
        "BadRequestError",
        400,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "400_api_key_invalid",
        "AuthenticationError",
        401,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "403_perm",
        "BadRequestError",
        403,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "404_not_found",
        "NotFoundError",
        404,
        False,
        False,
        None,
        None,
        "configuracion",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "429_rate_limit",
        "RateLimitError",
        429,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "500_internal",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "503_unavailable",
        "InternalServerError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "504_gw_timeout",
        "Timeout",
        504,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "200_prompt_bloqueado_sin_uso",
        "APIConnectionError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "read_timeout",
        "Timeout",
        408,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
    (
        "gemini",
        "connect_error",
        "APIConnectionError",
        500,
        False,
        False,
        None,
        None,
        "infraestructura",
        _CALLS_1_1_4_4,
        False,
    ),
)


_RETRY_DEBT_IDS: dict[str, str] = {"gemini_retry_200_prompt_bloqueado_sin_uso": "D-042"}


def _build_retry_case(
    spec: tuple[
        ProviderName,
        str,
        str | None,
        int | None,
        bool,
        bool | None,
        str | None,
        str | None,
        Spec104Class,
        dict[str, int],
        bool,
    ],
) -> FailurePayloadCase:
    (
        provider,
        slug,
        exc_name,
        exc_status,
        returns_none,
        body_preserved,
        body_code,
        psf_inner_code,
        spec104_class,
        calls,
        d023_quirk,
    ) = spec
    case_id = f"{provider}_retry_{slug}"
    model = PROVIDER_KWARGS[provider]["model"]
    if slug in _RETRY_TRANSPORT_ERRORS:
        t_type, t_msg = _RETRY_TRANSPORT_ERRORS[slug]
        return FailurePayloadCase(
            id=case_id,
            table="retry",
            provider=provider,
            model=model,
            case_type="transport_error",
            transport_exc_type=t_type,
            transport_exc_message=t_msg,
            expected_exception=exc_name,
            expected_status_code=exc_status,
            returns_none=returns_none,
            expected_body_preserved=body_preserved,
            expected_body_code=body_code,
            expected_exc_psf_innererror_code=psf_inner_code,
            spec104_class=spec104_class,
            expected_http_calls=dict(calls),
            d023_quirk=d023_quirk,
        )
    if provider == "gemini":
        pair = _RETRY_GEMINI_PAYLOADS[slug]
    else:
        pair = _RETRY_PROVIDER_400_PAYLOADS.get((provider, slug))
    if pair is None:
        pair = _RETRY_SHARED_HTTP_PAYLOADS[slug]
    status_code, payload = pair
    return FailurePayloadCase(
        id=case_id,
        table="retry",
        provider=provider,
        model=model,
        case_type="http_error",
        status_code=status_code,
        headers=dict(JSON_HEADERS),
        body=payload,
        expected_exception=exc_name,
        expected_status_code=exc_status,
        returns_none=returns_none,
        expected_body_preserved=body_preserved,
        expected_body_code=body_code,
        expected_exc_psf_innererror_code=psf_inner_code,
        spec104_class=spec104_class,
        expected_http_calls=dict(calls),
        d023_quirk=d023_quirk,
        debt_id=_RETRY_DEBT_IDS.get(case_id),
    )


RETRY_CASES: tuple[FailurePayloadCase, ...] = tuple(_build_retry_case(s) for s in _RETRY_SPECS)

ALL_HTTP_200_CASES: tuple[FailurePayloadCase, ...] = (
    *HTTP_200_CASES,
    *(c for c in CONTEXT_WINDOW_CASES if c.case_type == "http_200"),
)

ALL_FAILURE_CASES: tuple[FailurePayloadCase, ...] = (
    *INPUT_FILTER_CASES,
    *CONTEXT_WINDOW_CASES,
    *HTTP_200_CASES,
    *RETRY_CASES,
)


# ---- SPEC-115 D16: 429 por proveedor (cabeceras y cuerpos de la "Verificacion empirica") ----

# Fecha HTTP de la cabecera `retry-after` del caso `openai_429_http_date`, y el
# "ahora" (pared) con el que esa fecha equivale a 30 s: 2015-10-21 07:28:00 UTC.
RATE_LIMIT_HTTP_DATE = "Wed, 21 Oct 2015 07:28:00 GMT"
RATE_LIMIT_HTTP_DATE_NOW = 1445412480.0 - 30.0


def _rate_limit_case(
    slug: str,
    provider: ProviderName,
    headers: dict[str, str],
    body: dict[str, Any],
    expected_retry_after: tuple[float, str] | None,
    expected_body_code: str | None = None,
    expected_body_preserved: bool | None = None,
) -> FailurePayloadCase:
    return FailurePayloadCase(
        id=slug,
        table="rate_limit",
        provider=provider,
        model=PROVIDER_KWARGS[provider]["model"],
        case_type="http_error",
        spec104_class="infraestructura",
        status_code=429,
        headers={**JSON_HEADERS, **headers},
        body=body,
        expected_exception="RateLimitError",
        expected_status_code=429,
        expected_body_code=expected_body_code,
        expected_body_preserved=expected_body_preserved,
        expected_retry_after=expected_retry_after,
    )


RATE_LIMIT_CASES: tuple[FailurePayloadCase, ...] = (
    _rate_limit_case(
        "azure_429_tpm",
        "azure",
        {"retry-after": "20", "x-ms-retry-after-ms": "19500"},
        {"error": {"code": "429", "message": "Requests exceeded token rate limit"}},
        (19.5, "x-ms-retry-after-ms"),
        expected_body_preserved=False,
    ),
    _rate_limit_case(
        "azure_429_retry_after_only",
        "azure",
        {"retry-after": "20"},
        {"error": {"code": "429", "message": "Requests exceeded token rate limit"}},
        (20.0, "retry-after"),
        expected_body_preserved=False,
    ),
    _rate_limit_case(
        "openai_429_tpm",
        "openai",
        {"retry-after": "2", "retry-after-ms": "1500"},
        {
            "error": {
                "message": "Rate limit reached for gpt-4o-mini on tokens per min (TPM)",
                "type": "tokens",
                "code": "rate_limit_exceeded",
            }
        },
        (1.5, "retry-after-ms"),
        expected_body_code="rate_limit_exceeded",
    ),
    _rate_limit_case(
        "openai_429_retry_after_only",
        "openai",
        {"retry-after": "2"},
        {"error": {"message": "Rate limit reached", "code": "rate_limit_exceeded"}},
        (2.0, "retry-after"),
        expected_body_code="rate_limit_exceeded",
    ),
    _rate_limit_case(
        "anthropic_429",
        "anthropic",
        {"retry-after": "7"},
        {"type": "error", "error": {"type": "rate_limit_error", "message": "Rate limit"}},
        (7.0, "retry-after"),
    ),
    _rate_limit_case(
        "anthropic_429_no_header",
        "anthropic",
        {},
        {"type": "error", "error": {"type": "rate_limit_error", "message": "Rate limit"}},
        None,
    ),
    _rate_limit_case(
        "openai_429_http_date",
        "openai",
        {"retry-after": RATE_LIMIT_HTTP_DATE},
        {"error": {"message": "Rate limit reached", "code": "rate_limit_exceeded"}},
        (30.0, "retry-after"),
        expected_body_code="rate_limit_exceeded",
    ),
    _rate_limit_case(
        "openai_429_insufficient_quota",
        "openai",
        {},
        {
            "error": {
                "message": "You exceeded your current quota, please check your plan",
                "type": "insufficient_quota",
                "code": "insufficient_quota",
            }
        },
        None,
        expected_body_code="insufficient_quota",
    ),
    # H1: en Azure el cuerpo no llega a `exc.body` (queda `None`).
    _rate_limit_case(
        "azure_429_insufficient_quota",
        "azure",
        {},
        {"error": {"code": "insufficient_quota", "message": "You exceeded your current quota"}},
        None,
        expected_body_preserved=False,
    ),
    _rate_limit_case(
        "openai_429_request_too_large",
        "openai",
        {},
        {
            "error": {
                "message": "Request too large for gpt-4o-mini on tokens per min (TPM)",
                "type": "tokens",
                "code": "rate_limit_exceeded",
            }
        },
        None,
        expected_body_code="rate_limit_exceeded",
    ),
    # SPEC-125 FR-010 y D-040: la espera viene en el cuerpo (`RetryInfo.retryDelay`), sin
    # cabecera; LiteLLM no la interpreta y el sistema usa el backoff sin cabecera.
    _rate_limit_case(
        "gemini_429_retry_info",
        "gemini",
        {},
        _gem_error(
            429,
            "RESOURCE_EXHAUSTED",
            "You exceeded your current quota.",
            [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "17s"}],
        ),
        None,
        expected_body_preserved=False,
    ),
)
