# WEBHOOK_AND_NOTIFICATION_SECURITY.md — Webhook & Outbox Controls

## 1. Signed Webhook Ingestion (`security/webhooks.py`)

- **Signature Algorithm:** HMAC-SHA256 computed over `<ISO-8601-timestamp>.<raw_request_bytes>` with header `X-TrustSetu-Signature: v1=<hex>` compared via constant-time `hmac.compare_digest`.
- **Timestamp Replay Window:** `X-TrustSetu-Timestamp` must parse cleanly as UTC/ISO-8601 and fall within `±300` seconds of server clock (`WEBHOOK_TIMESTAMP_OUT_OF_WINDOW` -> HTTP `401`).
- **Delivery Deduplication:** `(provider_key, direction, delivery_id)` unique constraint on `integration_webhook_events` rejects duplicate `X-TrustSetu-Delivery-Id` deliveries with `409 WEBHOOK_REPLAY_DETECTED`.
- **Governance Gate:** Even with valid HMAC signature, non-synthetic webhooks reject unless `EXTERNAL_INTEGRATIONS_ENABLED=true`, and synthetic webhooks reject whenever `APP_ENV=production`.

## 2. Transactional Notification Outbox (`notifications/service.py`)

- **Idempotency:** Unique `idempotency_key` ensures retries during review or disclosure approval never generate duplicate notifications.
- **Secret & PII Hygiene:** `mask_recipient_address` masks local email parts (`ad***@communitywater.org`) and phone suffixes; `scrub_text_pii` strips PAN/Aadhaar/IFSC patterns from `payload_summary`; password-reset tokens are NEVER placed in `notification_outbox`.
- **Fail-Closed Channel Policy:** Local dev/CI uses `NOTIFICATION_EMAIL_MODE=local_capture` (`captured_local`); SMS requests persist as `status=blocked_disabled` while `NOTIFICATION_SMS_ENABLED=false`.
