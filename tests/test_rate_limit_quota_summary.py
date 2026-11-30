"""Resumen de cuota (cabeceras x-ratelimit-*) en la linea INFO de espera de SPEC-115."""

from types import SimpleNamespace

from shared.llm.rate_limit import quota_summary


def _exc(headers):
    return SimpleNamespace(litellm_response_headers=headers)


def test_quota_summary_with_tokens_and_requests():
    exc = _exc(
        {
            "x-ratelimit-remaining-tokens": "1200",
            "x-ratelimit-limit-tokens": "150000",
            "x-ratelimit-remaining-requests": "0",
            "x-ratelimit-limit-requests": "900",
        }
    )
    assert quota_summary(exc) == " cuota[tokens=1200/150000 req=0/900]"


def test_quota_summary_partial_headers():
    exc = _exc({"x-ratelimit-limit-tokens": "80000"})
    assert quota_summary(exc) == " cuota[tokens=?/80000]"


def test_quota_summary_without_headers_is_empty():
    assert quota_summary(_exc({})) == ""
    assert quota_summary(object()) == ""
