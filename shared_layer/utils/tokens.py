"""Token estimation helpers used for budget and metadata decisions."""

import json
from typing import Any


def estimate_text_tokens(
    text: str,
    *,
    use_tiktoken: bool = False,
    model: str = "gpt-4",
    minimum: int = 1,
) -> int:
    """Estimate tokens for text while preserving caller-controlled dependency behavior."""
    value = text or ""
    if use_tiktoken and value:
        try:
            import tiktoken

            encoding = tiktoken.encoding_for_model(model)
            return max(minimum, len(encoding.encode(value)))
        except ImportError:
            pass
    if not value and minimum <= 0:
        return 0
    return max(minimum, len(value) // 4)


def estimate_payload_tokens(
    value: Any,
    *,
    json_serialize: bool = True,
    minimum: int = 1,
) -> int:
    """Estimate tokens for arbitrary payloads using existing cheap heuristics."""
    if json_serialize:
        try:
            text = json.dumps(value, ensure_ascii=False, default=str)
        except TypeError:
            text = str(value)
    else:
        text = str(value)
    return estimate_text_tokens(text, minimum=minimum)
