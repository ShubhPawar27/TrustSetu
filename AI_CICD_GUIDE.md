# AI_CICD_GUIDE.md — TrustSetu360 × JANVISHWAS

**Workflow:** [`.github/workflows/ai_mlops_ci.yml`](file:///d:/Projects/TrustSetu360/.github/workflows/ai_mlops_ci.yml)

## 1. Automated CI Checks

Triggered on pushes/PRs touching `ml/**`, `ml/configs/**`, or the workflow file:
1. Installs pinned ML dependencies on Python 3.13 (`AI_PROVIDER=disabled`, `TRUSTSETU_ENV=ci`).
2. Executes `pytest -q tests/test_mlops_phase15_6.py tests/test_anomalylab_phase15_5.py`.
3. Runs `mlops_cli status` and `mlops_cli verify-registry` to validate registry integrity and governance gates.
4. Runs `python scripts/security_check.py` to enforce secret hygiene and `.gitignore` rules.

CI **never** deploys models to production or bypasses `D-17`–`D-22`.
