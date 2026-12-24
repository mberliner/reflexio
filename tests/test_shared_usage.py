"""Tests for shared.llm.usage (real token usage tracking)."""

from types import SimpleNamespace

import pytest

from shared.llm.call import checked_response
from shared.llm.usage import (
    UsageTracker,
    extract_reasoning_tokens,
    extract_usage,
    get_tracker,
    record_telemetry,
    record_usage,
    reflection_tokens_for_csv,
)
from tests.conftest import make_completion_response, patch_litellm_completion


@pytest.fixture
def tracker():
    """Fresh tracker via the singleton, reset before and after each test."""
    t = get_tracker()
    t.reset()
    yield t
    t.reset()


def _response(prompt_tokens, completion_tokens):
    """Build a litellm-like response object with a usage attribute."""
    return SimpleNamespace(
        usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens)
    )


class TestExtractUsage:
    def test_extracts_from_object(self):
        assert extract_usage(_response(100, 20)) == (100, 20)

    def test_extracts_from_dict(self):
        resp = {"usage": {"prompt_tokens": 50, "completion_tokens": 10}}
        assert extract_usage(resp) == (50, 10)

    def test_missing_usage_returns_zeros(self):
        assert extract_usage(SimpleNamespace()) == (0, 0)
        assert extract_usage({}) == (0, 0)

    def test_none_fields_treated_as_zero(self):
        assert extract_usage(_response(None, None)) == (0, 0)


class TestUsageTracker:
    def test_record_task_bucket(self, tracker):
        tracker.record("task", 100, 20)
        snap = tracker.snapshot()
        assert snap["task"] == {"calls": 1, "prompt_tokens": 100, "completion_tokens": 20}
        assert snap["reflection"]["calls"] == 0
        assert snap["total_tokens"] == 120

    def test_judge_has_its_own_bucket(self, tracker):
        """SPEC-106 FR-004: el juez no se pliega en `reflection`."""
        tracker.record("reflection", 200, 40)
        tracker.record("judge", 60, 10)
        snap = tracker.snapshot()
        assert snap["reflection"] == {"calls": 1, "prompt_tokens": 200, "completion_tokens": 40}
        assert snap["judge"] == {"calls": 1, "prompt_tokens": 60, "completion_tokens": 10}
        assert snap["task"]["calls"] == 0
        assert snap["total_tokens"] == 310

    def test_without_judge_bucket_is_zero(self, tracker):
        tracker.record("task", 10, 5)
        snap = tracker.snapshot()
        assert snap["judge"] == {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
        assert snap["total_tokens"] == 15

    def test_reflection_tokens_for_csv_is_reflection_plus_judge(self, tracker):
        tracker.record("reflection", 200, 40)
        tracker.record("judge", 60, 10)
        tracker.record("task", 1000, 1000)
        assert reflection_tokens_for_csv(tracker.snapshot()) == 310

    def test_reflection_tokens_for_csv_tolerates_missing_judge(self):
        usage = {"reflection": {"prompt_tokens": 7, "completion_tokens": 3}}
        assert reflection_tokens_for_csv(usage) == 10
        assert reflection_tokens_for_csv({}) == 0

    def test_judge_call_through_call_point_lands_in_judge_bucket(self, tracker, monkeypatch):
        """Respuesta real de LiteLLM por el punto de llamada comun, rol `judge`."""
        patch_litellm_completion(
            monkeypatch,
            lambda request, num_retries: make_completion_response(
                "0.8", prompt_tokens=120, completion_tokens=8
            ),
        )
        checked_response({"model": "openai/gpt-4o"}, [{"role": "user", "content": "x"}], "judge")
        snap = tracker.snapshot()
        assert snap["judge"] == {"calls": 1, "prompt_tokens": 120, "completion_tokens": 8}
        assert snap["reflection"]["calls"] == 0

    def test_unknown_role_falls_back_to_task(self, tracker):
        tracker.record("embedding", 10, 0)
        assert tracker.snapshot()["task"]["calls"] == 1

    def test_accumulates_across_calls(self, tracker):
        tracker.record("task", 10, 5)
        tracker.record("task", 10, 5)
        snap = tracker.snapshot()
        assert snap["task"] == {"calls": 2, "prompt_tokens": 20, "completion_tokens": 10}
        assert snap["total_tokens"] == 30

    def test_reset_clears(self, tracker):
        tracker.record("task", 10, 5)
        tracker.reset()
        snap = tracker.snapshot()
        assert snap["task"]["calls"] == 0
        assert snap["total_tokens"] == 0

    def test_record_usage_helper(self, tracker):
        record_usage("task", _response(80, 12))
        snap = tracker.snapshot()
        assert snap["task"] == {"calls": 1, "prompt_tokens": 80, "completion_tokens": 12}

    def test_isolated_instance(self):
        t = UsageTracker()
        t.record("task", 1, 1)
        assert t.snapshot()["total_tokens"] == 2


class TestReasoningTokens:
    def test_reasoning_tokens_not_double_counted(self, tracker):
        """LiteLLM ya incluye los tokens de razonamiento en completion_tokens
        (Anthropic y OpenAI): el detalle no se suma de nuevo."""
        usage = SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=70,
            completion_tokens_details=SimpleNamespace(reasoning_tokens=50),
        )
        resp = SimpleNamespace(usage=usage)
        assert extract_usage(resp) == (100, 70)
        record_usage("task", resp)
        assert tracker.snapshot()["task"]["completion_tokens"] == 70

    def test_reasoning_tokens_in_dict_usage(self):
        resp = {
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 40,
                "completion_tokens_details": {"reasoning_tokens": 30},
            }
        }
        assert extract_usage(resp) == (10, 40)


class TestGeminiThinkingTokens:
    """SPEC-125 FR-010: `thoughtsTokenCount` cuenta como salida, una sola vez."""

    @staticmethod
    def _body(candidates: int, thoughts: int, total: int) -> dict:
        return {
            "candidates": [
                {
                    "content": {"parts": [{"text": "ok"}], "role": "model"},
                    "finishReason": "STOP",
                    "index": 0,
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 10,
                "candidatesTokenCount": candidates,
                "thoughtsTokenCount": thoughts,
                "totalTokenCount": total,
            },
            "modelVersion": "m",
        }

    @pytest.mark.parametrize(
        ("candidates", "thoughts", "total"),
        [
            pytest.param(5, 100, 115, id="candidates-exclude-thoughts"),
            pytest.param(105, 100, 115, id="candidates-include-thoughts"),
        ],
    )
    def test_thinking_is_counted_once_as_output(
        self, tracker, capture_gemini_send, candidates, thoughts, total
    ):
        from shared.llm.config import LLMConfig

        capture_gemini_send.response_body = self._body(candidates, thoughts, total)
        config = LLMConfig(
            model="gemini/gemini-3.8-flash", api_key="fake-gemini-key", role="task", cache=False
        )

        assert config.get_lm_function(role="task")("hi") == "ok"

        snapshot = tracker.snapshot()["task"]
        assert snapshot["prompt_tokens"] == 10
        assert snapshot["completion_tokens"] == 105
        telemetry = tracker.telemetry_snapshot()["task"]
        assert telemetry["calls"] == 1
        assert telemetry["reasoning_tokens"] == 100
        assert telemetry["reasoning_zero_calls"] == 0
        assert telemetry["reasoning_tokens_per_call"] == [100]
        assert telemetry["completion_tokens_per_call"] == [105]
        assert telemetry["retries"] == 0
        assert len(telemetry["latencies_s"]) == 1
        assert telemetry["latency_mean_s"] is not None


class TestAdditiveTelemetry:
    """SPEC-125 FR-020: telemetria aditiva de pensamiento y latencia pura por llamada."""

    def test_extract_reasoning_tokens_variants(self):
        obj_resp = SimpleNamespace(
            usage=SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=40,
                completion_tokens_details=SimpleNamespace(reasoning_tokens=30),
            )
        )
        dict_resp = {
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 40,
                "completion_tokens_details": {"reasoning_tokens": 25},
            }
        }
        none_resp = SimpleNamespace(
            usage=SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=3,
                completion_tokens_details=SimpleNamespace(reasoning_tokens=None),
            )
        )
        assert extract_reasoning_tokens(obj_resp) == 30
        assert extract_reasoning_tokens(dict_resp) == 25
        assert extract_reasoning_tokens(none_resp) is None
        assert extract_reasoning_tokens(SimpleNamespace()) is None
        assert extract_reasoning_tokens({}) is None

    def test_telemetry_snapshot_keeps_usage_snapshot_unchanged(self, tracker):
        tracker.record("task", 100, 120)
        tracker.record_telemetry("task", 100, latency_s=1.0, retries=0)
        tracker.record("task", 100, 10)
        tracker.record_telemetry("task", None, latency_s=3.0, retries=1)
        tracker.record("task", 100, 80)
        tracker.record_telemetry("task", 70, latency_s=2.0, retries=0)

        # usage.snapshot() conserva exactamente su esquema historico.
        assert tracker.snapshot()["task"] == {
            "calls": 3,
            "prompt_tokens": 300,
            "completion_tokens": 210,
        }
        tel = tracker.telemetry_snapshot()["task"]
        assert tel["calls"] == 3
        assert tel["reasoning_tokens"] == 170
        assert tel["reasoning_zero_calls"] == 1
        assert tel["retries"] == 1
        # D-051: una entrada por llamada, alineada con `latencies_s`.
        assert tel["reasoning_tokens_per_call"] == [100, None, 70]
        assert tel["completion_tokens_per_call"] == [None, None, None]
        assert tel["latencies_s"] == [1.0, 3.0, 2.0]
        assert tel["latency_mean_s"] == 2.0
        assert tel["latency_p50_s"] == 2.0
        assert tel["latency_p95_s"] == 2.9

        tracker.reset()
        empty = tracker.telemetry_snapshot()["task"]
        assert empty["calls"] == 0
        assert empty["latencies_s"] == []
        assert empty["latency_mean_s"] is None
        assert empty["latency_p95_s"] is None

    def test_checked_response_excludes_retry_backoff_from_call_latency(self, tracker, monkeypatch):
        """La latencia mide solo el intento HTTP exitoso; el reintento se cuenta aparte."""
        import litellm

        sleeps: list[float] = []
        monkeypatch.setattr("shared.llm.call.time.sleep", lambda s: sleeps.append(s))

        # Reloj deterministico para perf_counter: intento 1 falla, intento 2 tarda 0.25s.
        ticks = iter([10.0, 50.0, 50.25])
        monkeypatch.setattr("shared.llm.call.time.perf_counter", lambda: next(ticks))

        calls = {"n": 0}

        def fake_completion(request, num_retries):
            calls["n"] += 1
            if calls["n"] == 1:
                raise litellm.APIConnectionError(
                    message="transient", llm_provider="openai", model="openai/gpt-4o"
                )
            resp = make_completion_response("ok", prompt_tokens=20, completion_tokens=50)
            resp.usage.completion_tokens_details = SimpleNamespace(reasoning_tokens=45)
            return resp

        patch_litellm_completion(monkeypatch, fake_completion)

        checked_response(
            {"model": "openai/gpt-4o"},
            [{"role": "user", "content": "hi"}],
            "task",
            infra_retries=2,
            backoff_base=1.0,
        )

        assert sleeps == [1.0]
        tel = tracker.telemetry_snapshot()["task"]
        assert tel["calls"] == 1
        assert tel["retries"] == 1
        assert tel["reasoning_tokens"] == 45
        assert tel["reasoning_zero_calls"] == 0
        assert tel["latencies_s"] == [0.25]
        assert tel["latency_p50_s"] == 0.25
        assert tel["latency_p95_s"] == 0.25

    def test_record_telemetry_helper_counts_zero_and_none_reasoning(self, tracker):
        zero_resp = {
            "usage": {"completion_tokens_details": {"reasoning_tokens": 0}},
        }
        record_telemetry("reflection", zero_resp, latency_s=1.5, retries=0)
        tel = tracker.telemetry_snapshot()["reflection"]
        assert tel["calls"] == 1
        assert tel["reasoning_tokens"] == 0
        assert tel["reasoning_zero_calls"] == 1
        assert tel["latencies_s"] == [1.5]
