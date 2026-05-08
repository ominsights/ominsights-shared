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
pip install ominsights-shared==0.6.2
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
| `shared_layer.config` | BaseConfigValidator for YAML config validation |
| `shared_layer.core_container` | Shared DI base for logger and AWS/Redis client provider |
| `shared_layer.exceptions` | OmInsightsException hierarchy + FastAPI handlers |
| `shared_layer.logging` | StructuredLogger, decorators, middleware |
| `shared_layer.model` | MongoModel and BS/CE KB request/context contracts |
| `shared_layer.utils` | Cross-service environment, MongoDB redaction, and token helpers |

## Versioning

- `0.x.y` — Pre-production, breaking changes possible
- `1.0.0` — First stable release (when CI/CD publishes to private PyPI)

## Package Smoke Check

```bash
ominsights-shared-info
```

## Rules

See `CONTRIBUTING.md` and the platform shared-layer steering document for
contribution rules.
