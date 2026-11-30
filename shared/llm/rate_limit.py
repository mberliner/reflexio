"""
Limite de tasa del proveedor (SPEC-115): funciones puras, reloj inyectable y estado.

Sin `dspy` y sin importar nada de `shared.llm` (la direccion es `failures.py ->
rate_limit.py`): quien llama pasa la excepcion raiz ya resuelta con
`root_exception`. Las cabeceras del proveedor se leen con `getattr` sobre la
excepcion (en LiteLLM llegan en `litellm_response_headers`), sin importar `litellm`.
"""

from __future__ import annotations

import logging
import math
import random
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime
from typing import Any, Protocol

RATE_LIMIT_LOGGER = "shared.llm.rate_limit"

# Cabeceras de espera, por prioridad: (nombre, divisor para pasar a segundos).
_HEADER_PRIORITY: tuple[tuple[str, float], ...] = (
    ("retry-after-ms", 1000.0),
    ("x-ms-retry-after-ms", 1000.0),
    ("retry-after", 1.0),
)

MOTIVO_INSUFFICIENT_QUOTA = "insufficient_quota"
MOTIVO_RETRY_AFTER_EXCEDE_TOPE = "retry_after_excede_tope"
MOTIVO_REQUEST_TOO_LARGE = "request_too_large"


# ==================== Reloj inyectable (D1, D15) ====================


class Clock(Protocol):
    """Reloj de la espera de limite de tasa."""

    def monotonic(self) -> float: ...

    def time(self) -> float: ...

    def sleep(self, seconds: float) -> None: ...

    def uniform(self, a: float, b: float) -> float: ...


class SystemClock:
    """Reloj real; resuelve cada funcion en la llamada (respeta parches de `time.sleep`)."""

    def monotonic(self) -> float:
        return time.monotonic()

    def time(self) -> float:
        return time.time()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def uniform(self, a: float, b: float) -> float:
        return random.uniform(a, b)


_clock: Clock = SystemClock()


def get_clock() -> Clock:
    """Reloj vigente de la espera de limite de tasa."""
    return _clock


@contextmanager
def use_clock(clock: Clock) -> Iterator[Clock]:
    """Instala `clock` mientras dure el bloque (tests); restaura el anterior al salir."""
    global _clock
    previous = _clock
    _clock = clock
    try:
        yield clock
    finally:
        _clock = previous


# ==================== Aviso visible (D6, FR-005) ====================

_CONSOLE_FORMAT = "[INFO]  %(message)s"


class _CurrentStdoutHandler(logging.StreamHandler):
    """Escribe en el `sys.stdout` vigente al emitir (lo ve `capsys` y un `stdout` reconfigurado)."""

    def __init__(self) -> None:
        super().__init__(sys.stdout)

    def emit(self, record: logging.LogRecord) -> None:
        # Asignacion directa: `setStream` hace `flush` del stream anterior fuera del `try`
        # de `emit` y rompe la llamada si ese stream ya esta cerrado. El lock lo toma
        # `Handler.handle`.
        self.stream = sys.stdout
        super().emit(record)


def enable_rate_limit_console() -> None:
    """
    Muestra en consola las lineas `INFO` del logger `shared.llm.rate_limit`, y solo esas.

    Idempotente. MUST NOT tocar el logger raiz ni `shared.llm` (FR-005): un handler en
    `shared.llm` desactivaria el `lastResort` de los WARNING del contador.
    """
    rl_logger = logging.getLogger(RATE_LIMIT_LOGGER)
    rl_logger.setLevel(logging.INFO)
    if any(isinstance(h, _CurrentStdoutHandler) for h in rl_logger.handlers):
        return
    handler = _CurrentStdoutHandler()
    handler.setLevel(logging.INFO)
    handler.setFormatter(logging.Formatter(_CONSOLE_FORMAT))
    rl_logger.addHandler(handler)


# ==================== Cabeceras (FR-002) ====================


def _header_mapping(candidate: Any) -> Mapping[str, str]:
    """Mapa de cabeceras sin distinguir mayusculas; vacio si `candidate` no es un mapa."""
    if candidate is None:
        return {}
    try:
        items = list(candidate.items())
    except Exception:
        return {}
    return {str(k).lower(): v for k, v in items}


def _header_sources(root: Any) -> list[Mapping[str, str]]:
    """Las tres fuentes de FR-002, en orden, sin lanzar."""
    sources: list[Any] = []
    for getter in (
        lambda r: r.litellm_response_headers,
        lambda r: r.response.headers,
        lambda r: r.headers,
    ):
        try:
            sources.append(getter(root))
        except Exception:
            sources.append(None)
    return [_header_mapping(s) for s in sources]


def response_headers(root: Any) -> Mapping[str, str]:
    """Cabeceras de la excepcion: la primera fuente que trae cada clave gana. Nunca lanza."""
    merged: dict[str, str] = {}
    for source in _header_sources(root):
        for key, value in source.items():
            merged.setdefault(key, value)
    return merged


def quota_summary(root: Any) -> str:
    """
    Diagnostico de cuota para la linea `INFO` de espera, de las cabeceras
    `x-ratelimit-*` del 429 (limite efectivo vs restante de tokens y peticiones).

    Cadena vacia si el proveedor no las envia. Solo informa: no interviene en la
    decision ni en la espera. Nunca lanza.
    """
    headers = response_headers(root)
    parts: list[str] = []
    for etiqueta, remaining, limit in (
        ("tokens", "x-ratelimit-remaining-tokens", "x-ratelimit-limit-tokens"),
        ("req", "x-ratelimit-remaining-requests", "x-ratelimit-limit-requests"),
    ):
        if remaining in headers or limit in headers:
            parts.append(f"{etiqueta}={headers.get(remaining, '?')}/{headers.get(limit, '?')}")
    return f" cuota[{' '.join(parts)}]" if parts else ""


def _parse_header(name: str, divisor: float, raw: Any, now_wall: float) -> float | None:
    text = str(raw).strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        if name != "retry-after":
            return None
        try:
            when = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        return max(0.0, when.timestamp() - now_wall)
    if not math.isfinite(value) or value < 0:
        return None
    return value / divisor


def retry_after_seconds(headers: Mapping[str, str], now_wall: float) -> tuple[float, str] | None:
    """
    Espera pedida por el proveedor y la cabecera de origen, o `None` sin cabecera valida.

    Prioridad `retry-after-ms`, `x-ms-retry-after-ms`, `retry-after` (segundos o fecha
    HTTP). Un valor invalido pasa a la siguiente. MUST NOT leer `x-ratelimit-reset-*`.
    """
    mapping = _header_mapping(headers)
    for name, divisor in _HEADER_PRIORITY:
        if name not in mapping:
            continue
        seconds = _parse_header(name, divisor, mapping[name], now_wall)
        if seconds is not None:
            return seconds, name
    return None


def _retry_after_from(root: Any, now_wall: float) -> tuple[float, str] | None:
    """Recorre las fuentes en orden; gana la primera cabecera valida (D21)."""
    for source in _header_sources(root):
        found = retry_after_seconds(source, now_wall)
        if found is not None:
            return found
    return None


# ==================== Decision (FR-003) ====================


def is_rate_limit(root: Any) -> bool:
    """`RateLimitError` en el MRO o `status_code == 429` sobre la excepcion raiz."""
    if any(c.__name__ == "RateLimitError" for c in type(root).__mro__):
        return True
    return getattr(root, "status_code", None) == 429


@dataclass(frozen=True)
class RateLimitDecision:
    """Resultado de `decide` para un 429."""

    transitorio: bool
    espera_pedida: float | None
    fuente: str | None
    motivo: str | None
    es_limite_tasa: bool


def _has_insufficient_quota(root: Any) -> bool:
    body = getattr(root, "body", None)
    if not isinstance(body, dict):
        return False
    candidates = [body]
    nested = body.get("error")
    if isinstance(nested, dict):
        candidates.append(nested)
    return any(
        c.get("code") == MOTIVO_INSUFFICIENT_QUOTA or c.get("type") == MOTIVO_INSUFFICIENT_QUOTA
        for c in candidates
    )


def decide(root: Any, max_wait: float, now_wall: float) -> RateLimitDecision:
    """
    Decide si un 429 es transitorio. Orden (C15): `insufficient_quota`,
    "request too large", cabecera mayor que `max_wait`; si no, transitorio.
    """
    if _has_insufficient_quota(root):
        return RateLimitDecision(False, None, None, MOTIVO_INSUFFICIENT_QUOTA, True)
    if "request too large" in str(root).lower():
        return RateLimitDecision(False, None, None, MOTIVO_REQUEST_TOO_LARGE, False)
    found = _retry_after_from(root, now_wall)
    if found is None:
        return RateLimitDecision(True, None, None, None, True)
    seconds, source = found
    if seconds > max_wait:
        return RateLimitDecision(False, seconds, source, MOTIVO_RETRY_AFTER_EXCEDE_TOPE, True)
    return RateLimitDecision(True, seconds, source, None, True)


def backoff_seconds(n: int, uniform: Callable[[float, float], float]) -> float:
    """Espera sin cabecera: `min(5 * 2**n, 60)` con jitter `U(0.8, 1.2)` (n desde 0)."""
    return min(5.0 * 2**n, 60.0) * uniform(0.8, 1.2)


def header_wait(seconds: float, uniform: Callable[[float, float], float]) -> float:
    """Espera por cabecera: lo pedido mas un jitter positivo `U(0, 0.25)`."""
    return seconds + uniform(0.0, 0.25)


# ==================== Estado (D5, D7, D18; C13) ====================


class RateLimitState:
    """
    Estado de espera por rol: esperas y segundos (D7), cooldown (D5) y corte (D18).

    Lo crea y posee el `FailureTracker`, que le pasa los roles y su lock; los metodos
    asumen el lock tomado por quien llama (`*_locked`).
    """

    def __init__(self, roles: tuple[str, ...], lock: threading.Lock) -> None:
        self._roles = roles
        self._lock = lock
        self._waits: dict[str, int] = dict.fromkeys(roles, 0)
        self._seconds: dict[str, float] = dict.fromkeys(roles, 0.0)
        self._cortes: dict[str, int] = dict.fromkeys(roles, 0)
        self._cut: set[str] = set()
        self._cooldown_until: dict[str, float] = {}

    def start_wait_locked(self, rol: str) -> None:
        self._waits[rol] += 1

    def add_seconds_locked(self, rol: str, seconds: float) -> None:
        self._seconds[rol] += seconds

    def extend_cooldown_locked(self, rol: str, until: float) -> None:
        if rol in self._cut:
            return
        self._cooldown_until[rol] = max(self._cooldown_until.get(rol, until), until)

    def cooldown_until_locked(self, rol: str) -> float:
        return self._cooldown_until.get(rol, -math.inf)

    def activate_cut_locked(self, rol: str) -> bool:
        self._cooldown_until.pop(rol, None)
        if rol in self._cut:
            return False
        self._cut.add(rol)
        self._cortes[rol] += 1
        return True

    def clear_cut_locked(self, rol: str) -> bool:
        if rol not in self._cut:
            return False
        self._cut.discard(rol)
        return True

    def cut_locked(self, rol: str) -> bool:
        return rol in self._cut

    def snapshot_locked(self) -> dict[str, dict[str, Any]]:
        return {
            rol: {
                "waits": self._waits[rol],
                "seconds": round(self._seconds[rol], 3),
                "cortes": self._cortes[rol],
            }
            for rol in self._roles
        }
