"""
Llamada comun con reintento propio de infraestructura (SPEC-104, D3, FR-011).

Sin importar `dspy`. La capa de llamada solo lanza: nunca llama a `record` ni a
`record_attempt` del contador (D4); cuenta quien conoce el caso. Las unicas
excepciones son `configuracion` y el 429 `insufficient_quota` (SPEC-115 C16), que
fijan el estado de aborto (pendiente) antes de lanzar.

La sonda de conexion (`probe_completion`, SPEC-106 D5) comparte el sitio unico
de `litellm.completion` (`_raw_completion`) pero no registra uso ni fija el
aborto; solo reintenta el 429 de limite de tasa (SPEC-115 FR-011), con sus
esperas contadas en `rate_limit_waits`.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from typing import Any

from .errors import EmptyResponseError
from .failures import (
    MOTIVO_ABORTO_INMEDIATO,
    FailureClass,
    LLMCallFailure,
    LLMFailure,
    RunAborted,
    classify_exception,
    classify_response,
    get_failure_tracker,
    root_exception,
)
from .rate_limit import (
    MOTIVO_INSUFFICIENT_QUOTA,
    MOTIVO_RETRY_AFTER_EXCEDE_TOPE,
    RATE_LIMIT_LOGGER,
    Clock,
    RateLimitDecision,
    backoff_seconds,
    decide,
    get_clock,
    header_wait,
    is_rate_limit,
    quota_summary,
)
from .usage import record_telemetry, record_usage

logger = logging.getLogger(__name__)
rate_limit_logger = logging.getLogger(RATE_LIMIT_LOGGER)

# Tramo maximo de una espera de limite de tasa (FR-006); margen numerico de los topes.
RATE_LIMIT_CHUNK_S = 5.0
_EPS = 1e-9

# Receptor opcional del finish_reason de la ultima respuesta sana del contexto actual.
_finish_reason_sink: ContextVar[list[str | None] | None] = ContextVar(
    "finish_reason_sink", default=None
)


@contextmanager
def capture_finish_reason() -> Iterator[list[str | None]]:
    """
    Captura el `finish_reason` de la respuesta sana de las llamadas hechas dentro
    del bloque (SPEC-104 FR-004: el de la llamada baseline sana). La lista cede el
    de la ultima llamada, o queda vacia si ninguna respondio sana.
    """
    sink: list[str | None] = []
    token = _finish_reason_sink.set(sink)
    try:
        yield sink
    finally:
        _finish_reason_sink.reset(token)


@dataclass
class _RateLimitBudget:
    """Presupuesto del 429 de una llamada (FR-004): intentos y tope acumulado (C14)."""

    retries: int
    max_wait: float
    attempt: int = 0
    consumed: float = 0.0
    # Ultimo 429 que esta llamada espero: para fallar sin reintento si el corte llega
    # durante una espera de cooldown posterior (FR-013, F5 c).
    last_failure: LLMFailure | None = None
    last_exc: BaseException | None = None


def call_with_infra_retry[T](
    fn: Callable[[], T],
    role: str,
    *,
    model: str | None = None,
    infra_retries: int | None = None,
    backoff_base: float = 1.0,
    rate_limit_retries: int | None = None,
    rate_limit_max_wait: float | None = None,
) -> T:
    """
    Ejecuta `fn` reintentando solo fallas de `infraestructura`.

    El 429 de limite de tasa (SPEC-115) tiene presupuesto propio
    (`rate_limit_retries`, tope acumulado `rate_limit_max_wait`) y espera por
    cabecera o backoff; el resto de `infraestructura` espera 1, 2, 4 s con
    `infra_retries`. `None` = lo del contador. Con el contador abortado lanza
    `RunAborted` sin llamar. `configuracion` fija el aborto y lanza; cualquier
    otra clase lanza `LLMCallFailure` desde la excepcion original.
    """
    tracker = get_failure_tracker()
    retries = tracker.infra_retries if infra_retries is None else infra_retries
    budget = _RateLimitBudget(
        retries=tracker.rate_limit_retries if rate_limit_retries is None else rate_limit_retries,
        max_wait=tracker.rate_limit_max_wait
        if rate_limit_max_wait is None
        else rate_limit_max_wait,
    )
    model_name = model or "(sin modelo)"
    attempt = 0
    waited_until = -math.inf
    while True:
        tracker.check_abort()
        waited_until = _cooldown_wait(role, model_name, budget, waited_until)
        try:
            result = fn()
        except (RunAborted, LLMCallFailure):
            raise
        except Exception as exc:
            clase = classify_exception(exc)
            root = root_exception(exc)
            failure = LLMFailure(
                clase=clase,
                rol=role,
                causa=type(root).__name__,
                finish_reason=None,
            )
            if clase == FailureClass.infraestructura and is_rate_limit(root):
                until = _handle_rate_limit(exc, root, failure, budget, model_name)
                waited_until = max(waited_until, until)
                continue
            if clase == FailureClass.infraestructura and attempt < retries:
                wait = backoff_base * 2**attempt
                logger.debug(
                    "Reintento de infraestructura %d/%d (rol=%s, causa=%s) en %.1fs",
                    attempt + 1,
                    retries,
                    role,
                    failure.causa,
                    wait,
                )
                time.sleep(wait)
                attempt += 1
                continue
            if clase == FailureClass.configuracion:
                tracker.abort(failure, f"{failure.causa}: {exc}")
            raise LLMCallFailure(
                failure,
                f"Falla de LLM (rol={role}, clase={clase.value}, causa={failure.causa}): {exc}",
            ) from exc
        if tracker.clear_rate_limit_cut(role):
            rate_limit_logger.info(
                "Limite de tasa: rol=%s modelo=%s corte levantado", role, model_name
            )
        return result


def _handle_rate_limit(
    exc: Exception,
    root: BaseException,
    failure: LLMFailure,
    budget: _RateLimitBudget,
    model: str,
) -> float:
    """
    Un 429 (SPEC-115 D3, D18): espera y vuelve para reintentar, o lanza `LLMCallFailure`.

    No transitorio (FR-003): sin esperar; `insufficient_quota` fija ademas el aborto
    (C16). Rol en corte (FR-013), tambien si se activa durante la espera: sin reintento.
    Presupuesto agotado por intentos o por tope (FR-004, C14): activa el corte si
    la llamada ya habia esperado (D23) y lanza. Devuelve el fin del cooldown que
    fijo y ya espero (D20): el hilo no lo espera dos veces.
    """
    tracker = get_failure_tracker()
    clock = get_clock()
    role = failure.rol
    decision = decide(root, budget.max_wait, clock.time())
    marked = replace(
        failure,
        es_limite_tasa=decision.es_limite_tasa,
        aborto_inmediato=decision.motivo == MOTIVO_INSUFFICIENT_QUOTA,
    )
    prefix = f"Falla de LLM (rol={role}, clase={failure.clase.value}, causa={failure.causa})"
    if not decision.transitorio:
        if marked.aborto_inmediato:
            # C16: el aborto se fija aca (pendiente, como `configuracion`), no en `record`.
            tracker.abort(marked, MOTIVO_ABORTO_INMEDIATO)
        raise LLMCallFailure(
            marked, f"{prefix}: {_non_transient_cause(decision, budget)}: {exc}"
        ) from exc
    cut_message = f"{prefix}: rol {role} en corte por limite de tasa persistente"
    if tracker.rate_limit_cut(role):
        raise LLMCallFailure(marked, f"{cut_message} (sin espera): {exc}") from exc
    planned = _planned_wait(decision, budget, clock) if budget.attempt < budget.retries else None
    if planned is None:
        if budget.attempt > 0 and tracker.activate_rate_limit_cut(role):
            rate_limit_logger.info(
                "Limite de tasa: rol=%s modelo=%s corte activado tras %d intentos%s",
                role,
                model,
                budget.attempt + 1,
                quota_summary(root),
            )
        raise LLMCallFailure(marked, f"{prefix}: {_persistent_cause(budget)}: {exc}") from exc
    seconds, discount, fuente = planned
    budget.attempt += 1
    budget.consumed += discount
    budget.last_failure, budget.last_exc = marked, exc
    until = clock.monotonic() + seconds
    tracker.extend_cooldown(role, until)
    if not _rate_limit_wait(
        role,
        model,
        seconds,
        budget.attempt + 1,
        budget.retries + 1,
        fuente,
        cuota=quota_summary(root),
    ):
        raise LLMCallFailure(
            marked, f"{cut_message} (espera interrumpida, sin reintento): {exc}"
        ) from exc
    return until


def _cooldown_wait(role: str, model: str, budget: _RateLimitBudget, waited_until: float) -> float:
    """
    Espera previa a la llamada por el cooldown del rol (FR-007, D5, D19, D20).

    Espera solo si el cooldown vigente va mas alla de lo ya esperado por esta
    llamada (`waited_until`); repite solo si otro hilo lo extendio durante la
    espera, nunca porque el reloj no avanzo (el bucle no re-sondea el reloj). Se omite con el
    rol en corte. Suma su propio jitter `U(0, 0.25)` s al resto y emite la linea
    `fuente=cooldown` con el intento que difiere, sin consumir presupuesto (C4).
    Si el corte se activa durante la espera y la llamada ya habia esperado un 429
    propio (`budget.attempt > 0`), falla sin la llamada siguiente (FR-013: "fallar
    sin reintentar"); si no, la llamada se hace igual (en corte falla en el acto y
    detecta que la cuota reabrio). Devuelve el nuevo `waited_until`.
    """
    tracker = get_failure_tracker()
    clock = get_clock()
    while not tracker.rate_limit_cut(role):
        until = tracker.cooldown_until(role)
        if until <= waited_until:
            break
        left = until - clock.monotonic()
        waited_until = until
        if left > _EPS:
            seconds = left + clock.uniform(0.0, 0.25)
            intento, total = budget.attempt + 1, budget.retries + 1
            if not _rate_limit_wait(role, model, seconds, intento, total, "cooldown"):
                _raise_if_already_waited(role, budget)
    return waited_until


def _raise_if_already_waited(role: str, budget: _RateLimitBudget) -> None:
    """Corte activado durante el cooldown de una llamada que ya espero: sin reintento."""
    failure, exc = budget.last_failure, budget.last_exc
    if budget.attempt == 0 or failure is None:
        return
    prefix = f"Falla de LLM (rol={role}, clase={failure.clase.value}, causa={failure.causa})"
    raise LLMCallFailure(
        failure,
        f"{prefix}: rol {role} en corte por limite de tasa persistente "
        f"(espera de cooldown interrumpida, sin reintento): {exc}",
    ) from exc


def _non_transient_cause(decision: RateLimitDecision, budget: _RateLimitBudget) -> str:
    """Causa de un 429 no transitorio para el mensaje (FR-003)."""
    if decision.motivo == MOTIVO_RETRY_AFTER_EXCEDE_TOPE:
        return (
            f"limite de tasa: el proveedor pide {decision.espera_pedida:g} s, mayor que "
            f"failures.rate_limit_max_wait={budget.max_wait:g} s"
        )
    if decision.motivo == MOTIVO_INSUFFICIENT_QUOTA:
        return "limite de tasa: insufficient_quota (saldo agotado, sin espera)"
    return "request too large (el request excede el limite del modelo, sin espera)"


def _persistent_cause(budget: _RateLimitBudget) -> str:
    """Causa de un 429 transitorio con el presupuesto agotado (FR-004) para el mensaje."""
    return (
        f"limite de tasa persistente tras {budget.attempt} esperas "
        f"({budget.consumed:g} s de failures.rate_limit_max_wait={budget.max_wait:g} s)"
    )


def _planned_wait(
    decision: RateLimitDecision, budget: _RateLimitBudget, clock: Clock
) -> tuple[float, float, str] | None:
    """
    `(a dormir, a descontar del tope, fuente)` o `None` si el tope no alcanza (C14).

    La cabecera descuenta lo pedido, sin el jitter positivo; el backoff, su valor
    truncado al resto del tope.
    """
    remaining = budget.max_wait - budget.consumed
    if remaining <= _EPS:
        return None
    if decision.espera_pedida is not None:
        if decision.espera_pedida > remaining + _EPS:
            return None
        requested = decision.espera_pedida
        return header_wait(requested, clock.uniform), requested, decision.fuente or "retry-after"
    wait = min(backoff_seconds(budget.attempt, clock.uniform), remaining)
    return wait, wait, "backoff"


def _rate_limit_wait(
    role: str,
    model: str,
    seconds: float,
    intento: int,
    total: int,
    fuente: str,
    *,
    in_run: bool = True,
    cuota: str = "",
) -> bool:
    """
    Espera interrumpible (D4, FR-005, FR-006, FR-009): una linea `INFO`, tramos de
    a lo sumo `RATE_LIMIT_CHUNK_S` con `check_abort` antes de cada uno, y lo
    dormido (tambien un tramo parcial) sumado al contador.

    `check_abort` va tambien antes de contar la espera (sin espera fantasma si el
    aborto llego con la llamada en vuelo). Devuelve `False` si el corte del rol se
    activo durante la espera (FR-013, D19): se consulta al terminar cada tramo y la
    llamada falla sin reintentar. Con `in_run=False` (sonda, FR-011, D22) no
    consulta ni el aborto ni el corte: todavia no hay corrida; la espera cuenta
    igual en `rate_limit_waits` (C5).
    """
    tracker = get_failure_tracker()
    clock = get_clock()
    if in_run:
        tracker.check_abort()
    tracker.start_rate_limit_wait(role)
    rate_limit_logger.info(
        "Limite de tasa: rol=%s modelo=%s intento %d/%d espera %.1fs fuente=%s%s",
        role,
        model,
        intento,
        total,
        seconds,
        fuente,
        cuota,
    )
    left = seconds
    while left > _EPS:
        if in_run:
            tracker.check_abort()
        chunk = min(RATE_LIMIT_CHUNK_S, left)
        start = clock.monotonic()
        try:
            clock.sleep(chunk)
        finally:
            tracker.add_rate_limit_seconds(role, clock.monotonic() - start)
        left -= chunk
        if in_run and tracker.rate_limit_cut(role):
            return False
    return True


def raise_for_response(response: Any, role: str) -> str:
    """
    Devuelve el texto de una respuesta sana (sin strip) o lanza la falla de capa 1.

    Lanza `EmptyResponseError` si no hay texto y `LLMCallFailure` en los demas
    casos; una respuesta `None` es `configuracion` y fija el aborto. No reintenta.
    """
    clase = classify_response(response)
    if clase is None:
        return response.choices[0].message.content
    if response is None:
        failure = LLMFailure(clase=clase, rol=role, causa="NoneResponse")
        get_failure_tracker().abort(failure, "litellm.completion devolvio None")
        raise LLMCallFailure(failure, f"Respuesta None del LLM (rol={role})")
    choice = response.choices[0] if getattr(response, "choices", None) else None
    finish_reason = getattr(choice, "finish_reason", None)
    content = getattr(getattr(choice, "message", None), "content", None)
    logger.debug(
        "Falla de respuesta (rol=%s, clase=%s, finish_reason=%s)", role, clase.value, finish_reason
    )
    if content is None or not str(content).strip():
        raise EmptyResponseError(role, finish_reason, clase)
    failure = LLMFailure(
        clase=clase, rol=role, causa=str(finish_reason), finish_reason=finish_reason
    )
    raise LLMCallFailure(failure)


def checked_completion(
    kwargs: dict[str, Any],
    messages: list[dict[str, Any]],
    role: str,
    *,
    infra_retries: int | None = None,
    backoff_base: float = 1.0,
) -> str:
    """
    Unica llamada a `litellm.completion` de produccion: `num_retries=0`, reintento
    propio de infraestructura, uso de tokens y clasificacion de la respuesta.

    Recibe los kwargs ya restringidos (`apply_constraints` sigue en el llamador).
    """
    return checked_completion_with_reason(
        kwargs, messages, role, infra_retries=infra_retries, backoff_base=backoff_base
    )[0]


def checked_completion_with_reason(
    kwargs: dict[str, Any],
    messages: list[dict[str, Any]],
    role: str,
    *,
    infra_retries: int | None = None,
    backoff_base: float = 1.0,
) -> tuple[str, str | None]:
    """
    Como `checked_completion`, pero devuelve `(texto, finish_reason)` de la
    respuesta sana; ademas lo publica en `capture_finish_reason` si hay un bloque
    activo. Las fallas se lanzan igual que en `checked_completion`.
    """
    response = checked_response(
        kwargs, messages, role, infra_retries=infra_retries, backoff_base=backoff_base
    )
    return response.choices[0].message.content, getattr(response.choices[0], "finish_reason", None)


def checked_response(
    kwargs: dict[str, Any],
    messages: list[dict[str, Any]],
    role: str,
    *,
    infra_retries: int | None = None,
    backoff_base: float = 1.0,
    allow_tool_calls: bool = False,
) -> Any:
    """
    Unico punto que invoca `litellm.completion` en produccion (SPEC-105 FR-001):
    `num_retries=0`, reintento propio de infraestructura, uso de tokens del rol
    (FR-004) y clasificacion de la respuesta cruda de LiteLLM (FR-003).

    Devuelve la respuesta cruda sana y publica su `finish_reason` en
    `capture_finish_reason`. Con `allow_tool_calls`, una respuesta con
    `tool_calls` no se revisa como texto (la usa el LM de DSPy).
    """

    attempt_count = 0
    last_latency_s: float | None = None

    def _call() -> Any:
        nonlocal attempt_count, last_latency_s
        attempt_count += 1
        t0 = time.perf_counter()
        resp = _raw_completion(kwargs, messages)
        last_latency_s = time.perf_counter() - t0
        return resp

    response = call_with_infra_retry(
        _call,
        role,
        model=kwargs.get("model"),
        infra_retries=infra_retries,
        backoff_base=backoff_base,
    )
    if response is not None:
        record_usage(role, response)
        record_telemetry(
            role,
            response,
            latency_s=last_latency_s,
            retries=max(0, attempt_count - 1),
        )
    if not (allow_tool_calls and _has_tool_calls(response)):
        raise_for_response(response, role)
    finish_reason = getattr(response.choices[0], "finish_reason", None)
    sink = _finish_reason_sink.get()
    if sink is not None:
        sink[:] = [finish_reason]
    return response


def _raw_completion(kwargs: dict[str, Any], messages: list[dict[str, Any]]) -> Any:
    """
    Unico sitio de `litellm.completion` en produccion (SPEC-105 FR-001, SPEC-106
    D5): un intento HTTP, sin reintento de LiteLLM (`num_retries=0`) y con
    `drop_params=True` por llamada, igual en todos los caminos (SPEC-105 FR-014;
    el global `litellm.drop_params` no se toca).
    """
    import litellm

    return litellm.completion(
        messages=messages, **{**kwargs, "num_retries": 0, "drop_params": True}
    )


PROBE_MESSAGES: list[dict[str, Any]] = [{"role": "user", "content": "Respond only 'OK'"}]


def probe_completion(kwargs: dict[str, Any], role: str) -> None:
    """
    Sonda de conexion de un rol (SPEC-106 FR-005, D5; SPEC-115 FR-011, D9, D22).

    Solo el 429 de limite de tasa reintenta, con la espera y el presupuesto de la
    corrida (FR-002 a FR-004, configuracion del contador): aviso `INFO` y esperas
    en `rate_limit_waits`, sin consultar el aborto ni el corte del contador. Toda
    otra clase sale en el primer intento (credencial, 404, red, 5xx). No registra
    uso (no es uso de la corrida) ni fija aborto (todavia no hay corrida). Una
    excepcion se clasifica con la capa 1 de SPEC-104 sin leer el texto y sale como
    `LLMCallFailure` (con `es_limite_tasa` si el limite persiste o es no
    transitorio); una respuesta `None` es `configuracion`. Una respuesta sin texto
    es conexion valida: el endpoint y la credencial respondieron; se avisa con
    `[WARN]`.
    """
    tracker = get_failure_tracker()
    budget = _RateLimitBudget(
        retries=tracker.rate_limit_retries, max_wait=tracker.rate_limit_max_wait
    )
    model_name = kwargs.get("model") or "(sin modelo)"
    while True:
        try:
            response = _raw_completion(kwargs, PROBE_MESSAGES)
            break
        except Exception as exc:
            clase = classify_exception(exc)
            root = root_exception(exc)
            failure = LLMFailure(
                clase=clase, rol=role, causa=type(root).__name__, finish_reason=None
            )
            prefix = (
                f"Sonda de conexion fallida (rol={role}, clase={clase.value}, "
                f"causa={failure.causa})"
            )
            if clase == FailureClass.infraestructura and is_rate_limit(root):
                _probe_rate_limit(exc, root, failure, budget, model_name, prefix)
                continue
            raise LLMCallFailure(failure, prefix) from exc
    clase = classify_response(response)
    if clase is None:
        return
    if response is None:
        failure = LLMFailure(clase=clase, rol=role, causa="NoneResponse")
        raise LLMCallFailure(failure, f"Sonda de conexion: respuesta None del LLM (rol={role})")
    choice = response.choices[0] if getattr(response, "choices", None) else None
    logger.warning(
        "[WARN] Sonda de conexion del rol %s: respuesta sin texto sano "
        "(clase=%s, finish_reason=%s); el endpoint y la credencial respondieron, "
        "se toma como conexion valida",
        role,
        clase.value,
        getattr(choice, "finish_reason", None),
    )


def _probe_rate_limit(
    exc: Exception,
    root: BaseException,
    failure: LLMFailure,
    budget: _RateLimitBudget,
    model: str,
    prefix: str,
) -> None:
    """
    Un 429 en la sonda (FR-011, D9): espera y vuelve para reintentar, o lanza.

    Misma decision, espera y tope que la corrida (FR-002 a FR-004), sin cooldown,
    sin corte (FR-013) y sin aborto: no transitorio (FR-003) o presupuesto agotado
    lanzan `LLMCallFailure` con `es_limite_tasa` de la decision; `insufficient_quota`
    no fija el aborto (no hay corrida, la salida 75 la decide el entry point).
    """
    clock = get_clock()
    decision = decide(root, budget.max_wait, clock.time())
    marked = replace(failure, es_limite_tasa=decision.es_limite_tasa)
    if not decision.transitorio:
        raise LLMCallFailure(marked, f"{prefix}: {_non_transient_cause(decision, budget)}") from exc
    planned = _planned_wait(decision, budget, clock) if budget.attempt < budget.retries else None
    if planned is None:
        raise LLMCallFailure(marked, f"{prefix}: {_persistent_cause(budget)}") from exc
    seconds, discount, fuente = planned
    budget.attempt += 1
    budget.consumed += discount
    _rate_limit_wait(
        failure.rol, model, seconds, budget.attempt + 1, budget.retries + 1, fuente, in_run=False
    )


def _has_tool_calls(response: Any) -> bool:
    return any(
        getattr(getattr(choice, "message", None), "tool_calls", None)
        for choice in getattr(response, "choices", None) or []
    )
