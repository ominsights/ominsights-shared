import importlib

from dependency_injector import providers


def test_core_container_imports_without_instantiating_aws_clients():
    module = importlib.import_module("shared_layer.core_container")

    assert hasattr(module, "CoreContainer")


def test_core_container_exposes_stable_provider_names():
    from shared_layer.core_container import CoreContainer
    from shared_layer.logging import StructuredLogger

    container = CoreContainer()

    assert isinstance(container.logger, providers.Singleton)
    assert isinstance(container.aws_clients, providers.Singleton)
    assert container.common_config.aws_region() is not None
    assert isinstance(container.logger(), StructuredLogger)
