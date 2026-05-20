"""Secrets Manager helpers with explicit env-var indirection.

Services pass the environment variable that contains a secret name, not the
secret value. JSON secret payloads may use either `value` or `secret`.
"""

from __future__ import annotations

import json
import os
from typing import Any


def load_secret_value(
	env_var_name: str,
	*,
	secrets_client: Any | None = None,
	aws_region: str | None = None,
) -> str | None:
	"""Resolve a string secret referenced by an environment variable."""
	secret_name = os.environ.get(env_var_name)
	if not secret_name:
		return None
	client = secrets_client or _secrets_client(aws_region)
	payload = client.get_secret_value(SecretId=secret_name).get("SecretString", "")
	if not payload:
		return None
	try:
		data = json.loads(payload)
	except json.JSONDecodeError:
		return payload
	if isinstance(data, dict):
		return data.get("value") or data.get("secret") or payload
	return payload


def _secrets_client(aws_region: str | None = None):
	import boto3

	return boto3.client("secretsmanager", region_name=aws_region or os.environ.get("AWS_REGION", "ap-south-1"))
