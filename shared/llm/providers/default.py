"""
Perfiles de OpenAI, Azure y el perfil por defecto (SPEC-125 FR-001, plan D2).

La regla de reasoning models de OpenAI (temperature=1.0, tope minimo de salida y
`max_completion_tokens` en DSPy) vive aca y la comparten `AZURE` y `OPENAI`. Un
proveedor no registrado (p. ej. `bedrock/`) usa `DEFAULT`: sin host ni
restricciones.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .base import REASONING_MIN_MAX_TOKENS, ConstrainedParams, ProviderProfile

# Misma regex que usa DSPy para detectar reasoning models (o1/3/4/5, familia gpt-5).
# El sufijo de la familia gpt-5 admite '-' (gpt-5-mini) y '.' para versiones menores
# con punto (gpt-5.4, gpt-5.4-mini): ambos exigen temperature=1.0.
_REASONING_MODEL_PATTERN = re.compile(
    r"^(?:o[1345](?:-(?:mini|nano|pro))?(?:-\d{4}-\d{2}-\d{2})?|gpt-5(?!-chat)(?:[.-].*)?)$"
)
_REASONING_TEMPERATURE = 1.0


@dataclass(frozen=True)
class OpenAIFamilyProfile(ProviderProfile):
    """OpenAI y Azure OpenAI: reasoning models por patron del ID."""

    def is_reasoning(self, model: str) -> bool:
        return bool(_REASONING_MODEL_PATTERN.match(model.split("/")[-1].lower()))

    def constrain(
        self, kwargs: dict[str, Any], model: str, effort: str | None, thinking: str
    ) -> ConstrainedParams:
        result = self._connection_kwargs(kwargs)
        if not self.is_reasoning(model):
            return ConstrainedParams(kwargs=result)
        result["temperature"] = _REASONING_TEMPERATURE
        if (result.get("max_tokens") or 0) < REASONING_MIN_MAX_TOKENS:
            result["max_tokens"] = REASONING_MIN_MAX_TOKENS
        return ConstrainedParams(kwargs=result, thinking="always")

    def dspy_max_tokens_param(self, model: str) -> str:
        return "max_completion_tokens" if self.is_reasoning(model) else "max_tokens"


@dataclass(frozen=True)
class AzureProfile(OpenAIFamilyProfile):
    """Azure OpenAI: `api_base` obligatorio, sin host por defecto."""

    def missing_api_base_message(self, expected_var: str) -> str:
        return f"{expected_var} (required for Azure)"


AZURE = AzureProfile(name="azure", requires_api_base=True)
OPENAI = OpenAIFamilyProfile(name="openai", default_host="api.openai.com")
DEFAULT = ProviderProfile(name="default")
