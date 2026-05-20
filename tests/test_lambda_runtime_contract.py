import importlib
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from shared_layer.lambda_runtime import (
	batch_item_failure,
	batch_item_failures,
	lambda_observer,
	parse_record_body,
	records_from_event,
)
from shared_layer.logging import LogContext, StructuredLogger
from shared_layer.mongo_client_factory import create_mongo_client
from shared_layer.mongodb.client_factory import create_mongo_client as create_mongo_client_new
from shared_layer.secrets import load_secret_value


@pytest.fixture(autouse=True)
def reset_logging_state():
	StructuredLogger.reset_instances()
	LogContext.clear()
	yield
	StructuredLogger.reset_instances()
	LogContext.clear()


def test_lambda_runtime_import_does_not_pull_web_or_cache_dependencies():
	code = """
import importlib, json, sys
importlib.import_module('shared_layer.lambda_runtime')
print(json.dumps({name: name in sys.modules for name in ['fastapi', 'starlette', 'redis']}))
"""
	result = subprocess.run([sys.executable, "-c", code], check=True, text=True, capture_output=True)
	loaded = json.loads(result.stdout.strip())
	assert loaded == {"fastapi": False, "starlette": False, "redis": False}


def test_logging_package_keeps_web_middleware_lazy():
	code = """
import json, sys
from shared_layer.logging import StructuredLogger, TRACE_ID_HEADER
print(json.dumps({
    'header': TRACE_ID_HEADER,
    'fastapi': 'fastapi' in sys.modules,
    'starlette': 'starlette' in sys.modules,
}))
"""
	result = subprocess.run([sys.executable, "-c", code], check=True, text=True, capture_output=True)
	loaded = json.loads(result.stdout.strip())
	assert loaded == {"header": "X-Trace-ID", "fastapi": False, "starlette": False}


def test_sqs_helpers_parse_records_and_partial_batch_failures():
	record = {"messageId": "msg-1", "body": '{"document_id": "doc_1"}'}

	assert records_from_event({"Records": [record]}) == [record]
	assert parse_record_body(record) == {"document_id": "doc_1"}
	assert batch_item_failure(record) == {"itemIdentifier": "msg-1"}
	assert batch_item_failures([record, "msg-2"]) == [
		{"itemIdentifier": "msg-1"},
		{"itemIdentifier": "msg-2"},
	]


def test_sqs_parse_record_body_rejects_non_object_json():
	with pytest.raises(ValueError, match="JSON object"):
		parse_record_body({"messageId": "msg-1", "body": '["not", "object"]'})


def test_lambda_observer_adds_context_and_clears_it(capsys):
	@lambda_observer(component="ContractLambda", service="contract-lambda")
	def handler(event, context):
		assert LogContext.get_dict()["request_id"] == "aws-1"
		return {"ok": True}

	result = handler({"Records": [{"messageId": "msg-1"}]}, SimpleNamespace(aws_request_id="aws-1"))

	assert result == {"ok": True}
	assert LogContext.get_dict() == {}
	output = capsys.readouterr().out
	assert "Lambda invocation started" in output
	assert "Lambda invocation completed" in output
	assert '"cold_start": true' in output


def test_load_secret_value_accepts_plain_and_json_payloads(monkeypatch):
	class FakeSecrets:
		def __init__(self, payload):
			self.payload = payload

		def get_secret_value(self, SecretId):
			assert SecretId == "secret/name"
			return {"SecretString": self.payload}

	monkeypatch.setenv("TEST_SECRET_NAME", "secret/name")

	assert load_secret_value("TEST_SECRET_NAME", secrets_client=FakeSecrets("plain")) == "plain"
	assert load_secret_value("TEST_SECRET_NAME", secrets_client=FakeSecrets('{"value": "from-value"}')) == "from-value"
	assert load_secret_value("TEST_SECRET_NAME", secrets_client=FakeSecrets('{"secret": "from-secret"}')) == "from-secret"


def test_create_mongo_client_infers_tls_from_uri(monkeypatch):
	calls = []

	class FakeMongoClient:
		def __init__(self, uri, **kwargs):
			calls.append((uri, kwargs))

	monkeypatch.setattr("pymongo.MongoClient", FakeMongoClient)

	create_mongo_client(uri="mongodb://localhost:27017")
	create_mongo_client(uri="mongodb+srv://cluster.example.mongodb.net")
	create_mongo_client(uri="mongodb://atlas.example:27017/?tls=true")
	create_mongo_client(uri="mongodb://localhost:27017", tls=True)

	assert calls[0][0] == "mongodb://localhost:27017"
	assert "tls" not in calls[0][1]
	assert calls[1][1]["tls"] is True
	assert calls[2][1]["tls"] is True
	assert calls[3][1]["tls"] is True
	assert all("tlsCAFile" in kwargs for _, kwargs in calls[1:])


def test_legacy_and_new_mongo_factory_import_paths_match():
	assert create_mongo_client is create_mongo_client_new


def test_core_container_import_no_longer_requires_redis_module():
	module = importlib.import_module("shared_layer.core_container")

	assert hasattr(module, "CoreContainer")
