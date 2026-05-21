"""Compatibility import path for shared AWS clients.

New code should import `AwsClientProvider` from `shared_layer.aws.clients`.
`AWSClientProvider` is kept as a class-name compatibility alias only. Redis
clients live under `shared_layer.cache.redis` and `CoreContainer.redis_client`.
"""

from __future__ import annotations

from shared_layer.aws.clients import AwsClientProvider


class AWSClientProvider(AwsClientProvider):
	"""Backward-compatible provider name used by existing services."""


__all__ = ["AWSClientProvider", "AwsClientProvider"]
