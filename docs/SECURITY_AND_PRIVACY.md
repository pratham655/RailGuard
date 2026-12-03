# RailGuard Security & Privacy — Implemented Controls and Release Gates

This document describes behavior present in the repository. It separates implemented controls from work that still requires verification. It is not a certification of legal compliance or a substitute for a security assessment.

## 1. Authentication and credentials

- Local passwords are hashed with Python hashlib.scrypt using n=2^14, r=8, p=1 and a random 16-byte salt.
- Access tokens are custom HMAC-SHA256 (HS256) JWTs with a 15-minute default lifetime.
- Refresh tokens are generated as high-entropy URL-safe values. Session records are persisted by the user repository; verify refresh, rotation, reuse detection, and revocation behavior against the auth endpoints and tests before release.
- Web auth cookies are HttpOnly, use SameSite=Lax, and set Secure when ENVIRONMENT=production.
- Google sign-in token validation checks issuer, expiry, and audience when GOOGLE_CLIENT_ID is configured.
- Production startup rejects the development secret, non-HTTPS or wildcard CORS origins, localhost public URLs, sandbox/mock railway providers, and missing keys for explicitly selected live providers.

Important limitation: do not describe access-token revocation as instantaneous unless every protected request checks a revocation/session record. A signed access JWT can remain valid until expiry unless the implementation adds such a check.

## 2. Database and persistence

- MongoDB is the persistence layer. Production startup fails when MongoDB is missing, unreachable, or configured with localhost.
- Session expiry and family-share expiry use MongoDB TTL indexes where configured.
- MongoDB connection diagnostics redact URI credentials before logging.
- Shared rate limiting uses atomic MongoDB updates when the database is connected, with a bounded in-memory fallback for development/test/offline operation.
- The assistant endpoint currently has its own in-process rate-limit implementation. It is not a distributed, multi-worker limiter and must be reviewed before scaling the API horizontally.

No Redis-backed token blocklist or Redis rate limiter is implemented by the current API code. Do not provision Redis or claim Redis guarantees based on old architecture drafts.

## 3. Family Connect and passenger privacy

- Family share tokens are generated using Python secrets.
- The repository stores a SHA-256 token hash for lookup and sets an expiry timestamp.
- Production family-share persistence requires MongoDB; database read/write failures are surfaced rather than silently falling back to memory.
- Public family views use a restricted response model. Verify that account identifiers and unrelated passenger data are never exposed.
- Sharing must remain passenger-initiated, revocable, and time-limited. Verify revocation and expiry behavior in staging before release.

## 4. Railway data integrity

- Historical 2017 timetable records are archival data, not current operating schedules.
- Live telemetry must retain provider provenance and freshness. Stale, unavailable, unsupported, and rate-limited responses must not be presented as current live status.
- Production must set USE_MOCK_RAILWAY_PROVIDER=false and select RAILWAY_DATA_PROVIDER=database for schedule/catalogue-only operation, or railcore when a valid authorized RailCore key is available.
- Do not enable background polling that consumes provider quota without explicit product need and user visibility.

## 5. Rate limits and operational protection

- Auth and other routes that call the shared rate limiter use MongoDB-backed atomic fixed-window counters when MongoDB is available.
- The assistant currently uses a local in-process limiter; this is a known production hardening item.
- Verify reverse-proxy client IP handling before trusting forwarded headers. Configure trusted proxies at the hosting layer; do not accept arbitrary client-supplied forwarding headers as authoritative.
- Monitor 401/403/429/5xx responses, provider throttling, MongoDB connectivity, and application exceptions.

## 6. Release gates — verify before public launch

- [ ] Confirm cookie behavior and CSRF protections for every state-changing cookie-authenticated endpoint.
- [ ] Verify refresh-token rotation, reuse detection, logout, password reset, and session revocation against tests.
- [ ] Review the assistant in-process rate limiter and replace it with the shared limiter before multi-worker scaling.
- [ ] Verify CORS against the exact deployed HTTPS web origin.
- [ ] Verify secrets are configured only in hosting secret managers and never exposed to the web bundle.
- [ ] Review MongoDB Atlas least-privilege users, network allowlist, backups, restore procedure, and alerts.
- [ ] Confirm public family-share responses expose only intended fields and revoked/expired links stop working.
- [ ] Verify production logs do not contain passwords, tokens, full MongoDB URIs, or unnecessary passenger data.
- [ ] Perform dependency and container image vulnerability checks.
- [ ] Record a tested rollback target and deployment owner.

## 7. Data minimization

Collect only information needed for the feature being used. Journey and family-sharing information is sensitive travel data. Keep retention periods explicit, avoid collecting PNR or identity documents unless a separately reviewed feature requires them, and provide clear user controls for sharing and account/session management.
