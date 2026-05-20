"""Boto3-only AWS client provider.

This module intentionally owns only AWS SDK clients. Cache clients, database
clients, and service-specific config probing belong in separate primitives.
"""

from __future__ import annotations

import os
from typing import Any

import boto3

from shared_layer.logging import StructuredLogger


class AwsClientProvider:
	"""Lazy, cached boto3 clients for service composition roots."""

	def __init__(self, config: Any | None = None, *, session: Any | None = None, region_name: str | None = None):
		self.config = config or {}
		self._aws_region = region_name or os.getenv("AWS_REGION") or _config_get(self.config, "aws_region", "ap-south-1")
		self._session = session or boto3.Session()
		self._clients: dict[str, Any] = {}
		self.logger = StructuredLogger.get_logger("aws-clients")

	def client(self, service_name: str) -> Any:
		"""Return a cached boto3 client for the given service name."""
		if service_name not in self._clients:
			self._clients[service_name] = self._session.client(service_name, region_name=self._aws_region)
		return self._clients[service_name]

	@property
	def region_name(self) -> str:
		return self._aws_region

	@property
	def s3_client(self) -> Any:
		return self.client("s3")

	@property
	def dynamodb_client(self) -> Any:
		return self.client("dynamodb")

	@property
	def sqs_client(self) -> Any:
		return self.client("sqs")

	@property
	def ssm_client(self) -> Any:
		return self.client("ssm")

	@property
	def batch_client(self) -> Any:
		return self.client("batch")

	@property
	def aoss_client(self) -> Any:
		return self.client("opensearch")

	@property
	def bedrock_client(self) -> Any:
		return self.client("bedrock-runtime")

	def close(self) -> None:
		"""Drop cached client references so long-lived processes can rebuild them."""
		self._clients.clear()


def _config_get(config: Any, key: str, default: Any = None) -> Any:
	if config is None:
		return default
	if isinstance(config, dict):
		return config.get(key, default)
	try:
		value = config.get(key, default)
		return value() if callable(value) else value
	except Exception:
		return default
