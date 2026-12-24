"""
Shared LLM configuration module.

Provides unified LLM configuration for both gepa_standalone and dspy_gepa_poc projects.
Uses LiteLLM as the underlying client.
"""

from .attribution import (
    BaselineOutcome,
    BaselineProbe,
    attribute_failure,
    failure_to_dict,
    is_evaluated,
    task_responded,
)
from .call import (
    call_with_infra_retry,
    capture_finish_reason,
    checked_completion,
    checked_completion_with_reason,
    raise_for_response,
)
from .config import LLMConfig, effective_reasoning, provider_of
from .errors import EmptyResponseError, LLMConfigError, LLMConnectionError, exit_code_for
from .failures import (
    EXIT_RATE_LIMIT,
    FailureClass,
    FailureTracker,
    LLMCallFailure,
    LLMFailure,
    RunAborted,
    classify_exception,
    classify_response,
    get_failure_tracker,
)
from .rate_limit import enable_rate_limit_console
from .usage import UsageTracker, get_tracker, record_usage

__all__ = [
    "EXIT_RATE_LIMIT",
    "enable_rate_limit_console",
    "exit_code_for",
    "BaselineOutcome",
    "BaselineProbe",
    "attribute_failure",
    "failure_to_dict",
    "task_responded",
    "is_evaluated",
    "EmptyResponseError",
    "FailureClass",
    "FailureTracker",
    "LLMCallFailure",
    "LLMFailure",
    "RunAborted",
    "call_with_infra_retry",
    "capture_finish_reason",
    "checked_completion",
    "checked_completion_with_reason",
    "classify_exception",
    "classify_response",
    "get_failure_tracker",
    "raise_for_response",
    "LLMConfig",
    "LLMConfigError",
    "LLMConnectionError",
    "effective_reasoning",
    "provider_of",
    "UsageTracker",
    "get_tracker",
    "record_usage",
]
