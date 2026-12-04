# RailGuard Security & Privacy — Implemented Controls and Release Gates

This document describes behavior present in the repository. It separates implemented controls from work that still requires verification. It is not a certification of legal compliance or a substitute for a security assessment.

## 1. Authentication and credentials

- Local passwords are hashed with Python hashlib.scrypt using n=2^14, r=8, p=1 and a random 16-byte salt.
- Access tokens are custom HMAC-SHA256 (HS256) JWTs with a 15-minute default lifetime and a required `sid` claim that binds each token to its issuing session.
- Every protected request validates that the referenced session exists, belongs to the subject user, is not revoked, and has not expired. Missing session claims and inactive sessions are rejected. In production, inability to reach the required MongoDB session record fails closed; this adds a database lookup to authenticated requests.
- Refresh tokens are generated as high-entropy URL-safe values. Refresh rotation atomically replaces the stored token hash, so a replayed prior refresh token is rejected. Logout revokes the session associated with the supplied refresh token; password reset revokes all of the user's sessions.
- Web auth cookies are HttpOnly, use SameSite=Lax, and set Secure when ENVIRONMENT=production. State-changing requests authenticated by RailGuard cookies must include an Origin matching ALLOWED_ORIGINS; missing and untrusted origins are rejected. Explicit Bearer-authenticated requests bypass this cookie CSRF check. Public registration, login, Google sign-in, password recovery/reset, and email-verification endpoints do not use an existing auth cookie to authorize the request and are excluded. Refresh, logout, and protected cookie-authenticated mutations remain guarded.
- Google sign-in rejects unverified email claims and requires issuer, expiry, and an exact audience match against GOOGLE_CLIENT_ID. If the client ID is absent, Google sign-in fails closed.
- Production startup rejects the development secret, non-HTTPS or wildcard CORS origins, localhost public URLs, sandbox/mock railway providers, and missing keys for explicitly selected live providers.
- In production, emergency incident history and creation require an authenticated passenger account. Caller-supplied `X-Passenger-Id` values and the shared development fallback identity are not accepted as production identities.
- In production, language preference reads and updates are bound to the authenticated account; updates persist to the MongoDB-backed user profile. Header-based passenger identity remains limited to development/test behavior.

Operational note: immediate access-token revocation depends on the active-session lookup remaining available. Production database unavailability must remain fail-closed; do not add a permissive in-memory fallback for authentication.

## 2. Database and persistence

- MongoDB is the persistence layer. Production startup fails when MongoDB is missing, unreachable, or configured with localhost.
- Session expiry and family-share expiry use MongoDB TTL indexes where configured.
- MongoDB connection diagnostics redact URI credentials before logging.
- Shared rate limiting uses atomic MongoDB updates. A bounded in-memory fallback is permitted only outside production; production returns HTTP 503 if the MongoDB limiter is unavailable or its atomic update fails.
- Assistant, auth, and family-share routes use the shared MongoDB-backed atomic fixed-window limiter. A bounded in-memory fallback exists only for development/test/offline operation and is not distributed across workers. Production fails closed with HTTP 503 if the MongoDB limiter cannot enforce the request limit.

No Redis-backed token blocklist or Redis rate limiter is implemented by the current API code. Do not provision Redis or claim Redis guarantees based on old architecture drafts.

## 3. Family Connect and passenger privacy

- Family share tokens are generated using Python secrets.
- The repository stores a SHA-256 token hash for lookup and sets an expiry timestamp.
- Production family-share persistence requires MongoDB; database read/write failures are surfaced rather than silently falling back to memory.
- Public family views use a restricted response model. Verify that account identifiers and unrelated passenger data are never exposed.
- Sharing must remain passenger-initiated, revocable, and time-limited. Verify revocation and expiry behavior in staging before release.
- Emergency incident records are scoped to the authenticated passenger in production. The API does not silently fall back to a shared `passenger_default` identity.
- The emergency response does not claim trusted contacts were notified unless a real delivery provider is configured and confirms delivery. With no provider configured, the incident is logged and the response reports `NOT_CONFIGURED`; this is not an emergency dispatch or notification service.

## 4. Railway data integrity

- Historical 2017 timetable records are archival data, not current operating schedules.
- Live telemetry must retain provider provenance and freshness. Stale, unavailable, unsupported, and rate-limited responses must not be presented as current live status.
- Production must set USE_MOCK_RAILWAY_PROVIDER=false and select RAILWAY_DATA_PROVIDER=database for schedule/catalogue-only operation, or railcore when a valid authorized RailCore key is available.
- Do not enable background polling that consumes provider quota without explicit product need and user visibility.

## 5. Rate limits and operational protection

- Registration, login, Google sign-in, password recovery/reset, refresh-token rotation, and email verification use the shared rate limiter. Routes that call it use MongoDB-backed atomic fixed-window counters when MongoDB is available.
- Assistant chat and streaming share the MongoDB-backed limiter scope, with a per-path bucket. The `rate_limits.expires_at` TTL index removes expired counters; TTL cleanup is asynchronous and should not be treated as an exact timer.
- Client IP extraction ignores `X-Forwarded-For` by default. Forwarded addresses are trusted only when the immediate TCP peer matches an explicitly configured `TRUSTED_PROXY_CIDRS` network. The parser walks the chain from right to left and selects the first untrusted hop; malformed headers or CIDR configuration fall back to the immediate peer. Never configure broad ranges such as `0.0.0.0/0` or `::/0`. Before setting this variable in production, verify the hosting ingress proxy's exact source CIDRs and confirm it strips or securely appends forwarding headers. If that cannot be verified, leave `TRUSTED_PROXY_CIDRS` empty; rate limiting will key on the proxy peer rather than an asserted client IP.
- Monitor 401/403/429/5xx responses, provider throttling, MongoDB connectivity, and application exceptions.

## 6. Release gates — verify before public launch

- [ ] Verify the cookie CSRF Origin guard in staging behind the deployed reverse proxy, including legitimate web requests and rejected cross-origin requests.
- [x] Automated regression coverage verifies that logout invalidates the existing access token and that access tokens without a valid session claim are rejected. Refresh rotation rejects replay of the prior token; password reset revokes all existing sessions.
- [ ] Verify refresh-token replay, logout, password-reset revocation, and cross-worker session invalidation against the deployed staging environment.
- [ ] Verify the shared limiter is active against MongoDB in staging and confirm the hosting proxy overwrites or securely appends forwarding headers before relying on client IP limits. Production must return HTTP 503, not fall back to per-worker memory, if limiter writes fail.
- [ ] Verify CORS against the exact deployed HTTPS web origin.
- [ ] Verify secrets are configured only in hosting secret managers and never exposed to the web bundle.
- [ ] Review MongoDB Atlas least-privilege users, network allowlist, backups, restore procedure, and alerts.
- [ ] Confirm public family-share responses expose only intended fields and revoked/expired links stop working.
- [ ] Verify production logs do not contain passwords, tokens, full MongoDB URIs, or unnecessary passenger data.
- [ ] Perform dependency and container image vulnerability checks.
- [ ] Record a tested rollback target and deployment owner.

## 7. Data minimization

Collect only information needed for the feature being used. Journey and family-sharing information is sensitive travel data. Keep retention periods explicit, avoid collecting PNR or identity documents unless a separately reviewed feature requires them, and provide clear user controls for sharing and account/session management.
