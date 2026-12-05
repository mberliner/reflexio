"""
Perfil Anthropic (SPEC-103, movido desde `config.py` por SPEC-125 FR-001).

Unico lugar del codigo que implementa la matriz de soporte de
specs/SPEC-103-proveedor-anthropic.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from .base import (
    DEFAULT_EFFORT,
    EFFORTS,
    REASONING_MIN_MAX_TOKENS,
    ConstrainedParams,
    ProviderProfile,
)

_ANTHROPIC_PREFIX = "anthropic/"
_SNAPSHOT_SUFFIX = re.compile(r"-\d{8}$")


def strip_snapshot_suffix(model: str) -> str:
    """Quita un sufijo de snapshot `-YYYYMMDD` (exactamente 8 digitos al final)."""
    return _SNAPSHOT_SUFFIX.sub("", model)


ReasoningDefault = Literal["off", "adaptive", "always"]
OffMechanism = Literal["noop", "disabled", "between_tools"]


@dataclass(frozen=True)
class AnthropicFamily:
    """
    Una fila de la matriz de soporte de SPEC-103.

    Attributes:
        aliases: IDs sin prefijo `anthropic/` ni sufijo de snapshot que comparten fila.
        sends_temperature: False = `temperature` se quita de los kwargs (FR-003).
        efforts: Valores de `output_config.effort` aceptados; None = el modelo no
            acepta effort y no se envia nada (FR-004).
        default_reasoning: Razonamiento si no se configura: "off" (apagado),
            "adaptive" o "always" (siempre activo). Con "adaptive"/"always" y
            thinking != "off" se eleva `max_tokens` (FR-006).
        off_mechanism: Que envia `LLM_THINKING_<ROL>=off`: "noop" (nada),
            "disabled" / "between_tools" (`thinking={"type": <valor>}`); None = no
            se permite apagar (error al validar, FR-005).
        off_max_effort: Tope de effort cuando thinking == "off" (comparado con
            `EFFORTS`); None = sin tope. Solo tiene sentido si off_mechanism no es None.
    """

    aliases: tuple[str, ...]
    sends_temperature: bool
    efforts: frozenset[str] | None
    default_reasoning: ReasoningDefault
    off_mechanism: OffMechanism | None
    off_max_effort: str | None = None


_EFFORTS_LOW_HIGH = frozenset({"low", "medium", "high"})
_EFFORTS_LOW_MAX_NO_XHIGH = frozenset({"low", "medium", "high", "max"})
_EFFORTS_ALL = frozenset(EFFORTS)

ANTHROPIC_FAMILIES: tuple[AnthropicFamily, ...] = (
    AnthropicFamily(("claude-haiku-4-5",), True, None, "off", "noop"),
    AnthropicFamily(("claude-opus-4-5",), True, _EFFORTS_LOW_HIGH, "off", "noop"),
    AnthropicFamily(("claude-sonnet-4-6",), True, _EFFORTS_LOW_MAX_NO_XHIGH, "off", "noop"),
    AnthropicFamily(("claude-opus-4-6",), True, _EFFORTS_LOW_MAX_NO_XHIGH, "off", "noop"),
    AnthropicFamily(("claude-opus-4-7", "claude-opus-4-8"), False, _EFFORTS_ALL, "off", "noop"),
    AnthropicFamily(("claude-sonnet-5",), False, _EFFORTS_ALL, "adaptive", "disabled"),
    AnthropicFamily(("claude-opus-5",), False, _EFFORTS_ALL, "adaptive", "disabled", "high"),
    AnthropicFamily(("claude-haiku-5-5",), False, _EFFORTS_ALL, "adaptive", "disabled", "high"),
    AnthropicFamily(
        ("claude-sonnet-5-5",), False, _EFFORTS_ALL, "adaptive", "between_tools", "high"
    ),
    AnthropicFamily(("claude-opus-5-5",), False, _EFFORTS_ALL, "adaptive", None),
    AnthropicFamily(
        ("claude-fable-5", "claude-fable-5-1", "claude-fable-5-2"),
        False,
        _EFFORTS_ALL,
        "always",
        None,
    ),
)


def resolve_anthropic_family(model: str) -> AnthropicFamily | None:
    """
    Resuelve un ID de modelo a su fila de la matriz (SPEC-103 D2).

    Pasos: quitar el prefijo `anthropic/` si esta; si queda otro prefijo con "/"
    (p. ej. `azure/...`) devolver None; quitar un sufijo de snapshot `-YYYYMMDD`
    (`strip_snapshot_suffix`, exactamente 8 digitos al final); buscar coincidencia
    exacta en `AnthropicFamily.aliases`. Sin prefijos parciales:
    `claude-opus-5` no resuelve `claude-opus-5-5`, y `claude-opus-5-5-preview` o
    `claude-opus-5-5-2026` devuelven None. Acepta IDs sin prefijo (lo usa
    `normalize_model_id` para precios).

    Returns:
        La instancia de `ANTHROPIC_FAMILIES` (misma identidad para alias,
        alias compartidos y snapshots de una fila) o None fuera de la matriz.
    """
    if model.startswith(_ANTHROPIC_PREFIX):
        model = model[len(_ANTHROPIC_PREFIX) :]
    if "/" in model:
        return None
    model = strip_snapshot_suffix(model)
    for family in ANTHROPIC_FAMILIES:
        if model in family.aliases:
            return family
    return None


@dataclass(frozen=True)
class AnthropicProfile(ProviderProfile):
    """Anthropic directo (`anthropic/<id>`): matriz de SPEC-103."""

    def validate_params(
        self,
        model: str,
        role: str,
        effort: str | None,
        thinking: str,
        effort_var: str,
        thinking_var: str,
    ) -> None:
        from ..errors import LLMConfigError

        super().validate_params(model, role, effort, thinking, effort_var, thinking_var)
        family = resolve_anthropic_family(model)
        if family is None:
            return

        if effort is not None and family.efforts is None:
            raise LLMConfigError(
                f"{effort_var} is set but {model} (role {role}) does not accept effort",
                model,
                effort_var,
            )
        if effort is not None and family.efforts is not None and effort not in family.efforts:
            accepted = [e for e in EFFORTS if e in family.efforts]
            raise LLMConfigError(
                f"{effort_var}={effort!r} is not accepted by {model} "
                f"(role {role}). Accepted: {', '.join(accepted)}",
                model,
                effort_var,
                accepted,
            )
        if thinking != "off":
            return
        if family.off_mechanism is None:
            raise LLMConfigError(
                f"{thinking_var}=off is not supported by {model} "
                f"(role {role}): reasoning cannot be turned off",
                model,
                thinking_var,
                ["default"],
            )
        if family.off_max_effort is not None:
            effective = effort or DEFAULT_EFFORT
            if EFFORTS.index(effective) > EFFORTS.index(family.off_max_effort):
                allowed = list(EFFORTS[: EFFORTS.index(family.off_max_effort) + 1])
                raise LLMConfigError(
                    f"{thinking_var}=off with effort {effective!r} is not supported by "
                    f"{model} (role {role}): with thinking off, "
                    f"{effort_var} must be one of {', '.join(allowed)}",
                    model,
                    thinking_var,
                    ["default"],
                )

    def constrain(
        self, kwargs: dict[str, Any], model: str, effort: str | None, thinking: str
    ) -> ConstrainedParams:
        """
        Restricciones de SPEC-103 (FR-002 a FR-007). Siempre quita `api_version`
        y conserva `api_base` (solo llega desde `LLM_API_BASE_<ROL>`). En la
        matriz:

        1. quita `temperature` si `not family.sends_temperature` (FR-003);
        2. si `family.efforts` no es None: `output_config={"effort": effort or
           "medium"}` (FR-004; nunca `reasoning_effort`);
        3. si thinking == "off" y off_mechanism es "disabled"/"between_tools":
           `thinking={"type": off_mechanism}` (FR-005; "noop" no envia nada);
        4. si default_reasoning != "off" y thinking != "off": `max_tokens =
           max(max_tokens or 0, REASONING_MIN_MAX_TOKENS)` (FR-006).

        Fuera de la matriz: solo lo de conexion (FR-001, FR-007).
        """
        result = self._connection_kwargs(kwargs)
        family = resolve_anthropic_family(model)
        if family is None:
            return ConstrainedParams(kwargs=result)

        sent_effort: str | None = None
        thinking_param: dict[str, str] | None = None
        if not family.sends_temperature:
            result.pop("temperature", None)
        if family.efforts is not None:
            sent_effort = effort or DEFAULT_EFFORT
            result["output_config"] = {"effort": sent_effort}
        if thinking == "off" and family.off_mechanism in ("disabled", "between_tools"):
            thinking_param = {"type": family.off_mechanism}
            result["thinking"] = thinking_param
        if family.default_reasoning != "off" and thinking != "off":
            result["max_tokens"] = max(result.get("max_tokens") or 0, REASONING_MIN_MAX_TOKENS)
        mode = "off" if thinking == "off" else family.default_reasoning
        return ConstrainedParams(
            kwargs=result, effort=sent_effort, thinking=mode, thinking_param=thinking_param
        )

    def accepts_effort(self, model: str) -> bool:
        family = resolve_anthropic_family(model)
        return family is not None and family.efforts is not None

    def startup_warnings(
        self,
        model: str,
        role: str,
        effort_var: str,
        thinking_var: str,
        global_base_ignored: bool,
    ) -> tuple[str, ...]:
        warnings: list[str] = []
        if resolve_anthropic_family(model) is None:
            warnings.append(
                f"Model {model} is not in the SPEC-103 support matrix: sent without "
                "restrictions (temperature, max_tokens as configured); "
                f"{effort_var} and {thinking_var} are not sent."
            )
        if global_base_ignored:
            warnings.append(
                f"LLM_API_BASE is not inherited by role {role} ({model}): the global is not "
                f"sent to Anthropic. Set LLM_API_BASE_{role.upper()} to use a gateway."
            )
        return tuple(warnings)

    def normalize_id(self, bare: str) -> str | None:
        if resolve_anthropic_family(bare) is None:
            return None
        return strip_snapshot_suffix(bare)


ANTHROPIC = AnthropicProfile(
    name="anthropic",
    default_host="api.anthropic.com",
    own_endpoint=True,
    tracks_reasoning=True,
)
