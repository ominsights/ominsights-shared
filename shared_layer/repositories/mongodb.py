"""MongoDB repository primitives that should be boring and reusable.

These helpers keep service repositories readable without hiding product logic.
They know about MongoDB mechanics such as index conflicts and skip/limit
pagination; they do not know about OmInsights domains, verticals, plans, or
tenant semantics.
"""

from __future__ import annotations

from typing import Any

from pymongo.collection import Collection
from pymongo.errors import OperationFailure


def safe_create_index(
    collection: Collection,
    keys: list[tuple[str, Any]] | str,
    **kwargs: Any,
) -> None:
    """Create one MongoDB index while tolerating equivalent/conflicting legacy indexes.

    Atlas deployments can already contain an index with the same keys but a
    different generated name or option set. Treating those conflicts as fatal
    during service cold start is worse than letting the setup script own index
    convergence, so repositories use this helper for best-effort auto-indexing.
    """

    try:
        collection.create_index(keys, **kwargs)
    except OperationFailure as exc:
        if exc.code in {85, 86}:  # IndexOptionsConflict / IndexKeySpecsConflict
            return
        raise


def ensure_indexes_if_enabled(
    mongodb: Any,
    collection_name: str,
    indexes: list[dict[str, Any]],
    *,
    enabled: bool | None = None,
) -> None:
    """Run MongoDBAdapter.ensure_collection_exists only when auto-indexing is enabled."""

    should_create = (
        bool(getattr(mongodb, "auto_create_indexes", True))
        if enabled is None
        else bool(enabled)
    )
    if not should_create:
        return
    mongodb.ensure_collection_exists(collection_name, indexes)


def paginated_query(
    collection: Collection,
    filter: dict[str, Any],
    *,
    page: int,
    page_size: int,
    sort: list[tuple[str, int]] | tuple[str, int] | None = None,
    projection: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Execute a simple MongoDB paginated find and return ``(items, total)``."""

    safe_page = max(int(page or 1), 1)
    safe_page_size = max(int(page_size or 1), 1)
    skip = (safe_page - 1) * safe_page_size

    cursor = collection.find(filter, projection)
    if sort:
        cursor = cursor.sort(sort)
    total = collection.count_documents(filter)
    items = list(cursor.skip(skip).limit(safe_page_size))
    return items, total
