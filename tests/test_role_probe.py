"""
SPEC-106 subfase 2a: sonda de conexion por el punto de llamada comun (FR-005, D5).

- La sonda (`LLMConfig.validate_connection`) pasa por `shared/llm/call.py`
  (`probe_completion`), con `num_retries=0` y una sola llamada HTTP, sin
  reintento propio.
- La falla se clasifica con las reglas de SPEC-104 (capa 1, sin leer el texto):
  401 y 404 son `configuracion`; 429 y timeout son `infraestructura`, y su
  mensaje no habla de credencial invalida.
- `LLMConnectionError` nombra rol, proveedor, modelo y la variable concreta del
  rol (`LLM_API_KEY_REFLECTION` cuando la credencial salio de ella).
- La sonda no registra uso ni fija el aborto del contador (no hay corrida).
- Una respuesta sin texto cuenta como conexion valida con `[WARN]`.
- SPEC-115 subfase 2a (FR-011, SC-009, D9, D22): ante un 429 la sonda espera
  segun FR-002 a FR-004 (aviso `INFO`, cuenta en `rate_limit_waits`), sin
  consultar el aborto ni el corte del contador; si el limite persiste o es no
  transitorio, `LLMConnectionError.rate_limited` y un mensaje con la causa que
  no senala la credencial. Las demas clases siguen sin reintento.

Sin red ni esperas reales: payloads de `tests/litellm_failure_payloads.py`
inyectados en `httpx.Client.send` (`intercept_httpx`), respuestas con el helper
de `tests/conftest.py` y el reloj simulado autouse (`fake_clock`, D15).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import replace
from typing import Any
from unittest import mock

import httpx
import litellm
import pytest

from shared.llm import LLMConfig, get_failure_tracker
from shared.llm.errors import LLMConnectionError
from shared.llm.failures import FailureClass, LLMCallFailure, LLMFailure
from shared.llm.usage import get_tracker as get_usage_tracker
from tests.conftest import FakeClock, make_completion_response, patch_litellm_completion
from tests.litellm_failure_payloads import (
    PROVIDER_KWARGS,
    RATE_LIMIT_CASES,
    RETRY_CASES,
    FailurePayloadCase,
    _oai_200_body,
)
from tests.test_litellm_failure_mapping import intercept_httpx

_CASES = {c.id: c for c in RETRY_CASES}
_RL = {c.id: c for c in RATE_LIMIT_CASES}

# (caso, clase esperada): 401 y 404 son configuracion; 5xx y timeout, infraestructura.
# El 429 ya no es "un intento": espera segun SPEC-115 FR-011 (TestProbeRateLimit).
CONFIG_CASES = ("azure_retry_401_auth", "anthropic_retry_401_auth", "azure_retry_404_not_found")
INFRA_CASES = ("azure_retry_500_internal", "anthropic_retry_read_timeout")

RATE_LIMIT_LOGGER = "shared.llm.rate_limit"


@pytest.fixture(autouse=True)
def _litellm_globals(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(litellm, "drop_params", False)
    monkeypatch.setattr(litellm, "num_retries", None)
    monkeypatch.setattr(litellm, "suppress_debug_info", True)
    yield


@pytest.fixture
def no_llm_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "LLM_MODEL_TASK",
        "LLM_MODEL_REFLECTION",
        "LLM_API_KEY",
        "LLM_API_BASE",
        "LLM_API_VERSION",
        "LLM_API_KEY_TASK",
        "LLM_API_BASE_TASK",
        "LLM_API_VERSION_TASK",
        "LLM_API_KEY_REFLECTION",
        "LLM_API_BASE_REFLECTION",
        "LLM_API_VERSION_REFLECTION",
        "LLM_ENV_FILE",
    ):
        monkeypatch.delenv(var, raising=False)


def _config_for(case: FailurePayloadCase, role: str = "task") -> LLMConfig:
    return LLMConfig(**PROVIDER_KWARGS[case.provider], role=role)


def _probe(cfg: LLMConfig, case: FailurePayloadCase) -> tuple[LLMConnectionError, int]:
    with intercept_httpx(case) as calls, pytest.raises(LLMConnectionError) as exc_info:
        cfg.validate_connection()
    return exc_info.value, len(calls)


def _azure_task_anthropic_reflection(monkeypatch: pytest.MonkeyPatch) -> LLMConfig:
    """Escenario 1 de la spec: tarea Azure con globales, profesor Claude con su clave."""
    monkeypatch.setenv("LLM_MODEL_TASK", "azure/gpt-4.1-mini")
    monkeypatch.setenv("LLM_API_KEY", "azure-global-key")
    monkeypatch.setenv("LLM_API_BASE", "https://fake.openai.azure.com")
    monkeypatch.setenv("LLM_MODEL_REFLECTION", "anthropic/claude-sonnet-5-5")
    monkeypatch.setenv("LLM_API_KEY_REFLECTION", "anthropic-role-key")
    return LLMConfig.from_env("reflection", load_env=False)


# ==================== Clasificacion por capa 1 ====================


class TestProbeClassification:
    @pytest.mark.parametrize("case_id", CONFIG_CASES)
    def test_credential_or_model_invalid_is_configuracion(self, case_id: str) -> None:
        case = _CASES[case_id]
        err, calls = _probe(_config_for(case), case)

        assert err.failure_class == "configuracion"
        assert calls == 1
        assert err.rate_limited is False
        assert err.role == "task"
        assert err.provider == case.provider
        assert err.model == case.model

    @pytest.mark.parametrize("case_id", INFRA_CASES)
    def test_server_error_or_timeout_is_infraestructura(self, case_id: str) -> None:
        case = _CASES[case_id]
        err, calls = _probe(_config_for(case), case)

        assert err.failure_class == "infraestructura"
        # Un intento: la sonda no reintenta (ni LiteLLM ni el reintento propio).
        assert calls == 1
        text = " ".join([err.message, *err.suggestions]).lower()
        assert "credential" not in text
        assert "credencial" not in text
        assert "api key" not in text

    def test_classification_does_not_depend_on_message_text(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Texto que la sonda vieja leia como "401": sin tipo de API es configuracion,
        # y un 429 real con texto de "Unauthorized" sigue siendo infraestructura.
        def fake(request, num_retries):
            raise litellm.RateLimitError(
                message="401 Unauthorized invalid api key",
                llm_provider="azure",
                model="gpt-4.1-mini",
            )

        patch_litellm_completion(monkeypatch, fake)
        cfg = LLMConfig(**PROVIDER_KWARGS["azure"], role="task")
        with pytest.raises(LLMConnectionError) as exc_info:
            cfg.validate_connection()

        assert exc_info.value.failure_class == "infraestructura"

    def test_none_response_is_configuracion(self, monkeypatch: pytest.MonkeyPatch) -> None:
        patch_litellm_completion(monkeypatch, lambda request, num_retries: None)
        cfg = LLMConfig(**PROVIDER_KWARGS["openai"], role="reflection")

        with pytest.raises(LLMConnectionError) as exc_info:
            cfg.validate_connection()

        assert exc_info.value.failure_class == "configuracion"
        assert exc_info.value.role == "reflection"

    def test_probe_completion_raises_llm_call_failure(self) -> None:
        from shared.llm.call import probe_completion

        case = _CASES["azure_retry_401_auth"]
        kwargs = _config_for(case).to_kwargs()

        with intercept_httpx(case), pytest.raises(LLMCallFailure) as exc_info:
            probe_completion(kwargs, "reflection")

        assert exc_info.value.failure.clase.value == "configuracion"
        assert exc_info.value.failure.rol == "reflection"


# ==================== Rol, proveedor, modelo y variable ====================


class TestProbeErrorNamesRole:
    def test_role_variable_when_credential_came_from_it(
        self, no_llm_env, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cfg = _azure_task_anthropic_reflection(monkeypatch)
        err, calls = _probe(cfg, _CASES["anthropic_retry_401_auth"])

        assert calls == 1
        assert err.role == "reflection"
        assert err.provider == "anthropic"
        assert err.model == "anthropic/claude-sonnet-5-5"
        assert err.variable == "LLM_API_KEY_REFLECTION"
        assert err.failure_class == "configuracion"
        text = str(err)
        assert "Role: reflection" in text
        assert "LLM_API_KEY_REFLECTION" in text
        # Nunca el valor de la credencial (ni la global ni la del rol).
        assert "anthropic-role-key" not in text
        assert "azure-global-key" not in text

    def test_global_variable_when_role_inherits(
        self, no_llm_env, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LLM_MODEL_TASK", "azure/gpt-4.1-mini")
        monkeypatch.setenv("LLM_MODEL_REFLECTION", "azure/gpt-4.1-mini")
        monkeypatch.setenv("LLM_API_KEY", "azure-global-key")
        monkeypatch.setenv("LLM_API_BASE", "https://fake.openai.azure.com")
        cfg = LLMConfig.from_env("reflection", load_env=False)

        err, _ = _probe(cfg, _CASES["azure_retry_401_auth"])

        assert err.role == "reflection"
        assert err.variable == "LLM_API_KEY"
        assert "azure-global-key" not in str(err)

    def test_suggestions_name_role_variables_not_generic(
        self, no_llm_env, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        cfg = _azure_task_anthropic_reflection(monkeypatch)
        err, _ = _probe(cfg, _CASES["anthropic_retry_401_auth"])

        joined = " ".join(err.suggestions)
        assert "LLM_API_KEY_REFLECTION" in joined
        assert "LLM_MODEL_REFLECTION" in joined
        assert "LLM_MODEL_*" not in joined

    def test_diagnostic_details_preserved(self) -> None:
        case = _CASES["azure_retry_401_auth"]
        err, _ = _probe(_config_for(case), case)

        assert err.extra_details["status_code"] == 401
        assert err.extra_details["error_type"] == "AuthenticationError"
        assert err.original_error


# ==================== Una llamada, sin uso ni aborto ====================


class TestProbeSideEffects:
    def test_one_call_with_num_retries_zero(self, monkeypatch: pytest.MonkeyPatch) -> None:
        requests: list[dict] = []

        def fake(request, num_retries):
            requests.append(request)
            return make_completion_response("OK")

        patch_litellm_completion(monkeypatch, fake)
        cfg = LLMConfig(**PROVIDER_KWARGS["azure"], role="task")

        assert cfg.validate_connection() is True
        assert len(requests) == 1
        assert requests[0]["num_retries"] == 0
        assert requests[0]["max_tokens"] == 5

    def test_success_does_not_record_usage(self, monkeypatch: pytest.MonkeyPatch) -> None:
        get_usage_tracker().reset()
        before = get_usage_tracker().snapshot()
        patch_litellm_completion(
            monkeypatch, lambda request, num_retries: make_completion_response("OK")
        )

        assert LLMConfig(**PROVIDER_KWARGS["openai"], role="task").validate_connection() is True
        assert get_usage_tracker().snapshot() == before

    def test_configuracion_does_not_abort_run(self) -> None:
        case = _CASES["azure_retry_401_auth"]
        _probe(_config_for(case), case)

        tracker = get_failure_tracker()
        assert not tracker.aborted
        tracker.check_abort()  # no lanza RunAborted

    @pytest.mark.parametrize(
        "case_id",
        ["azure_retry_500_internal", "azure_retry_503_unavailable", "anthropic_retry_read_timeout"],
    )
    def test_infraestructura_is_not_retried(self, case_id: str, fake_clock: FakeClock) -> None:
        # El reintento propio de infraestructura de la corrida no aplica a la sonda;
        # el 429 si espera (SPEC-115 FR-011), el resto sigue sin reintento.
        case = _CASES[case_id]
        err, calls = _probe(_config_for(case), case)

        assert calls == 1
        assert fake_clock.sleeps == []
        assert err.rate_limited is False
        assert not get_failure_tracker().aborted


# ==================== Respuesta sin texto ====================


class TestProbeEmptyResponse:
    @pytest.mark.parametrize("finish_reason", ["stop", "length", "content_filter"])
    def test_empty_text_is_valid_connection_with_warning(
        self,
        finish_reason: str,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        patch_litellm_completion(
            monkeypatch,
            lambda request, num_retries: make_completion_response(
                content="", finish_reason=finish_reason
            ),
        )
        cfg = LLMConfig(**PROVIDER_KWARGS["anthropic"], role="reflection")

        with caplog.at_level(logging.WARNING):
            assert cfg.validate_connection() is True

        warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
        assert any("[WARN]" in m and "reflection" in m for m in warnings), warnings
        assert not get_failure_tracker().aborted


# ==================== SPEC-115: la sonda espera ante 429 (FR-011, SC-009) ====================

_OK_BODY = _oai_200_body({"role": "assistant", "content": "OK"}, "stop")
_AZURE_429 = _RL["azure_429_retry_after_only"]


def _http_429(headers: dict[str, str]) -> tuple[int, dict[str, str], Any]:
    return 429, {"content-type": "application/json", **headers}, _AZURE_429.body


def _http_ok() -> tuple[int, dict[str, str], Any]:
    return 200, {"content-type": "application/json"}, _OK_BODY


def _probe_sequence(
    responses: list[tuple[int, dict[str, str], Any]],
) -> tuple[bool | LLMConnectionError, int]:
    """Sonda Azure con respuestas HTTP en secuencia (la ultima se repite)."""
    calls: list[str] = []

    def fake_send(self: httpx.Client, request: httpx.Request, *args: Any, **kw: Any):
        calls.append(str(request.url))
        status, headers, body = responses[min(len(calls) - 1, len(responses) - 1)]
        return httpx.Response(status, headers=headers, json=body, request=request)

    cfg = _config_for(_AZURE_429)
    with intercept_httpx(_AZURE_429), mock.patch.object(httpx.Client, "send", fake_send):
        try:
            return cfg.validate_connection(), len(calls)
        except LLMConnectionError as err:
            return err, len(calls)


def _wait_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    infos = [
        r.getMessage()
        for r in caplog.records
        if r.name == RATE_LIMIT_LOGGER and r.levelno == logging.INFO
    ]
    return [m for m in infos if " espera " in m]


def _waits(rol: str = "task") -> dict[str, Any]:
    return get_failure_tracker().snapshot()["rate_limit_waits"][rol]


def _no_credential_blame(err: LLMConnectionError) -> None:
    text = " ".join([err.message, *err.suggestions]).lower()
    for word in ("credential", "credencial", "api key", "api_key"):
        assert word not in text, text
    assert err.variable is None


class TestProbeRateLimit:
    def test_retry_after_then_ok_is_a_valid_connection_after_waiting(
        self, fake_clock: FakeClock, caplog: pytest.LogCaptureFixture
    ) -> None:
        caplog.set_level(logging.INFO, logger=RATE_LIMIT_LOGGER)
        get_usage_tracker().reset()
        before = get_usage_tracker().snapshot()

        out, calls = _probe_sequence([_http_429({"retry-after": "2"}), _http_ok()])

        assert out is True
        assert calls == 2
        assert fake_clock.total >= 2.0
        lines = _wait_lines(caplog)
        assert len(lines) == 1
        assert "rol=task" in lines[0]
        assert f"modelo={PROVIDER_KWARGS['azure']['model']}" in lines[0]
        # C5: las esperas de la sonda cuentan en rate_limit_waits; sin uso ni fallas.
        assert _waits()["waits"] == 1
        assert _waits()["seconds"] >= 2.0
        assert get_failure_tracker().snapshot()["counts"] == {}
        assert get_usage_tracker().snapshot() == before
        assert not get_failure_tracker().aborted

    def test_persistent_429_is_rate_limited_after_the_budget(
        self, fake_clock: FakeClock, caplog: pytest.LogCaptureFixture
    ) -> None:
        caplog.set_level(logging.INFO, logger=RATE_LIMIT_LOGGER)
        get_failure_tracker().configure(rate_limit_retries=2)

        err, calls = _probe(_config_for(_AZURE_429), _AZURE_429)

        assert err.rate_limited is True
        assert err.failure_class == "infraestructura"
        assert calls == 1 + 2
        assert len(_wait_lines(caplog)) == 2
        assert _waits()["waits"] == 2
        assert "limite de tasa" in err.message.lower()
        assert "persistente tras 2 esperas" in err.message
        _no_credential_blame(err)
        assert not get_failure_tracker().aborted

    def test_persistent_429_without_header_waits_at_most_the_cap(
        self, fake_clock: FakeClock
    ) -> None:
        case = _RL["anthropic_429_no_header"]
        err, calls = _probe(_config_for(case), case)

        assert err.rate_limited is True
        assert 1 < calls <= 1 + get_failure_tracker().rate_limit_retries
        assert fake_clock.total <= get_failure_tracker().rate_limit_max_wait + 1e-6
        # La sonda no consulta ni activa el corte de FR-013.
        assert _waits()["cortes"] == 0
        assert not get_failure_tracker().rate_limit_cut("task")

    def test_rate_limit_max_wait_zero_never_waits(self, fake_clock: FakeClock) -> None:
        get_failure_tracker().configure(rate_limit_max_wait=0)

        err, calls = _probe(_config_for(_AZURE_429), _AZURE_429)

        assert err.rate_limited is True
        assert calls == 1
        assert fake_clock.sleeps == []

    def test_retry_after_above_the_cap_fails_without_waiting(self, fake_clock: FakeClock) -> None:
        case = replace(_AZURE_429, headers={**_AZURE_429.headers, "retry-after": "3600"})
        err, calls = _probe(_config_for(case), case)

        assert calls == 1
        assert fake_clock.sleeps == []
        assert _waits()["waits"] == 0
        assert err.rate_limited is True
        assert "3600" in err.message
        _no_credential_blame(err)

    def test_insufficient_quota_fails_without_waiting_and_without_abort(
        self, fake_clock: FakeClock
    ) -> None:
        case = _RL["openai_429_insufficient_quota"]
        err, calls = _probe(_config_for(case), case)

        assert calls == 1
        assert fake_clock.sleeps == []
        assert err.rate_limited is True
        assert "insufficient_quota" in err.message
        _no_credential_blame(err)
        # La sonda MUST NOT fijar el aborto (no hay corrida), ni siquiera por C16.
        assert not get_failure_tracker().aborted
        get_failure_tracker().check_abort()

    def test_request_too_large_is_not_rate_limited(self, fake_clock: FakeClock) -> None:
        case = _RL["openai_429_request_too_large"]
        err, calls = _probe(_config_for(case), case)

        assert calls == 1
        assert fake_clock.sleeps == []
        assert err.rate_limited is False
        assert err.failure_class == "infraestructura"

    def test_probe_does_not_consult_the_abort_of_the_tracker(self, fake_clock: FakeClock) -> None:
        tracker = get_failure_tracker()
        tracker.abort(LLMFailure(FailureClass.configuracion, "judge", "AuthenticationError"), "x")

        out, calls = _probe_sequence([_http_429({"retry-after": "2"}), _http_ok()])

        assert out is True
        assert calls == 2
        assert fake_clock.total >= 2.0

    def test_probe_does_not_consult_the_cut_of_the_role(self, fake_clock: FakeClock) -> None:
        tracker = get_failure_tracker()
        assert tracker.activate_rate_limit_cut("task")

        out, calls = _probe_sequence([_http_429({"retry-after": "2"}), _http_ok()])

        assert out is True
        assert calls == 2
        assert fake_clock.total >= 2.0
        # Ni lo consulta ni lo levanta: el corte es de la corrida (FR-013).
        assert tracker.rate_limit_cut("task")

    def test_probe_completion_marks_es_limite_tasa(self, fake_clock: FakeClock) -> None:
        from shared.llm.call import probe_completion

        get_failure_tracker().configure(rate_limit_retries=1)
        kwargs = _config_for(_AZURE_429).to_kwargs()

        with intercept_httpx(_AZURE_429) as calls, pytest.raises(LLMCallFailure) as exc_info:
            probe_completion(kwargs, "judge")

        assert len(calls) == 2
        failure = exc_info.value.failure
        assert failure.es_limite_tasa is True
        assert failure.rol == "judge"
        assert _waits("judge")["waits"] == 1
