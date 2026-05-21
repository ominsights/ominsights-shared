import importlib
import subprocess
import sys

from shared_layer.aws.clients import AwsClientProvider
from shared_layer.aws_clients import AWSClientProvider


class FakeSession:
	def __init__(self):
		self.calls = []

	def client(self, service_name, region_name=None):
		client = {"service_name": service_name, "region_name": region_name, "index": len(self.calls)}
		self.calls.append(client)
		return client


def test_new_and_legacy_aws_import_paths_are_compatible():
	assert issubclass(AWSClientProvider, AwsClientProvider)
	assert importlib.import_module("shared_layer.aws").AwsClientProvider is AwsClientProvider


def test_aws_client_provider_caches_common_clients():
	session = FakeSession()
	provider = AwsClientProvider(config={"aws_region": "us-east-1"}, session=session)

	assert provider.sqs_client is provider.sqs_client
	assert provider.ssm_client is provider.ssm_client
	assert provider.batch_client is provider.batch_client
	assert provider.s3_client is provider.s3_client
	assert provider.bedrock_client is provider.bedrock_client
	assert not hasattr(provider, "aoss_client")
	assert [call["service_name"] for call in session.calls] == ["sqs", "ssm", "batch", "s3", "bedrock-runtime"]


def test_aws_client_provider_import_does_not_pull_redis():
	code = """
import json, sys
from shared_layer.aws.clients import AwsClientProvider
print(json.dumps({"redis": "redis" in sys.modules, "provider": AwsClientProvider.__name__}))
"""
	result = subprocess.run([sys.executable, "-c", code], check=True, text=True, capture_output=True)
	assert result.stdout.strip() == '{"redis": false, "provider": "AwsClientProvider"}'


def test_legacy_aws_provider_no_longer_owns_cache_clients():
	provider = AWSClientProvider(config={"aws_region": "us-east-1"}, session=FakeSession())

	assert not hasattr(provider, "redis_client")
	assert not hasattr(provider, "async_redis_client")


def test_core_container_exposes_redis_providers_separately_from_aws_clients():
	from shared_layer.core_container import CoreContainer

	container = CoreContainer()

	assert hasattr(container, "aws_clients")
	assert hasattr(container, "redis_client")
	assert hasattr(container, "async_redis_client")
	assert not hasattr(type(container.aws_clients()), "redis_client")
