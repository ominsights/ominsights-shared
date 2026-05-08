import pytest

from shared_layer.config import BaseConfigValidator


class ExampleValidator(BaseConfigValidator):
    REQUIRED_KEYS = ["mongo.uri", "llm.model"]
    OPTIONAL_DEFAULTS = {"llm.temperature": 0.1, "mcp.timeout_seconds": 30}
    NUMERIC_RANGES = [
        ("llm.temperature", 0.0, 2.0, False),
        ("mcp.timeout_seconds", 1, 120, True),
    ]


def test_base_config_validator_reads_and_sets_dot_paths():
    config = {"mongo": {"uri": "mongodb://localhost:27017"}}

    assert BaseConfigValidator._get_nested_value(config, "mongo.uri") == "mongodb://localhost:27017"
    assert BaseConfigValidator._get_nested_value(config, "mongo.missing") is None

    BaseConfigValidator._set_nested_value(config, "llm.model", "gpt-4.1")
    assert config["llm"]["model"] == "gpt-4.1"


def test_base_config_validator_applies_defaults_and_returns_same_config():
    config = {"mongo": {"uri": "mongodb://localhost:27017"}, "llm": {"model": "gpt-4.1"}}

    validated = ExampleValidator.validate_all(config)

    assert validated is config
    assert validated["llm"]["temperature"] == 0.1
    assert validated["mcp"]["timeout_seconds"] == 30


def test_base_config_validator_reports_missing_required_keys():
    with pytest.raises(ValueError, match="mongo.uri, llm.model"):
        ExampleValidator.validate_all({})


def test_base_config_validator_reports_numeric_range_errors():
    config = {
        "mongo": {"uri": "mongodb://localhost:27017"},
        "llm": {"model": "gpt-4.1", "temperature": 3.0},
        "mcp": {"timeout_seconds": 0},
    }

    with pytest.raises(ValueError) as exc_info:
        ExampleValidator.validate_all(config)

    message = str(exc_info.value)
    assert "llm.temperature must be <= 2.0" in message
    assert "mcp.timeout_seconds must be >= 1" in message


def test_base_config_validator_enforces_integer_ranges():
    config = {
        "mongo": {"uri": "mongodb://localhost:27017"},
        "llm": {"model": "gpt-4.1", "temperature": 0.2},
        "mcp": {"timeout_seconds": 1.5},
    }

    with pytest.raises(ValueError, match="mcp.timeout_seconds must be an integer"):
        ExampleValidator.validate_all(config)
