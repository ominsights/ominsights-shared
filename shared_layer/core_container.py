import os

from dependency_injector import containers, providers

from shared_layer.aws_clients import AWSClientProvider
from shared_layer.logging import StructuredLogger


_COMMON_CONFIG_PATH=os.path.join(os.path.dirname(__file__), '..', 'config', 'common_config.yaml')


class CoreContainer(containers.DeclarativeContainer):
	"""Core dependency container providing shared utilities and services."""
	
	# ✅ Common Config (Shared across all Lambdas)
	common_config=providers.Configuration()
	
	# Load common configurations
	if os.path.exists(_COMMON_CONFIG_PATH):
		common_config.from_yaml(_COMMON_CONFIG_PATH)
	common_config.from_dict({"aws_region": os.getenv("AWS_REGION", "ap-south-1")})
	
	# ✅ Shared Logger
	logger=providers.Singleton(StructuredLogger.get_logger, service="core-container")
	
	# ✅ AWS Clients (Managed via `AWSClientProvider`)
	aws_clients=providers.Singleton(AWSClientProvider, config=common_config)
