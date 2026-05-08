# shared_layer/logging/filters.py
"""Sensitive data filtering for log messages and structured data.

Allowlist-first design: safe metric keys (token_usage, input_tokens, etc.)
are never redacted even if they partially match a sensitive keyword.
This ensures cost/performance metrics are always visible in logs.

Usage:
    f = SensitiveDataFilter()
    safe = f.filter_dict({"password": "secret", "token_usage": {"input": 100}})
    # {"password": "[REDACTED]", "token_usage": {"input": 100}}
"""

import re
from typing import Any, Dict, List, Optional, Set

REDACTED = "[REDACTED]"

# Keys whose values are always redacted (case-insensitive substring match).
# Deliberately narrow — "token", "key", "auth" removed because they match
# too many legitimate metric fields (token_usage, sort_key, auth_method).
SENSITIVE_KEYS: Set[str] = {
    "password", "secret", "api_key", "apikey", "credential",
    "bearer", "authorization", "credit_card", "creditcard",
    "ssn", "social_security", "private_key", "privatekey",
    "access_token", "refresh_token", "email", "phone",
}

# Keys that look sensitive but must NEVER be redacted.
# Allowlist check runs before sensitive key check — safe keys always win.
SAFE_KEYS: Set[str] = {
    "token_usage", "input_tokens", "output_tokens", "total_tokens",
    "tokens_used", "token_count", "auth_method", "auth_type",
    "authentication_method", "authorization_type",
}

# Patterns to redact in string values
SENSITIVE_PATTERNS: List[str] = [
    r"password['\"]?\s*[:=]\s*['\"]?[^'\"\s,}]+",          # password=xxx
    r"secret['\"]?\s*[:=]\s*['\"]?[^'\"\s,}]+",            # secret=xxx
    r"api[_-]?key['\"]?\s*[:=]\s*['\"]?[^'\"\s,}]+",       # api_key=xxx
	r"Bearer\s+[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+",  # JWT
	r"credential['\"]?\s*[:=]\s*['\"]?[^'\"\s,}]+",        # credential=xxx
	r"mongodb(?:\+srv)?://[^@]+@",                           # MongoDB URI creds
	r"sk-[A-Za-z0-9\-_]{20,}",                             # OpenAI API keys
	r"llx-[A-Za-z0-9\-_]{20,}",                            # LlamaParse API keys
	r"eci_(?:live|test)_[A-Za-z0-9\-_]+",                  # eCourts India tokens
	r"rzp_(?:live|test)_[A-Za-z0-9\-_]+",                  # Razorpay key ids/secrets
]


class SensitiveDataFilter:
    """Filter sensitive data from log messages and structured data.

    Allowlist takes priority over sensitive key matching.
    Does NOT modify original data — creates filtered copies.
    """

    def __init__(
        self,
        extra_keys: Optional[Set[str]] = None,
        extra_patterns: Optional[List[str]] = None,
    ):
        self.sensitive_keys = SENSITIVE_KEYS.copy()
        if extra_keys:
            self.sensitive_keys.update(k.lower() for k in extra_keys)

        self.patterns = [re.compile(p, re.IGNORECASE) for p in SENSITIVE_PATTERNS]
        if extra_patterns:
            self.patterns.extend(re.compile(p, re.IGNORECASE) for p in extra_patterns)

    def filter_string(self, value: str) -> str:
        """Redact sensitive patterns from a string."""
        if not isinstance(value, str):
            return value
        result = value
        for pattern in self.patterns:
            result = pattern.sub(REDACTED, result)
        return result

    def filter_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively filter sensitive keys from a dictionary.

        Allowlist (SAFE_KEYS) takes priority — those keys are never redacted.
        """
        if not isinstance(data, dict):
            return data

        result = {}
        for key, value in data.items():
            key_lower = key.lower()
            if key_lower in SAFE_KEYS:
                # Always pass through safe metric keys unchanged
                result[key] = value
            elif any(sensitive in key_lower for sensitive in self.sensitive_keys):
                result[key] = REDACTED
            elif isinstance(value, dict):
                result[key] = self.filter_dict(value)
            elif isinstance(value, list):
                result[key] = [
                    self.filter_dict(item) if isinstance(item, dict)
                    else self.filter_string(item) if isinstance(item, str)
                    else item
                    for item in value
                ]
            elif isinstance(value, str):
                result[key] = self.filter_string(value)
            else:
                result[key] = value
        return result

    def filter(self, data: Any) -> Any:
        """Filter any data type."""
        if isinstance(data, dict):
            return self.filter_dict(data)
        elif isinstance(data, str):
            return self.filter_string(data)
        elif isinstance(data, list):
            return [self.filter(item) for item in data]
        return data
