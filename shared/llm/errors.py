"""
LLM Error classes.

Provides structured error handling for LLM connection issues.
"""

from typing import Any

from .failures import (
    EXIT_RATE_LIMIT,
    FailureClass,
    LLMCallFailure,
    LLMFailure,
    RunAborted,
    get_failure_tracker,
)


class LLMConnectionError(Exception):
    """
    Error de conexion con el LLM.

    Provides structured error information with actionable suggestions.
    """

    title = "LLM CONNECTION ERROR"

    def __init__(
        self,
        message: str,
        provider: str,
        model: str,
        endpoint: str | None = None,
        api_version: str | None = None,
        original_error: str | None = None,
        extra_details: dict[str, Any] | None = None,
        suggestions: list[str] | None = None,
        role: str | None = None,
        failure_class: str | None = None,
        variable: str | None = None,
        rate_limited: bool = False,
    ):
        """
        Initialize LLMConnectionError.

        Args:
            message: Human-readable error message.
            provider: LLM provider (e.g., "azure", "openai").
            model: Model identifier.
            endpoint: API endpoint URL.
            original_error: Original exception message.
            suggestions: List of actionable suggestions to fix the error.
            role: Rol afectado (task, reflection, judge, ...), SPEC-106 D4.
            failure_class: Clase de falla de SPEC-104, si aplica.
            variable: Variable de entorno esperada para el rol.
            rate_limited: La sonda fallo por limite de tasa del proveedor
                (SPEC-115 FR-011, `es_limite_tasa`): el entry point sale con 75.
        """
        self.rate_limited = rate_limited
        self.role = role
        self.failure_class = failure_class
        self.variable = variable
        self.message = message
        self.provider = provider
        self.model = model
        self.endpoint = endpoint
        self.api_version = api_version
        self.original_error = original_error
        self.extra_details = extra_details or {}
        self.suggestions = suggestions or []
        super().__init__(self.format_error())

    def format_error(self) -> str:
        """Format the error as a readable string."""
        lines = [
            "",
            "=" * 60,
            self.title,
            "=" * 60,
            "",
            f"Message: {self.message}",
            "",
            "Configuration:",
        ]
        if self.role:
            lines.append(f"  - Role: {self.role}")
        lines.extend([f"  - Provider: {self.provider}", f"  - Model: {self.model}"])
        if self.failure_class:
            lines.append(f"  - Class: {self.failure_class}")
        if self.variable:
            lines.append(f"  - Variable: {self.variable}")

        if self.endpoint:
            lines.append(f"  - Endpoint: {self.endpoint}")

        if self.api_version:
            lines.append(f"  - API Version: {self.api_version}")

        if self.original_error:
            lines.extend(
                [
                    "",
                    "Original error:",
                    f"  {self.original_error}",
                ]
            )

        if self.extra_details:
            lines.extend(
                [
                    "",
                    "Details:",
                ]
            )
            for key, value in self.extra_details.items():
                if value is None or value == "":
                    continue
                lines.append(f"  - {key}: {value}")

        if self.suggestions:
            lines.extend(
                [
                    "",
                    "Suggested actions:",
                ]
            )
            for i, suggestion in enumerate(self.suggestions, 1):
                lines.append(f"  {i}. {suggestion}")

        lines.extend(["", "=" * 60, ""])
        return "\n".join(lines)


class LLMConfigError(LLMConnectionError):
    """
    Combinacion invalida de parametros de configuracion del LLM (SPEC-103, FR-005/FR-008).

    Hereda de LLMConnectionError para que los entry points que ya la atrapan sigan
    funcionando. El mensaje nombra modelo, rol, parametro y valores aceptados.
    """

    title = "LLM CONFIGURATION ERROR"

    def __init__(
        self,
        message: str,
        model: str,
        parameter: str,
        accepted: list[str] | tuple[str, ...] | None = None,
    ):
        self.parameter = parameter
        self.accepted = list(accepted) if accepted else []
        from .config import provider_of

        provider = provider_of(model)
        suggestions = [f"Set {parameter} to one of: {', '.join(self.accepted)}"] if accepted else []
        super().__init__(
            message=message,
            provider=provider,
            model=model,
            suggestions=suggestions,
        )


class EmptyResponseError(LLMCallFailure):
    """
    Respuesta del LLM sin texto (SPEC-103, FR-009; SPEC-104, D1).

    Se lanza cuando el contenido es None o vacio (p. ej. `finish_reason`
    `max_tokens` o `refusal`). Es una `LLMCallFailure` con la clase real de la
    falla (`sin_texto` por defecto). No hereda de LLMConnectionError: los
    adapters la tratan como fallo del ejemplo, no como corte de la corrida.
    """

    def __init__(
        self,
        role: str,
        finish_reason: str | None = None,
        clase: FailureClass = FailureClass.sin_texto,
    ):
        self.role = role
        self.finish_reason = finish_reason
        failure = LLMFailure(
            clase=clase,
            rol=role,
            causa=str(finish_reason) if finish_reason else "EmptyContent",
            finish_reason=finish_reason,
        )
        super().__init__(
            failure,
            f"Respuesta sin texto del LLM (rol={role}, finish_reason={finish_reason})",
        )


def exit_code_for(exc: BaseException) -> int:
    """
    Codigo de salida de un entry point ante `exc` (SPEC-115 FR-010, D8).

    75 (`EXIT_RATE_LIMIT`) si el limite del proveedor causo el aborto
    (`RunAborted`, segun el contador) o la falla de la sonda (`LLMConnectionError`
    con `rate_limited`); 1 en cualquier otro caso.
    """
    if isinstance(exc, RunAborted):
        return EXIT_RATE_LIMIT if get_failure_tracker().is_rate_limit_abort() else 1
    if isinstance(exc, LLMConnectionError) and exc.rate_limited:
        return EXIT_RATE_LIMIT
    return 1
