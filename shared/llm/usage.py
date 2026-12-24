"""
Real token usage tracking for LLM calls.

Accumulates the actual token consumption reported by the provider
(litellm/DSPy ``response.usage``) instead of relying on fixed per-case
estimates. Tokens are split into three buckets (SPEC-106 FR-004):

- ``task``: calls made by the task/student model (candidate evaluation).
- ``reflection``: calls made by the reflection/teacher model.
- ``judge``: calls made by the LLM-as-judge (RAG adapter). It has its own
  bucket so it can be priced with its own model; the CSV column
  ``Tokens Reflection`` sums reflection + judge (``reflection_tokens_for_csv``).

The tracker is a process-level singleton: LLM calls happen at several
points without a tracker being threaded through, so callers record into
the shared instance. Entry points are expected to ``reset()`` at the
start of a run and ``snapshot()`` at the end.
"""

import math
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field

_BUCKETS = ("task", "reflection", "judge")

# Run phases (SPEC-120 FR-001). The current one is tracker state, so every worker
# thread sees it; only `usage_phase` overrides it, for the calls of its own thread.
PHASES = ("optimizacion", "test", "atribucion", "referencia")
_DEFAULT_PHASE = PHASES[0]
_phase_override: ContextVar[str | None] = ContextVar("usage_phase_override", default=None)


def _check_phase(phase: str) -> str:
    if phase not in PHASES:
        raise ValueError(f"fase de uso desconocida: {phase!r} (validas: {', '.join(PHASES)})")
    return phase


@contextmanager
def usage_phase(phase: str) -> Iterator[None]:
    """Record the calls made by this thread inside the block under ``phase``."""
    token = _phase_override.set(_check_phase(phase))
    try:
        yield
    finally:
        _phase_override.reset(token)


@dataclass
class UsageBucket:
    """Accumulated usage for a single role."""

    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class PhaseBucket(UsageBucket):
    """Usage of a role within a phase; also counts the calls without reported tokens."""

    calls_without_tokens: int = 0


@dataclass
class TelemetryBucket:
    """Additive per-call telemetry for a single role (SPEC-125 FR-020)."""

    calls: int = 0
    reasoning_tokens: int = 0
    reasoning_zero_calls: int = 0
    retries: int = 0
    latencies_s: list[float] = field(default_factory=list)
    reasoning_tokens_per_call: list[int | None] = field(default_factory=list)
    completion_tokens_per_call: list[int | None] = field(default_factory=list)


def _percentile(sorted_values: list[float], pct: float) -> float | None:
    """Linear-interpolated percentile over a pre-sorted non-empty list."""
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return round(sorted_values[0], 4)
    pos = (len(sorted_values) - 1) * pct / 100.0
    lo = math.floor(pos)
    hi = math.ceil(pos)
    val = sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)
    return round(val, 4)


def _new_telemetry_buckets() -> dict[str, TelemetryBucket]:
    return {name: TelemetryBucket() for name in _BUCKETS}


def _normalize_role(role: str) -> str:
    """Map a raw role/model_name to its usage bucket.

    'reflection' and 'judge' keep their own bucket; everything else (task,
    embedding probes, unknown) lands in 'task'.
    """
    name = (role or "").lower()
    return name if name in ("reflection", "judge") else "task"


def _new_buckets() -> dict:
    return {name: UsageBucket() for name in _BUCKETS}


class UsageTracker:
    """Thread-safe accumulator of real token usage, split by role bucket."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._init_state()

    def _init_state(self) -> None:
        self._buckets = _new_buckets()
        self._telemetry = _new_telemetry_buckets()
        self._phase = _DEFAULT_PHASE
        self._phases = {phase: {name: PhaseBucket() for name in _BUCKETS} for phase in PHASES}

    def reset(self) -> None:
        """Clear all accumulated usage and return to the first phase."""
        with self._lock:
            self._init_state()

    @property
    def phase(self) -> str:
        """Current run phase (without the per-thread override)."""
        with self._lock:
            return self._phase

    def set_phase(self, phase: str) -> None:
        """Set the run phase for every thread (SPEC-120 FR-001)."""
        _check_phase(phase)
        with self._lock:
            self._phase = phase

    def record(self, role: str, prompt_tokens: int, completion_tokens: int) -> None:
        """Add a single call's token counts to the appropriate bucket."""
        bucket_name = _normalize_role(role)
        with self._lock:
            phase = _phase_override.get() or self._phase
            phase_bucket = self._phases[phase][bucket_name]
            if not prompt_tokens and not completion_tokens:
                phase_bucket.calls_without_tokens += 1
            for bucket in (self._buckets[bucket_name], phase_bucket):
                bucket.calls += 1
                bucket.prompt_tokens += int(prompt_tokens or 0)
                bucket.completion_tokens += int(completion_tokens or 0)

    def record_telemetry(
        self,
        role: str,
        reasoning_tokens: int | None,
        *,
        latency_s: float | None = None,
        retries: int = 0,
        completion_tokens: int | None = None,
    ) -> None:
        """Add per-call reasoning/completion tokens, successful attempt latency and retries.

        The ``*_per_call`` lists get one entry per call, in completion order (None =
        not reported). With several threads that order is not the dataset order.
        """
        bucket_name = _normalize_role(role)
        with self._lock:
            bucket = self._telemetry[bucket_name]
            bucket.calls += 1
            if reasoning_tokens is not None and int(reasoning_tokens) > 0:
                bucket.reasoning_tokens += int(reasoning_tokens)
            else:
                bucket.reasoning_zero_calls += 1
            bucket.reasoning_tokens_per_call.append(
                None if reasoning_tokens is None else int(reasoning_tokens)
            )
            bucket.completion_tokens_per_call.append(completion_tokens)
            if latency_s is not None:
                bucket.latencies_s.append(round(float(latency_s), 4))
            bucket.retries += max(0, int(retries))

    def snapshot(self) -> dict:
        """Return a serializable snapshot of accumulated usage.

        Shape::

            {
              "task":       {"calls", "prompt_tokens", "completion_tokens"},
              "reflection": {"calls", "prompt_tokens", "completion_tokens"},
              "judge":      {"calls", "prompt_tokens", "completion_tokens"},
              "total_tokens": int,
            }
        """
        with self._lock:
            snap = {name: asdict(self._buckets[name]) for name in _BUCKETS}
            total = sum(self._buckets[name].total_tokens for name in _BUCKETS)
        snap["total_tokens"] = total
        return snap

    def phase_snapshot(self) -> dict[str, dict[str, dict[str, int]]]:
        """Return usage per phase and bucket; its sum equals ``snapshot()``."""
        with self._lock:
            return {
                phase: {name: asdict(bucket) for name, bucket in buckets.items()}
                for phase, buckets in self._phases.items()
            }

    def telemetry_snapshot(self) -> dict:
        """Return additive per-role reasoning and pure-call latency telemetry."""
        with self._lock:
            snap = {}
            for name in _BUCKETS:
                b = self._telemetry[name]
                lats = list(b.latencies_s)
                sorted_lats = sorted(lats)
                mean_s = round(sum(sorted_lats) / len(sorted_lats), 4) if sorted_lats else None
                snap[name] = {
                    "calls": b.calls,
                    "reasoning_tokens": b.reasoning_tokens,
                    "reasoning_zero_calls": b.reasoning_zero_calls,
                    "retries": b.retries,
                    "reasoning_tokens_per_call": list(b.reasoning_tokens_per_call),
                    "completion_tokens_per_call": list(b.completion_tokens_per_call),
                    "latencies_s": lats,
                    "latency_mean_s": mean_s,
                    "latency_p50_s": _percentile(sorted_lats, 50.0),
                    "latency_p95_s": _percentile(sorted_lats, 95.0),
                }
        return snap


def reflection_tokens_for_csv(usage: dict) -> int:
    """Tokens of the ``Tokens Reflection`` CSV column: reflection + judge."""
    return sum(
        (usage.get(name) or {}).get("prompt_tokens", 0)
        + (usage.get(name) or {}).get("completion_tokens", 0)
        for name in ("reflection", "judge")
    )


# Process-level singleton.
_tracker = UsageTracker()


def get_tracker() -> UsageTracker:
    """Return the shared process-level UsageTracker."""
    return _tracker


def extract_usage(response) -> tuple[int, int]:
    """Extract (prompt_tokens, completion_tokens) from a litellm/DSPy response.

    Defensive: returns (0, 0) when usage is missing or malformed, so a
    provider that omits usage never breaks the call path.
    """
    usage = getattr(response, "usage", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage")
    if usage is None:
        return 0, 0

    def _get(obj, key):
        if isinstance(obj, dict):
            return obj.get(key, 0)
        return getattr(obj, key, 0)

    return int(_get(usage, "prompt_tokens") or 0), int(_get(usage, "completion_tokens") or 0)


def extract_reasoning_tokens(response) -> int | None:
    """Extract `completion_tokens_details.reasoning_tokens` when exposed by LiteLLM."""
    usage = getattr(response, "usage", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage")
    if usage is None:
        return None
    details = (
        usage.get("completion_tokens_details")
        if isinstance(usage, dict)
        else getattr(usage, "completion_tokens_details", None)
    )
    if details is None:
        return None
    value = (
        details.get("reasoning_tokens")
        if isinstance(details, dict)
        else getattr(details, "reasoning_tokens", None)
    )
    if value is None:
        return None
    return int(value)


def record_usage(role: str, response) -> None:
    """Extract usage from a response and record it under the given role."""
    prompt_tokens, completion_tokens = extract_usage(response)
    _tracker.record(role, prompt_tokens, completion_tokens)


def record_telemetry(
    role: str,
    response,
    *,
    latency_s: float | None = None,
    retries: int = 0,
) -> None:
    """Extract reasoning tokens and record call telemetry under the given role."""
    reasoning_tokens = extract_reasoning_tokens(response)
    _, completion_tokens = extract_usage(response)
    _tracker.record_telemetry(
        role,
        reasoning_tokens,
        latency_s=latency_s,
        retries=retries,
        completion_tokens=completion_tokens,
    )
