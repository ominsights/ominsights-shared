#!/usr/bin/env bash
set -euo pipefail

DOMAIN="${CODEARTIFACT_DOMAIN:-ominsights}"
REPOSITORY="${CODEARTIFACT_REPOSITORY:-ominsights-python}"
REGION="${AWS_REGION:-ap-south-1}"
DOMAIN_OWNER="${CODEARTIFACT_DOMAIN_OWNER:-$(aws sts get-caller-identity --query Account --output text)}"

python -m pytest tests
rm -rf build dist *.egg-info
python -m build
python -m twine check dist/*

TOKEN="$(aws codeartifact get-authorization-token \
  --domain "${DOMAIN}" \
  --domain-owner "${DOMAIN_OWNER}" \
  --region "${REGION}" \
  --query authorizationToken \
  --output text)"

REPOSITORY_URL="$(aws codeartifact get-repository-endpoint \
  --domain "${DOMAIN}" \
  --domain-owner "${DOMAIN_OWNER}" \
  --repository "${REPOSITORY}" \
  --format pypi \
  --region "${REGION}" \
  --query repositoryEndpoint \
  --output text)"

TWINE_USERNAME=aws \
TWINE_PASSWORD="${TOKEN}" \
TWINE_REPOSITORY_URL="${REPOSITORY_URL}" \
  python -m twine upload --non-interactive --skip-existing dist/*
