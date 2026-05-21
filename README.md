# ominsights-shared

Shared utilities for OmInsights Python services.

Repository: https://github.com/ominsights/ominsights-shared

## Prerequisites

- Python 3.11
- AWS CLI authenticated to account `119623945317`
- Access to the `ominsights` GitHub organization

## Configure CodeArtifact

Run once per machine or whenever the token expires:

```bash
aws codeartifact login --tool pip --domain ominsights --domain-owner 119623945317 --repository ominsights-python --region ap-south-1
```

## Install

```bash
# Private registry install after CodeArtifact login:
pip install ominsights-shared==0.6.7
```

Local editable installs are still useful while changing the package:

```bash
cd ../om-insights-business-service
pip install -r requirements.txt
pip install -e ../ominsights-shared
```

Service deployments and normal service onboarding should install the pinned
package from AWS CodeArtifact, not a sibling checkout.

## Develop

```bash
pip install -e ".[dev]"
python -m pytest tests
python -m build
```

Optional runtime extras are intentionally split from the core package:

```bash
pip install "ominsights-shared[web]"    # FastAPI/Starlette middleware helpers
pip install "ominsights-shared[cache]"  # Redis client helpers
```

## Publish

`main` branch changes to `shared_layer/`, tests, package metadata, or the publish
workflow run `.github/workflows/publish-codeartifact.yml`. The workflow assumes
the stack-managed role `arn:aws:iam::119623945317:role/ominsights-shared-publish-prod`
and runs the same contract-test, build, twine-check, and upload script used for
the current package publish.

## What's Inside

| Module | Purpose |
|--------|---------|
| `shared_layer.adapters` | MongoDB adapter |
| `shared_layer.aws` | Boto3-only AWS client provider |
| `shared_layer.cache` | Redis/Valkey client provider |
| `shared_layer.config` | BaseConfigValidator for YAML config validation |
| `shared_layer.core_container` | Compatibility DI base for logger, AWS clients, and explicit Redis clients |
| `shared_layer.exceptions` | OmInsightsException hierarchy; FastAPI handlers are lazy web helpers |
| `shared_layer.lambda_runtime` | Lambda observer and SQS partial-batch helpers |
| `shared_layer.logging` | StructuredLogger, decorators, and lazy web middleware exports |
| `shared_layer.model` | MongoModel and BS/CE KB request/context contracts |
| `shared_layer.mongodb` | Lean PyMongo client factory with URI-aware TLS/certifi/secrets support |
| `shared_layer.mongo_client_factory` | Compatibility import path for the MongoDB client factory |
| `shared_layer.repositories` | Small MongoDB repository helpers such as safe index creation and pagination |
| `shared_layer.secrets` | Secrets Manager string resolution helpers |
| `shared_layer.utils` | Cross-service environment, MongoDB redaction, and token helpers |

Compatibility paths such as `shared_layer.aws_clients`, `shared_layer.core_container`,
and `shared_layer.mongo_client_factory` are kept for current services while new
code moves to the explicit primitive packages above.

`shared_layer.aws_clients.AWSClientProvider` is an AWS-client compatibility alias
only. Redis construction is intentionally separate under `shared_layer.cache.redis`
or `CoreContainer.redis_client`.

AWS service clients are added only when a current service consumes them. For
example, OpenSearch Serverless/AOSS has no shared convenience property today;
add one only with a real consumer and a contract test for the exact boto3
service name.

## Versioning

- `0.x.y` — Pre-production, breaking changes possible
- `1.0.0` — First stable release (when CI/CD publishes to private PyPI)

## Package Smoke Check

```bash
ominsights-shared-info
```

## Rules

See `../.kiro/steering/shared-layer.md` for shared-layer contribution rules.
