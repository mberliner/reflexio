"""
Contrato del perfil de proveedor (SPEC-125 FR-001, plan D2).

`ProviderProfile` es una dataclass congelada con la conducta por defecto: sin
host, sin restricciones, sin effort ni razonamiento. Cada proveedor con logica
propia es una subclase congelada que sobreescribe las operaciones que necesita.
`config.py` y el resto de `shared/` solo hablan con esta interfaz: no comparan
nombres de proveedor ni leen claves que solo existen en el pedido de uno.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Vocabulario comun de effort y razonamiento (SPEC-103 FR-008). Orden canonico de
# effort: se usa para listar valores aceptados y comparar topes.
EFFORTS: tuple[str, ...] = ("low", "medium", "high", "xhigh", "max")
DEFAULT_EFFORT = "medium"
THINKING_VALUES: tuple[str, ...] = ("default", "off")
# Tope minimo de salida cuando el modelo razona (SPEC-103 FR-006, reasoning models).
REASONING_MIN_MAX_TOKENS = 16000


@dataclass(frozen=True)
class ConstrainedParams:
    """
    Resultado de `ProviderProfile.constrain`: un solo calculo para el pedido y
    para los parametros efectivos (`apply_constraints` y `effective_params`).

    Attributes:
        kwargs: kwargs de LiteLLM a enviar (dict nuevo).
        effort: effort enviado; None si no se envia.
        thinking: modo de razonamiento efectivo ("adaptive", "always", "off");
            None si no se sabe.
        thinking_param: parametro de razonamiento enviado tal cual; None si no hay.
    """

    kwargs: dict[str, Any]
    effort: str | None = None
    thinking: str | None = None
    thinking_param: Any = None


@dataclass(frozen=True)
class EngineCapabilities:
    """Pistas de capacidad que `CheckedEngine` da a DSPy (SPEC-125 FR-019)."""

    supports_response_schema: bool
    supports_reasoning: bool
    supported_params: frozenset[str]


@dataclass(frozen=True)
class ProviderProfile:
    """
    Perfil de un proveedor: datos de conexion y operaciones puras.

    Attributes:
        name: nombre del proveedor; el prefijo de sus IDs es `name + "/"`.
        default_host: host del endpoint si no hay `api_base`; None si no se conoce.
        requires_api_base: True si `validate()` exige `api_base`.
        own_endpoint: True si el rol no hereda `LLM_API_BASE` ni
            `LLM_API_VERSION` globales y no envia `api_version` (la herencia de
            `LLM_API_KEY` sigue SPEC-106 FR-003).
        tracks_reasoning: True si effort/thinking entran en la comparabilidad
            (SPEC-111).
    """

    name: str
    default_host: str | None = None
    requires_api_base: bool = False
    own_endpoint: bool = False
    tracks_reasoning: bool = False

    @property
    def prefix(self) -> str:
        return f"{self.name}/"

    def validate_params(
        self,
        model: str,
        role: str,
        effort: str | None,
        thinking: str,
        effort_var: str,
        thinking_var: str,
    ) -> None:
        """
        Reglas de validez de effort/thinking; el orden de chequeo define que
        parametro nombra el error. Las subclases llaman primero a esta.

        Raises:
            LLMConfigError: combinacion invalida para el modelo.
        """
        from ..errors import LLMConfigError

        if effort is not None and effort not in EFFORTS:
            raise LLMConfigError(
                f"{effort_var}={effort!r} is not valid for {model} "
                f"(role {role}). Accepted: {', '.join(EFFORTS)}",
                model,
                effort_var,
                EFFORTS,
            )
        if thinking not in THINKING_VALUES:
            raise LLMConfigError(
                f"{thinking_var}={thinking!r} is not valid for {model} "
                f"(role {role}). Accepted: {', '.join(THINKING_VALUES)}",
                model,
                thinking_var,
                THINKING_VALUES,
            )

    def _connection_kwargs(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        """Copia de `kwargs` sin `api_version` si el perfil no lo envia."""
        result = dict(kwargs)
        if self.own_endpoint:
            result.pop("api_version", None)
        return result

    def constrain(
        self, kwargs: dict[str, Any], model: str, effort: str | None, thinking: str
    ) -> ConstrainedParams:
        """Kwargs a enviar y parametros efectivos; por defecto, sin restricciones."""
        return ConstrainedParams(kwargs=self._connection_kwargs(kwargs))

    def is_reasoning(self, model: str) -> bool:
        """True si el modelo es un reasoning model (temperature y tope fijos)."""
        return False

    def accepts_effort(self, model: str) -> bool:
        """True si el modelo acepta un effort configurable."""
        return False

    def startup_warnings(
        self,
        model: str,
        role: str,
        effort_var: str,
        thinking_var: str,
        global_base_ignored: bool,
    ) -> tuple[str, ...]:
        """Avisos de arranque del rol (los loguea `LLMConfig`, una vez)."""
        return ()

    def missing_api_base_message(self, expected_var: str) -> str:
        """Texto del faltante de `api_base` cuando `requires_api_base`."""
        return expected_var

    def dspy_max_tokens_param(self, model: str) -> str:
        """Nombre del tope de tokens en el LM de DSPy."""
        return "max_tokens"

    def normalize_id(self, bare: str) -> str | None:
        """ID canonico para precios de un ID sin prefijo; None si no lo reconoce."""
        return None

    def request_params(
        self, model: str, params: dict[str, Any], overrides: dict[str, Any]
    ) -> dict[str, Any]:
        """Pedido final del engine de DSPy: los `overrides` del Request pisan a `params`."""
        return {**params, **overrides}

    def engine_capabilities(self, model: str) -> EngineCapabilities | None:
        """Capacidades para DSPy (FR-019); None = las resuelve LiteLLM."""
        return None
