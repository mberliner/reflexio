"""
Perfil Gemini (SPEC-125 FR-003 a FR-008, FR-012, FR-019; plan D4 a D6).

Unico lugar del codigo que implementa las "Reglas de soporte" de
specs/SPEC-125-proveedor-gemini.md. A diferencia de Anthropic, Gemini se define
por generacion: un ID nuevo de una generacion conocida recibe sus reglas sin
cambiar codigo y la tabla de excepciones solo registra lo que difiere.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from .base import (
    DEFAULT_EFFORT,
    REASONING_MIN_MAX_TOKENS,
    ConstrainedParams,
    EngineCapabilities,
    ProviderProfile,
)

# D4: una sola regex de generacion. `-latest` y las variantes excluidas se
# descartan antes (D6).
_GENERATION = re.compile(r"^gemini-(?P<major>\d+)(?:\.(?P<minor>\d+))?-(?P<variant>.+)$")
_EXCLUDED_SUFFIXES = ("-live", "-image", "-tts", "-audio")
_MOVING_ALIAS_SUFFIX = "-latest"

_EFFORTS_LOW_HIGH: tuple[str, ...] = ("low", "medium", "high")
_EFFORTS_WITH_XHIGH: tuple[str, ...] = (*_EFFORTS_LOW_HIGH, "xhigh")
# Presupuesto de pensamiento (tokens) por effort en la generacion 2.5.
_BUDGETS: dict[str, int] = {"low": 1024, "medium": 4096, "high": 8192}
_NOOP: Literal["noop"] = "noop"

# Pedido de capacidad que `CheckedEngine` traduce y Gemini acepta (D6).
_COMMON_SUPPORTED_PARAMS = frozenset(
    {
        "max_tokens",
        "stop",
        "top_p",
        "seed",
        "frequency_penalty",
        "presence_penalty",
        "response_format",
    }
)


@dataclass(frozen=True)
class _Rules:
    """
    Reglas de un ID dentro de las reglas de soporte.

    Attributes:
        thinking_level: True = `thinkingLevel` con el nombre del effort (3+);
            False = `thinkingBudget` (2.5).
        sends_temperature: False = `temperature` se quita (FR-004).
        efforts: effort aceptado, en orden canonico (FR-005).
        default_on: razonamiento activo si no se configura (FR-005).
        off: que envia `LLM_THINKING_<ROL>=off`: dict (el `thinkingConfig` sin
            `includeThoughts`), "noop" (nada) o None (no se permite apagar).
    """

    thinking_level: bool
    sends_temperature: bool
    efforts: tuple[str, ...]
    default_on: bool
    off: dict[str, Any] | Literal["noop"] | None

    def translate(self, effort: str) -> dict[str, Any]:
        """`thinkingConfig` de un effort, sin resumenes de pensamiento (FR-007)."""
        if self.thinking_level:
            return {"thinkingLevel": effort, "includeThoughts": False}
        return {"thinkingBudget": _BUDGETS[effort], "includeThoughts": False}


_RULES_2_5 = _Rules(False, True, _EFFORTS_LOW_HIGH, True, None)
_RULES_3_PLUS = _Rules(True, False, _EFFORTS_LOW_HIGH, True, None)

# Modelos nombrados sin numero de generacion (SPEC-125 iteracion 6, FR-003, D4).
# Se consultan tras descartar `-latest` y sufijos excluidos, y antes de `_GENERATION`.
_NAMED_MODELS: dict[str, _Rules] = {
    "gemini-helium": _Rules(True, False, _EFFORTS_WITH_XHIGH, True, None),
}

# Excepciones por ID exacto dentro de una generacion numerada: pisan los campos que difieren.
_EXCEPTIONS: dict[str, _Rules] = {
    "gemini-2.5-flash": _Rules(False, True, _EFFORTS_LOW_HIGH, True, {"thinkingBudget": 0}),
    "gemini-2.5-flash-lite": _Rules(False, True, _EFFORTS_LOW_HIGH, False, _NOOP),
    "gemini-4-neon": _Rules(True, False, _EFFORTS_WITH_XHIGH, True, None),
    "gemini-4-hydrogen": _Rules(True, False, _EFFORTS_WITH_XHIGH, True, None),
}


def _bare(model: str) -> str:
    """ID sin prefijo de proveedor."""
    return model.split("/", 1)[1] if "/" in model else model


def _is_moving_alias(model: str) -> bool:
    return _bare(model).endswith(_MOVING_ALIAS_SUFFIX)


def _rules_for(model: str) -> _Rules | None:
    """Reglas del modelo; None si queda fuera de las reglas (FR-003)."""
    bare = _bare(model)
    if bare.endswith(_MOVING_ALIAS_SUFFIX):
        return None
    if bare.endswith(_EXCLUDED_SUFFIXES) or "-live-" in bare:
        return None
    named = _NAMED_MODELS.get(bare)
    if named is not None:
        return named
    match = _GENERATION.match(bare)
    if match is None:
        return None
    major = int(match.group("major"))
    minor = match.group("minor")
    if major >= 3:
        rules = _RULES_3_PLUS
    elif major == 2 and minor == "5":
        rules = _RULES_2_5
    else:
        return None
    return _EXCEPTIONS.get(bare, rules)


@dataclass(frozen=True)
class GeminiProfile(ProviderProfile):
    """Google AI Studio (`gemini/<id>`): reglas por generacion de SPEC-125."""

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
        rules = _rules_for(model)
        if rules is None:
            return

        if effort is not None and effort not in rules.efforts:
            raise LLMConfigError(
                f"{effort_var}={effort!r} is not accepted by {model} "
                f"(role {role}). Accepted: {', '.join(rules.efforts)}",
                model,
                effort_var,
                list(rules.efforts),
            )
        if thinking != "off":
            return
        if rules.off is None:
            raise LLMConfigError(
                f"{thinking_var}=off is not supported by {model} "
                f"(role {role}): reasoning cannot be turned off",
                model,
                thinking_var,
                ["default"],
            )
        if effort is not None:
            raise LLMConfigError(
                f"{effort_var} is set but {thinking_var}=off for {model} "
                f"(role {role}): effort is not sent with reasoning off",
                model,
                effort_var,
            )

    def constrain(
        self, kwargs: dict[str, Any], model: str, effort: str | None, thinking: str
    ) -> ConstrainedParams:
        """
        Restricciones de SPEC-125 (FR-004 a FR-008). Siempre quita `api_version`.
        Dentro de las reglas: quita `temperature` si la generacion no la envia y
        arma `thinkingConfig` (y `max_tokens` >= 16000 con razonamiento activo).
        Fuera de las reglas: solo lo de conexion, sin `thinkingConfig`.
        """
        result = self._connection_kwargs(kwargs)
        rules = _rules_for(model)
        if rules is None:
            return ConstrainedParams(kwargs=result)

        if not rules.sends_temperature:
            result.pop("temperature", None)

        if thinking == "off":
            config = None
            if isinstance(rules.off, dict):
                config = {**rules.off, "includeThoughts": False}
                result["thinkingConfig"] = config
            return ConstrainedParams(kwargs=result, thinking="off", thinking_param=config)

        if effort is None and not rules.default_on:
            return ConstrainedParams(kwargs=result, thinking="off")

        sent_effort = effort or DEFAULT_EFFORT
        config = rules.translate(sent_effort)
        result["thinkingConfig"] = config
        result["max_tokens"] = max(result.get("max_tokens") or 0, REASONING_MIN_MAX_TOKENS)
        return ConstrainedParams(
            kwargs=result, effort=sent_effort, thinking="adaptive", thinking_param=config
        )

    def request_params(
        self, model: str, params: dict[str, Any], overrides: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Pedido final del engine de DSPy (plan D5): los `overrides` del `Request`
        pisan a `params`, asi que se reaplican las reglas que ellos pueden romper
        (`temperature` en 3+, tope de salida con razonamiento activo).
        """
        merged = {**params, **overrides}
        rules = _rules_for(model)
        if rules is None:
            return merged
        if not rules.sends_temperature:
            merged.pop("temperature", None)
        config = params.get("thinkingConfig")
        if isinstance(config, dict) and config.get("thinkingBudget") != 0:
            merged["max_tokens"] = max(merged.get("max_tokens") or 0, REASONING_MIN_MAX_TOKENS)
        return merged

    def accepts_effort(self, model: str) -> bool:
        return _rules_for(model) is not None

    def startup_warnings(
        self,
        model: str,
        role: str,
        effort_var: str,
        thinking_var: str,
        global_base_ignored: bool,
    ) -> tuple[str, ...]:
        warnings: list[str] = []
        if _rules_for(model) is None:
            message = (
                f"Model {model} is outside the SPEC-125 Gemini rules: sent without "
                f"restrictions and without thinkingConfig; {effort_var} and "
                f"{thinking_var} are not sent."
            )
            if _is_moving_alias(model):
                message += f" {model} is a moving alias (-latest): results are not reproducible."
            warnings.append(message)
        if global_base_ignored:
            warnings.append(
                f"LLM_API_BASE is not inherited by role {role} ({model}): the global is not "
                f"sent to Gemini. Set LLM_API_BASE_{role.upper()} to use a gateway."
            )
        return tuple(warnings)

    def engine_capabilities(self, model: str) -> EngineCapabilities | None:
        rules = _rules_for(model)
        if rules is None:
            return None
        supported = _COMMON_SUPPORTED_PARAMS
        if rules.sends_temperature:
            supported = supported | {"temperature"}
        return EngineCapabilities(
            supports_response_schema=True,
            supports_reasoning=True,
            supported_params=supported,
        )


GEMINI = GeminiProfile(
    name="gemini",
    default_host="generativelanguage.googleapis.com",
    own_endpoint=True,
    tracks_reasoning=True,
)
