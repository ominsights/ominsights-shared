"""Package metadata helpers for install and cold-start verification."""

from __future__ import annotations

import json
from importlib import metadata

PACKAGE_NAME = "ominsights-shared"
PUBLIC_MODULES = [
    "shared_layer.adapters",
    "shared_layer.aws",
    "shared_layer.aws_clients",
    "shared_layer.cache",
    "shared_layer.config",
    "shared_layer.core_container",
    "shared_layer.exceptions",
    "shared_layer.lambda_runtime",
    "shared_layer.logging",
    "shared_layer.model",
    "shared_layer.mongodb",
    "shared_layer.mongo_client_factory",
    "shared_layer.repositories",
    "shared_layer.secrets",
    "shared_layer.utils",
]


def package_version() -> str:
    """Return the installed distribution version."""
    try:
        return metadata.version(PACKAGE_NAME)
    except metadata.PackageNotFoundError:
        return "0+source"


def package_summary() -> dict[str, object]:
    """Return stable metadata for package smoke checks."""
    return {
        "package": PACKAGE_NAME,
        "version": package_version(),
        "public_modules": PUBLIC_MODULES,
    }


def main() -> None:
    """Print package metadata as JSON for build and cold-start smoke checks."""
    print(json.dumps(package_summary(), sort_keys=True))
