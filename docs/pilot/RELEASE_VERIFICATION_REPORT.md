# TrustSetu360 × JANVISHWAS — Release Verification Report (Step 12)

**Date:** 2026-12-30  
**Package Tested:** `D:\Projects\TrustSetu360\releases\trustsetu360-pre-pilot-v0.1.0.zip`  
**SHA-256:** `c395d248b36f9fa43ace48fa16df885e5f4a730e27dea679991157f3a16363c9`

## Verification Gates Executed

| Check | Result | Evidence |
|---|---|---|
| `.env` / `.env.staging` absent from archive | **`PASS`** | Hard assertions in `build_release_zip.py` passed (`secret_env_excluded: true`) |
| Isolated temp-dir extraction of all files | **`PASS`** | Extracted cleanly via Python `zipfile.ZipFile.extractall()` (`extraction_verified: true`) |
| Per-file SHA-256 vs. `RELEASE_MANIFEST.json` | **`PASS`** | All `1,213` extracted files matched embedded SHA-256 digests |
| External publication / upload | **`NOT_PERFORMED`** | Per policy, artifact remains local-only inside `.gitignore`-excluded `releases/` |
| Repo-wide secret scan after packaging | **`PASS`** | `scripts/security_check.py`: `7/7 PASS` (`924` files inspected, `0` secrets) |
| `NYAYASETU` exclusion check | **`PASS`** | `0` matches across `apps/web/src`, `services/api/src`, `ml/src` |

**Note:** External transfer and clean-machine deployment on a separate pilot workstation or India-region staging VM (`D-22`) remain pending for Step 13+.
