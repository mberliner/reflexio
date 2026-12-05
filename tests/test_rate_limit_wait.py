"""
Tests de SPEC-115: espera ante limite de tasa del proveedor (429).

Sin red y sin dormir (D15): las respuestas HTTP se inyectan en `httpx.Client.send`
(payloads de `tests/litellm_failure_payloads.py`) o se simula la excepcion con
`litellm.RateLimitError`; el reloj es el `FakeClock` de `tests/conftest.py`, que avanza con
`sleep`.
"""

from __future__ import annotations

import io
import logging
import re
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any
from unittest import mock

import httpx
import litellm
import pytest

from shared.llm.failures import (
    FailureClass,
    LLMCallFailure,
    LLMFailure,
    RunAborted,
    get_failure_tracker,
    root_exception,
    with_case,
)
from tests.conftest import NOW_WALL, FakeClock
from tests.litellm_failure_payloads import (
    PROVIDER_KWARGS,
    RATE_LIMIT_CASES,
    RATE_LIMIT_HTTP_DATE,
    RATE_LIMIT_HTTP_DATE_NOW,
    RETRY_CASES,
    FailurePayloadCase,
    _oai_200_body,
)
from tests.test_litellm_failure_mapping import _call_completion, intercept_httpx

LOGGER = "shared.llm.rate_limit"
MODEL = "azure/gpt-4.1-mini"
MAX_WAIT = 120.0


# ---- reloj simulado (D15): `FakeClock` vive en `tests/conftest.py` ----


def _low(a: float, _b: float) -> float:
    return a


def _high(_a: float, b: float) -> float:
    return b


@pytest.fixture
def make_clock() -> Iterator[Callable[..., FakeClock]]:
    with ExitStack() as stack:

        def make(**kwargs: Any) -> FakeClock:
            from shared.llm.rate_limit import use_clock

            clock = FakeClock(**kwargs)
            stack.enter_context(use_clock(clock))
            return clock

        yield make


@pytest.fixture
def clock(make_clock: Callable[..., FakeClock]) -> FakeClock:
    return make_clock()


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Backoff de 1, 2 y 4 s de las demas fallas: tampoco duerme (SC-005 lo mide)."""
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    return slept


@pytest.fixture
def tracker() -> Any:
    return get_failure_tracker()


# ---- excepciones y funciones simuladas ----


def rl_error(
    headers: dict[str, str] | None = None,
    body: Any = None,
    message: str = "Rate limit exceeded",
    response_headers: dict[str, str] | None = None,
) -> litellm.RateLimitError:
    """429 real de LiteLLM con las cabeceras donde las deja (`litellm_response_headers`)."""
    request = httpx.Request("POST", "https://fake.openai.azure.com/chat")
    response = httpx.Response(429, request=request, headers=response_headers or {})
    exc = litellm.RateLimitError(
        message=message, llm_provider="azure", model="gpt-4.1-mini", response=response
    )
    exc.litellm_response_headers = httpx.Headers(headers or {})
    exc.body = body
    return exc


def server_error() -> litellm.InternalServerError:
    request = httpx.Request("POST", "https://fake.openai.azure.com/chat")
    response = httpx.Response(500, request=request)
    return litellm.InternalServerError(
        message="boom", llm_provider="azure", model="gpt-4.1-mini", response=response
    )


class Script:
    """`fn` que devuelve o lanza segun una lista; repite el ultimo resultado."""

    def __init__(self, *outcomes: Any, clock: FakeClock | None = None) -> None:
        self.outcomes = outcomes
        self.calls = 0
        self.clock = clock
        self.times: list[float] = []

    def __call__(self) -> Any:
        if self.clock is not None:
            self.times.append(self.clock.monotonic())
        out = self.outcomes[min(self.calls, len(self.outcomes) - 1)]
        self.calls += 1
        if isinstance(out, BaseException):
            raise out
        return out


def call(fn: Callable[[], Any], role: str = "task", **kwargs: Any) -> Any:
    from shared.llm.call import call_with_infra_retry

    kwargs.setdefault("model", MODEL)
    return call_with_infra_retry(fn, role, **kwargs)


def lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if r.name == LOGGER and r.levelno == logging.INFO
    ]


def wait_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [m for m in lines(caplog) if " espera " in m]


def rate_waits(tracker: Any, rol: str = "task") -> dict[str, Any]:
    return tracker.snapshot()["rate_limit_waits"][rol]


def abort_failure(rol: str = "task") -> LLMFailure:
    return LLMFailure(FailureClass.infraestructura, rol, "RateLimitError")


# ---- 1b: funciones puras (FR-002, FR-003, D1) ----


class TestRetryAfterSeconds:
    @staticmethod
    def _parse(headers: dict[str, str], now_wall: float = NOW_WALL) -> Any:
        from shared.llm.rate_limit import retry_after_seconds

        return retry_after_seconds(httpx.Headers(headers), now_wall)

    def test_milliseconds_header_wins_over_seconds(self) -> None:
        got = self._parse({"retry-after": "5", "retry-after-ms": "1500"})
        assert got == (1.5, "retry-after-ms")

    def test_azure_ms_header_wins_over_retry_after(self) -> None:
        got = self._parse({"retry-after": "20", "x-ms-retry-after-ms": "19500"})
        assert got == (19.5, "x-ms-retry-after-ms")

    def test_retry_after_ms_wins_over_x_ms(self) -> None:
        got = self._parse({"x-ms-retry-after-ms": "9000", "retry-after-ms": "1500"})
        assert got == (1.5, "retry-after-ms")

    def test_seconds_may_be_fractional(self) -> None:
        assert self._parse({"retry-after": "2.5"}) == (2.5, "retry-after")

    def test_http_date_is_converted_against_now(self) -> None:
        assert self._parse({"retry-after": RATE_LIMIT_HTTP_DATE}, RATE_LIMIT_HTTP_DATE_NOW) == (
            30.0,
            "retry-after",
        )

    def test_http_date_in_the_past_is_zero(self) -> None:
        got = self._parse({"retry-after": RATE_LIMIT_HTTP_DATE}, RATE_LIMIT_HTTP_DATE_NOW + 3600)
        assert got == (0.0, "retry-after")

    @pytest.mark.parametrize("bad", ["abc", "-1", "nan", "inf", ""])
    def test_invalid_value_is_ignored_and_next_header_wins(self, bad: str) -> None:
        got = self._parse({"retry-after-ms": bad, "retry-after": "3"})
        assert got == (3.0, "retry-after")

    @pytest.mark.parametrize("bad", ["abc", "-1", "nan", "inf"])
    def test_only_invalid_values_mean_no_header(self, bad: str) -> None:
        assert self._parse({"retry-after": bad, "retry-after-ms": bad}) is None

    def test_no_headers_mean_no_header(self) -> None:
        assert self._parse({}) is None

    def test_ratelimit_reset_headers_are_never_read(self) -> None:
        headers = {"x-ratelimit-reset-requests": "1s", "x-ratelimit-reset-tokens": "3600"}
        assert self._parse(headers) is None


class TestResponseHeaders:
    def test_returns_litellm_response_headers_when_present(self) -> None:
        from shared.llm.rate_limit import response_headers

        got = response_headers(rl_error(headers={"retry-after": "4"}))
        assert got["retry-after"] == "4"

    @pytest.mark.parametrize("root", [Exception("x"), object(), None])
    def test_never_raises_on_objects_without_headers(self, root: Any) -> None:
        from shared.llm.rate_limit import response_headers

        assert len(response_headers(root)) == 0


class TestIsRateLimit:
    def test_rate_limit_error_class(self) -> None:
        from shared.llm.rate_limit import is_rate_limit

        assert is_rate_limit(rl_error())

    def test_status_429_without_the_class(self) -> None:
        from shared.llm.rate_limit import is_rate_limit

        exc = Exception("x")
        exc.status_code = 429  # type: ignore[attr-defined]
        assert is_rate_limit(exc)

    def test_other_errors_are_not_rate_limit(self) -> None:
        from shared.llm.rate_limit import is_rate_limit

        assert not is_rate_limit(server_error())
        assert not is_rate_limit(ValueError("429"))


class TestDecide:
    @staticmethod
    def _decide(exc: BaseException, max_wait: float = MAX_WAIT) -> Any:
        from shared.llm.rate_limit import decide

        return decide(exc, max_wait, NOW_WALL)

    @pytest.mark.parametrize("field", ["code", "type"])
    def test_insufficient_quota_in_body_is_not_transient(self, field: str) -> None:
        d = self._decide(rl_error(body={field: "insufficient_quota"}))
        assert not d.transitorio
        assert d.es_limite_tasa is True
        assert d.motivo == "insufficient_quota"

    def test_insufficient_quota_in_nested_error_body(self) -> None:
        d = self._decide(rl_error(body={"error": {"code": "insufficient_quota"}}))
        assert not d.transitorio
        assert d.es_limite_tasa is True
        assert d.motivo == "insufficient_quota"

    def test_request_too_large_is_not_transient_nor_rate_limit(self) -> None:
        d = self._decide(rl_error(message="Request too large for gpt-4o (TPM)"))
        assert not d.transitorio
        assert d.es_limite_tasa is False
        assert d.motivo == "request_too_large"

    def test_request_too_large_ignores_case(self) -> None:
        d = self._decide(rl_error(message="REQUEST TOO LARGE"))
        assert d.motivo == "request_too_large"

    def test_request_too_large_wins_over_a_huge_retry_after(self) -> None:
        # C15: un prompt grande nunca marca es_limite_tasa, aunque llegue con Retry-After.
        d = self._decide(rl_error(headers={"retry-after": "3600"}, message="Request too large"))
        assert not d.transitorio
        assert d.es_limite_tasa is False
        assert d.motivo == "request_too_large"

    def test_insufficient_quota_wins_over_request_too_large(self) -> None:
        exc = rl_error(body={"code": "insufficient_quota"}, message="Request too large")
        assert self._decide(exc).motivo == "insufficient_quota"

    def test_retry_after_above_the_cap_is_not_transient(self) -> None:
        d = self._decide(rl_error(headers={"retry-after": "3600"}))
        assert not d.transitorio
        assert d.es_limite_tasa is True
        assert d.espera_pedida == 3600.0
        assert d.motivo == "retry_after_excede_tope"

    def test_retry_after_equal_to_the_cap_is_transient(self) -> None:
        d = self._decide(rl_error(headers={"retry-after": "120"}))
        assert d.transitorio
        assert (d.espera_pedida, d.fuente) == (120.0, "retry-after")

    def test_transient_with_header(self) -> None:
        d = self._decide(rl_error(headers={"retry-after-ms": "1500"}))
        assert d.transitorio and d.es_limite_tasa is True
        assert (d.espera_pedida, d.fuente) == (1.5, "retry-after-ms")

    def test_transient_without_header(self) -> None:
        d = self._decide(rl_error())
        assert d.transitorio and d.es_limite_tasa is True
        assert d.espera_pedida is None and d.fuente is None

    def test_exception_without_any_attribute_is_transient_without_header(self) -> None:
        d = self._decide(Exception("429"))
        assert d.transitorio and d.espera_pedida is None

    def test_header_is_read_from_the_second_source(self) -> None:
        # D21: `litellm_response_headers` vacio no oculta `response.headers`.
        d = self._decide(rl_error(headers={}, response_headers={"retry-after": "7"}))
        assert d.transitorio
        assert (d.espera_pedida, d.fuente) == (7.0, "retry-after")

    def test_azure_style_body_none_is_transient(self) -> None:
        # H1: en Azure el cuerpo no llega a `exc.body`: no se distingue de un 429 normal.
        d = self._decide(rl_error(body=None, message="You exceeded your current quota"))
        assert d.transitorio and d.es_limite_tasa is True


class TestWaitFormulas:
    @pytest.mark.parametrize(
        ("n", "base"), [(0, 5), (1, 10), (2, 20), (3, 40), (4, 60), (5, 60), (9, 60)]
    )
    def test_backoff_is_bounded_and_jittered(self, n: int, base: int) -> None:
        from shared.llm.rate_limit import backoff_seconds

        assert backoff_seconds(n, _low) == pytest.approx(0.8 * base)
        assert backoff_seconds(n, _high) == pytest.approx(1.2 * base)

    def test_backoff_draws_its_jitter_from_0_8_to_1_2(self) -> None:
        from shared.llm.rate_limit import backoff_seconds

        seen: list[tuple[float, float]] = []

        def uniform(a: float, b: float) -> float:
            seen.append((a, b))
            return 1.0

        assert backoff_seconds(0, uniform) == pytest.approx(5.0)
        assert seen == [(0.8, 1.2)]

    def test_header_wait_never_goes_below_the_header(self) -> None:
        from shared.llm.rate_limit import header_wait

        assert header_wait(2.0, _low) == pytest.approx(2.0)
        assert header_wait(2.0, _high) == pytest.approx(2.25)

    def test_header_wait_jitter_range_is_0_to_0_25(self) -> None:
        from shared.llm.rate_limit import header_wait

        seen: list[tuple[float, float]] = []

        def uniform(a: float, b: float) -> float:
            seen.append((a, b))
            return a

        header_wait(1.0, uniform)
        assert seen == [(0.0, 0.25)]


# ---- 1b: SC-002 por proveedor (httpx interceptado) ----


class TestSc002HeadersByProvider:
    @pytest.mark.parametrize("case", RATE_LIMIT_CASES, ids=lambda c: c.id)
    def test_header_read_from_the_real_exception(self, case: FailurePayloadCase) -> None:
        from shared.llm.rate_limit import decide

        _, exc, calls = _call_completion(case, extra_kwargs={"num_retries": 0})
        assert exc is not None and type(exc).__name__ == case.expected_exception
        assert calls == 1
        d = decide(root_exception(exc), 10_000.0, RATE_LIMIT_HTTP_DATE_NOW)
        if case.id == "openai_429_request_too_large":
            assert not d.transitorio and d.es_limite_tasa is False
        elif case.id == "openai_429_insufficient_quota":
            assert not d.transitorio and d.motivo == "insufficient_quota"
        elif case.expected_retry_after is None:
            assert d.transitorio and (d.espera_pedida, d.fuente) == (None, None)
        else:
            expected_seconds, expected_source = case.expected_retry_after
            assert d.transitorio
            assert d.espera_pedida == pytest.approx(expected_seconds)
            assert d.fuente == expected_source


class TestPayloadHelpers:
    """Sin marca (verde hoy): coherencia de `RATE_LIMIT_CASES` y de los dobles del test."""

    @pytest.mark.parametrize("case", RATE_LIMIT_CASES, ids=lambda c: c.id)
    def test_case_reaches_the_exception_with_headers_in_litellm_response_headers(
        self, case: FailurePayloadCase
    ) -> None:
        _, exc, calls = _call_completion(case, extra_kwargs={"num_retries": 0})
        root = root_exception(exc)
        assert calls == 1 and type(root).__name__ == "RateLimitError"
        got = getattr(root, "litellm_response_headers", None)
        expected = {k: v for k, v in case.headers.items() if k != "content-type"}
        assert {k: got.get(k) for k in expected} == expected

    def test_doubles_are_infrastructure_failures(self) -> None:
        from shared.llm.failures import classify_exception

        assert classify_exception(rl_error()) == FailureClass.infraestructura
        assert classify_exception(server_error()) == FailureClass.infraestructura

    def test_http_date_fixture_matches_the_helper_constants(self) -> None:
        expected = parsedate_to_datetime(RATE_LIMIT_HTTP_DATE).timestamp()
        assert expected - RATE_LIMIT_HTTP_DATE_NOW == 30.0
        assert datetime.fromtimestamp(expected).year == 2015


# ---- helpers HTTP secuenciales (SC-001, FR-008, SC-004, SC-005) ----

_OK_BODY = _oai_200_body({"role": "assistant", "content": "hola"}, "stop")
_AZURE = RATE_LIMIT_CASES[0]


def _http_429(headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], Any]:
    return 429, {"content-type": "application/json", **(headers or {})}, _AZURE.body


def _http_ok() -> tuple[int, dict[str, str], Any]:
    return 200, {"content-type": "application/json"}, _OK_BODY


def _checked(responses: list[tuple[int, dict[str, str], Any]], **kwargs: Any) -> tuple[Any, ...]:
    """`checked_completion` con respuestas HTTP en secuencia (la ultima se repite)."""
    from shared.llm.call import checked_completion

    requests: list[tuple[str, bytes]] = []

    def fake_send(self: httpx.Client, request: httpx.Request, *args: Any, **kw: Any):
        requests.append((str(request.url), request.content))
        status, headers, body = responses[min(len(requests) - 1, len(responses) - 1)]
        return httpx.Response(status, headers=headers, json=body, request=request)

    call_kwargs = {**PROVIDER_KWARGS["azure"], "max_tokens": 50, "drop_params": True}
    messages = [{"role": "user", "content": "hello"}]
    with intercept_httpx(_AZURE), mock.patch.object(httpx.Client, "send", fake_send):
        try:
            out = checked_completion(call_kwargs, messages, "task", **kwargs)
            return out, None, requests
        except Exception as exc:
            return None, exc, requests


class TestSc001HeaderWaitThenSuccess:
    def test_waits_at_least_the_header_then_the_case_is_evaluated(
        self, make_clock: Callable[..., FakeClock], tracker: Any, caplog: Any
    ) -> None:
        clock = make_clock(uniform=_low)
        caplog.set_level(logging.INFO, logger=LOGGER)
        out, exc, requests = _checked([_http_429({"retry-after": "2"}), _http_ok()])
        assert exc is None and out == "hola"
        assert len(requests) == 2
        assert 2.0 <= clock.total < MAX_WAIT
        assert tracker.snapshot()["counts"] == {}
        assert rate_waits(tracker)["waits"] == 1
        assert len(wait_lines(caplog)) == 1

    def test_same_request_on_every_attempt_fr008(
        self, make_clock: Callable[..., FakeClock]
    ) -> None:
        make_clock()
        _, exc, requests = _checked([_http_429({"retry-after": "1"})] * 2 + [_http_ok()])
        assert exc is None
        assert len(requests) == 3
        assert len(set(requests)) == 1  # mismo deployment, mismo modelo, mismo cuerpo

    def test_line_carries_the_model_taken_from_kwargs(
        self, make_clock: Callable[..., FakeClock], caplog: Any
    ) -> None:
        make_clock(uniform=_low)
        caplog.set_level(logging.INFO, logger=LOGGER)
        _checked([_http_429({"retry-after": "2"}), _http_ok()])
        assert f"modelo={PROVIDER_KWARGS['azure']['model']}" in wait_lines(caplog)[0]


class TestWaitInChunks:
    def test_long_header_wait_sleeps_in_chunks_of_at_most_5_s(self, clock: FakeClock) -> None:
        fn = Script(rl_error(headers={"retry-after": "12"}), "ok")
        assert call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT) == "ok"
        assert len(clock.durations) >= 3
        assert all(s <= 5.0 for s in clock.durations)
        assert 12.0 <= clock.total <= 12.25 + 1e-9

    def test_header_wait_has_a_positive_jitter_only(
        self, make_clock: Callable[..., FakeClock]
    ) -> None:
        for uniform, upper in ((_low, 2.0), (_high, 2.25)):
            get_failure_tracker().reset()  # sin el cooldown de la vuelta anterior (FR-007)
            clock = make_clock(uniform=uniform)
            call(Script(rl_error(headers={"retry-after": "2"}), "ok"), rate_limit_retries=6)
            assert clock.total == pytest.approx(upper)


class TestSc003PersistentWithoutHeader:
    def test_default_budget_waits_5_10_20_40_45_and_fails(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        fn = Script(rl_error(), clock=clock)
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        waits = [round(s) for s in _per_wait(fn)]
        assert waits == [5, 10, 20, 40, 45]
        assert fn.calls == 6
        failure = info.value.failure
        assert failure.clase == FailureClass.infraestructura
        assert failure.es_limite_tasa is True
        assert "persistente" in str(info.value)

    def test_gemini_429_without_header_follows_the_headerless_path(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        # SPEC-125 FR-010 y D-040: el 429 real de Gemini trae la espera en el cuerpo
        # (`retryDelay`), no en una cabecera; se usa el backoff sin cabecera de SPEC-115.
        case = next(c for c in RATE_LIMIT_CASES if c.id == "gemini_429_retry_info")
        _, exc, _ = _call_completion(case, extra_kwargs={"num_retries": 0})
        assert exc is not None and type(exc).__name__ == "RateLimitError"
        fn = Script(exc, clock=clock)
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert [round(s) for s in _per_wait(fn)] == [5, 10, 20, 40, 45]
        failure = info.value.failure
        assert failure.clase == FailureClass.infraestructura
        assert failure.es_limite_tasa is True

    @pytest.mark.parametrize("uniform", [_low, _high])
    def test_waits_stay_in_range_and_never_exceed_the_cap(
        self, make_clock: Callable[..., FakeClock], uniform: Any
    ) -> None:
        clock = make_clock(uniform=uniform)
        fn = Script(rl_error(), clock=clock)
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        waits = _per_wait(fn)
        assert fn.calls <= 7
        assert sum(waits) <= MAX_WAIT + 1e-6
        for n, wait in enumerate(waits[:-1]):
            base = min(5 * 2**n, 60)
            assert 0.8 * base - 1e-6 <= wait <= 1.2 * base + 1e-6
        last_base = min(5 * 2 ** (len(waits) - 1), 60)
        assert waits[-1] <= 1.2 * last_base + 1e-6

    def test_without_a_binding_cap_it_makes_1_plus_rate_limit_retries_calls(
        self, clock: FakeClock
    ) -> None:
        fn = Script(rl_error(), clock=clock)
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=10_000.0)
        assert fn.calls == 7
        assert len(_per_wait(fn)) == 6

    def test_zero_cap_means_one_call_and_no_wait(self, clock: FakeClock) -> None:
        fn = Script(rl_error())
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=0)
        assert fn.calls == 1 and clock.total == 0
        assert info.value.failure.es_limite_tasa is True

    def test_budget_comes_from_the_tracker_when_not_passed(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        tracker.configure(rate_limit_retries=2, rate_limit_max_wait=10_000)
        fn = Script(rl_error())
        with pytest.raises(LLMCallFailure):
            call(fn)
        assert fn.calls == 3

    def test_rate_limit_and_infra_budgets_are_independent(self, clock: FakeClock) -> None:
        fn = Script(
            rl_error(headers={"retry-after": "1"}),
            server_error(),
            server_error(),
            server_error(),
            "ok",
        )
        out = call(fn, infra_retries=3, rate_limit_retries=1, rate_limit_max_wait=MAX_WAIT)
        assert out == "ok" and fn.calls == 5

    def test_zero_rate_limit_retries_never_waits_nor_cuts(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        # D23: sin espera que ahorrar, no se activa el corte.
        fn = Script(rl_error())
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=0, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 1 and clock.total == 0
        assert tracker.rate_limit_cut("task") is False
        assert rate_waits(tracker)["cortes"] == 0

    def test_zero_cap_never_cuts(self, clock: FakeClock, tracker: Any) -> None:
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error()), rate_limit_retries=6, rate_limit_max_wait=0)
        assert tracker.rate_limit_cut("task") is False


def _per_wait(fn: Script) -> list[float]:
    """
    Esperas completas: tiempo simulado entre llamadas consecutivas (`Script` con reloj).

    No se deducen de los tramos de 5 s: una espera de 5, 10, 20 o 40 s son solo tramos
    de 5 s y no se distinguen de la siguiente.
    """
    return [b - a for a, b in zip(fn.times, fn.times[1:], strict=False)]


class TestCumulativeCapPerCall:
    def test_repeated_retry_after_60_waits_twice_then_fails(
        self, make_clock: Callable[..., FakeClock]
    ) -> None:
        clock = make_clock(uniform=_low)
        fn = Script(rl_error(headers={"retry-after": "60"}))
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert clock.total == pytest.approx(120.0)
        assert fn.calls == 3
        assert info.value.failure.es_limite_tasa is True

    def test_header_larger_than_the_remainder_fails_without_waiting(
        self, make_clock: Callable[..., FakeClock]
    ) -> None:
        clock = make_clock(uniform=_low)
        fn = Script(rl_error(headers={"retry-after": "20"}))
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=30.0)
        assert clock.total == pytest.approx(20.0)  # la segunda pediria 20 s con 10 s de resto
        assert fn.calls == 2

    def test_header_waits_never_exceed_the_cap_in_total(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        # FR-002 (iteracion 5, M1): lo pedido suma a lo sumo el tope; lo dormido lo
        # excede a lo sumo en el jitter de 0.25 s por espera con cabecera.
        clock = make_clock(uniform=_high)
        fn = Script(rl_error(headers={"retry-after": "10"}))
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=50, rate_limit_max_wait=30.0)
        waits = rate_waits(tracker)["waits"]
        assert waits == 3 and fn.calls == 4
        assert 10.0 * waits <= 30.0 + 1e-6
        assert clock.total <= 30.0 + 0.25 * waits + 1e-6
        assert clock.total > 30.0  # el jitter positivo no se descuenta del tope (C14 a)

    def test_repeated_retry_after_60_with_high_jitter_still_waits_twice(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        clock = make_clock(uniform=_high)
        fn = Script(rl_error(headers={"retry-after": "60"}))
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert rate_waits(tracker)["waits"] == 2 and fn.calls == 3
        assert clock.total == pytest.approx(120.5)


class TestSc004NonTransient:
    def test_insufficient_quota_one_call_no_wait_and_immediate_abort_flag(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        fn = Script(rl_error(body={"type": "insufficient_quota", "code": "insufficient_quota"}))
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        failure = info.value.failure
        assert fn.calls == 1 and clock.total == 0
        assert failure.clase == FailureClass.infraestructura
        assert failure.es_limite_tasa is True
        assert failure.aborto_inmediato is True
        assert "insufficient_quota" in str(info.value)

    def test_request_too_large_payload_one_call_not_rate_limit(self, clock: FakeClock) -> None:
        case = next(c for c in RETRY_CASES if c.id == "openai_retry_413_too_large")
        _, exc, calls = _run_case(case)
        assert isinstance(exc, LLMCallFailure)
        assert calls == 1 and clock.total == 0
        assert exc.failure.es_limite_tasa is False
        assert exc.failure.aborto_inmediato is False

    def test_request_too_large_with_huge_retry_after_stays_not_rate_limit(
        self, clock: FakeClock
    ) -> None:
        base = next(c for c in RETRY_CASES if c.id == "openai_retry_413_too_large")
        case = replace(base, headers={**base.headers, "retry-after": "3600"})
        _, exc, calls = _run_case(case)
        assert isinstance(exc, LLMCallFailure)
        assert calls == 1 and clock.total == 0
        assert exc.failure.es_limite_tasa is False

    def test_retry_after_above_the_cap_names_the_requested_wait(self, clock: FakeClock) -> None:
        fn = Script(rl_error(headers={"retry-after": "3600"}))
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 1 and clock.total == 0
        assert info.value.failure.es_limite_tasa is True
        assert "3600" in str(info.value) and "rate_limit_max_wait" in str(info.value)

    def test_insufficient_quota_record_aborts_the_run_with_exit_75_semantics(
        self, tracker: Any
    ) -> None:
        # C16: el contador fija el aborto sin umbral ni min_attempts.
        tracker.record(abort_failure())  # una falla de infraestructura que no es de tasa
        tracker.record(replace(abort_failure(), es_limite_tasa=True, aborto_inmediato=True))
        assert tracker.aborted
        assert "insufficient_quota" in tracker.snapshot()["abort"]["motivo"]
        assert tracker.is_rate_limit_abort() is True


def _run_case(case: FailurePayloadCase) -> tuple[Any, Exception | None, int]:
    from shared.llm.call import checked_completion

    kwargs = {**PROVIDER_KWARGS[case.provider], "max_tokens": 50, "drop_params": True}
    messages = [{"role": "user", "content": "hello"}]
    with intercept_httpx(case) as calls:
        try:
            return checked_completion(kwargs, messages, "task", infra_retries=3), None, len(calls)
        except Exception as exc:
            return None, exc, len(calls)


class TestSc005OtherInfrastructureUnchanged:
    """Sin marca (verde hoy): timeout, red, 5xx y 529 siguen con 1 + infra_retries y 1, 2, 4 s."""

    # `413_too_large` llega como `RateLimitError` (429 de tamano, FR-003 (iii)): 1 llamada,
    # lo cubre `TestSc004NonTransient`.
    CASES = tuple(
        c
        for c in RETRY_CASES
        if c.spec104_class == "infraestructura" and "429" not in c.id and "too_large" not in c.id
    )

    @pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
    def test_calls_and_backoff(self, case: FailurePayloadCase) -> None:
        slept: list[float] = []
        assert case.expected_http_calls is not None
        base = case.expected_http_calls["num_retries_0"]
        _, exc, calls = _run_case_sleeping(case, slept)
        assert isinstance(exc, LLMCallFailure)
        assert calls == base * (1 + 3)
        assert slept == [1.0, 2.0, 4.0]


def _run_case_sleeping(
    case: FailurePayloadCase, slept: list[float]
) -> tuple[Any, Exception | None, int]:
    from shared.llm.call import checked_completion

    kwargs = {**PROVIDER_KWARGS[case.provider], "max_tokens": 50, "drop_params": True}
    messages = [{"role": "user", "content": "hello"}]
    with intercept_httpx(case) as calls, mock.patch.object(time, "sleep", slept.append):
        try:
            return checked_completion(kwargs, messages, "task", infra_retries=3), None, len(calls)
        except Exception as exc:
            return None, exc, len(calls)


# ---- 1c: aviso INFO (FR-005), aborto (FR-006) ----


class TestInfoLine:
    LINE = re.compile(
        r"^Limite de tasa: rol=(?P<rol>\w+) modelo=(?P<modelo>\S+) "
        r"intento (?P<n>\d+)/(?P<m>\d+) espera (?P<s>\d+\.\d)s fuente=(?P<fuente>\S+)$"
    )

    def test_header_wait_line_format(
        self, make_clock: Callable[..., FakeClock], caplog: Any, tracker: Any
    ) -> None:
        make_clock(uniform=_low)
        caplog.set_level(logging.INFO, logger=LOGGER)
        call(
            Script(rl_error(headers={"retry-after": "2"}), "ok"),
            rate_limit_retries=6,
            rate_limit_max_wait=MAX_WAIT,
        )
        (line,) = wait_lines(caplog)
        m = self.LINE.match(line)
        assert m, line
        assert (m["rol"], m["modelo"], m["n"], m["m"], m["s"], m["fuente"]) == (
            "task",
            MODEL,
            "2",
            "7",
            "2.0",
            "retry-after",
        )
        assert tracker.snapshot()["counts"] == {}

    def test_backoff_line_and_one_line_per_wait(
        self, clock: FakeClock, caplog: Any, tracker: Any
    ) -> None:
        caplog.set_level(logging.INFO, logger=LOGGER)
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error()), rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        got = wait_lines(caplog)
        assert len(got) == 5 == rate_waits(tracker)["waits"]
        first = self.LINE.match(got[0])
        assert first and first["fuente"] == "backoff" and first["s"] == "5.0"
        assert first["n"] == "2" and first["m"] == "7"

    def test_missing_model_is_named(self, clock: FakeClock, caplog: Any) -> None:
        caplog.set_level(logging.INFO, logger=LOGGER)
        from shared.llm.call import call_with_infra_retry

        call_with_infra_retry(
            Script(rl_error(headers={"retry-after": "1"}), "ok"), "task", rate_limit_retries=1
        )
        assert "(sin modelo)" in wait_lines(caplog)[0]

    def test_seconds_are_the_slept_time(self, clock: FakeClock, tracker: Any) -> None:
        call(Script(rl_error(headers={"retry-after": "12"}), "ok"), rate_limit_retries=6)
        waits = rate_waits(tracker)
        assert waits["waits"] == 1
        assert waits["seconds"] == pytest.approx(clock.total, abs=1e-3)


class TestAbortDuringWait:
    def test_abort_set_by_another_thread_stops_at_the_next_chunk(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        clock = make_clock(on_sleep=lambda _s: tracker.abort(abort_failure(), "otro hilo"))
        fn = Script(rl_error(headers={"retry-after": "12"}), "ok")
        with pytest.raises(RunAborted):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 1
        assert clock.durations == [5.0]  # un solo tramo dormido
        assert rate_waits(tracker)["seconds"] == pytest.approx(5.0)  # el parcial cuenta

    def test_ctrl_c_during_a_chunk_keeps_the_partial_chunk_counted(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        clock = make_clock()
        original = clock.sleep
        state = {"n": 0}

        def sleep_then_interrupt(s: float) -> None:
            original(s)
            state["n"] += 1
            if state["n"] == 2:
                raise KeyboardInterrupt

        clock.sleep = sleep_then_interrupt  # type: ignore[method-assign]
        with pytest.raises(KeyboardInterrupt):
            call(Script(rl_error(headers={"retry-after": "30"})), rate_limit_retries=6)
        assert rate_waits(tracker)["seconds"] == pytest.approx(10.0)

    def test_insufficient_quota_aborts_immediately_through_the_counter_c16(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        fn = Script(rl_error(body={"code": "insufficient_quota"}))
        with pytest.raises(LLMCallFailure) as info:
            call(fn)
        tracker.record(with_case(info.value.failure, "c1"))
        with pytest.raises(RunAborted):
            call(Script("ok"))
        assert tracker.is_rate_limit_abort() is True

    def test_insufficient_quota_sets_the_abort_at_the_call_point_and_one_error(
        self, clock: FakeClock, tracker: Any, caplog: Any
    ) -> None:
        # Revision de 1c, A2: el aborto no espera a `record` (atribucion, hilos de DSPy).
        caplog.set_level(logging.ERROR)

        def errors() -> list[str]:
            return [
                r.getMessage()
                for r in caplog.records
                if r.levelno == logging.ERROR and "Corrida abortada" in r.getMessage()
            ]

        with pytest.raises(LLMCallFailure) as info:
            call(Script(rl_error(body={"code": "insufficient_quota"})))
        assert tracker.aborted
        assert tracker.is_rate_limit_abort() is True
        assert errors() == []  # pendiente hasta que el envoltorio la cuente
        with pytest.raises(RunAborted):
            call(Script("ok"))
        tracker.record(with_case(info.value.failure, "c1"))
        assert len(errors()) == 1
        assert tracker.snapshot()["abort"]["conteo"] == 1
        assert len(errors()) == 1

    def test_abort_set_while_the_call_is_in_flight_counts_no_wait(
        self, clock: FakeClock, tracker: Any, caplog: Any
    ) -> None:
        # Revision de 1c, B1: `check_abort` antes de contar la espera y de emitir la linea.
        caplog.set_level(logging.INFO, logger=LOGGER)

        def fn() -> Any:
            tracker.abort(abort_failure("judge"), "otro hilo")
            raise rl_error(headers={"retry-after": "2"})

        with pytest.raises(RunAborted):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert rate_waits(tracker)["waits"] == 0
        assert wait_lines(caplog) == []
        assert clock.sleeps == []


# ---- 1c: corte por limite persistente (FR-013, SC-012) ----


class TestSc012PersistentCut:
    def test_cut_bounds_the_total_wait_and_the_run_aborts_with_75(
        self, clock: FakeClock, tracker: Any, caplog: Any
    ) -> None:
        caplog.set_level(logging.INFO, logger=LOGGER)
        fn = Script(rl_error())
        per_invocation: list[int] = []
        for i in range(40):
            tracker.record_attempt("task", f"c{i}")
            before = fn.calls
            try:
                call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
            except LLMCallFailure as exc:
                tracker.record(with_case(exc.failure, f"c{i}"))
                per_invocation.append(fn.calls - before)
            except RunAborted:
                break
        assert clock.total <= MAX_WAIT + 1e-6
        assert per_invocation[0] == 6
        assert set(per_invocation[1:]) == {1}  # tras el corte: 1 llamada y 0 s
        assert tracker.rate_limit_cut("task") is True
        assert rate_waits(tracker)["cortes"] == 1
        assert len([m for m in lines(caplog) if "corte activado" in m]) == 1
        assert tracker.aborted and tracker.is_rate_limit_abort() is True

    def test_failure_in_cut_names_the_cut_and_keeps_the_class(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error()), rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        slept = clock.total
        with pytest.raises(LLMCallFailure) as info:
            call(Script(rl_error()), rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert clock.total == slept
        assert "corte" in str(info.value)
        assert info.value.failure.clase == FailureClass.infraestructura
        assert info.value.failure.es_limite_tasa is True

    def test_cut_activation_line_does_not_count_as_a_wait(
        self, clock: FakeClock, tracker: Any, caplog: Any
    ) -> None:
        caplog.set_level(logging.INFO, logger=LOGGER)
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error()), rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        activation = [m for m in lines(caplog) if "corte activado" in m]
        assert len(activation) == 1
        assert "rol=task" in activation[0] and f"modelo={MODEL}" in activation[0]
        assert all(" espera " not in m for m in activation)
        assert rate_waits(tracker)["waits"] == len(wait_lines(caplog))

    def test_healthy_response_lifts_the_cut_and_the_budget_is_full_again(
        self, clock: FakeClock, tracker: Any, caplog: Any
    ) -> None:
        caplog.set_level(logging.INFO, logger=LOGGER)
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error()), rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert tracker.rate_limit_cut("task") is True
        assert call(Script("ok"), rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT) == "ok"
        assert tracker.rate_limit_cut("task") is False
        assert len([m for m in lines(caplog) if "corte levantado" in m]) == 1
        fn = Script(rl_error())
        with pytest.raises(LLMCallFailure):
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 6
        assert rate_waits(tracker)["cortes"] == 2

    def test_cut_is_per_role(self, clock: FakeClock, tracker: Any) -> None:
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error()), "task", rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        fn = Script(rl_error(headers={"retry-after": "1"}), "ok")
        assert call(fn, "judge", rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT) == "ok"
        assert fn.calls == 2

    def test_other_infrastructure_errors_keep_their_retries_in_cut(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        tracker.activate_rate_limit_cut("task")
        fn = Script(server_error())
        with pytest.raises(LLMCallFailure):
            call(fn, infra_retries=3)
        assert fn.calls == 4

    def test_thread_waiting_when_the_cut_is_activated_fails_without_waiting_again(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        clock = make_clock(on_sleep=lambda _s: tracker.activate_rate_limit_cut("task"))
        # FR-013 (iteracion 5, M2): el corte se consulta al terminar cada tramo; una
        # espera de 5 s o menos tampoco hace la llamada siguiente.
        fn = Script(rl_error(headers={"retry-after": "4"}))
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 1
        assert len(clock.sleeps) == 1
        assert "corte" in str(info.value)
        assert info.value.failure.es_limite_tasa is True
        assert info.value.failure.clase == FailureClass.infraestructura

    def test_non_transient_429_does_not_activate_the_cut(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        with pytest.raises(LLMCallFailure):
            call(Script(rl_error(headers={"retry-after": "3600"})), rate_limit_max_wait=MAX_WAIT)
        assert tracker.rate_limit_cut("task") is False


class TestCutInterruptsWaitingThreads:
    def test_wait_is_interrupted_within_one_chunk_when_another_thread_cuts(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        clock = make_clock(on_sleep=lambda _s: tracker.activate_rate_limit_cut("task"))
        fn = Script(rl_error(headers={"retry-after": "40"}))
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 1
        assert clock.total <= 5.0
        assert "corte" in str(info.value)
        assert info.value.failure.es_limite_tasa is True

    def test_activating_the_cut_clears_the_cooldown(self, clock: FakeClock, tracker: Any) -> None:
        tracker.extend_cooldown("task", clock.monotonic() + 100.0)
        tracker.activate_rate_limit_cut("task")
        assert call(Script("ok")) == "ok"
        assert clock.sleeps == []

    def test_cooldown_is_not_extended_while_the_role_is_cut(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        tracker.activate_rate_limit_cut("task")
        tracker.extend_cooldown("task", clock.monotonic() + 100.0)
        assert call(Script("ok")) == "ok"
        assert clock.sleeps == []

    def test_thread_that_already_waited_fails_if_the_cut_comes_during_a_cooldown_wait(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        # FR-013 (F5 c): el hilo espero su propio 429; otro hilo extiende el cooldown
        # y despues activa el corte durante esa espera: falla sin la llamada siguiente.
        holder: dict[str, Any] = {"sleeps": 0}

        def other_thread(_s: float) -> None:
            holder["sleeps"] += 1
            if holder["sleeps"] == 1:
                tracker.extend_cooldown("task", holder["t0"] + 20.0)
                holder["clock"].on_sleep = other_thread  # el hook es de un solo uso
            else:
                tracker.activate_rate_limit_cut("task")

        clock = make_clock(uniform=_low, on_sleep=other_thread)
        holder["clock"], holder["t0"] = clock, clock.monotonic()
        fn = Script(rl_error(headers={"retry-after": "2"}), "ok")
        with pytest.raises(LLMCallFailure) as info:
            call(fn, rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT)
        assert fn.calls == 1  # 0 llamadas HTTP extra
        assert holder["sleeps"] == 2  # la espera de cooldown se interrumpio en un tramo
        assert "corte" in str(info.value)
        assert info.value.failure.es_limite_tasa is True
        assert info.value.failure.clase == FailureClass.infraestructura

    def test_call_that_never_waited_is_made_if_the_cut_comes_during_a_cooldown_wait(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        # FR-013 y decision de 1d: sin espera propia (`attempt == 0`) la llamada se hace
        # igual, para detectar que la cuota reabrio.
        clock = make_clock(on_sleep=lambda _s: tracker.activate_rate_limit_cut("task"))
        tracker.extend_cooldown("task", clock.monotonic() + 30.0)
        fn = Script("ok")
        assert call(fn) == "ok"
        assert fn.calls == 1
        assert len(clock.sleeps) == 1


# ---- 1d: cooldown compartido por rol (FR-007, SC-007) ----


class TestSc007Cooldown:
    def test_other_calls_of_the_role_wait_for_the_cooldown_and_other_roles_do_not(
        self, make_clock: Callable[..., FakeClock], tracker: Any, caplog: Any
    ) -> None:
        caplog.set_level(logging.INFO, logger=LOGGER)
        holder: dict[str, Any] = {}

        def other_threads(_s: float) -> None:
            t = holder["clock"].monotonic()
            judge = Script("ok", clock=holder["clock"])
            call(judge, "judge")
            holder["judge"] = (judge.times[0] - t, len(holder["clock"].sleeps))
            task = Script("ok", clock=holder["clock"])
            call(task, "task")
            holder["task_time"] = task.times[0]

        clock = make_clock(uniform=_low, on_sleep=other_threads)
        holder["clock"] = clock
        t0 = clock.monotonic()
        fn = Script(rl_error(headers={"retry-after": "10"}), "ok")
        assert call(fn, "task", rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT) == "ok"
        assert holder["judge"] == (0.0, 0)  # otro rol: ni espera ni demora
        assert holder["task_time"] >= t0 + 10.0  # ninguna llamada del rol antes de T
        cooldown = [m for m in wait_lines(caplog) if "fuente=cooldown" in m]
        assert len(cooldown) == 1
        assert rate_waits(tracker)["waits"] == len(wait_lines(caplog))  # C4

    def test_reset_clears_the_cooldown(self, clock: FakeClock, tracker: Any) -> None:
        t0 = clock.monotonic()
        tracker.extend_cooldown("task", t0 + 50.0)
        tracker.reset()
        assert call(Script("ok")) == "ok"
        assert clock.sleeps == [] and clock.monotonic() == t0

    def test_cooldown_wait_does_not_consume_the_rate_limit_budget(
        self, clock: FakeClock, tracker: Any
    ) -> None:
        tracker.extend_cooldown("task", clock.monotonic() + 10.0)
        fn = Script(rl_error(headers={"retry-after": "1"}), "ok")
        assert call(fn, rate_limit_retries=1, rate_limit_max_wait=MAX_WAIT) == "ok"
        assert clock.total >= 11.0  # B2 (b): la espera previa de cooldown ocurrio

    def test_threads_of_the_role_wait_for_the_cooldown_in_a_pool(
        self, make_clock: Callable[..., FakeClock], tracker: Any, caplog: Any
    ) -> None:
        # SC-007 con hilos reales sobre el reloj simulado compartido (thread-safe, D20).
        from concurrent.futures import ThreadPoolExecutor

        caplog.set_level(logging.INFO, logger=LOGGER)
        holder: dict[str, Any] = {}
        # Los tres hilos leen el resto del cooldown antes de que alguno duerma: el
        # jitter se sortea entre esa lectura y la espera (con el reloj compartido,
        # sin esto el primero en dormir adelanta el tiempo de los demas).
        barrier = threading.Barrier(3, timeout=5)

        def jitter(a: float, _b: float) -> float:
            if threading.current_thread() is not threading.main_thread():
                barrier.wait()
            return a

        def launch_others(_s: float) -> None:
            scripts = [Script("ok", clock=holder["clock"]) for _ in range(3)]
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(lambda fn: call(fn, "task"), scripts))
            holder["results"] = results
            holder["times"] = [fn.times[0] for fn in scripts]

        clock = make_clock(uniform=jitter, on_sleep=launch_others)
        holder["clock"] = clock
        t0 = clock.monotonic()
        fn = Script(rl_error(headers={"retry-after": "10"}), "ok")
        assert call(fn, "task", rate_limit_retries=6, rate_limit_max_wait=MAX_WAIT) == "ok"
        assert holder["results"] == ["ok", "ok", "ok"]
        assert all(t >= t0 + 10.0 for t in holder["times"])
        assert fn.calls == 2
        cooldown = [m for m in wait_lines(caplog) if "fuente=cooldown" in m]
        assert len(cooldown) == 3  # una por hilo que difirio su llamada
        assert rate_waits(tracker)["waits"] == len(wait_lines(caplog)) == 4

    def test_cooldown_is_skipped_with_the_role_in_cut(self, clock: FakeClock, tracker: Any) -> None:
        # D19: la espera previa se omite con el rol en corte (el corte limpia el cooldown).
        tracker.extend_cooldown("task", clock.monotonic() + 30.0)
        tracker.activate_rate_limit_cut("task")
        tracker.extend_cooldown("task", clock.monotonic() + 30.0)
        assert tracker.cooldown_until("task") == float("-inf")
        assert call(Script("ok")) == "ok"
        assert clock.sleeps == []

    def test_a_thread_waits_again_only_if_the_cooldown_was_extended(
        self, make_clock: Callable[..., FakeClock], tracker: Any, caplog: Any
    ) -> None:
        # FR-007: re-espera solo si otro hilo extendio el cooldown mas alla de lo esperado.
        caplog.set_level(logging.INFO, logger=LOGGER)
        holder: dict[str, Any] = {}
        clock = make_clock(
            uniform=_low,
            on_sleep=lambda _s: tracker.extend_cooldown("task", holder["t0"] + 20.0),
        )
        holder["t0"] = clock.monotonic()
        tracker.extend_cooldown("task", holder["t0"] + 10.0)
        fn = Script("ok", clock=clock)
        assert call(fn) == "ok"
        assert fn.times[0] >= holder["t0"] + 20.0
        cooldown = [m for m in wait_lines(caplog) if "fuente=cooldown" in m]
        assert len(cooldown) == 2

    def test_each_waking_thread_adds_its_own_jitter(
        self, make_clock: Callable[..., FakeClock], tracker: Any
    ) -> None:
        counter = {"n": 0}

        def distinct(a: float, _b: float) -> float:
            counter["n"] += 1
            return a + 0.01 * counter["n"]

        clock = make_clock(uniform=distinct)
        start = clock.monotonic()
        tracker.extend_cooldown("task", start + 10.0)
        waits: list[float] = []
        for _ in range(3):
            clock.now = start
            before = len(clock.sleeps)
            call(Script("ok"))
            waits.append(sum(clock.durations[before:]))
        assert all(10.0 <= w <= 10.25 + 1e-9 for w in waits)
        assert len(set(waits)) == 3

    def test_time_sleep_noop_yields_a_single_cooldown_line(
        self, monkeypatch: pytest.MonkeyPatch, tracker: Any, caplog: Any
    ) -> None:
        # D20: con `time.sleep` sin efecto no se gira en vacio ni se repite la linea.
        from shared.llm.rate_limit import SystemClock, use_clock

        caplog.set_level(logging.INFO, logger=LOGGER)
        monkeypatch.setattr(time, "sleep", lambda _s: None)
        with use_clock(SystemClock()):
            tracker.extend_cooldown("task", time.monotonic() + 10.0)
            fn = Script("ok")
            assert call(fn) == "ok"
        cooldown = [m for m in wait_lines(caplog) if "fuente=cooldown" in m]
        assert len(cooldown) == 1
        assert fn.calls == 1


# ---- 1c: consola acotada al logger de limite de tasa (D6, FR-005, riesgo H3) ----


@pytest.fixture
def console() -> Iterator[logging.Logger]:
    """Instala `enable_rate_limit_console` y deja el logger como estaba al terminar."""
    from shared.llm.rate_limit import enable_rate_limit_console

    rl_logger = logging.getLogger(LOGGER)
    handlers, level = list(rl_logger.handlers), rl_logger.level
    root_handlers = list(logging.getLogger().handlers)
    enable_rate_limit_console()
    yield rl_logger
    rl_logger.handlers[:] = handlers
    rl_logger.setLevel(level)
    assert logging.getLogger().handlers == root_handlers


class TestRateLimitConsole:
    def test_wait_line_is_printed_with_the_info_prefix(
        self, console: logging.Logger, clock: FakeClock, capsys: Any
    ) -> None:
        call(Script(rl_error(headers={"retry-after": "2"}), "ok"), rate_limit_retries=6)
        out = capsys.readouterr().out
        assert out.count("[INFO]  Limite de tasa: rol=task") == 1
        assert f"modelo={MODEL}" in out

    def test_is_idempotent_and_touches_only_its_logger(
        self, console: logging.Logger, clock: FakeClock, capsys: Any
    ) -> None:
        from shared.llm.rate_limit import enable_rate_limit_console

        before = list(console.handlers)
        enable_rate_limit_console()
        assert console.handlers == before
        assert console.level == logging.INFO
        assert logging.getLogger("shared.llm").handlers == []
        call(Script(rl_error(headers={"retry-after": "1"}), "ok"), rate_limit_retries=6)
        assert capsys.readouterr().out.count("[INFO]  Limite de tasa") == 1

    def test_counter_failure_stays_warning_without_the_info_prefix(
        self, console: logging.Logger, tracker: Any, capsys: Any, caplog: Any
    ) -> None:
        caplog.set_level(logging.INFO)
        tracker.record(abort_failure())
        (record,) = [r for r in caplog.records if r.getMessage().startswith("Falla de LLM")]
        assert record.levelno == logging.WARNING
        assert record.name != LOGGER
        assert not record.name.startswith(LOGGER)
        out = capsys.readouterr().out
        assert "Falla de LLM" not in out and "[INFO]" not in out

    def test_a_closed_previous_stdout_does_not_break_the_next_line(
        self, console: logging.Logger, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Revision de 1c, A1: cambiar de stream no hace `flush` del anterior ya cerrado.
        first = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        monkeypatch.setattr(sys, "stdout", first)
        call(Script(rl_error(headers={"retry-after": "1"}), "ok"), rate_limit_retries=6)
        first.close()
        second = io.StringIO()
        monkeypatch.setattr(sys, "stdout", second)
        assert call(Script(rl_error(headers={"retry-after": "1"}), "ok"), rate_limit_retries=6)
        assert second.getvalue().count("[INFO]  Limite de tasa: rol=task") == 1
