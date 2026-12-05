"""
Registro de perfiles de proveedor (SPEC-125 FR-001).

Lo que depende del proveedor se resuelve en el perfil que devuelve
`profile_for(model)`; un proveedor no registrado usa `DEFAULT` (sin host ni
restricciones). Agregar un proveedor es agregar un perfil aca, no ramas en el
codigo comun.
"""

from __future__ import annotations

from .anthropic import ANTHROPIC
from .base import ConstrainedParams, EngineCapabilities, ProviderProfile
from .default import AZURE, DEFAULT, OPENAI
from .gemini import GEMINI

# Orden de registro = orden en que `normalize_model_id` quita prefijos.
_REGISTERED: tuple[ProviderProfile, ...] = (AZURE, OPENAI, ANTHROPIC, GEMINI)
_BY_NAME = {profile.name: profile for profile in _REGISTERED}


def provider_of(model: str) -> str:
    """
    Proveedor de un modelo (SPEC-106 D1): prefijo antes de la primera `/` en
    minusculas; sin `/` es `openai` (convencion de LiteLLM).
    """
    return model.split("/", 1)[0].lower() if "/" in model else "openai"


def profile_for(model: str) -> ProviderProfile:
    """Perfil del proveedor de `model`; `DEFAULT` si no esta registrado."""
    return _BY_NAME.get(provider_of(model), DEFAULT)


def normalize_model_id(model: str) -> str:
    """
    ID canonico para precios y comparacion (SPEC-103 FR-011, SPEC-125 FR-001).

    Minusculas, sin el prefijo de ningun proveedor registrado; despues, el primer
    perfil que reconoce el ID sin prefijo lo canoniza (p. ej. un snapshot de
    Anthropic a su alias, tambien sin prefijo). Lo que ninguno reconoce queda
    como esta.
    """
    name = (model or "").lower()
    for profile in _REGISTERED:
        name = name.replace(profile.prefix, "")
    for profile in _REGISTERED:
        normalized = profile.normalize_id(name)
        if normalized is not None:
            return normalized
    return name


__all__ = [
    "ConstrainedParams",
    "EngineCapabilities",
    "ProviderProfile",
    "normalize_model_id",
    "profile_for",
    "provider_of",
]
