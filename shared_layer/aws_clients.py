import boto3
import redis
from redis.asyncio import Redis as AsyncRedis
import os
from urllib.parse import urlparse

from shared_layer.logging import StructuredLogger

# Try to import Glide for production use, but fall back to redis-py if not available
try:
	from glide import (ClosingError, ConnectionError, GlideClusterClient, GlideClusterClientConfiguration, LogLevel,
					   NodeAddress, RequestError, TimeoutError, )
	
	GLIDE_AVAILABLE=True
except ImportError:
	GLIDE_AVAILABLE=False


class AWSClientProvider:
	def __init__(self, config):
		self.config=config
		self._redis_client=None
		self._async_redis_client=None
		self._aws_region=os.getenv("AWS_REGION") or self.config.get("aws_region", "ap-south-1")
		self.logger=StructuredLogger.get_logger("aws-clients")
		
		# ✅ Use profile directly for now (hardcoded)
		self._session=boto3.Session()
		
		# Clients
		self._s3_client=None
		self._dynamodb_client=None
		self._aoss_client=None
		self._bedrock_client=None
		
	def _build_client(self, service_name):
		return self._session.client(service_name, region_name=self._aws_region)
	
	@property
	def s3_client(self):
		if not self._s3_client:
			self._s3_client=self._build_client("s3")
		return self._s3_client
	
	@property
	def dynamodb_client(self):
		if not self._dynamodb_client:
			self._dynamodb_client=self._build_client("dynamodb")
		return self._dynamodb_client
	
	@property
	def sqs_client(self):
		return self._build_client("sqs")
	
	@property
	def ssm_client(self):
		return self._build_client("ssm")
	
	@property
	def batch_client(self):
		return self._build_client("batch")
	
	@property
	def aoss_client(self):
		if not self._aoss_client:
			self._aoss_client=self._build_client("opensearch")
		return self._aoss_client
	
	@property
	def bedrock_client(self):
		if not self._bedrock_client:
			self._bedrock_client=boto3.client("bedrock-runtime", region_name=self._aws_region)
		return self._bedrock_client
	
	@property
	def redis_client(self):
		"""
		Get Redis client. Uses redis-py for local/test environments,
		and Glide for production AWS ElastiCache.
		
		Configuration priority:
		1. Check context_engine_config.yaml (if available)
		2. Fall back to common_config.yaml
		"""
		if self._redis_client is None:
			elasticache_config={}
			redis_config=self.config.get("redis", {})
			redis_url=os.getenv("REDIS_URL")
			context_engine_config=self._try_load_context_engine_config() if not redis_url else None
			if context_engine_config:
				elasticache_config=context_engine_config.get("elasticache", {})
				redis_config=context_engine_config.get("redis", {})
			else:
				elasticache_config=self.config.get("elasticache", {})
			
			# Use ElastiCache if endpoint is configured and Glide is available.
			# For now, we still use redis-py so initialization stays synchronous.
			use_elasticache=elasticache_config.get("endpoint") and GLIDE_AVAILABLE
			if use_elasticache:
				self.logger.warning("Glide client requires async initialization. Falling back to redis-py.")
			
			if redis_url:
				parsed=urlparse(redis_url)
				host=parsed.hostname or "localhost"
				port=parsed.port or 6379
				use_tls=parsed.scheme in {"rediss", "valkeys"}
				self.logger.info(f"Using redis-py client from REDIS_URL: {host}:{port}")
			elif elasticache_config.get("endpoint"):
				host=elasticache_config.get("endpoint")
				port=elasticache_config.get("port", 6379)
				use_tls=elasticache_config.get("use_tls", True)
				self.logger.info(f"Using redis-py client for ElastiCache: {host}:{port}")
			else:
				host=redis_config.get("host", "localhost")
				port=redis_config.get("port", 6379)
				use_tls=redis_config.get("use_tls", False)
				self.logger.info(f"Using redis-py client for local Redis: {host}:{port}")
			
			self._redis_client=redis.Redis(
				host=host,
				port=port,
				ssl=use_tls,
				decode_responses=redis_config.get("decode_responses", True),
				socket_connect_timeout=redis_config.get("socket_connect_timeout", 5),
				socket_timeout=redis_config.get("socket_timeout", 5),
				max_connections=50,
			)
		
		return self._redis_client
	
	@property
	def async_redis_client(self):
		"""
		Get async Redis client for use with asyncio-based code.
		Uses redis.asyncio for both local and production environments.
		
		Configuration priority:
		1. Check context_engine_config.yaml (if available)
		2. Fall back to common_config.yaml
		"""
		if self._async_redis_client is None:
			elasticache_config={}
			redis_config=self.config.get("redis", {})
			redis_url=os.getenv("REDIS_URL")
			context_engine_config=self._try_load_context_engine_config() if not redis_url else None
			if context_engine_config:
				elasticache_config=context_engine_config.get("elasticache", {})
				redis_config=context_engine_config.get("redis", {})
			else:
				elasticache_config=self.config.get("elasticache", {})
			
			if redis_url:
				parsed=urlparse(redis_url)
				host=parsed.hostname or "localhost"
				port=parsed.port or 6379
				use_tls=parsed.scheme in {"rediss", "valkeys"}
				self.logger.info(f"Using async redis client from REDIS_URL: {host}:{port}")
			elif elasticache_config.get("endpoint"):
				host=elasticache_config.get("endpoint")
				port=elasticache_config.get("port", 6379)
				use_tls=elasticache_config.get("use_tls", True)
				self.logger.info(f"Using async redis client for ElastiCache: {host}:{port}")
			else:
				host=redis_config.get("host", "localhost")
				port=redis_config.get("port", 6379)
				use_tls=redis_config.get("use_tls", False)
				self.logger.info(f"Using async redis client for local Redis: {host}:{port}")
			
			self._async_redis_client=AsyncRedis(
				host=host,
				port=port,
				ssl=use_tls,
				decode_responses=redis_config.get("decode_responses", True),
				socket_connect_timeout=redis_config.get("socket_connect_timeout", 5),
				socket_timeout=redis_config.get("socket_timeout", 5),
				max_connections=50,
			)
		
		return self._async_redis_client
	
	def _try_load_context_engine_config(self):
		"""
		Try to load context_engine_config.yaml if it exists.
		This allows Redis config to be centralized in context_engine_config.yaml.
		"""
		try:
			import os
			import yaml
			
			# Try to find context_engine_config.yaml
			possible_paths=[
				os.path.join(os.path.dirname(__file__), '..', 'context_engine', 'config', 'context_engine_config.yaml'),
				'context_engine/config/context_engine_config.yaml', ]
			
			for path in possible_paths:
				if os.path.exists(path):
					with open(path, 'r') as f:
						config=yaml.safe_load(f)
						self.logger.info(f"Loaded Redis config from context_engine_config.yaml")
						return config
			
			return None
		except Exception as e:
			self.logger.debug(f"Could not load context_engine_config.yaml: {e}")
			return None
	
	def close(self):
		"""Closes AWS Clients (if needed)."""
		self._s3_client=None
		self._dynamodb_client=None
		self._aoss_client=None
