# ASKJANVISHWAS API GUIDE

**Base Prefix:** `/api/v1` · **Authentication:** Public (unauthenticated citizen access, rate-limited & D-20 production-gated)  
**Source Router:** [`services/api/src/trustsetu/modules/askjanvishwas/router.py`](services/api/src/trustsetu/modules/askjanvishwas/router.py)

---

## 1. Endpoints

### `POST /api/v1/public/ngos/{organization_id}/questions` (`AI_API.md §6`)

Ask a grounded question scoped strictly to a specific NGO's currently published JANVISHWAS snapshot.

**Request JSON:**
```json
{
  "question": "What is the total expenditure reported?",
  "reporting_period": "2026-04-01 to 2027-03-31",
  "conversation_id": "optional-conv-id",
  "language": "en",
  "use_optional_llm": false
}
```
- Returns **HTTP `200`** with `data` (`status`, `answerability_status`, `answer`, `organization_id`, `resolved_public_organization`, `clarification_choices`, `snapshot_version`, `reporting_period`, `published_at`, `publication_timestamp`, `sources`, `citations`, `financial_facts`, `intent`, `language`, `generation_method`, `provider_name`, `model_version`, `prompt_version`, `limitations`, `suggested_follow_up_questions`, `disclaimer`, `conversation_id`).
- Returns **HTTP `404`** if the NGO has no currently `published` snapshot (e.g., draft, returned, superseded, retracted).
- Returns **HTTP `422`** for empty / >500 char questions, **HTTP `429`** (+ `Retry-After`) when rate-limited (`30/min`), and **HTTP `503`** in production unless `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=True`.

### `POST /api/v1/public/questions`

Cross-NGO citizen assistant supporting NGO discovery, disambiguation (`clarification_choices`), multi-turn follow-ups (`conversation_id`), and EN/HI/MR queries.

### `DELETE /api/v1/public/conversations/{conversation_id}`

Clears ephemeral in-memory conversation state (`data: {"conversation_id": "...", "cleared": true}`).
