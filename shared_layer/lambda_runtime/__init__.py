"""Small Lambda runtime helpers shared by OmInsights services."""

from shared_layer.lambda_runtime.observability import lambda_observer
from shared_layer.lambda_runtime.sqs import (
	batch_item_failure,
	batch_item_failures,
	message_id,
	parse_record_body,
	records_from_event,
)

__all__ = [
	"lambda_observer",
	"batch_item_failure",
	"batch_item_failures",
	"message_id",
	"parse_record_body",
	"records_from_event",
]
