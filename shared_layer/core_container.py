"""Compatibility shared DI container for service composition roots."""

import os

from dependency_injector import containers, providers

from shared_layer.aws.clients import AwsClientProvider
from shared_layer.cache.redis import RedisClientProvider
from shared_layer.logging import StructuredLogger


def _redis_client(redis_clients: RedisClientProvider):
	return redis_clients.redis_client


def _async_redis_client(redis_clients: RedisClientProvider):
	return redis_clients.async_redis_client


class CoreContainer(containers.DeclarativeContainer):
	"""Core dependency container preserved for existing CE/BS consumers."""
	
	common_config=providers.Configuration()
	common_config.from_dict({"aws_region": os.getenv("AWS_REGION", "ap-south-1")})
	
	logger=providers.Singleton(StructuredLogger.get_logger, "core-container")
	
	aws_clients=providers.Singleton(AwsClientProvider, config=common_config)
	redis_clients=providers.Singleton(RedisClientProvider, config=common_config)
	redis_client=providers.Singleton(_redis_client, redis_clients=redis_clients)
	async_redis_client=providers.Singleton(_async_redis_client, redis_clients=redis_clients)
