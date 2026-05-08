"""Environment helpers shared by service startup and provider guards."""

import os
from typing import Optional

LOCAL_ENVIRONMENTS = frozenset({"", "local", "dev", "development", "test", "testing"})


def is_local_environment(environment: Optional[str], *, default: str = "local") -> bool:
    """Return whether an environment name should use local/dev behavior."""
    return str(environment or default).strip().lower() in LOCAL_ENVIRONMENTS


def env_flag_enabled(name: str, *, default: bool = False) -> bool:
    """Parse a boolean-like environment flag."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def allow_local_provider_override(
    env_var: str = "ALLOW_LOCAL_LLM_PROVIDER_FOR_TESTS",
    *,
    default: bool = False,
) -> bool:
    """Return whether a non-local environment may explicitly use a local provider."""
    return env_flag_enabled(env_var, default=default)
