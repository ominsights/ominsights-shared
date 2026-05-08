#!/usr/bin/env bash
set -euo pipefail

DOMAIN="${CODEARTIFACT_DOMAIN:-ominsights}"
REPOSITORY="${CODEARTIFACT_REPOSITORY:-ominsights-python}"
REGION="${AWS_REGION:-ap-south-1}"
DOMAIN_OWNER="${CODEARTIFACT_DOMAIN_OWNER:-$(aws sts get-caller-identity --query Account --output text)}"

TOKEN="$(aws codeartifact get-authorization-token \
  --domain "${DOMAIN}" \
  --domain-owner "${DOMAIN_OWNER}" \
  --region "${REGION}" \
  --query authorizationToken \
  --output text)"

ENDPOINT="$(aws codeartifact get-repository-endpoint \
  --domain "${DOMAIN}" \
  --domain-owner "${DOMAIN_OWNER}" \
  --repository "${REPOSITORY}" \
  --format pypi \
  --region "${REGION}" \
  --query repositoryEndpoint \
  --output text)"

ENDPOINT_WITHOUT_SCHEME="${ENDPOINT#https://}"
printf "https://aws:%s@%ssimple/\n" "${TOKEN}" "${ENDPOINT_WITHOUT_SCHEME}"
