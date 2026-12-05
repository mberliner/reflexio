"""
Offline regression tests for LiteLLM request serialization (Anthropic, Azure OpenAI
and Gemini).

Verifies wire-level HTTP payloads and headers built by the pinned LiteLLM version
without making real network requests:
- Pinned LiteLLM version matches requirements.txt (SSOT).
- Anthropic Messages API headers (anthropic-version) and parameter pass-through
  (output_config.effort, reasoning_effort, thinking, api_version isolation).
- Anthropic support matrix (SPEC-103): models that preserve vs drop temperature.
- Azure OpenAI Chat Completions payloads (max_tokens vs max_completion_tokens,
  temperature, deployment routing, api-version) directly and through LLMConfig.
- Gemini via Google AI Studio (SPEC-125 FR-007, FR-009, FR-011, SC-001 at LiteLLM
  level): `thinkingConfig` passed intact, `temperature` passed as-is (the repo must
  omit it in 3+), `max_output_tokens`, host, key in header and `api_version`
  dropped, `response_format` translation. Model IDs: the SC-003 candidate list.
"""

import json
from importlib.metadata import version as pkg_version
from pathlib import Path
from unittest import mock

import litellm
import pytest

from shared.llm.config import LLMConfig
from tests.conftest import GEMINI_OK_BODY

EXPECTED_LITELLM_VERSION = "1.108.5"
EXPECTED_ANTHROPIC_VERSION_HEADER = "2023-06-01"

ANTHROPIC_TEMPERATURE_MATRIX: list[tuple[str, bool]] = [
    ("claude-haiku-4-5", True),
    ("claude-opus-4-5", True),
    ("claude-sonnet-4-6", True),
    ("claude-opus-4-6", True),
    ("claude-opus-4-7", False),
    ("claude-opus-4-8", False),
    ("claude-sonnet-5", False),
    ("claude-opus-5", False),
    ("claude-haiku-5-5", False),
    ("claude-sonnet-5-5", False),
    ("claude-opus-5-5", False),
    ("claude-fable-5", False),
    ("claude-fable-5-1", False),
    ("claude-fable-5-2", False),
]


@pytest.fixture(autouse=True)
def _reset_litellm_drop_params(monkeypatch):
    """Ensure global litellm.drop_params starts False and never leaks across tests."""
    monkeypatch.setattr(litellm, "drop_params", False)


# ==================== Version Pinning ====================


class TestLiteLLMPinnedVersion:
    def test_installed_version_matches_pinned_requirement(self):
        repo_root = Path(__file__).resolve().parents[1]
        req_lines = [
            line.strip()
            for line in (repo_root / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        assert f"litellm=={EXPECTED_LITELLM_VERSION}" in req_lines
        assert pkg_version("litellm") == EXPECTED_LITELLM_VERSION


# ==================== Anthropic Wire Contract (probe_litellm) ====================


class TestAnthropicWireContract:
    @pytest.mark.parametrize(
        "model",
        ["claude-haiku-4-5", "claude-sonnet-5-5", "claude-opus-5-5"],
    )
    def test_anthropic_version_header_and_azure_api_version_isolation(
        self, capture_anthropic_post, model
    ):
        response = litellm.completion(
            model=f"anthropic/{model}",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            drop_params=True,
            api_version="2024-02-15-preview",
        )

        assert response.choices[0].message.content == "ok"
        assert capture_anthropic_post["headers"].get("anthropic-version") == (
            EXPECTED_ANTHROPIC_VERSION_HEADER
        )
        assert "api_version" not in capture_anthropic_post["body"]

    @pytest.mark.parametrize("model", ["claude-sonnet-5-5", "claude-opus-5-5"])
    def test_claude_5_5_drops_temperature_with_drop_params(self, capture_anthropic_post, model):
        litellm.completion(
            model=f"anthropic/{model}",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            temperature=0.1,
            drop_params=True,
            api_version="2024-02-15-preview",
        )

        body = capture_anthropic_post["body"]
        assert "temperature" not in body
        assert body["max_tokens"] == 100

    def test_haiku_4_5_sends_temperature(self, capture_anthropic_post):
        litellm.completion(
            model="anthropic/claude-haiku-4-5",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            temperature=0.1,
            drop_params=True,
            api_version="2024-02-15-preview",
        )

        body = capture_anthropic_post["body"]
        assert body["temperature"] == 0.1
        assert body["max_tokens"] == 100

    def test_output_config_effort_passed_intact_without_thinking(self, capture_anthropic_post):
        litellm.completion(
            model="anthropic/claude-sonnet-5-5",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            drop_params=True,
            output_config={"effort": "low"},
        )

        body = capture_anthropic_post["body"]
        assert body["output_config"] == {"effort": "low"}
        assert "thinking" not in body

    def test_reasoning_effort_translates_to_adaptive_thinking_and_output_config(
        self, capture_anthropic_post
    ):
        litellm.completion(
            model="anthropic/claude-sonnet-5-5",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            drop_params=True,
            reasoning_effort="low",
        )

        body = capture_anthropic_post["body"]
        assert body["output_config"] == {"effort": "low"}
        assert body["thinking"] == {"type": "adaptive", "display": "summarized"}
        assert "budget_tokens" not in body["thinking"]

    def test_thinking_between_tools_passed_intact(self, capture_anthropic_post):
        litellm.completion(
            model="anthropic/claude-sonnet-5-5",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            drop_params=True,
            thinking={"type": "between_tools"},
        )

        body = capture_anthropic_post["body"]
        assert body["thinking"] == {"type": "between_tools"}
        assert "output_config" not in body


# ==================== Anthropic Matrix (probe_matrix) ====================


class TestAnthropicMatrixTemperatureContract:
    @pytest.mark.parametrize(("model", "expects_temperature"), ANTHROPIC_TEMPERATURE_MATRIX)
    def test_matrix_temperature_with_drop_params_true(
        self, capture_anthropic_post, model, expects_temperature
    ):
        litellm.completion(
            model=f"anthropic/{model}",
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            max_tokens=100,
            temperature=0.1,
            drop_params=True,
        )

        body = capture_anthropic_post["body"]
        assert body["model"] == model
        assert body["max_tokens"] == 100
        assert ("temperature" in body) is expects_temperature
        if expects_temperature:
            assert body["temperature"] == 0.1
        assert capture_anthropic_post["headers"].get("anthropic-version") == (
            EXPECTED_ANTHROPIC_VERSION_HEADER
        )

    @pytest.mark.parametrize(
        "model",
        [m for m, sends_temp in ANTHROPIC_TEMPERATURE_MATRIX if not sends_temp],
    )
    def test_matrix_non_temperature_models_reject_temperature_when_drop_params_false(
        self, capture_anthropic_post, model
    ):
        with pytest.raises(litellm.UnsupportedParamsError):
            litellm.completion(
                model=f"anthropic/{model}",
                messages=[{"role": "user", "content": "hi"}],
                api_key="x",
                max_tokens=100,
                temperature=0.1,
                drop_params=False,
            )


# ==================== Azure OpenAI Regression (probe_azure) ====================


class TestAzureOpenAIWireRegression:
    @pytest.mark.parametrize(
        ("model", "call_kwargs", "expected_fields", "absent_token_key"),
        [
            (
                "azure/gpt-4.1-mini",
                {"temperature": 0.1, "max_tokens": 100},
                {"model": "gpt-4.1-mini", "temperature": 0.1, "max_tokens": 100},
                "max_completion_tokens",
            ),
            (
                "azure/gpt-5.4-mini",
                {"temperature": 1.0, "max_tokens": 16000},
                {"model": "gpt-5.4-mini", "temperature": 1.0, "max_completion_tokens": 16000},
                "max_tokens",
            ),
            (
                "azure/gpt-4o",
                {"temperature": 0.7, "max_tokens": 2000},
                {"model": "gpt-4o", "temperature": 0.7, "max_tokens": 2000},
                "max_completion_tokens",
            ),
        ],
    )
    def test_azure_completion_wire_payload(
        self, capture_azure_post, model, call_kwargs, expected_fields, absent_token_key
    ):
        response = litellm.completion(
            model=model,
            messages=[{"role": "user", "content": "hi"}],
            api_key="x",
            api_base="https://x.openai.azure.com",
            api_version="2024-02-15-preview",
            drop_params=True,
            num_retries=0,
            **call_kwargs,
        )

        assert response.choices[0].message.content == "ok"
        assert capture_azure_post["path"] == "/chat/completions"
        assert capture_azure_post["query"].get("api-version") == "2024-02-15-preview"
        assert capture_azure_post["base_url"] == "https://x.openai.azure.com/openai/"

        body = capture_azure_post["body"]
        assert body["messages"] == [{"role": "user", "content": "hi"}]
        for key, value in expected_fields.items():
            assert body[key] == value
        assert absent_token_key not in body

    def test_azure_reasoning_model_through_llm_config(self, capture_azure_post):
        config = LLMConfig(
            model="azure/gpt-5.4-mini",
            api_key="x",
            api_base="https://x.openai.azure.com",
            api_version="2024-02-15-preview",
            temperature=0.1,
            max_tokens=400,
        )
        lm_fn = config.get_lm_function(role="task")
        with mock.patch("shared.llm.usage.record_usage"):
            result = lm_fn("hi")

        assert result == "ok"
        body = capture_azure_post["body"]
        assert body["model"] == "gpt-5.4-mini"
        assert body["temperature"] == 1.0
        assert body["max_completion_tokens"] == 16000
        assert "max_tokens" not in body


# ==================== Gemini Wire Contract (SPEC-125, fase 1) ====================

GEMINI_3_PLUS_IDS = [
    "gemini-4-carbon",
    "gemini-4-neon",
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]
GEMINI_2_5_IDS = ["gemini-2.5-flash-lite"]
GEMINI_HOST = "https://generativelanguage.googleapis.com/"


def _gemini_completion(model: str, **kwargs):
    return litellm.completion(
        model=f"gemini/{model}",
        messages=[{"role": "user", "content": "hi"}],
        api_key="fake-gemini-key",
        num_retries=0,
        **kwargs,
    )


class TestGeminiWireContract:
    @pytest.mark.parametrize("drop_params", [True, False])
    @pytest.mark.parametrize(
        ("model", "thinking_config"),
        [
            *[
                (m, {"thinkingLevel": "medium", "includeThoughts": False})
                for m in GEMINI_3_PLUS_IDS
            ],
            ("gemini-4-neon", {"thinkingLevel": "xhigh", "includeThoughts": False}),
            *[(m, {"thinkingBudget": 1024, "includeThoughts": False}) for m in GEMINI_2_5_IDS],
            *[(m, {"thinkingBudget": 0, "includeThoughts": False}) for m in GEMINI_2_5_IDS],
        ],
    )
    def test_thinking_config_passed_intact(
        self, capture_gemini_send, model, thinking_config, drop_params
    ):
        response = _gemini_completion(
            model, max_tokens=16000, drop_params=drop_params, thinkingConfig=thinking_config
        )

        assert response.choices[0].message.content == "ok"
        generation_config = capture_gemini_send.requests[0]["body"]["generationConfig"]
        assert generation_config["thinkingConfig"] == thinking_config
        assert generation_config["max_output_tokens"] == 16000
        assert "max_tokens" not in generation_config

    @pytest.mark.parametrize("model", GEMINI_3_PLUS_IDS + GEMINI_2_5_IDS)
    def test_temperature_sent_as_is_so_profile_must_omit_it(self, capture_gemini_send, model):
        # LiteLLM no la quita en 3+ ni con drop_params: omitirla es tarea del repo (FR-004).
        _gemini_completion(model, max_tokens=100, temperature=0.1, drop_params=True)

        assert capture_gemini_send.requests[0]["body"]["generationConfig"]["temperature"] == 0.1

    def test_no_thinking_config_unless_sent(self, capture_gemini_send):
        # Sin `thinkingConfig` ni `reasoning_effort`, LiteLLM no agrega nada (FR-007).
        _gemini_completion("gemini-3.8-flash", max_tokens=100, drop_params=True)

        assert "thinkingConfig" not in capture_gemini_send.requests[0]["body"]["generationConfig"]

    @pytest.mark.parametrize("model", GEMINI_3_PLUS_IDS + GEMINI_2_5_IDS)
    def test_host_key_header_and_api_version_dropped(self, capture_gemini_send, model):
        _gemini_completion(
            model, max_tokens=100, drop_params=True, api_version="2024-02-15-preview"
        )

        sent = capture_gemini_send.requests[0]
        assert sent["url"].startswith(GEMINI_HOST)
        assert sent["url"].endswith(f"/models/{model}:generateContent")
        assert sent["headers"]["x-goog-api-key"] == "fake-gemini-key"
        assert "fake-gemini-key" not in sent["url"]
        assert "api_version" not in json.dumps(sent["body"])
        assert "2024-02-15-preview" not in sent["url"]

    def test_response_format_json_schema_translated(self, capture_gemini_send):
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
            "additionalProperties": False,
        }
        _gemini_completion(
            "gemini-3.8-flash",
            max_tokens=100,
            drop_params=True,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "response", "schema": schema, "strict": True},
            },
        )

        generation_config = capture_gemini_send.requests[0]["body"]["generationConfig"]
        assert generation_config["response_mime_type"] == "application/json"
        assert generation_config["response_json_schema"] == schema

    def test_response_format_json_object_translated(self, capture_gemini_send):
        _gemini_completion(
            "gemini-3.8-flash",
            max_tokens=100,
            drop_params=True,
            response_format={"type": "json_object"},
        )

        generation_config = capture_gemini_send.requests[0]["body"]["generationConfig"]
        assert generation_config["response_mime_type"] == "application/json"
        assert "response_json_schema" not in generation_config


class TestGeminiModelMapAndDSPyPath:
    """
    Mapa de modelos que trae LiteLLM 1.108.5 y camino de DSPy con `JSONAdapter`
    (SPEC-125 FR-011, FR-018 y FR-019). El mapa incluido en el paquete no conoce la
    generacion 4: sin FR-019 su salida estructurada dependeria de bajar el mapa
    remoto. Si una version nueva de LiteLLM la incluye, este test falla y hay que
    revisar FR-019.
    """

    @staticmethod
    def _bundled_map() -> dict:
        from importlib.resources import files

        raw = files("litellm").joinpath("model_prices_and_context_window_backup.json")
        return json.loads(raw.read_bytes())

    @pytest.mark.parametrize("model", GEMINI_3_PLUS_IDS[3:] + GEMINI_2_5_IDS)
    def test_bundled_map_knows_gemini_2_5_and_3_x(self, model):
        entry = self._bundled_map()[f"gemini/{model}"]

        assert entry["supports_reasoning"] is True
        assert entry["supports_response_schema"] is True

    @pytest.mark.parametrize("model", GEMINI_3_PLUS_IDS[:3])
    def test_bundled_map_does_not_know_gemini_4(self, model):
        assert f"gemini/{model}" not in self._bundled_map()

    def test_json_adapter_sends_schema_for_known_model(self, capture_gemini_send):
        import dspy

        class QA(dspy.Signature):
            question: str = dspy.InputField()
            answer: str = dspy.OutputField()

        capture_gemini_send.response_body = {
            **GEMINI_OK_BODY,
            "candidates": [
                {
                    "content": {"parts": [{"text": '{"answer": "x"}'}], "role": "model"},
                    "finishReason": "STOP",
                    "index": 0,
                }
            ],
        }
        lm = LLMConfig(
            model="gemini/gemini-3.8-flash", api_key="fake-gemini-key", role="task", cache=False
        ).get_dspy_lm()
        with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
            assert dspy.Predict(QA)(question="q").answer == "x"

        generation_config = capture_gemini_send.requests[0]["body"]["generationConfig"]
        assert generation_config["response_mime_type"] == "application/json"
        assert generation_config["response_json_schema"]["required"] == ["answer"]

    def test_chat_adapter_fallback_to_json_adapter_builds_a_valid_gemini_request(
        self, capture_gemini_send, monkeypatch
    ):
        """
        SPEC-125 FR-011: ante una respuesta que `ChatAdapter` no parsea, DSPy repite
        con `JSONAdapter` y `response_format`; el segundo pedido sigue siendo valido
        para Gemini 3+ (esquema, `thinkingConfig`, sin `temperature`).
        """
        import dspy
        import httpx

        class QA(dspy.Signature):
            question: str = dspy.InputField()
            answer: str = dspy.OutputField()

        def _body(text: str) -> dict:
            candidate = {
                "content": {"parts": [{"text": text}], "role": "model"},
                "finishReason": "STOP",
                "index": 0,
            }
            return {**GEMINI_OK_BODY, "candidates": [candidate]}

        answers = iter([_body("sin campos de salida"), _body('{"answer": "x"}')])
        record_and_answer = httpx.Client.send  # el doble del fixture

        def send(self, request, *args, **kwargs):
            capture_gemini_send.response_body = next(answers)
            return record_and_answer(self, request, *args, **kwargs)

        monkeypatch.setattr(httpx.Client, "send", send)
        lm = LLMConfig(
            model="gemini/gemini-3.8-flash",
            api_key="fake-gemini-key",
            role="task",
            temperature=0.1,
            cache=False,
        ).get_dspy_lm()
        with dspy.context(lm=lm, adapter=dspy.ChatAdapter()):
            assert dspy.Predict(QA)(question="q").answer == "x"

        assert len(capture_gemini_send.requests) == 2
        first, second = (r["body"]["generationConfig"] for r in capture_gemini_send.requests)
        assert "response_json_schema" not in first
        assert second["response_mime_type"] == "application/json"
        assert second["response_json_schema"]["required"] == ["answer"]
        for generation_config in (first, second):
            assert "temperature" not in generation_config
            assert generation_config["thinkingConfig"] == {
                "thinkingLevel": "medium",
                "includeThoughts": False,
            }
            assert generation_config["max_output_tokens"] >= 16000
