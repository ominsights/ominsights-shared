"""MongoDB logging and safety helpers."""

from urllib.parse import urlsplit


def safe_mongodb_target(uri: str) -> str:
    """Return a log-safe MongoDB target without credentials or query params."""
    try:
        parsed = urlsplit(uri)
        host = parsed.netloc.rsplit("@", 1)[-1]
        if parsed.path and parsed.path != "/":
            host = f"{host}{parsed.path}"
        return f"{parsed.scheme or 'mongodb'}://{host or '<unknown-host>'}"
    except Exception:
        return "<redacted-mongodb-target>"
