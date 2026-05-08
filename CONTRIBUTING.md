# Contributing to ominsights-shared

`ominsights-shared` is the private Python package for cross-service OmInsights contracts. It stays small: add code here only when at least two Python services use the same behavior, or when the module protects package/build smoke behavior.

## Prerequisites

- Python 3.11
- AWS CLI access to account `119623945317`
- GitHub org access to `ominsights`

## Configure Pip

```bash
aws codeartifact login --tool pip --domain ominsights --domain-owner 119623945317 --repository ominsights-python --region ap-south-1
```

## Install

```bash
pip install -e ".[dev]"
```

## Test

```bash
python -m pytest tests
```

## Build

```bash
python -m build
```

## Publish

Publishing is handled by GitHub Actions on `main`. The workflow assumes `arn:aws:iam::119623945317:role/ominsights-shared-publish-prod` through OIDC and runs `scripts/publish_codeartifact.sh`.

Manual publish from an authenticated shell:

```bash
./scripts/publish_codeartifact.sh
```

## Local Service Override

Normal services install the pinned package from CodeArtifact. While editing shared locally, override the packaged install inside a service virtualenv:

```bash
cd ../om-insights-business-service
pip install -r requirements.txt
pip install -e ../ominsights-shared
```

Remove the editable override before testing a cold packaged install.
