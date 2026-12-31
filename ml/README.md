# TrustSetu360 ML — `ml/` Package

## Overview

Isolated Python package for AI/ML data engineering, synthetic dataset generation, preprocessing pipelines, feature engineering, evaluation datasets, and metric implementations.

**Phase 15.1 — Data Engineering Foundation**

## Setup

```powershell
# From d:\Projects\TrustSetu360\ml\
C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

## Pipeline Commands

```powershell
# Generate synthetic financial data (small profile: 100 NGOs)
python -m ml.scripts.pipeline generate-financial --profile small

# Generate synthetic documents (100 PDFs)
python -m ml.scripts.pipeline generate-documents --count 100

# Validate datasets
python -m ml.scripts.pipeline validate --dataset financial

# Preprocess financial data
python -m ml.scripts.pipeline preprocess-financial

# Preprocess documents
python -m ml.scripts.pipeline preprocess-documents

# Build financial features
python -m ml.scripts.pipeline build-features

# Export public corpus
python -m ml.scripts.pipeline export-public-corpus

# Generate evaluation cases
python -m ml.scripts.pipeline generate-eval-cases

# Split datasets (org-grouped, 70/15/15)
python -m ml.scripts.pipeline split --strategy org-grouped

# Generate dataset manifests
python -m ml.scripts.pipeline generate-manifests

# Data quality report
python -m ml.scripts.pipeline quality-report
```

## Run Tests

```powershell
python -m pytest tests/ -v --tb=short
```

## Directory Structure

```
ml/
  configs/           — Generation config profiles (small/medium/large)
  contracts/         — Pydantic v2 schemas for all record types
  datasets/
    raw/             — Generated synthetic data (gitignored)
    interim/         — Partially processed (gitignored)
    processed/       — Cleaned, feature-engineered (gitignored)
    golden/          — Golden financial fixture (checksummed)
    evaluation/      — Evaluation datasets (gitignored)
    manifests/       — JSON manifests with checksums (versioned)
  pipelines/         — Dataset splitting, validation, CLI orchestration
  preprocessing/     — Financial preprocessing module
  features/          — Feature engineering
  generators/        — Synthetic data generators
  document_ai/       — Document preprocessing pipeline
  explanation/       — ExplainMyAlert evaluation dataset
  retrieval/         — AskJANVISHWAS public corpus export
  anomaly/           — AnomalyLab research dataset
  evaluation/        — Metric implementations
  experiments/       — Experiment tracking stubs
  artifacts/         — Model artifacts (gitignored)
  registry/          — Model registry stubs
  reports/           — Generated quality reports
  scripts/           — CLI entry points
  tests/             — pytest test suite
  src/ml/            — Package root (importable as `ml.*`)
```

## Security and Data Governance

- All generated data is **synthetic** — clearly watermarked and labelled
- NO real NGO data, government IDs, or personal identifiers
- Real-data processing remains BLOCKED (D-17–D-21 pending)
- AI_PROVIDER remains `disabled` in production
- Documents watermarked "SYNTHETIC TEST DOCUMENT"
