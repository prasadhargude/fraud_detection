# PHASE 6H — Enterprise Security, Auth, RBAC & Hardening Report

**Project:** Fraud Intelligence Platform Enterprise v1.0  
**Modules:** `fraud_platform/config.py`, `fraud_platform/api/security.py`, `fraud_platform/api/app.py`, `fraud_platform/api/routes.py`, `fraud_platform/api/stream_routes.py`, `fraud_platform/api/analytics_routes.py`, `.env.example`, `frontend/src/services/apiClient.ts`, `frontend/src/services/websocketService.ts`

---

## 1. Environment-Driven Security Configuration

Added typed settings in `PlatformSettings` (`fraud_platform/config.py`) backed by `.env.example`:

- `FRAUD_AUTH_REQUIRED` (default `false` for local dev convenience; when `true`, rejects unauthenticated HTTP requests with `401` and WebSockets with code `1008`)
- `FRAUD_JWT_SECRET` (HS256 symmetric signing/verification key)
- `FRAUD_API_KEYS` (comma-separated `<key>:<role>` entries validated via `hmac.compare_digest`)
- `FRAUD_CORS_ORIGINS` (explicit origin allowlist defaulting to local Vite dev/preview ports `5173`/`4173`; wildcard `*` removed)
- `FRAUD_RATE_LIMIT_ENABLED`, `FRAUD_RATE_LIMIT_RPM` (default `600`), `FRAUD_RATE_LIMIT_HEAVY_RPM` (default `60`)

Even when `FRAUD_AUTH_REQUIRED=false`, supplying an invalid/expired Bearer JWT or unknown `X-API-Key` is still strictly rejected with `401` rather than silently falling back to `local_dev`.

---

## 2. Authentication & Role-Based Access Control (RBAC)

Implemented hierarchical RBAC (`viewer: 1 < analyst: 2 < admin: 3`) in `fraud_platform/api/security.py`:

| Role Tier | Permitted Operations |
|---|---|
| **`viewer`** | Read endpoints across datasets, jobs, transactions, alerts, cases, graph summary/subgraph/search/export, evaluation runs, global/transaction explainability, reports downloads, health & metrics |
| **`analyst`** | Dataset uploads, batch scoring & cancel, `/predict`, replay start/pause/resume/stop/step/speed, alert review, case creation/transition/metadata/notes/evidence link+unlink/case report, evaluation runs, `/graph/build`, `/reports/generate` |
| **`admin`** | All `analyst` actions plus `/stream/reset` |

Unauthorized role attempts are logged via `audit_logger.warning` (`RBAC denied: subject=... role=... required=...`) and return HTTP `403`.

---

## 3. Network, Transport & Middleware Controls

1. **Restricted CORS (`app.py`)**: Explicit allowlist via `settings.get_cors_origins()`, limited methods (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`) and headers (`Authorization`, `Content-Type`, `X-API-Key`).
2. **Security Response Headers (`app.py`)**: Every HTTP response sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.
3. **Sliding-Window Rate Limiter (`SlidingWindowRateLimiter` in `security.py`)**: Thread-safe per-IP 60-second sliding window with separate buckets (`default` and `heavy` for `/datasets/upload`, `/datasets/.../score`, `/graph/build`, `/evaluation/run`, `/explain/transaction`, `/predict/batch`, `/reports/generate`), returning HTTP `429` + `Retry-After` header when exceeded.
4. **WebSocket Authentication (`verify_websocket_principal`)**: Validates `?token=<jwt>`, `?api_key=<key>`, `Authorization`, or `X-API-Key` before calling `hub.connect()`; closes unauthorized connections with WebSocket policy violation code `1008`.
5. **Credential Redaction (`redact_sensitive_headers`)**: Replaces `authorization`, `x-api-key`, `cookie`, and `set-cookie` values with `[REDACTED]`.
6. **Frontend Client Support**: `apiClient.ts` attaches `Authorization: Bearer <token>` (`localStorage.fraud_api_token`) or `X-API-Key` (`VITE_API_KEY` / `localStorage.fraud_api_key`), and `websocketService.ts` forwards `?token=` or `?api_key=` on WebSocket handshake.

---

## 4. Security Verification Status

All security behaviors above were verified by automated integration tests in `tests_platform/test_phase6_case_and_security.py::test_security_jwt_apikey_rbac_cors_ratelimit_ws_and_redaction` and live server CORS probing.

