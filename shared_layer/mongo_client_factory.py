"""Lean MongoClient factory for services that need raw PyMongo clients."""

from __future__ import annotations

import os
from typing import Any

from shared_layer.secrets import load_secret_value


def create_mongo_client(
	*,
	uri: str | None = None,
	secret_env_var: str = "MONGODB_SECRET_NAME",
	default_uri: str = "mongodb://localhost:27017",
	tls: bool | None = None,
	server_selection_timeout_ms: int = 5000,
	max_pool_size: int = 50,
	min_pool_size: int = 0,
	max_idle_time_ms: int = 30000,
	**kwargs: Any,
):
	"""Create a PyMongo client from env/Secrets Manager/config defaults."""
	import certifi
	from pymongo import MongoClient

	resolved_uri = uri or os.environ.get("MONGODB_URI") or load_secret_value(secret_env_var) or default_uri
	options: dict[str, Any] = {
		"serverSelectionTimeoutMS": server_selection_timeout_ms,
		"maxPoolSize": max_pool_size,
		"minPoolSize": min_pool_size,
		"maxIdleTimeMS": max_idle_time_ms,
	}
	tls_enabled = _should_use_tls(resolved_uri, tls)
	if tls_enabled:
		options.update({"tls": True, "tlsCAFile": certifi.where()})
	options.update(kwargs)
	return MongoClient(resolved_uri, **options)


def _should_use_tls(uri: str, explicit: bool | None) -> bool:
	if explicit is not None:
		return explicit
	normalized = uri.lower()
	return (
		normalized.startswith("mongodb+srv://")
		or "tls=true" in normalized
		or "ssl=true" in normalized
	)
