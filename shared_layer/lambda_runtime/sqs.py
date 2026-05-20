"""SQS event helpers for Lambda partial-batch handlers."""

from __future__ import annotations

import json
from typing import Any


def records_from_event(event: dict[str, Any] | None) -> list[dict[str, Any]]:
	"""Return SQS records from a Lambda event without raising on empty input."""
	if not event:
		return []
	records = event.get("Records", [])
	return records if isinstance(records, list) else []


def message_id(record: dict[str, Any] | str | None) -> str | None:
	"""Return the SQS message id from a record or pass through a string id."""
	if isinstance(record, str):
		return record
	if isinstance(record, dict):
		value = record.get("messageId") or record.get("message_id")
		return str(value) if value else None
	return None


def batch_item_failure(record: dict[str, Any] | str) -> dict[str, str]:
	"""Build one SQS partial-batch failure item."""
	item_id = message_id(record)
	if not item_id:
		raise ValueError("SQS batch item failure requires a message id")
	return {"itemIdentifier": item_id}


def batch_item_failures(records_or_ids: list[dict[str, Any] | str]) -> list[dict[str, str]]:
	"""Build AWS Lambda's `batchItemFailures` response list."""
	return [batch_item_failure(record) for record in records_or_ids]


def parse_record_body(record: dict[str, Any]) -> dict[str, Any]:
	"""Parse a JSON SQS record body into a dictionary."""
	try:
		raw_body = record["body"]
	except KeyError as exc:
		raise ValueError("SQS record body is missing") from exc
	if isinstance(raw_body, dict):
		return raw_body
	try:
		body = json.loads(raw_body)
	except json.JSONDecodeError as exc:
		raise ValueError("SQS record body is not valid JSON") from exc
	if not isinstance(body, dict):
		raise ValueError("SQS record body must decode to a JSON object")
	return body
