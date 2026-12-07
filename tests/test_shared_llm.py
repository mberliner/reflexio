"""
Tests for shared/llm/ module.

Covers errors.py (LLMConnectionError) and config.py (LLMConfig).
"""

from unittest.mock import MagicMock

import litellm
import pytest

from shared.llm.config import (
    ANTHROPIC_FAMILIES,
    LLMConfig,
    effective_reasoning,
    resolve_anthropic_family,
)
from shared.llm.errors import LLMConnectionError

# ==================== LLMConnectionError ====================


class TestLLMConnectionError:
    def test_minimal_creation(self):
        err = LLMConnectionError(
            message="test error",
            provider="azure",
            model="azure/gpt-4",
        )
        assert err.message == "test error"
        assert err.provider == "azure"
        assert err.model == "azure/gpt-4"

    def test_full_creation(self):
        err = LLMConnectionError(
            message="full error",
            provider="openai",
            model="openai/gpt-4",
            endpoint="https://api.example.com",
            api_version="2024-01-01",
            original_error="Connection refused",
            extra_details={"status_code": 500},
            suggestions=["Check endpoint", "Retry later"],
        )
        assert err.endpoint == "https://api.example.com"
        assert err.api_version == "2024-01-01"
        assert err.original_error == "Connection refused"
        assert err.extra_details == {"status_code": 500}
        assert len(err.suggestions) == 2

    def test_format_error_contains_header(self):
        err = LLMConnectionError(message="x", provider="azure", model="m")
        formatted = err.format_error()
        assert "LLM CONNECTION ERROR" in formatted
        assert "=" * 60 in formatted
        assert "Provider: azure" in formatted
        assert "Model: m" in formatted

    def test_format_error_includes_endpoint_when_set(self):
        err = LLMConnectionError(
            message="x",
            provider="azure",
            model="m",
            endpoint="https://ep.com",
            api_version="v1",
        )
        formatted = err.format_error()
        assert "Endpoint: https://ep.com" in formatted
        assert "API Version: v1" in formatted

    def test_format_error_excludes_endpoint_when_none(self):
        err = LLMConnectionError(message="x", provider="p", model="m")
        formatted = err.format_error()
        assert "Endpoint:" not in formatted
        assert "API Version:" not in formatted

    def test_format_error_filters_none_extra_details(self):
        err = LLMConnectionError(
            message="x",
            provider="p",
            model="m",
            extra_details={"valid": "yes", "empty": "", "none_val": None},
        )
        formatted = err.format_error()
        assert "valid: yes" in formatted
        details_section = formatted.split("Details:")[1].split("=")[0]
        assert "empty" not in details_section
        assert "none_val" not in formatted

    def test_str_equals_format_error(self):
        err = LLMConnectionError(message="test", provider="p", model="m")
        assert str(err) == err.format_error()


# ==================== LLMConfig Basics ====================


class TestLLMConfigBasics:
    def test_defaults(self):
        config = LLMConfig(model="azure/gpt-4")
        assert config.api_version == "2024-02-15-preview"
        assert config.temperature == 0.7
        assert config.max_tokens == 1000
        assert config.cache is False
        assert config.timeout == 600.0

    def test_explicit_params(self):
        config = LLMConfig(
            model="openai/gpt-4",
            api_key="key123",
            api_base="https://api.openai.com",
            api_version="2024-01-01",
            temperature=0.0,
            max_tokens=500,
            cache=True,
        )
        assert config.model == "openai/gpt-4"
        assert config.api_key == "key123"
        assert config.temperature == 0.0
        assert config.cache is True


# ==================== LLMConfig.from_env ====================


class TestLLMConfigFromEnv:
    def test_reads_model_task(self, mock_env):
        config = LLMConfig.from_env("task")
        assert config.model == "azure/gpt-4.1-mini"
        assert config.api_key == "test-key-123"
        assert config.api_base == "https://test.openai.azure.com/"

    def test_reads_different_model(self, mock_env, monkeypatch):
        monkeypatch.setenv("LLM_MODEL_REFLECTION", "azure/gpt-4o")
        config = LLMConfig.from_env("reflection")
        assert config.model == "azure/gpt-4o"

    def test_overrides_priority(self, mock_env):
        config = LLMConfig.from_env("task", temperature=0.0, max_tokens=50)
        assert config.temperature == 0.0
        assert config.max_tokens == 50

    def test_reads_max_tokens_per_role_and_records_env_source(self, mock_env, monkeypatch):
        monkeypatch.setenv("LLM_MODEL_REFLECTION", "azure/gpt-4o")
        monkeypatch.setenv("LLM_MAX_TOKENS_REFLECTION", "65536")
        task = LLMConfig.from_env("task")
        reflection = LLMConfig.from_env("reflection")
        assert task.max_tokens == 1000
        assert "max_tokens" not in task.env_sources
        assert reflection.max_tokens == 65536
        assert reflection.env_sources["max_tokens"] == "LLM_MAX_TOKENS_REFLECTION"

    @pytest.mark.parametrize("raw", ["", "   "])
    def test_max_tokens_env_empty_is_unset(self, mock_env, monkeypatch, raw):
        monkeypatch.setenv("LLM_MAX_TOKENS_TASK", raw)
        config = LLMConfig.from_env("task", max_tokens=4000)
        assert config.max_tokens == 4000
        assert "max_tokens" not in config.env_sources

    def test_max_tokens_env_wins_over_from_env_override(self, mock_env, monkeypatch):
        monkeypatch.setenv("LLM_MODEL_REFLECTION", "azure/gpt-4o")
        monkeypatch.setenv("LLM_MAX_TOKENS_REFLECTION", "32000")
        config = LLMConfig.from_env("reflection", temperature=0.2, max_tokens=2000)
        assert config.temperature == 0.2
        assert config.max_tokens == 32000
        assert config.env_sources["max_tokens"] == "LLM_MAX_TOKENS_REFLECTION"

    @pytest.mark.parametrize("bad", ["0", "-5", "abc", "16.5", "16_000", "true"])
    def test_max_tokens_env_invalid_raises_config_error(self, mock_env, monkeypatch, bad):
        from shared.llm.errors import LLMConfigError

        monkeypatch.setenv("LLM_MODEL_REFLECTION", "gemini/gemini-4-carbon")
        monkeypatch.setenv("LLM_MAX_TOKENS_REFLECTION", bad)
        with pytest.raises(LLMConfigError) as exc_info:
            LLMConfig.from_env("reflection")
        assert exc_info.value.parameter == "LLM_MAX_TOKENS_REFLECTION"
        assert "LLM_MAX_TOKENS_REFLECTION" in str(exc_info.value)

    def test_max_tokens_env_preserves_reasoning_floor_and_higher_values(
        self, mock_env, monkeypatch
    ):
        monkeypatch.setenv("LLM_MODEL_REFLECTION", "gemini/gemini-4-carbon")
        monkeypatch.setenv("LLM_API_KEY_REFLECTION", "gem-key")
        monkeypatch.setenv("LLM_MAX_TOKENS_REFLECTION", "4000")
        low_eff = LLMConfig.from_env("reflection").effective_params()
        assert low_eff["max_tokens_requested"] == 4000
        assert low_eff["max_tokens"] == 16000

        monkeypatch.setenv("LLM_MAX_TOKENS_REFLECTION", "65536")
        high_eff = LLMConfig.from_env("reflection").effective_params()
        assert high_eff["max_tokens_requested"] == 65536
        assert high_eff["max_tokens"] == 65536

    @pytest.mark.parametrize("env_val", ["true", "True", "TRUE"])
    def test_cache_parsing_true(self, mock_env, monkeypatch, env_val):
        monkeypatch.setenv("LLM_CACHE", env_val)
        config = LLMConfig.from_env("task")
        assert config.cache is True

    def test_cache_parsing_false(self, mock_env, monkeypatch):
        monkeypatch.setenv("LLM_CACHE", "false")
        config = LLMConfig.from_env("task")
        assert config.cache is False

    def test_defaults_without_env(self, clear_env):
        # D12: el modelo no tiene default; lo rechaza validate().
        config = LLMConfig.from_env("task", load_env=False)
        assert config.model == ""
        assert config.api_key is None

    def test_timeout_default(self, mock_env):
        config = LLMConfig.from_env("task")
        assert config.timeout == 600.0

    def test_timeout_custom(self, mock_env, monkeypatch):
        monkeypatch.setenv("LLM_TIMEOUT", "120")
        config = LLMConfig.from_env("task")
        assert config.timeout == 120.0

    def test_timeout_zero_means_none(self, mock_env, monkeypatch):
        monkeypatch.setenv("LLM_TIMEOUT", "0")
        config = LLMConfig.from_env("task")
        assert config.timeout is None

    def test_env_file_override_loads_when_no_api_key(self, clear_env, monkeypatch, tmp_path):
        # Sin API key en el entorno y con LLM_ENV_FILE apuntando a un .env explicito,
        # from_env carga ESE archivo (override sin nombres de subproyecto).
        monkeypatch.chdir(tmp_path)  # cwd sin .env: aisla del repo
        env = tmp_path / "custom.env"
        env.write_text(
            "LLM_API_KEY=key-from-file\nLLM_MODEL_TASK=azure/gpt-5-mini\n", encoding="utf-8"
        )
        monkeypatch.setenv("LLM_ENV_FILE", str(env))
        config = LLMConfig.from_env("task")
        assert config.api_key == "key-from-file"
        assert config.model == "azure/gpt-5-mini"

    def test_process_env_wins_over_env_file(self, clear_env, monkeypatch, tmp_path):
        # Lo ya presente en el entorno (proceso/CI) gana sobre el .env (override=False).
        monkeypatch.chdir(tmp_path)
        env = tmp_path / "custom.env"
        env.write_text("LLM_API_KEY=from-file\nLLM_MODEL_TASK=azure/from-file\n", encoding="utf-8")
        monkeypatch.setenv("LLM_ENV_FILE", str(env))
        monkeypatch.setenv("LLM_API_KEY", "from-process")
        monkeypatch.setenv("LLM_MODEL_TASK", "azure/from-process")
        config = LLMConfig.from_env("task")
        assert config.api_key == "from-process"
        assert config.model == "azure/from-process"

    def test_no_subproject_fallback(self, clear_env, monkeypatch, tmp_path):
        # Sin API key, sin LLM_ENV_FILE y con un cwd sin .env, from_env NO inventa
        # credenciales buscando subproyectos por nombre (el viejo fallback hardcodeado
        # que cargaba el .env equivocado).
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("LLM_ENV_FILE", raising=False)
        config = LLMConfig.from_env("task")
        assert config.api_key is None


# ==================== LLMConfig.to_kwargs ====================


class TestLLMConfigToKwargs:
    def test_includes_required_fields(self):
        config = LLMConfig(
            model="azure/gpt-4",
            api_key="key",
            api_base="https://base.com",
            api_version="v1",
        )
        kwargs = config.to_kwargs()
        assert kwargs["model"] == "azure/gpt-4"
        assert kwargs["temperature"] == 0.7
        assert kwargs["max_tokens"] == 1000
        assert kwargs["api_key"] == "key"
        assert kwargs["api_base"] == "https://base.com"

    def test_excludes_cache_and_none_fields(self):
        config = LLMConfig(model="openai/gpt-4")
        kwargs = config.to_kwargs()
        assert "cache" not in kwargs
        assert "api_key" not in kwargs
        assert "api_base" not in kwargs

    def test_includes_timeout_when_set(self):
        config = LLMConfig(model="openai/gpt-4", timeout=120.0)
        assert config.to_kwargs()["timeout"] == 120.0

    def test_excludes_timeout_when_none(self):
        config = LLMConfig(model="openai/gpt-4", timeout=None)
        assert "timeout" not in config.to_kwargs()


# ==================== Reasoning model detection ====================


class TestReasoningModelDetection:
    @pytest.mark.parametrize(
        "model",
        [
            "azure/gpt-5",
            "azure/gpt-5-mini",
            "openai/gpt-5-nano",
            "azure/gpt-5.4",  # version menor con punto
            "azure/gpt-5.4-mini",  # modelo activo del proyecto (gpt-5.4-mini)
            "o1",
            "o3-mini",
        ],
    )
    def test_reasoning_models_detected(self, model):
        assert LLMConfig(model=model).is_reasoning_model is True

    @pytest.mark.parametrize(
        "model",
        ["azure/gpt-4.1-mini", "azure/gpt-4o", "openai/gpt-4", "azure/gpt-5-chat"],
    )
    def test_non_reasoning_models_not_detected(self, model):
        assert LLMConfig(model=model).is_reasoning_model is False

    def test_reasoning_forces_temperature_one(self):
        # gpt-5.4-mini con temperature de config 0.1 -> overridden a 1.0 (litellm lo exige).
        config = LLMConfig(model="azure/gpt-5.4-mini", temperature=0.1, max_tokens=4000)
        kwargs = config.to_kwargs()
        assert kwargs["temperature"] == 1.0
        assert kwargs["max_tokens"] >= 16000


# ==================== LLMConfig.validate ====================


class TestLLMConfigValidate:
    def test_passes_with_complete_config(self):
        config = LLMConfig(
            model="azure/gpt-4",
            api_key="key",
            api_base="https://base.com",
        )
        config.validate()

    def test_fails_without_api_key(self):
        config = LLMConfig(model="azure/gpt-4")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate()
        assert "LLM_API_KEY" in str(exc_info.value)

    def test_azure_fails_without_api_base(self):
        config = LLMConfig(model="azure/gpt-4", api_key="key")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate()
        assert "LLM_API_BASE" in str(exc_info.value)

    def test_openai_passes_without_api_base(self):
        config = LLMConfig(model="openai/gpt-4", api_key="key")
        config.validate()


# ==================== LLMConfig.get_dspy_lm ====================


class TestLLMConfigGetDspyLM:
    def test_creates_dspy_lm(self):
        import dspy

        config = LLMConfig(
            model="azure/gpt-4",
            api_key="key",
            api_base="https://base.com",
        )
        lm = config.get_dspy_lm()

        assert isinstance(lm, dspy.LM)
        assert lm.model == "azure/gpt-4"
        assert lm.engine.params["api_base"] == "https://base.com"
        assert lm.engine.role == "task"
        # SPEC-105 FR-002: el engine es dueno de la conexion; dspy no reintenta.
        assert "api_base" not in lm.kwargs
        assert lm.num_retries == 0

    def test_cache_is_rejected(self):
        """SPEC-105: el LM propio no usa la cache de DSPy; activarla falla al armarlo."""
        from shared.llm.errors import LLMConfigError

        with pytest.raises(LLMConfigError, match="cache"):
            LLMConfig(model="azure/gpt-4", cache=True).get_dspy_lm()

    def test_cache_off_keeps_dspy_cache_off(self):
        assert LLMConfig(model="azure/gpt-4").get_dspy_lm().cache is False

    def test_role_passed_to_dspy(self):
        config = LLMConfig(model="azure/gpt-4", role="reflection")
        assert config.get_dspy_lm().engine.role == "reflection"


# ==================== LLMConfig.get_lm_function ====================


class TestLLMConfigGetLMFunction:
    def test_returns_callable(self, mock_litellm):
        config = LLMConfig(model="azure/gpt-4")
        fn = config.get_lm_function()
        assert callable(fn)

    def test_callable_invokes_litellm(self, mock_litellm):
        config = LLMConfig(model="azure/gpt-4")
        fn = config.get_lm_function()
        result = fn("Hello")

        assert result == "OK"
        mock_litellm.assert_called_once()
        call_kwargs = mock_litellm.call_args
        assert call_kwargs[1]["model"] == "azure/gpt-4"
        assert call_kwargs[1]["messages"] == [{"role": "user", "content": "Hello"}]


# ==================== LLMConfig.validate_connection ====================


class TestLLMConfigValidateConnection:
    def test_success(self, mock_litellm):
        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        assert config.validate_connection() is True

    # SPEC-106 D5: la clase sale de la capa 1 de SPEC-104 (tipo de excepcion), no
    # de subcadenas del mensaje.

    def test_error_401(self, monkeypatch):
        exc = litellm.AuthenticationError(
            message="Invalid API key", llm_provider="azure", model="gpt-4"
        )
        monkeypatch.setattr("litellm.completion", MagicMock(side_effect=exc))

        config = LLMConfig(model="azure/gpt-4", api_key="bad", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        assert exc_info.value.failure_class == "configuracion"
        assert "credential" in exc_info.value.message

    def test_error_404(self, monkeypatch):
        exc = litellm.NotFoundError(message="Not found", llm_provider="azure", model="gpt-4")
        monkeypatch.setattr("litellm.completion", MagicMock(side_effect=exc))

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        assert exc_info.value.failure_class == "configuracion"
        assert any("azure/gpt-4" in s for s in exc_info.value.suggestions)

    # SPEC-115 FR-011 (D9, D22): ante un 429 la sonda espera (reloj simulado autouse)
    # y, si el limite persiste o es no transitorio, el mensaje nombra el limite de
    # tasa y su causa, sin senalar la credencial ni la variable de la clave.

    @staticmethod
    def _rate_limit_error(body=None, message="Rate limit"):
        exc = litellm.RateLimitError(message=message, llm_provider="azure", model="gpt-4")
        exc.body = body
        return exc

    @staticmethod
    def _assert_no_credential_blame(err):
        text = " ".join([err.message, *err.suggestions]).lower()
        assert "credential" not in text
        assert "api key" not in text
        assert err.variable is None

    def test_error_429(self, monkeypatch):
        completion = MagicMock(side_effect=self._rate_limit_error())
        monkeypatch.setattr("litellm.completion", completion)

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        err = exc_info.value
        assert err.failure_class == "infraestructura"
        assert err.rate_limited is True
        assert completion.call_count > 1
        assert "limite de tasa del proveedor (429)" in err.message
        assert "persistente tras" in err.message
        self._assert_no_credential_blame(err)

    def test_error_429_insufficient_quota_message(self, monkeypatch):
        body = {"type": "insufficient_quota", "code": "insufficient_quota"}
        completion = MagicMock(side_effect=self._rate_limit_error(body=body))
        monkeypatch.setattr("litellm.completion", completion)

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        err = exc_info.value
        assert completion.call_count == 1
        assert err.rate_limited is True
        assert "limite de tasa del proveedor (429)" in err.message
        assert "insufficient_quota" in err.message
        self._assert_no_credential_blame(err)

    def test_error_429_request_too_large_is_not_rate_limited(self, monkeypatch):
        exc = self._rate_limit_error(message="Request too large for gpt-4 on tokens per min")
        completion = MagicMock(side_effect=exc)
        monkeypatch.setattr("litellm.completion", completion)

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        err = exc_info.value
        assert completion.call_count == 1
        assert err.rate_limited is False
        assert err.failure_class == "infraestructura"

    def test_error_5xx_is_not_rate_limited(self, monkeypatch):
        exc = litellm.InternalServerError(message="boom", llm_provider="azure", model="gpt-4")
        completion = MagicMock(side_effect=exc)
        monkeypatch.setattr("litellm.completion", completion)

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        assert completion.call_count == 1
        assert exc_info.value.rate_limited is False
        assert "retry later" in exc_info.value.message

    def test_connection_error_rate_limited_defaults_to_false(self):
        err = LLMConnectionError(message="x", provider="azure", model="gpt-4")
        assert err.rate_limited is False
        assert LLMConnectionError(
            message="x", provider="azure", model="gpt-4", rate_limited=True
        ).rate_limited

    def test_message_text_does_not_drive_class(self, monkeypatch):
        # Un texto con "429" en una excepcion sin tipo de API no es infraestructura.
        exc = Exception("429 rate limit exceeded")
        monkeypatch.setattr("litellm.completion", MagicMock(side_effect=exc))

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        assert exc_info.value.failure_class == "configuracion"

    def test_error_generic(self, monkeypatch):
        exc = Exception("Something totally unexpected")
        monkeypatch.setattr("litellm.completion", MagicMock(side_effect=exc))

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        assert exc_info.value.role == "task"
        assert exc_info.value.failure_class == "configuracion"
        assert exc_info.value.extra_details["error_type"] == "Exception"

    def test_truncates_original_error(self, monkeypatch):
        long_msg = "x" * 1000
        exc = Exception(long_msg)
        monkeypatch.setattr("litellm.completion", MagicMock(side_effect=exc))

        config = LLMConfig(model="azure/gpt-4", api_key="key", api_base="https://base.com")
        with pytest.raises(LLMConnectionError) as exc_info:
            config.validate_connection()
        assert len(exc_info.value.original_error) == 500


# ==================== SPEC-111 FR-005: effective_reasoning ====================

_REASONING_MODELS = [
    "anthropic/claude-haiku-4-5",
    "anthropic/claude-opus-4-5",
    "anthropic/claude-sonnet-4-6",
    "anthropic/claude-opus-4-7",
    "anthropic/claude-sonnet-5-5",
    "anthropic/claude-fable-5",
    "anthropic/claude-fable-5-2",
]


_ALL_MODEL_IDS = [
    f"anthropic/{alias}{suffix}"
    for family in ANTHROPIC_FAMILIES
    for alias in family.aliases
    for suffix in ("", "-20260101")
]


def _expected_pair(model, effort, thinking, role):
    cfg = LLMConfig(
        model=model,
        role=role,
        effort=(effort or "").strip().lower() or None,
        thinking=(thinking or "").strip().lower() or "default",
    )
    p = cfg.effective_params()
    return p["effort"], p["thinking"]


class TestEffectiveReasoning:
    @pytest.mark.parametrize("model", _REASONING_MODELS)
    def test_undefined_effort_and_thinking_match_effective_params(self, model):
        assert effective_reasoning(model, None, None, "TASK") == _expected_pair(
            model, None, None, "task"
        )

    @pytest.mark.parametrize("model", _REASONING_MODELS)
    def test_defined_thinking_matches_effective_params(self, model):
        got = effective_reasoning(model, None, "default", "reflection")
        assert got == _expected_pair(model, None, "default", "reflection")

    @pytest.mark.parametrize("model", [m for m in _REASONING_MODELS if "haiku-4-5" not in m])
    def test_defined_effort_matches_effective_params(self, model):
        got = effective_reasoning(model, "medium", None, "task")
        assert got == _expected_pair(model, "medium", None, "task")

    @pytest.mark.parametrize("model", _ALL_MODEL_IDS)
    @pytest.mark.parametrize("combo", ["none", "effort", "off"])
    def test_sc003_todos_los_alias_y_snapshots(self, model, combo):
        """SC-003: igual que `effective_params()` en toda la matriz, o mismo error."""
        from shared.llm.errors import LLMConfigError

        family = resolve_anthropic_family(model)
        effort = "low" if combo == "effort" and family.efforts else None
        thinking = "off" if combo == "off" else None
        try:
            expected = _expected_pair(model, effort, thinking, "task")
        except LLMConfigError:
            with pytest.raises(LLMConfigError):
                effective_reasoning(model, effort, thinking, "task")
            return
        assert effective_reasoning(model, effort, thinking, "task") == expected

    def test_matriz_cubre_alias_y_snapshots(self):
        assert len(_ALL_MODEL_IDS) == 2 * sum(len(f.aliases) for f in ANTHROPIC_FAMILIES)
        assert any(m.endswith("-20260101") for m in _ALL_MODEL_IDS)

    def test_normalizes_case_and_spaces(self):
        model = "anthropic/claude-sonnet-5-5"
        assert effective_reasoning(model, " Medium ", " OFF ", "task") == _expected_pair(
            model, "medium", "off", "task"
        )

    def test_invalid_value_propagates_llm_config_error(self):
        from shared.llm.errors import LLMConfigError

        with pytest.raises(LLMConfigError):
            effective_reasoning("anthropic/claude-haiku-4-5", "high", None, "task")

    def test_does_not_read_environment(self, monkeypatch):
        model = "anthropic/claude-sonnet-5-5"
        before = effective_reasoning(model, None, None, "task")
        monkeypatch.setenv("LLM_EFFORT_TASK", "high")
        monkeypatch.setenv("LLM_THINKING_TASK", "off")
        assert effective_reasoning(model, None, None, "task") == before
