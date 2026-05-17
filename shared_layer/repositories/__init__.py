"""Stable repository helpers shared by OmInsights Python services.

This package is intentionally small. Only helpers that are domain-neutral,
MongoDB-oriented, and unlikely to change with product behavior belong here.
Business rules, tenant-specific conventions, and collection-specific query
shapes stay in the owning service repository package.
"""

from shared_layer.repositories.mongodb import (
    ensure_indexes_if_enabled,
    paginated_query,
    safe_create_index,
)

__all__ = [
    "ensure_indexes_if_enabled",
    "paginated_query",
    "safe_create_index",
]
