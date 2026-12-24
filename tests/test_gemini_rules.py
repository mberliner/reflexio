"""
Tests sin red de SPEC-125 fase 3: perfil Gemini (reglas por generacion y
excepciones) sobre los cuatro caminos de llamada.

Los pedidos HTTP se interceptan con `capture_gemini_send` (tests/conftest.py);
nunca se llama a la API. Reglas: specs/SPEC-125-proveedor-gemini.md; decisiones:
specs/plans/PLAN_SPEC-125_proveedor_gemini.md (D4 a D6).
"""

from __future__ import annotations

import json
import logging

import dspy
import litellm
import pytest
from dspy.lm15 import Config, Message, Request

from shared.llm.config import LLMConfig
from shared.llm.errors import LLMConfigError

REQUESTED_MAX_TOKENS = 100
REQUESTED_TEMPERATURE = 0.1
EFFORT_BUDGETS = {"low": 1024, "medium": 4096, "high": 8192}
ALL_EFFORTS = ("low", "medium", "high", "xhigh", "max")

# (ID sin prefijo, envia temperature, efforts aceptados)
GEN_2_5 = ("gemini-2.5-pro", True, ("low", "medium", "high"))
GEN_3 = ("gemini-3.8-flash", False, ("low", "medium", "high"))
GEN_3_PREVIEW = ("gemini-3.1-pro-preview", False, ("low", "medium", "high"))
GEN_4 = ("gemini-4-carbon", False, ("low", "medium", "high"))
NEON = ("gemini-4-neon", False, ("low", "medium", "high", "xhigh"))
HYDROGEN = ("gemini-4-hydrogen", False, ("low", "medium", "high", "xhigh"))
HELIUM = ("gemini-helium", False, ("low", "medium", "high", "xhigh"))
FLASH_25 = ("gemini-2.5-flash", True, ("low", "medium", "high"))
LITE_25 = ("gemini-2.5-flash-lite", True, ("low", "medium", "high"))

ACTIVE_BY_DEFAULT = [GEN_2_5, GEN_3, GEN_3_PREVIEW, GEN_4, NEON, HYDROGEN, HELIUM, FLASH_25]
ALL_RULE_MODELS = [*ACTIVE_BY_DEFAULT, LITE_25]
OUTSIDE_RULES = [
    "gemini-flash-latest",
    "gemini-helium-latest",
    "gemini-2.0-flash",
    "gemini-1.5-pro",
    "gemini-pro",
    "gemini-3.1-flash-lite-image",
    "gemini-helium-image",
    "gemini-2.5-flash-live",
    "gemini-3-flash-live-preview",
    "gemini-helium-live",
    "gemini-helium-live-preview",
    "gemini-2.5-flash-preview-tts",
    "gemini-helium-tts",
    "gemini-3-flash-audio",
    "gemini-helium-audio",
    "Gemini-3.8-Flash",
    "Gemini-Helium",
]


def _level(effort: str) -> dict:
    return {"thinkingLevel": effort, "includeThoughts": False}


def _budget(effort: str) -> dict:
    return {"thinkingBudget": EFFORT_BUDGETS[effort], "includeThoughts": False}


def _expected_config(model: str, effort: str) -> dict:
    return _budget(effort) if model.startswith("gemini-2.5") else _level(effort)


def _cfg(model: str, **kwargs) -> LLMConfig:
    params = {
        "model": f"gemini/{model}",
        "api_key": "fake-gemini-key",
        "temperature": REQUESTED_TEMPERATURE,
        "max_tokens": REQUESTED_MAX_TOKENS,
        "role": "task",
        "effort": None,
        "thinking": "default",
        "cache": False,
    }
    params.update(kwargs)
    return LLMConfig(**params)


@pytest.fixture(autouse=True)
def _no_usage_and_drop_params(monkeypatch):
    monkeypatch.setattr(litellm, "drop_params", False)
    monkeypatch.setattr("shared.llm.usage.record_usage", lambda *a, **kw: None)


@pytest.fixture
def gemini_env(monkeypatch):
    for var in (
        "LLM_API_BASE",
        "LLM_API_VERSION",
        "LLM_CACHE",
        "LLM_EFFORT_TASK",
        "LLM_EFFORT_REFLECTION",
        "LLM_THINKING_TASK",
        "LLM_THINKING_REFLECTION",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LLM_API_KEY", "fake-gemini-key")

    def _set(task: str, reflection: str | None = None) -> None:
        monkeypatch.setenv("LLM_MODEL_TASK", f"gemini/{task}")
        monkeypatch.setenv("LLM_MODEL_REFLECTION", f"gemini/{reflection or task}")

    return _set


def _generation_config(capture) -> dict:
    return capture.requests[-1]["body"]["generationConfig"]


def _assert_wire(capture, model: str) -> dict:
    sent = capture.requests[-1]
    assert sent["url"].endswith(f"/models/{model}:generateContent")
    assert "api_version" not in json.dumps(sent["body"])
    return sent["body"]["generationConfig"]


# ==================== SC-001: get_lm_function ====================


class TestGetLmFunction:
    @pytest.mark.parametrize(("model", "sends_temp", "efforts"), ACTIVE_BY_DEFAULT)
    def test_defaults_send_medium_and_raise_max_tokens(
        self, capture_gemini_send, model, sends_temp, efforts
    ):
        assert _cfg(model).get_lm_function(role="task")("hi") == "ok"

        generation = _assert_wire(capture_gemini_send, model)
        assert generation["thinkingConfig"] == _expected_config(model, "medium")
        assert ("temperature" in generation) is sends_temp
        assert generation["max_output_tokens"] >= 16000

    @pytest.mark.parametrize(("model", "sends_temp", "efforts"), ALL_RULE_MODELS)
    def test_every_valid_effort_is_translated(
        self, capture_gemini_send, model, sends_temp, efforts
    ):
        for effort in efforts:
            _cfg(model, effort=effort).get_lm_function(role="task")("hi")
            generation = _generation_config(capture_gemini_send)
            if effort == "xhigh":
                assert generation["thinkingConfig"] == _level("xhigh")
            else:
                assert generation["thinkingConfig"] == _expected_config(model, effort)
            assert generation["max_output_tokens"] >= 16000
            assert ("temperature" in generation) is sends_temp

    @pytest.mark.parametrize(("model", "sends_temp", "efforts"), [FLASH_25])
    def test_2_5_flash_off_sends_zero_budget(self, capture_gemini_send, model, sends_temp, efforts):
        _cfg(model, thinking="off").get_lm_function(role="task")("hi")

        generation = _assert_wire(capture_gemini_send, model)
        assert generation["thinkingConfig"] == {"thinkingBudget": 0, "includeThoughts": False}
        assert generation["temperature"] == REQUESTED_TEMPERATURE
        assert generation["max_output_tokens"] == REQUESTED_MAX_TOKENS

    def test_2_5_flash_lite_default_is_off_and_sends_nothing(self, capture_gemini_send):
        _cfg("gemini-2.5-flash-lite").get_lm_function(role="task")("hi")

        generation = _assert_wire(capture_gemini_send, "gemini-2.5-flash-lite")
        assert "thinkingConfig" not in generation
        assert generation["temperature"] == REQUESTED_TEMPERATURE
        assert generation["max_output_tokens"] == REQUESTED_MAX_TOKENS

    def test_2_5_flash_lite_off_is_noop(self, capture_gemini_send):
        _cfg("gemini-2.5-flash-lite", thinking="off").get_lm_function(role="task")("hi")

        generation = _generation_config(capture_gemini_send)
        assert "thinkingConfig" not in generation
        assert generation["max_output_tokens"] == REQUESTED_MAX_TOKENS

    def test_2_5_flash_lite_with_effort_turns_reasoning_on(self, capture_gemini_send):
        _cfg("gemini-2.5-flash-lite", effort="low").get_lm_function(role="task")("hi")

        generation = _generation_config(capture_gemini_send)
        assert generation["thinkingConfig"] == _budget("low")
        assert generation["max_output_tokens"] >= 16000

    def test_never_sends_reasoning_effort_or_thinking(self, capture_gemini_send):
        _cfg("gemini-3.8-flash", effort="high").get_lm_function(role="task")("hi")

        body = capture_gemini_send.requests[0]["body"]
        assert "reasoning_effort" not in json.dumps(body)
        assert "thinking" not in body
        assert body["generationConfig"]["thinkingConfig"] == _level("high")

    def test_thoughts_never_become_response_text(self, capture_gemini_send):
        # FR-007: includeThoughts false; un resumen de pensamiento no es texto de respuesta.
        _cfg("gemini-3.8-flash").get_lm_function(role="task")("hi")

        assert _generation_config(capture_gemini_send)["thinkingConfig"]["includeThoughts"] is False

    def test_connection_defaults(self, capture_gemini_send):
        _cfg("gemini-3.8-flash", api_version="2024-02-15-preview").get_lm_function()("hi")

        sent = capture_gemini_send.requests[0]
        assert sent["url"].startswith("https://generativelanguage.googleapis.com/")
        assert "2024-02-15-preview" not in sent["url"]
        assert "api_version" not in json.dumps(sent["body"])


# ==================== SC-001: call_llm ====================


class TestCallLlm:
    @pytest.mark.parametrize(("model", "sends_temp", "efforts"), [GEN_2_5, GEN_3, NEON, HELIUM])
    def test_overrides_then_constraints(
        self, capture_gemini_send, gemini_env, model, sends_temp, efforts
    ):
        from gepa_standalone.core.llm_factory import call_llm

        gemini_env(model)
        assert call_llm("hi", temperature=REQUESTED_TEMPERATURE, max_tokens=50) == "ok"

        generation = _assert_wire(capture_gemini_send, model)
        assert ("temperature" in generation) is sends_temp
        assert generation["thinkingConfig"] == _expected_config(model, "medium")
        assert generation["max_output_tokens"] == 16000

    def test_reads_effort_from_env(self, capture_gemini_send, gemini_env, monkeypatch):
        from gepa_standalone.core.llm_factory import call_llm

        gemini_env("gemini-4-hydrogen")
        monkeypatch.setenv("LLM_EFFORT_TASK", " XHIGH ")
        call_llm("hi")

        assert _generation_config(capture_gemini_send)["thinkingConfig"] == _level("xhigh")

    def test_off_in_flash_2_5_keeps_requested_tokens(
        self, capture_gemini_send, gemini_env, monkeypatch
    ):
        from gepa_standalone.core.llm_factory import call_llm

        gemini_env("gemini-2.5-flash")
        monkeypatch.setenv("LLM_THINKING_TASK", "off")
        call_llm("hi", max_tokens=50)

        generation = _generation_config(capture_gemini_send)
        assert generation["thinkingConfig"] == {"thinkingBudget": 0, "includeThoughts": False}
        assert generation["max_output_tokens"] == 50


# ==================== SC-001: SimpleRAGAdapter._complete ====================


class TestSimpleRagAdapter:
    def test_task_and_judge_share_constraints(self, capture_gemini_send, gemini_env, monkeypatch):
        from gepa_standalone.adapters.simple_rag_adapter import SimpleRAGAdapter

        gemini_env("gemini-2.5-flash-lite", reflection="gemini-4-hydrogen")
        monkeypatch.setenv("LLM_EFFORT_REFLECTION", "xhigh")
        adapter = SimpleRAGAdapter(
            LLMConfig.from_env("reflection"),
            temperature=REQUESTED_TEMPERATURE,
            task_config=LLMConfig.from_env("task"),
        )
        messages = [{"role": "user", "content": "hi"}]

        adapter._complete(messages, max_tokens=400)
        task = _assert_wire(capture_gemini_send, "gemini-2.5-flash-lite")
        assert task["temperature"] == REQUESTED_TEMPERATURE
        assert task["max_output_tokens"] == 400
        assert "thinkingConfig" not in task

        adapter._complete(messages, max_tokens=200, is_judge=True)
        judge = _assert_wire(capture_gemini_send, "gemini-4-hydrogen")
        assert "temperature" not in judge
        assert judge["thinkingConfig"] == _level("xhigh")
        assert judge["max_output_tokens"] >= 16000


# ==================== SC-001: get_dspy_lm con dspy.Predict ====================


class _QA(dspy.Signature):
    question: str = dspy.InputField()
    answer: str = dspy.OutputField()


_CHAT_ADAPTER_TEXT = "[[ ## answer ## ]]\nx\n\n[[ ## completed ## ]]"


def _predict(capture, config: LLMConfig, n: int | None = None) -> None:
    capture.response_body = _ok_body(_CHAT_ADAPTER_TEXT)
    lm = config.get_dspy_lm()
    with dspy.context(lm=lm):
        dspy.Predict(_QA, **({} if n is None else {"n": n}))(question="q")


class TestDspyPredict:
    @pytest.mark.parametrize(("model", "sends_temp", "efforts"), [GEN_2_5, GEN_3, HYDROGEN, HELIUM])
    def test_predict_follows_rules(self, capture_gemini_send, model, sends_temp, efforts):
        _predict(capture_gemini_send, _cfg(model))

        generation = _assert_wire(capture_gemini_send, model)
        assert ("temperature" in generation) is sends_temp
        assert generation["thinkingConfig"] == _expected_config(model, "medium")
        assert generation["max_output_tokens"] >= 16000

    def test_lite_2_5_predict_sends_no_thinking(self, capture_gemini_send):
        _predict(capture_gemini_send, _cfg("gemini-2.5-flash-lite"))

        generation = _generation_config(capture_gemini_send)
        assert "thinkingConfig" not in generation
        assert generation["max_output_tokens"] == REQUESTED_MAX_TOKENS

    def test_n_greater_than_one_does_not_reintroduce_temperature_in_3_plus(
        self, capture_gemini_send
    ):
        # D5: dspy.Predict con n > 1 fija temperature=0.7 por llamada.
        _predict(capture_gemini_send, _cfg("gemini-3.8-flash"), n=2)

        assert capture_gemini_send.requests
        assert all(
            "temperature" not in r["body"]["generationConfig"] for r in capture_gemini_send.requests
        )

    def test_n_greater_than_one_keeps_temperature_in_2_5(self, capture_gemini_send):
        _predict(capture_gemini_send, _cfg("gemini-2.5-pro"), n=2)

        assert capture_gemini_send.requests[0]["body"]["generationConfig"]["temperature"] == 0.7


def _ok_body(text: str) -> dict:
    from tests.conftest import GEMINI_OK_BODY

    return {
        **GEMINI_OK_BODY,
        "candidates": [
            {
                "content": {"parts": [{"text": text}], "role": "model"},
                "finishReason": "STOP",
                "index": 0,
            }
        ],
    }


# ==================== SC-001 (D5): Request del engine ====================


def _request(model: str, **config) -> Request:
    return Request(model=model, messages=(Message.user("hola"),), config=Config(**config))


class TestEngineRequest:
    def test_request_to_3_plus_omits_temperature_and_raises_tokens(self, capture_gemini_send):
        lm = _cfg("gemini-3.8-flash").get_dspy_lm()
        _, kwargs = lm.engine.request_kwargs(
            _request("gemini-3.8-flash", temperature=0.5, max_tokens=100)
        )

        assert "temperature" not in kwargs
        assert kwargs["max_tokens"] >= 16000
        assert kwargs["thinkingConfig"] == _level("medium")
        assert kwargs["model"] == "gemini/gemini-3.8-flash"

    def test_request_to_2_5_with_reasoning_keeps_temperature_and_raises_tokens(
        self, capture_gemini_send
    ):
        lm = _cfg("gemini-2.5-pro").get_dspy_lm()
        _, kwargs = lm.engine.request_kwargs(
            _request("gemini-2.5-pro", temperature=0.5, max_tokens=100)
        )

        assert kwargs["temperature"] == 0.5
        assert kwargs["max_tokens"] >= 16000

    def test_request_with_reasoning_off_keeps_requested_tokens(self, capture_gemini_send):
        lm = _cfg("gemini-2.5-flash", thinking="off").get_dspy_lm()
        _, kwargs = lm.engine.request_kwargs(
            _request("gemini-2.5-flash", temperature=0.5, max_tokens=100)
        )

        assert kwargs["max_tokens"] == 100
        assert kwargs["temperature"] == 0.5

    def test_request_sends_through_wire(self, capture_gemini_send):
        lm = _cfg("gemini-3.8-flash").get_dspy_lm()
        lm.engine.complete(_request("gemini-3.8-flash", temperature=0.5, max_tokens=100))

        generation = _generation_config(capture_gemini_send)
        assert "temperature" not in generation
        assert generation["max_output_tokens"] >= 16000

    @pytest.mark.parametrize(
        "model", ["anthropic/claude-sonnet-4-6", "azure/gpt-4.1-mini", "gpt-4o-mini"]
    )
    def test_other_providers_keep_request_params_unchanged(self, model):
        from shared.llm.providers import profile_for

        merged = profile_for(model).request_params(
            model, {"temperature": 0.1, "max_tokens": 5}, {"temperature": 0.7}
        )

        assert merged == {"temperature": 0.7, "max_tokens": 5}


# ==================== SC-001 (FR-019): salida estructurada ====================


class TestStructuredOutput:
    @pytest.mark.parametrize("model", ["gemini-3.8-flash", "gemini-4-carbon"])
    def test_json_adapter_same_mechanism_without_litellm_queries(
        self, capture_gemini_send, monkeypatch, model
    ):
        def _fail(*args, **kwargs):
            raise AssertionError("las capacidades salen del perfil, no de LiteLLM")

        monkeypatch.setattr(litellm, "supports_response_schema", _fail)
        monkeypatch.setattr(litellm, "supports_reasoning", _fail)
        capture_gemini_send.response_body = _ok_body('{"answer": "x"}')
        lm = _cfg(model).get_dspy_lm()
        with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
            assert dspy.Predict(_QA)(question="q").answer == "x"

        generation = _generation_config(capture_gemini_send)
        assert "temperature" not in generation
        assert generation["response_mime_type"] == "application/json"
        assert generation["response_json_schema"]["required"] == ["answer"]

    def test_json_adapter_named_model_builds_valid_request_without_litellm_queries(
        self, capture_gemini_send, monkeypatch
    ):
        """En LiteLLM 1.108.5, `supports_response_json_schema` exige digito de
        generacion (D-049): para `gemini-helium` envia `response_mime_type=application/json`
        e inyecta el esquema en `contents` (o `response_json_schema` si LiteLLM se actualiza),
        sin consultar el mapa remoto y sin enviar `temperature`."""

        def _fail(*args, **kwargs):
            raise AssertionError("las capacidades salen del perfil, no de LiteLLM")

        monkeypatch.setattr(litellm, "supports_response_schema", _fail)
        monkeypatch.setattr(litellm, "supports_reasoning", _fail)
        capture_gemini_send.response_body = _ok_body('{"answer": "x"}')
        lm = _cfg("gemini-helium", temperature=0.1, effort="low").get_dspy_lm()
        with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
            assert dspy.Predict(_QA)(question="q").answer == "x"

        sent_body = capture_gemini_send.requests[-1]["body"]
        generation = sent_body["generationConfig"]
        assert "temperature" not in generation
        assert generation["response_mime_type"] == "application/json"
        assert generation["thinkingConfig"] == _level("low")
        has_native = generation.get("response_json_schema", {}).get("required") == ["answer"]
        has_prompt_schema = "Use this JSON schema:" in json.dumps(sent_body["contents"])
        assert has_native or has_prompt_schema

    def test_capabilities_by_generation(self):
        from shared.llm.providers import profile_for

        caps_3 = profile_for("gemini/gemini-3.8-flash").engine_capabilities(
            "gemini/gemini-3.8-flash"
        )
        caps_25 = profile_for("gemini/gemini-2.5-pro").engine_capabilities("gemini/gemini-2.5-pro")

        assert caps_3 is not None and caps_25 is not None
        assert caps_3.supports_response_schema and caps_3.supports_reasoning
        assert "temperature" not in caps_3.supported_params
        assert "temperature" in caps_25.supported_params
        assert {"max_tokens", "stop", "top_p", "seed", "response_format"} <= caps_3.supported_params

    @pytest.mark.parametrize("model", ["gemini-flash-latest", "gemini-2.0-flash"])
    def test_outside_rules_defines_nothing(self, model):
        from shared.llm.providers import profile_for

        assert profile_for(f"gemini/{model}").engine_capabilities(f"gemini/{model}") is None


# ==================== SC-002: combinaciones invalidas ====================


def _assert_invalid(config: LLMConfig, parameter: str, *fragments: str, accepted=None) -> None:
    with pytest.raises(LLMConfigError) as validating:
        config._check_params()
    with pytest.raises(LLMConfigError) as applying:
        config.apply_constraints({"model": config.model})
    for error in (validating.value, applying.value):
        assert config.model in str(error)
        assert error.parameter == parameter
        for fragment in fragments:
            assert fragment in str(error)
        if accepted is not None:
            assert list(error.accepted) == accepted


class TestInvalidCombinations:
    @pytest.mark.parametrize(
        ("model", "effort"),
        [
            ("gemini-3.8-flash", "xhigh"),
            ("gemini-4-carbon", "xhigh"),
            ("gemini-2.5-pro", "xhigh"),
            ("gemini-2.5-flash-lite", "xhigh"),
            ("gemini-3.1-pro-preview", "max"),
            ("gemini-4-neon", "max"),
            ("gemini-4-hydrogen", "max"),
            ("gemini-helium", "max"),
            ("gemini-2.5-flash", "max"),
        ],
    )
    def test_effort_not_accepted(self, model, effort) -> None:
        accepted = (
            ["low", "medium", "high", "xhigh"]
            if model in ("gemini-4-neon", "gemini-4-hydrogen", "gemini-helium")
            else ["low", "medium", "high"]
        )
        _assert_invalid(
            _cfg(model, effort=effort),
            "LLM_EFFORT_TASK",
            f"{effort!r} is not accepted by gemini/{model}",
            "Accepted: " + ", ".join(accepted),
            accepted=accepted,
        )

    @pytest.mark.parametrize(
        "model", ["gemini-2.5-pro", "gemini-3.8-flash", "gemini-4-neon", "gemini-helium"]
    )
    def test_off_not_supported(self, model) -> None:
        _assert_invalid(
            _cfg(model, thinking="off"),
            "LLM_THINKING_TASK",
            "reasoning cannot be turned off",
            accepted=["default"],
        )

    @pytest.mark.parametrize("model", ["gemini-2.5-flash", "gemini-2.5-flash-lite"])
    def test_off_with_effort(self, model) -> None:
        _assert_invalid(
            _cfg(model, thinking="off", effort="low"),
            "LLM_EFFORT_TASK",
            "effort is not sent with reasoning off",
        )

    def test_names_role_env_variable(self) -> None:
        config = _cfg("gemini-3.8-flash", effort="max", role="reflection")
        config.env_role = "judge"

        with pytest.raises(LLMConfigError) as error:
            config._check_params()
        assert error.value.parameter == "LLM_EFFORT_JUDGE"

    def test_vocabulary_checked_first(self) -> None:
        with pytest.raises(LLMConfigError) as error:
            _cfg("gemini-3.8-flash", effort="ultra")._check_params()
        assert "is not valid" in str(error.value)

    def test_outside_rules_accepts_anything_in_vocabulary(self) -> None:
        for model in ("gemini-flash-latest", "gemini-2.0-flash"):
            _cfg(model, effort="max", thinking="off")._check_params()

    def test_invalid_combination_never_reaches_the_wire(self, capture_gemini_send) -> None:
        with pytest.raises(LLMConfigError):
            _cfg("gemini-3.8-flash", effort="xhigh").get_lm_function(role="task")("hi")
        with pytest.raises(LLMConfigError):
            _cfg("gemini-2.5-pro", thinking="off").get_dspy_lm()

        assert capture_gemini_send.requests == []


# ==================== FR-003: fuera de las reglas y alias ====================


def _gemini_warnings(caplog, config: LLMConfig) -> list[str]:
    with caplog.at_level(logging.WARNING):
        config._warn_once()
        config._warn_once()
    return [r.getMessage() for r in caplog.records if config.model in r.getMessage()]


class TestOutsideRules:
    @pytest.mark.parametrize("model", OUTSIDE_RULES)
    def test_sent_without_restrictions_and_with_warning_once(
        self, capture_gemini_send, caplog, model
    ):
        config = _cfg(model, effort="high")
        warnings = _gemini_warnings(caplog, config)
        config.get_lm_function(role="task")("hi")

        assert len(warnings) == 1
        assert "outside the SPEC-125 Gemini rules" in warnings[0]
        assert "LLM_EFFORT_TASK" in warnings[0] and "LLM_THINKING_TASK" in warnings[0]
        generation = _generation_config(capture_gemini_send)
        assert "thinkingConfig" not in generation
        assert generation["temperature"] == REQUESTED_TEMPERATURE
        assert generation["max_output_tokens"] == REQUESTED_MAX_TOKENS

    def test_moving_alias_says_not_reproducible(self, caplog):
        warnings = _gemini_warnings(caplog, _cfg("gemini-flash-latest"))

        assert len(warnings) == 1
        assert "not reproducible" in warnings[0]

    def test_other_outside_rules_do_not_claim_moving_alias(self, caplog):
        warnings = _gemini_warnings(caplog, _cfg("gemini-2.0-flash"))

        assert "not reproducible" not in warnings[0]

    def test_inside_rules_has_no_warning(self, caplog):
        assert _gemini_warnings(caplog, _cfg("gemini-3.8-flash")) == []

    def test_preview_inside_rules_gets_3_plus(self, capture_gemini_send):
        _cfg("gemini-3.1-pro-preview").get_lm_function(role="task")("hi")

        generation = _generation_config(capture_gemini_send)
        assert generation["thinkingConfig"] == _level("medium")
        assert "temperature" not in generation

    def test_outside_rules_dspy_path_is_unrestricted(self, capture_gemini_send):
        lm = _cfg("gemini-flash-latest").get_dspy_lm()
        lm.engine.complete(_request("gemini-flash-latest", temperature=0.5, max_tokens=100))

        generation = _generation_config(capture_gemini_send)
        assert generation["temperature"] == 0.5
        assert generation["max_output_tokens"] == 100
        assert "thinkingConfig" not in generation


# ==================== Escenarios de la spec (sin FR-009) ====================


class TestScenarios:
    def test_scenario_1_gemini_3_5_flash_defaults(self, capture_gemini_send):
        config = _cfg("gemini-3.5-flash", temperature=0.1, max_tokens=500)
        effective = config.effective_params()
        text = config.describe()

        assert effective["temperature"] is None and effective["temperature_omitted"] is True
        assert effective["thinking_param"] == _level("medium")
        assert effective["max_tokens"] >= 16000
        assert "temperature: not sent" in text
        assert "(requested)" in text

    def test_scenario_2_2_5_flash_off(self, capture_gemini_send):
        config = _cfg("gemini-2.5-flash", thinking="off", max_tokens=500)
        effective = config.effective_params()

        assert effective["thinking_param"] == {"thinkingBudget": 0, "includeThoughts": False}
        assert effective["temperature"] == REQUESTED_TEMPERATURE
        assert effective["max_tokens"] == 500
        assert effective["effort"] is None
        assert effective["thinking"] == "off"

    def test_scenario_3_lite_with_low_effort(self):
        effective = _cfg("gemini-2.5-flash-lite", effort="low").effective_params()

        assert effective["thinking_param"] == {"thinkingBudget": 1024, "includeThoughts": False}
        assert effective["max_tokens"] >= 16000
        assert effective["thinking"] == "adaptive"

    def test_scenario_4_pro_off_fails(self):
        _assert_invalid(
            _cfg("gemini-2.5-pro", thinking="off"), "LLM_THINKING_TASK", "cannot be turned off"
        )

    def test_scenario_5_max_lists_accepted(self):
        _assert_invalid(
            _cfg("gemini-3.1-pro-preview", effort="max", role="reflection"),
            "LLM_EFFORT_REFLECTION",
            "Accepted: low, medium, high",
        )

    def test_scenario_6_latest_warns_and_sends_no_thinking_config(
        self, capture_gemini_send, caplog
    ):
        config = _cfg("gemini-flash-latest")
        warnings = _gemini_warnings(caplog, config)
        config.get_lm_function(role="task")("hi")

        assert "not reproducible" in warnings[0]
        assert "thinkingConfig" not in _generation_config(capture_gemini_send)


# ==================== FR-012: registro ====================


class TestEffectiveParams:
    @pytest.mark.parametrize(("model", "sends_temp", "efforts"), ACTIVE_BY_DEFAULT)
    def test_active_reasoning(self, model, sends_temp, efforts):
        effective = _cfg(model).effective_params()

        assert effective["provider"] == "gemini"
        assert effective["effort"] == "medium"
        assert effective["thinking"] == "adaptive"
        assert effective["thinking_param"] == _expected_config(model, "medium")
        assert effective["endpoint_host"] == "generativelanguage.googleapis.com"

    def test_off_registers_off_and_no_effort(self):
        effective = _cfg("gemini-2.5-flash", thinking="off").effective_params()

        assert (effective["effort"], effective["thinking"]) == (None, "off")
        assert effective["thinking_param"] == {"thinkingBudget": 0, "includeThoughts": False}

    def test_off_by_default_registers_off_without_param(self):
        effective = _cfg("gemini-2.5-flash-lite").effective_params()

        assert (effective["effort"], effective["thinking"]) == (None, "off")
        assert effective["thinking_param"] is None

    def test_outside_rules_registers_unknown(self):
        effective = _cfg("gemini-flash-latest").effective_params()

        assert effective["provider"] == "gemini"
        assert (effective["effort"], effective["thinking"], effective["thinking_param"]) == (
            None,
            None,
            None,
        )

    def test_describe_reports_omitted_temperature_and_raised_tokens(self):
        text = _cfg("gemini-3.8-flash", max_tokens=500).describe()

        assert "temperature: not sent (0.1 in config is ignored)" in text
        assert "effort:      medium (default)" in text
        assert "thinking:    adaptive" in text
        assert "500 (requested) -> 16000" in text

    def test_describe_does_not_tag_gemini_as_reasoning_model(self):
        assert "[reasoning model]" not in _cfg("gemini-3.8-flash").describe()

    def test_effective_params_matches_wire(self, capture_gemini_send):
        config = _cfg("gemini-4-neon", effort="xhigh")
        effective = config.effective_params(max_tokens=300)
        config.get_lm_function(role="task")("hi")

        assert (
            _generation_config(capture_gemini_send)["thinkingConfig"] == effective["thinking_param"]
        )


# ==================== Propiedades del perfil ====================


class TestProfileProperties:
    def test_apply_constraints_is_idempotent(self):
        for model, _, _ in ALL_RULE_MODELS:
            for thinking in ("default", "off"):
                config = _cfg(model, thinking=thinking)
                if thinking == "off" and model not in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
                    continue
                once = config.apply_constraints(config._base_kwargs())
                assert config.apply_constraints(once) == once

    def test_does_not_mutate_input(self):
        kwargs = _cfg("gemini-3.8-flash")._base_kwargs()
        snapshot = dict(kwargs)

        _cfg("gemini-3.8-flash").apply_constraints(kwargs)

        assert kwargs == snapshot

    def test_registered_for_price_normalization(self):
        from shared.llm.providers import normalize_model_id

        assert normalize_model_id("gemini/gemini-3.8-flash") == "gemini-3.8-flash"

    def test_not_a_reasoning_model_in_openai_sense(self):
        assert _cfg("gemini-3.8-flash").is_reasoning_model is False

    def test_dspy_max_tokens_param(self):
        from shared.llm.providers import profile_for

        assert profile_for("gemini/gemini-3.8-flash").dspy_max_tokens_param("x") == "max_tokens"


# ================== SPEC-125 iteracion 6: modelos nombrados (`gemini-helium`) ==================


class TestGeminiHeliumNamedModel:
    """Blindaje de `gemini-helium` en `_NAMED_MODELS` (FR-003, D4, hallazgo S1b)."""

    def test_temperature_never_sent_across_all_four_http_paths(
        self, capture_gemini_send, gemini_env, monkeypatch
    ):
        """Ningun camino HTTP envia `temperature` aunque la config o DSPy la fijen."""
        from gepa_standalone.adapters.simple_rag_adapter import SimpleRAGAdapter
        from gepa_standalone.core.llm_factory import call_llm

        # 1) get_lm_function
        _cfg("gemini-helium", temperature=0.1, effort="low").get_lm_function(role="task")("hi")
        g1 = _assert_wire(capture_gemini_send, "gemini-helium")
        assert "temperature" not in g1
        assert g1["thinkingConfig"] == _level("low")
        assert g1["max_output_tokens"] >= 16000

        # 2) call_llm con override explicito de temperature
        gemini_env("gemini-helium")
        monkeypatch.setenv("LLM_EFFORT_TASK", "xhigh")
        call_llm("hi", temperature=0.3, max_tokens=50)
        g2 = _assert_wire(capture_gemini_send, "gemini-helium")
        assert "temperature" not in g2
        assert g2["thinkingConfig"] == _level("xhigh")
        assert g2["max_output_tokens"] >= 16000

        # 3) SimpleRAGAdapter._complete (task y judge) con temperature en el adapter
        gemini_env("gemini-helium", reflection="gemini-helium")
        monkeypatch.setenv("LLM_EFFORT_TASK", "low")
        monkeypatch.setenv("LLM_EFFORT_REFLECTION", "medium")
        adapter = SimpleRAGAdapter(
            LLMConfig.from_env("reflection"),
            temperature=0.2,
            task_config=LLMConfig.from_env("task"),
        )
        adapter._complete([{"role": "user", "content": "hi"}], max_tokens=400)
        g3_task = _assert_wire(capture_gemini_send, "gemini-helium")
        assert "temperature" not in g3_task
        assert g3_task["thinkingConfig"] == _level("low")
        adapter._complete([{"role": "user", "content": "hi"}], max_tokens=200, is_judge=True)
        g3_judge = _assert_wire(capture_gemini_send, "gemini-helium")
        assert "temperature" not in g3_judge
        assert g3_judge["thinkingConfig"] == _level("medium")

        # 4) DSPy Predict con n=2 (fija temperature=0.7 por llamada) y JSONAdapter
        before_predict = len(capture_gemini_send.requests)
        _predict(capture_gemini_send, _cfg("gemini-helium", temperature=0.1, effort="high"), n=2)
        predict_reqs = capture_gemini_send.requests[before_predict:]
        assert predict_reqs
        for req in predict_reqs:
            assert "temperature" not in req["body"]["generationConfig"]
            assert req["body"]["generationConfig"]["thinkingConfig"] == _level("high")

        capture_gemini_send.response_body = _ok_body('{"answer": "x"}')
        lm = _cfg("gemini-helium", temperature=0.1, effort="low").get_dspy_lm()
        with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
            assert dspy.Predict(_QA)(question="q").answer == "x"
        g4_json = _generation_config(capture_gemini_send)
        assert "temperature" not in g4_json
        assert g4_json["response_mime_type"] == "application/json"

    def test_max_rejected_by_validate_params_even_if_server_accepts_enum(self):
        """`max` no esta documentado por Google para `gemini-helium`: debe rechazarse."""
        from shared.llm.providers import profile_for

        profile = profile_for("gemini/gemini-helium")
        with pytest.raises(LLMConfigError) as exc:
            profile.validate_params(
                "gemini/gemini-helium",
                "task",
                "max",
                "default",
                "LLM_EFFORT_TASK",
                "LLM_THINKING_TASK",
            )
        assert exc.value.parameter == "LLM_EFFORT_TASK"
        assert list(exc.value.accepted) == ["low", "medium", "high", "xhigh"]

    def test_helium_latest_and_excluded_variants_stay_outside_rules(
        self, capture_gemini_send, caplog
    ):
        from shared.llm.providers import profile_for

        latest_cfg = _cfg("gemini-helium-latest")
        warnings = _gemini_warnings(caplog, latest_cfg)
        assert "not reproducible" in warnings[0]
        assert (
            profile_for("gemini/gemini-helium-latest").engine_capabilities(
                "gemini/gemini-helium-latest"
            )
            is None
        )

        for variant in (
            "gemini-helium-live",
            "gemini-helium-live-preview",
            "gemini-helium-image",
            "gemini-helium-tts",
            "gemini-helium-audio",
        ):
            assert profile_for(f"gemini/{variant}").accepts_effort(f"gemini/{variant}") is False
