"""SPEC-120 FR-001: uso real por fase y bucket, correcto con hilos y con probes."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from shared.llm.attribution import BaselineProbe
from shared.llm.failures import FailureClass, LLMCallFailure, LLMFailure
from shared.llm.usage import PHASES, UsageTracker, get_tracker, usage_phase


@pytest.fixture
def tracker():
    return UsageTracker()


@pytest.fixture
def shared_tracker():
    get_tracker().reset()
    yield get_tracker()
    get_tracker().reset()


def _tokens(tracker, phase, bucket="task"):
    data = tracker.phase_snapshot()[phase][bucket]
    return data["prompt_tokens"], data["completion_tokens"]


def test_starts_in_optimizacion_with_every_phase_at_zero(tracker):
    assert tracker.phase == "optimizacion"
    snap = tracker.phase_snapshot()
    assert set(snap) == set(PHASES) == {"optimizacion", "test", "atribucion", "referencia"}
    for buckets in snap.values():
        assert set(buckets) == {"task", "reflection", "judge"}
        assert all(b["calls"] == 0 for b in buckets.values())


def test_records_go_to_the_current_phase_and_total_is_unchanged(tracker):
    tracker.record("task", 100, 10)
    tracker.record("reflection", 50, 5)
    tracker.set_phase("test")
    tracker.record("task", 7, 3)
    tracker.record("judge", 20, 2)

    assert _tokens(tracker, "optimizacion") == (100, 10)
    assert _tokens(tracker, "optimizacion", "reflection") == (50, 5)
    assert _tokens(tracker, "test") == (7, 3)
    assert _tokens(tracker, "test", "judge") == (20, 2)
    assert set(tracker.snapshot()) == {"task", "reflection", "judge", "total_tokens"}
    assert tracker.snapshot()["task"] == {
        "calls": 2,
        "prompt_tokens": 107,
        "completion_tokens": 13,
    }


def test_reset_clears_phases_and_returns_to_optimizacion(tracker):
    tracker.set_phase("test")
    tracker.record("task", 1, 1)
    tracker.reset()
    assert tracker.phase == "optimizacion"
    assert _tokens(tracker, "test") == (0, 0)


def test_unknown_phase_is_rejected(tracker):
    with pytest.raises(ValueError, match="fase"):
        tracker.set_phase("produccion")
    with pytest.raises(ValueError, match="fase"), usage_phase("produccion"):
        pass


def test_workers_see_the_phase_even_if_created_before_the_change(tracker):
    """Un pool que ya existia al cambiar de fase registra en la fase vigente."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        barrier = threading.Barrier(4)
        list(pool.map(lambda _: barrier.wait(timeout=10), range(4)))
        tracker.set_phase("test")
        list(pool.map(lambda _: tracker.record("task", 1, 2), range(200)))

    assert _tokens(tracker, "test") == (200, 400)
    assert _tokens(tracker, "optimizacion") == (0, 0)


def test_override_is_local_to_its_thread(tracker):
    """Mientras un hilo corre un probe, los demas siguen en la fase de la corrida."""
    tracker.set_phase("test")
    inside, done = threading.Event(), threading.Event()

    def probe():
        with usage_phase("atribucion"):
            inside.set()
            assert done.wait(timeout=10)
            tracker.record("task", 5, 5)
        tracker.record("task", 1, 1)

    thread = threading.Thread(target=probe)
    thread.start()
    assert inside.wait(timeout=10)
    tracker.record("task", 10, 10)
    done.set()
    thread.join(timeout=10)

    assert _tokens(tracker, "atribucion") == (5, 5)
    assert _tokens(tracker, "test") == (11, 11)


@pytest.mark.parametrize("phase", ["optimizacion", "test"])
@pytest.mark.parametrize("fails", [False, True])
def test_attribution_probe_never_counts_in_the_current_phase(shared_tracker, phase, fails):
    """SC-004: el probe suma en `atribucion`, tambien si el baseline falla."""
    failure = LLMFailure(clase=FailureClass.entrada, rol="task", causa="x")

    def call_baseline(_case):
        shared_tracker.record("task", 30, 4)
        if fails:
            raise LLMCallFailure(failure)

    shared_tracker.set_phase(phase)
    probe = BaselineProbe(call_baseline)
    probe.attribute(failure, "c1", {}, is_baseline=False)
    shared_tracker.record("task", 1, 1)

    assert _tokens(shared_tracker, "atribucion") == (30, 4)
    assert _tokens(shared_tracker, phase) == (1, 1)
