"""
Tests de SPEC-104 (1a, GREEN en 1c): clasificador de la capa 1 y `FailureTracker`.

Sin red: los payloads HTTP de `tests/litellm_failure_payloads.py` (102 casos) se
inyectan en el transporte HTTP (`httpx.Client.send`) y la excepcion o respuesta
real de LiteLLM se pasa al clasificador de `shared/llm/failures.py` (FR-001,
FR-015, SC-009).

Los nombres siguen las decisiones D1 y D2 del plan
(`specs/plans/PLAN_SPEC-104_fallas_tecnicas_justas.md`), confirmadas o
corregidas en la subfase 1b. Roles del contador: los del codigo (`task`,
`reflection`, `judge`), como en `shared/llm/usage.py`.

"""

from __future__ import annotations

import importlib
import json
import threading
from collections.abc import Iterator
from types import ModuleType
from typing import Any

import dspy
import litellm
import pytest

from shared.llm.config import LLMConfig
from tests.litellm_failure_payloads import (
    ALL_FAILURE_CASES,
    PROVIDER_KWARGS,
    FailurePayloadCase,
)
from tests.test_litellm_failure_mapping import _call_completion, intercept_httpx


def _failures() -> ModuleType:
    return importlib.import_module("shared.llm.failures")


@pytest.fixture(autouse=True)
def _isolate_litellm_globals(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(litellm, "drop_params", False)
    monkeypatch.setattr(litellm, "num_retries", None)
    monkeypatch.setattr(litellm, "suppress_debug_info", True)
    yield


@pytest.fixture
def tracker() -> Iterator[Any]:
    t = _failures().get_failure_tracker()
    t.reset()
    yield t
    t.reset()


def _classify_case(case: FailurePayloadCase) -> Any:
    """Corre el payload contra LiteLLM real (sin red) y clasifica el resultado."""
    f = _failures()
    resp, exc, _ = _call_completion(
        case, drop_params=True, extra_kwargs={"num_retries": 0, "drop_params": True}
    )
    if exc is not None:
        return f.classify_exception(exc)
    return f.classify_response(resp)


def _expected(case: FailurePayloadCase) -> Any:
    """Clase esperada o `None` si el payload es una respuesta sana."""
    return None if case.spec104_class == "ok" else _failures().FailureClass(case.spec104_class)


# ==================== Clasificador de capa 1 sobre los 102 payloads ====================


class TestClassifierOnPayloads:
    @pytest.mark.parametrize("case", ALL_FAILURE_CASES, ids=lambda c: c.id)
    def test_layer1_class_matches_expected(self, case: FailurePayloadCase) -> None:
        assert _classify_case(case) == _expected(case)

    def test_failure_class_values_match_spec(self) -> None:
        names = {c.value for c in _failures().FailureClass}
        assert names == {
            "configuracion",
            "entrada",
            "infraestructura",
            "filtro_salida",
            "presupuesto",
            "sin_texto",
            "formato",
        }


class TestClassifierEdgeCases:
    def test_none_response_is_configuracion(self) -> None:
        # Regla 3: `litellm.completion` que devuelve None (bug 422 + drop_params)
        f = _failures()
        assert f.classify_response(None) == f.FailureClass.configuracion

    def test_unclassified_exception_is_configuracion(self) -> None:
        f = _failures()
        assert f.classify_exception(RuntimeError("boom")) == f.FailureClass.configuracion

    @pytest.mark.parametrize("body", [None, "texto plano", ["lista"], 42])
    def test_non_dict_body_is_read_defensively(self, body: Any) -> None:
        f = _failures()
        exc = _bad_request_with_body(body)
        assert f.classify_exception(exc) == f.FailureClass.configuracion

    def test_bad_request_body_code_content_filter_is_entrada(self) -> None:
        f = _failures()
        exc = _bad_request_with_body({"code": "content_filter"})
        assert f.classify_exception(exc) == f.FailureClass.entrada

    def test_checked_lm_context_window_is_entrada_with_litellm_cause(self) -> None:
        # CheckedLM (SPEC-105) clasifica la excepcion cruda de LiteLLM en el punto de
        # llamada: lanza LLMCallFailure `entrada` con el original en __cause__, sin el
        # disfraz de ContextWindowExceededError de dspy que hacia falta en 3.2.1.
        f = _failures()
        case = next(
            c
            for c in ALL_FAILURE_CASES
            if c.expected_exception == "ContextWindowExceededError" and c.case_type == "http_error"
        )
        cfg = LLMConfig(**{**PROVIDER_KWARGS[case.provider], "role": "task", "cache": False})
        lm = cfg.get_dspy_lm()
        with intercept_httpx(case), pytest.raises(f.LLMCallFailure) as exc_info:
            lm("hello")
        assert exc_info.value.failure.clase == f.FailureClass.entrada
        assert not isinstance(exc_info.value, dspy.utils.exceptions.ContextWindowExceededError)
        assert f.classify_exception(f.root_exception(exc_info.value)) == f.FailureClass.entrada

    def test_response_without_refusal_attribute_is_read_defensively(self) -> None:
        f = _failures()

        class _Msg:
            content = "texto"

        class _Choice:
            finish_reason = "stop"
            message = _Msg()

        class _Resp:
            choices = [_Choice()]

        assert f.classify_response(_Resp()) is None

    def test_refusal_wins_over_stop_without_text(self) -> None:
        f = _failures()

        class _Msg:
            content = None
            refusal = "no puedo ayudar"

        class _Choice:
            finish_reason = "stop"
            message = _Msg()

        class _Resp:
            choices = [_Choice()]

        assert f.classify_response(_Resp()) == f.FailureClass.filtro_salida


def _bad_request_with_body(body: Any) -> Exception:
    exc = litellm.BadRequestError(message="bad request", model="m", llm_provider="azure")
    exc.body = body
    return exc


# ==================== LLMFailure / LLMCallFailure ====================


class TestFailureTypes:
    def test_llm_failure_is_frozen(self) -> None:
        f = _failures()
        failure = f.LLMFailure(
            clase=f.FailureClass.sin_texto,
            rol="task",
            causa="EmptyContent",
            finish_reason="stop",
            case_id=None,
            atribucion=None,
        )
        with pytest.raises(Exception):  # noqa: B017 - FrozenInstanceError
            failure.rol = "judge"  # type: ignore[misc]

    def test_call_failure_carries_the_failure(self) -> None:
        f = _failures()
        failure = f.LLMFailure(
            clase=f.FailureClass.presupuesto,
            rol="judge",
            causa="length",
            finish_reason="length",
            case_id=None,
            atribucion=None,
        )
        err = f.LLMCallFailure(failure)
        assert isinstance(err, Exception)
        assert err.failure == failure


# ==================== FailureTracker ====================


def _failure(f: ModuleType, clase: str, rol: str = "task", **kw: Any) -> Any:
    return f.LLMFailure(
        clase=f.FailureClass(clase),
        rol=rol,
        causa=kw.pop("causa", "test"),
        finish_reason=kw.pop("finish_reason", None),
        case_id=kw.pop("case_id", None),
        atribucion=kw.pop("atribucion", None),
    )


def _attempts(tracker: Any, rol: str, n: int) -> None:
    for _ in range(n):
        tracker.record_attempt(rol)


class TestFailureTrackerCounts:
    def test_counts_by_class_and_role(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "task", 100)
        _attempts(tracker, "judge", 100)
        for _ in range(3):
            tracker.record(_failure(f, "sin_texto", "task"))
        tracker.record(_failure(f, "sin_texto", "judge"))
        counts = tracker.snapshot()["counts"]
        assert counts["sin_texto"]["task"] == 3
        assert counts["sin_texto"]["judge"] == 1
        assert not tracker.aborted

    def test_entrada_dato_counts_unique_cases(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "task", 100)
        for case_id in ("a", "a", "b", "a", "b"):
            tracker.record(_failure(f, "entrada", case_id=case_id, atribucion="externa"))
        snap = tracker.snapshot()
        assert sorted(snap["entrada_dato"]) == ["a", "b"]

    def test_snapshot_is_json_serializable(self, tracker: Any) -> None:
        f = _failures()
        tracker.record_attempt("task")
        tracker.record(_failure(f, "infraestructura"))
        json.dumps(tracker.snapshot())

    def test_reset_clears_counts_attempts_and_abort(self, tracker: Any) -> None:
        f = _failures()
        tracker.abort(_failure(f, "configuracion"), "401")
        tracker.record_attempt("task")
        tracker.reset()
        snap = tracker.snapshot()
        assert not tracker.aborted
        assert snap["counts"] == {} or all(
            v == 0 for by_role in snap["counts"].values() for v in by_role.values()
        )
        assert snap["entrada_dato"] == []

    def test_get_failure_tracker_is_singleton(self) -> None:
        f = _failures()
        assert f.get_failure_tracker() is f.get_failure_tracker()

    def test_concurrent_recording_is_exact(self, tracker: Any) -> None:
        f = _failures()
        n_threads, per_thread = 8, 100

        def worker() -> None:
            for _ in range(per_thread):
                tracker.record_attempt("task")
                # `formato` en tarea no tiene umbral: no aborta
                tracker.record(_failure(f, "formato"))

        threads = [threading.Thread(target=worker) for _ in range(n_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert tracker.snapshot()["counts"]["formato"]["task"] == n_threads * per_thread
        assert not tracker.aborted

    def test_check_abort_reads_consistent_state_under_lock(self, tracker: Any) -> None:
        """H-05: `check_abort` y `aborted` leen bajo el lock del tracker, nunca un
        dict `_abort` a medio actualizar por `_settle_pending_locked`."""
        f = _failures()
        failure = _failure(f, "configuracion", "task", causa="AuthenticationError")
        tracker.record_attempt("task", "val:0")
        tracker.abort(failure, "401")
        started = threading.Event()
        observed: list[tuple[int, str | None]] = []

        def reader() -> None:
            started.set()
            try:
                tracker.check_abort()
            except f.RunAborted as exc:
                observed.append((exc.conteo, exc.failure.case_id))

        with tracker._lock:
            t = threading.Thread(target=reader)
            t.start()
            started.wait(timeout=1.0)
            # Mientras el hilo principal tiene el lock y muta `_abort` a medias,
            # `check_abort` debe esperar el lock y ver el estado ya asentado.
            tracker._abort["failure"] = f.with_case(failure, "val:0")
            # Dar tiempo al hilo lector para intentar leer sin lock.
            t.join(timeout=0.05)
            tracker._abort["conteo"] = 1
            tracker._abort["intentos"] = 1
            tracker._abort["pendiente"] = False
        t.join(timeout=2.0)

        assert observed == [(1, "val:0")]


class TestFailureTrackerThresholds:
    def test_configuracion_aborts_on_first_occurrence(self, tracker: Any) -> None:
        f = _failures()
        tracker.abort(
            _failure(f, "configuracion", "reflection", causa="AuthenticationError"), "401"
        )
        assert tracker.aborted
        with pytest.raises(f.RunAborted) as exc_info:
            tracker.check_abort()
        msg = str(exc_info.value)
        assert "configuracion" in msg
        assert "reflection" in msg

    def test_call_layer_abort_count_includes_the_recorded_failure(
        self, tracker: Any, caplog: pytest.LogCaptureFixture
    ) -> None:
        # La capa de llamada fija el aborto antes de que el envoltorio cuente la
        # falla: el conteo y el ERROR salen despues del `record`, no con 0/N.
        f = _failures()
        failure = _failure(f, "configuracion", "task", causa="AuthenticationError")
        tracker.record_attempt("task", "val:1")
        with caplog.at_level("ERROR", logger=f.__name__):
            tracker.abort(failure, "401")
            assert not [r for r in caplog.records if r.levelname == "ERROR"]
            tracker.record(f.with_case(failure, "val:1"))
        errors = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert len(errors) == 1
        assert "conteo=1/1" in errors[0]
        snap = tracker.snapshot()
        assert snap["abort"]["conteo"] == snap["counts"]["configuracion"]["task"] == 1
        with pytest.raises(f.RunAborted) as exc_info:
            tracker.check_abort()
        assert exc_info.value.conteo == 1

    def test_unrecorded_call_layer_abort_is_logged_by_snapshot(
        self, tracker: Any, caplog: pytest.LogCaptureFixture
    ) -> None:
        f = _failures()
        tracker.abort(_failure(f, "configuracion", "task", causa="NoneResponse"), "None")
        with caplog.at_level("ERROR", logger=f.__name__):
            snap = tracker.snapshot()
            tracker.snapshot()
        errors = [r for r in caplog.records if r.levelname == "ERROR"]
        assert len(errors) == 1
        assert snap["abort"]["conteo"] == 0

    def test_check_abort_is_silent_when_not_aborted(self, tracker: Any) -> None:
        tracker.check_abort()

    def test_rate_above_default_threshold_aborts(self, tracker: Any) -> None:
        # infraestructura / task: umbral 0.10, minimo 20 intentos
        f = _failures()
        _attempts(tracker, "task", 20)
        for _ in range(2):  # 2/20 = 0.10, no supera
            tracker.record(_failure(f, "infraestructura"))
        assert not tracker.aborted
        tracker.record(_failure(f, "infraestructura"))  # 3/20 = 0.15
        assert tracker.aborted
        with pytest.raises(f.RunAborted) as exc_info:
            tracker.check_abort()
        assert "infraestructura" in str(exc_info.value)

    def test_below_min_attempts_does_not_abort(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "task", 5)
        for _ in range(5):
            tracker.record(_failure(f, "presupuesto"))
        assert not tracker.aborted

    def test_presupuesto_default_threshold_is_stricter(self, tracker: Any) -> None:
        # presupuesto / task: umbral 0.05, minimo 20 intentos
        f = _failures()
        _attempts(tracker, "task", 20)
        tracker.record(_failure(f, "presupuesto"))  # 1/20 = 0.05, no supera
        assert not tracker.aborted
        tracker.record(_failure(f, "presupuesto"))  # 2/20 = 0.10
        assert tracker.aborted

    def test_reflection_sums_all_classes_against_half(self, tracker: Any) -> None:
        # reflexion: cualquier clase sumada, umbral 0.50, minimo 4 intentos
        f = _failures()
        _attempts(tracker, "reflection", 4)
        tracker.record(_failure(f, "formato", "reflection"))
        tracker.record(_failure(f, "sin_texto", "reflection"))  # 2/4 = 0.50, no supera
        assert not tracker.aborted
        tracker.record(_failure(f, "infraestructura", "reflection"))  # 3/4
        assert tracker.aborted

    def test_reflection_total_abort_ending_with_presupuesto_does_not_suggest_max_tokens(
        self, tracker: Any
    ) -> None:
        """H-07: si reflexion aborta por `total` y la ultima falla fue `presupuesto`
        (1/4 <= 0.25), el mensaje no debe sugerir subir `max_tokens`."""
        f = _failures()
        _attempts(tracker, "reflection", 4)
        tracker.record(_failure(f, "formato", "reflection"))
        tracker.record(_failure(f, "sin_texto", "reflection"))
        tracker.record(_failure(f, "presupuesto", "reflection", causa="length"))
        assert tracker.aborted
        with pytest.raises(f.RunAborted) as exc_info:
            tracker.check_abort()
        assert exc_info.value.clave == "total"
        assert "clase=total" in str(exc_info.value)
        assert "max_tokens" not in str(exc_info.value)

    def test_task_candidate_attributed_classes_have_no_threshold(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "task", 100)
        for _ in range(100):
            tracker.record(_failure(f, "entrada", atribucion="candidato"))
            tracker.record(_failure(f, "presupuesto", atribucion="candidato"))
            tracker.record(_failure(f, "formato"))
        assert not tracker.aborted

    def test_entrada_dato_threshold_uses_unique_cases(self, tracker: Any) -> None:
        # 1b: tasa = casos unicos entrada_dato / casos unicos intentados en tarea
        # (no intentos). 5 candidatos sobre los mismos 20 casos: 100 intentos.
        f = _failures()
        for _ in range(5):
            for i in range(20):
                tracker.record_attempt("task", case_id=f"c{i}")
        for _ in range(10):  # el mismo caso repetido no sube la tasa
            tracker.record(_failure(f, "entrada", case_id="c0", atribucion="externa"))
        tracker.record(_failure(f, "entrada", case_id="c1", atribucion="externa"))
        assert not tracker.aborted  # 2/20 = 0.10, no supera
        tracker.record(_failure(f, "entrada", case_id="c2", atribucion="externa"))
        assert tracker.aborted  # 3/20 = 0.15 (sobre intentos seria 3/100)

    def test_entrada_dato_min_attempts_counts_unique_cases(self, tracker: Any) -> None:
        # Minimo de 20 sobre casos unicos: 100 intentos sobre 10 casos no alcanzan
        f = _failures()
        for _ in range(10):
            for i in range(10):
                tracker.record_attempt("task", case_id=f"c{i}")
        for i in range(5):
            tracker.record(_failure(f, "entrada", case_id=f"c{i}", atribucion="externa"))
        assert not tracker.aborted

    def test_count_keys_carry_task_attribution(self, tracker: Any) -> None:
        # Claves de conteo de la spec: entrada_candidato / entrada_dato y
        # presupuesto_candidato / presupuesto; entrada_dato cuenta casos unicos
        f = _failures()
        _attempts(tracker, "task", 100)
        tracker.record(_failure(f, "entrada", case_id="a", atribucion="candidato"))
        tracker.record(_failure(f, "entrada", case_id="b", atribucion="externa"))
        tracker.record(_failure(f, "entrada", case_id="b", atribucion="externa"))
        tracker.record(_failure(f, "presupuesto", case_id="c", atribucion="candidato"))
        tracker.record(_failure(f, "presupuesto", case_id="d", atribucion="externa"))
        tracker.record(_failure(f, "entrada", "judge", case_id="e"))
        counts = tracker.snapshot()["counts"]
        assert counts["entrada_candidato"]["task"] == 1
        assert counts["entrada_dato"]["task"] == 1
        assert counts["presupuesto_candidato"]["task"] == 1
        assert counts["presupuesto"]["task"] == 1
        assert counts["entrada"]["judge"] == 1

    def test_judge_entrada_threshold_is_010_with_min_20(self, tracker: Any) -> None:
        # Decidido tras 1b: `entrada` en juez con umbral 0.10 y minimo 20 intentos
        f = _failures()
        _attempts(tracker, "judge", 19)
        for _ in range(19):  # bajo el minimo: no aborta aunque la tasa sea 1.0
            tracker.record(_failure(f, "entrada", "judge"))
        assert not tracker.aborted
        tracker.reset()
        _attempts(tracker, "judge", 20)
        for _ in range(2):  # 2/20 = 0.10, no supera
            tracker.record(_failure(f, "entrada", "judge"))
        assert not tracker.aborted
        tracker.record(_failure(f, "entrada", "judge"))  # 3/20 = 0.15
        assert tracker.aborted
        with pytest.raises(f.RunAborted) as exc_info:
            tracker.check_abort()
        assert "entrada" in str(exc_info.value)
        assert "judge" in str(exc_info.value)

    def test_judge_formato_has_threshold(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "judge", 20)
        for _ in range(3):
            tracker.record(_failure(f, "formato", "judge"))
        assert tracker.aborted

    def test_configure_overrides_thresholds_and_min_attempts(self, tracker: Any) -> None:
        f = _failures()
        # 1b: min_attempts por rol (la spec fija 20 en tarea/juez y 4 en reflexion)
        tracker.configure(thresholds={"infraestructura": {"task": 0.9}}, min_attempts={"task": 2})
        _attempts(tracker, "task", 10)
        for _ in range(5):
            tracker.record(_failure(f, "infraestructura"))
        assert not tracker.aborted
        for _ in range(5):
            tracker.record(_failure(f, "infraestructura"))  # 10/10 > 0.9
        assert tracker.aborted


# ============ SPEC-115 (1a RED, 1b GREEN): limite de tasa en el contador ============


def _rl(rol: str = "task", *, rate_limit: bool = True, inmediato: bool = False) -> Any:
    """Falla de `infraestructura`; los campos de SPEC-115 se pasan por keyword."""
    f = _failures()
    return f.LLMFailure(
        f.FailureClass.infraestructura,
        rol,
        "RateLimitError",
        es_limite_tasa=rate_limit,
        aborto_inmediato=inmediato,
    )


class TestRateLimitFailureFields:
    def test_defaults_keep_existing_constructions_valid(self) -> None:
        f = _failures()
        failure = f.LLMFailure(f.FailureClass.infraestructura, "task", "X")
        assert failure.es_limite_tasa is False
        assert failure.aborto_inmediato is False

    def test_with_case_keeps_the_flags(self) -> None:
        f = _failures()
        copy = f.with_case(_rl(inmediato=True), "c1", "externa")
        assert copy.es_limite_tasa is True and copy.aborto_inmediato is True
        assert copy.case_id == "c1"

    def test_flag_does_not_change_the_count_keys(self, tracker: Any) -> None:
        f = _failures()
        tracker.record(_rl())
        tracker.record(_rl(rate_limit=False))
        assert tracker.snapshot()["counts"] == {"infraestructura": {"task": 2}}
        assert f.count_key(_rl()) == f.count_key(_rl(rate_limit=False))


class TestRateLimitConfigure:
    def test_defaults(self, tracker: Any) -> None:
        assert tracker.rate_limit_retries == 6
        assert tracker.rate_limit_max_wait == 120.0

    def test_valid_values_are_applied(self, tracker: Any) -> None:
        tracker.configure(rate_limit_retries=0, rate_limit_max_wait=0)
        assert (tracker.rate_limit_retries, tracker.rate_limit_max_wait) == (0, 0)
        tracker.configure(rate_limit_retries=2, rate_limit_max_wait=30.5)
        assert (tracker.rate_limit_retries, tracker.rate_limit_max_wait) == (2, 30.5)

    def test_partial_configure_keeps_the_other_value(self, tracker: Any) -> None:
        tracker.configure(rate_limit_retries=2)
        assert tracker.rate_limit_max_wait == 120.0

    @pytest.mark.parametrize("bad", [-1, True, "3", 1.5, [2]])
    def test_invalid_retries_raise(self, tracker: Any, bad: Any) -> None:
        with pytest.raises(ValueError, match="rate_limit_retries"):
            tracker.configure(rate_limit_retries=bad)
        assert tracker.rate_limit_retries == 6

    @pytest.mark.parametrize("bad", [-1, -0.5, True, "5", float("nan"), float("inf")])
    def test_invalid_max_wait_raise(self, tracker: Any, bad: Any) -> None:
        with pytest.raises(ValueError, match="rate_limit_max_wait"):
            tracker.configure(rate_limit_max_wait=bad)
        assert tracker.rate_limit_max_wait == 120.0

    def test_reset_restores_the_defaults(self, tracker: Any) -> None:
        tracker.configure(rate_limit_retries=1, rate_limit_max_wait=5)
        tracker.reset()
        assert (tracker.rate_limit_retries, tracker.rate_limit_max_wait) == (6, 120.0)


class TestRateLimitWaitsInSnapshot:
    def test_all_roles_start_at_zero(self, tracker: Any) -> None:
        f = _failures()
        waits = tracker.snapshot()["rate_limit_waits"]
        assert set(waits) == set(f.ROLES)
        for rol in f.ROLES:
            assert waits[rol] == {"waits": 0, "seconds": 0.0, "cortes": 0}

    def test_waits_and_seconds_accumulate_per_role(self, tracker: Any) -> None:
        tracker.start_rate_limit_wait("task")
        tracker.start_rate_limit_wait("task")
        tracker.add_rate_limit_seconds("task", 1.23456)
        tracker.add_rate_limit_seconds("task", 2.0)
        tracker.start_rate_limit_wait("judge")
        waits = tracker.snapshot()["rate_limit_waits"]
        assert waits["task"] == {"waits": 2, "seconds": 3.235, "cortes": 0}
        assert waits["judge"]["waits"] == 1 and waits["reflection"]["waits"] == 0

    def test_unknown_role_is_rejected(self, tracker: Any) -> None:
        with pytest.raises(ValueError):
            tracker.start_rate_limit_wait("planner")

    def test_waits_do_not_touch_counts_nor_attempts(self, tracker: Any) -> None:
        tracker.start_rate_limit_wait("task")
        tracker.add_rate_limit_seconds("task", 5.0)
        snap = tracker.snapshot()
        assert snap["counts"] == {} and snap["attempts"]["task"] == 0


class TestRetryBudgetInSnapshot:
    """D-036: `run.json` dice con que presupuesto de reintentos corrio."""

    def test_defaults(self, tracker: Any) -> None:
        assert tracker.snapshot()["retry_budget"] == {
            "infra_retries": tracker.infra_retries,
            "rate_limit_retries": 6,
            "rate_limit_max_wait": 120.0,
        }

    def test_configured_values(self, tracker: Any) -> None:
        tracker.configure(infra_retries=1, rate_limit_retries=2, rate_limit_max_wait=30)
        assert tracker.snapshot()["retry_budget"] == {
            "infra_retries": 1,
            "rate_limit_retries": 2,
            "rate_limit_max_wait": 30,
        }


class TestSnapshotKeys:
    """Sin marca (verde hoy): `rate_limit_waits` agrega una clave, no quita las vigentes."""

    def test_snapshot_keeps_the_existing_keys(self, tracker: Any) -> None:
        keys = set(tracker.snapshot())
        assert {"counts", "attempts", "unique_cases", "entrada_dato", "aborted", "abort"} <= keys


class TestRateLimitCut:
    def test_activate_is_true_only_the_first_time_and_counts_once(self, tracker: Any) -> None:
        assert tracker.rate_limit_cut("task") is False
        assert tracker.activate_rate_limit_cut("task") is True
        assert tracker.activate_rate_limit_cut("task") is False
        assert tracker.rate_limit_cut("task") is True
        assert tracker.snapshot()["rate_limit_waits"]["task"]["cortes"] == 1

    def test_clear_returns_whether_it_was_active(self, tracker: Any) -> None:
        assert tracker.clear_rate_limit_cut("task") is False
        tracker.activate_rate_limit_cut("task")
        assert tracker.clear_rate_limit_cut("task") is True
        assert tracker.rate_limit_cut("task") is False
        tracker.activate_rate_limit_cut("task")
        assert tracker.snapshot()["rate_limit_waits"]["task"]["cortes"] == 2

    def test_cut_is_per_role_and_touches_neither_counts_nor_abort(self, tracker: Any) -> None:
        tracker.activate_rate_limit_cut("task")
        assert tracker.rate_limit_cut("judge") is False
        assert tracker.snapshot()["counts"] == {} and not tracker.aborted

    def test_reset_clears_cut_waits_and_cortes(self, tracker: Any) -> None:
        tracker.activate_rate_limit_cut("task")
        tracker.start_rate_limit_wait("task")
        tracker.add_rate_limit_seconds("task", 4.0)
        tracker.reset()
        assert tracker.rate_limit_cut("task") is False
        zero = {"waits": 0, "seconds": 0.0, "cortes": 0}
        assert tracker.snapshot()["rate_limit_waits"]["task"] == zero

    def test_cut_state_is_thread_safe(self, tracker: Any) -> None:
        results: list[bool] = []
        barrier = threading.Barrier(8)

        def worker() -> None:
            barrier.wait()
            results.append(tracker.activate_rate_limit_cut("task"))

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert results.count(True) == 1
        assert tracker.snapshot()["rate_limit_waits"]["task"]["cortes"] == 1


class TestIsRateLimitAbort:
    """SC-008 sobre el estado del contador (no sobre la excepcion)."""

    def test_exit_code_constant_is_75_and_reexported(self) -> None:
        import shared.llm as shared_llm

        assert _failures().EXIT_RATE_LIMIT == 75
        assert shared_llm.EXIT_RATE_LIMIT == 75

    def test_no_abort_is_not_rate_limit(self, tracker: Any) -> None:
        assert tracker.is_rate_limit_abort() is False

    @staticmethod
    def _task_infra_abort(tracker: Any, rate_limit_flags: list[bool]) -> None:
        tracker.configure(min_attempts={"task": 3})
        _attempts(tracker, "task", 3)
        for flag in rate_limit_flags:
            tracker.record(_rl(rate_limit=flag))
        assert tracker.aborted

    def test_task_infra_abort_with_2_of_3_is_rate_limit(self, tracker: Any) -> None:
        self._task_infra_abort(tracker, [True, True, False])
        assert tracker.is_rate_limit_abort() is True

    def test_task_infra_abort_with_1_of_3_is_not(self, tracker: Any) -> None:
        self._task_infra_abort(tracker, [True, False, False])
        assert tracker.is_rate_limit_abort() is False

    def test_exactly_half_is_not_a_majority(self, tracker: Any) -> None:
        self._task_infra_abort(tracker, [True, False])
        assert tracker.is_rate_limit_abort() is False

    def test_reflection_total_abort_with_3_of_4_is_rate_limit(self, tracker: Any) -> None:
        _attempts(tracker, "reflection", 4)
        for flag in (True, True, True, False):
            tracker.record(_rl("reflection", rate_limit=flag))
        assert tracker.aborted and tracker.snapshot()["abort"]["clase"] == "total"
        assert tracker.is_rate_limit_abort() is True

    def test_reflection_total_abort_with_1_of_4_is_not(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "reflection", 4)
        tracker.record(_rl("reflection", rate_limit=True))
        for _ in range(3):
            tracker.record(_failure(f, "sin_texto", "reflection"))
        assert tracker.aborted
        assert tracker.is_rate_limit_abort() is False

    def test_insufficient_quota_abort_is_rate_limit_even_with_other_failures(
        self, tracker: Any
    ) -> None:
        for _ in range(3):
            tracker.record(_rl(rate_limit=False))
        tracker.record(_rl(inmediato=True))
        assert tracker.aborted
        assert "insufficient_quota" in tracker.snapshot()["abort"]["motivo"]
        assert tracker.is_rate_limit_abort() is True

    def test_immediate_abort_ignores_threshold_and_min_attempts(self, tracker: Any) -> None:
        assert tracker.snapshot()["attempts"]["task"] == 0
        tracker.record(_rl(inmediato=True))
        assert tracker.aborted

    def test_size_429_does_not_add_up(self, tracker: Any) -> None:
        self._task_infra_abort(tracker, [False, False, False])
        assert tracker.is_rate_limit_abort() is False

    def test_other_abort_keys_are_not_rate_limit(self, tracker: Any) -> None:
        f = _failures()
        _attempts(tracker, "task", 20)
        tracker.record(_rl())
        for _ in range(3):
            tracker.record(_failure(f, "sin_texto", "task"))
        assert tracker.aborted and tracker.snapshot()["abort"]["clase"] == "sin_texto"
        assert tracker.is_rate_limit_abort() is False

    def test_reset_forgets_the_rate_limit_count(self, tracker: Any) -> None:
        self._task_infra_abort(tracker, [True, True, True])
        tracker.reset()
        self._task_infra_abort(tracker, [False, False, False])
        assert tracker.is_rate_limit_abort() is False
