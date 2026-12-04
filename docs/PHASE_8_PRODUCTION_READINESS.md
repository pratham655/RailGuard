# Phase 8 — Production Readiness Gate

This checklist separates automated evidence from checks that require a real deployment or Android device. A green CI run is necessary, but it is not a production-release approval by itself.

## Automated gates

- [x] Backend unit tests pass in GitHub Actions.
- [x] Web tests pass in GitHub Actions.
- [x] Next.js production build succeeds in GitHub Actions.
- [x] Android unit tests pass in GitHub Actions.
- [x] Android debug APK assembles in GitHub Actions.
- [x] Production rate limiter fails closed when MongoDB is unavailable or its atomic update fails.
- [x] Review the recent Android CI failure and fix Robolectric runtime artifact resolution without skipping or xfail-ing tests.
- [x] Production emergency incident and language-preference endpoints reject unauthenticated passenger identity; authenticated language preferences persist through MongoDB. Emergency responses do not claim that trusted-contact notifications were sent when no delivery provider is configured.

Automated CI evidence:
- GitHub Actions run `47265065151` completed successfully for merge commit `7f88e40bd27f45b7b014b243864e83c2f1178b27`. Backend tests, web tests and production build, and Android unit tests/debug build all passed. This run includes PR #13's passenger identity and emergency notification-state changes.
- Earlier run `47069038740` completed successfully for commit `33ed2b4a682511027194c0812169521838dd8efc`, including the Robolectric Maven Central endpoint fix. Earlier rate-limiter regression tests passed in run `47060091275`.

## Backend deployment configuration

- [ ] Set `ENVIRONMENT=production`.
- [ ] Set a unique `SECRET_KEY` with at least 32 characters using the hosting provider's secret manager.
- [ ] Set `ALLOWED_ORIGINS` to explicit HTTPS production web origins only.
- [ ] Set `PUBLIC_WEB_URL` to the deployed HTTPS web URL.
- [ ] Set `MONGODB_URI` and `MONGODB_DATABASE_NAME` to the intended Atlas database.
- [ ] Set `USE_MOCK_RAILWAY_PROVIDER=false`.
- [ ] Set `RAILWAY_DATA_PROVIDER=database` for verified schedule-only mode, or `railcore` only when a valid authorized RailCore key is configured.
- [ ] Never expose secrets in build logs, issue comments, client bundles, screenshots, or committed files.
- [ ] Verify `/health` and `/api/v1/health/ops` from the deployed environment.
- [ ] Confirm no test, seed, ingestion, or rollback script was run against production data during deployment.

The API now validates the production secret, HTTPS CORS origins, public web URL, and mock/provider settings before opening its database connection. Database-only production mode is valid and does not require a live railway API key.

## MongoDB Atlas operational review (read-only inspection, 2026-12-03)

- Atlas project and cluster inventory were inspected without modifying cluster settings or application data.
- The application cluster is an AWS M0 Free cluster in the Mumbai region, MongoDB 8.0.39.
- The project currently has one database user assigned the broad built-in `atlasAdmin` role. This is broader than the application's runtime needs; create and validate a dedicated least-privilege application user scoped to the `railguard` database, rotate the application secret, verify connectivity, and only then remove/restrict the broad user.
- The project network allowlist contains two individual IPv4 /32 entries. Confirm each is still required and remove obsolete entries only after confirming the active application/developer egress addresses.
- The existing application user has the built-in `atlasAdmin` role on `admin`, which is excessive for runtime API access.
- The backend's startup index initialization uses collection `create_index` operations. MongoDB's built-in `readWrite` role on the `railguard` database includes `createIndex` and `createCollection`, so it supports the current app's collection/index initialization without granting cluster-wide administration. Keep administrative backup/restore operations on a separate operator identity.
- The application validates the immediate peer against `TRUSTED_PROXY_CIDRS` before accepting forwarded client IPs (see the trusted-proxy hardening merged in PR #10). The remaining deployment gate is operational: verify the hosting ingress source CIDRs and its forwarding-header behavior before configuring this variable. If that cannot be verified, leave `TRUSTED_PROXY_CIDRS=[]` so rate limits use the immediate peer address.
- No currently open Atlas alerts were returned by the read-only inspection.
- Atlas Free-cluster backups are an optional private-preview feature with a recurring charge (currently documented by MongoDB as $0.10/day, capped at $3/month per Free cluster); availability is not guaranteed for every cluster. Do not enable it without explicit budget approval.
- No Atlas snapshot restore was performed. The existing ingestion rollback snapshot is not a full database backup and must not be treated as one.

Required before production:
- [ ] Create a separate database user with only `readWrite` on `railguard`; update the deployment secret, verify startup/index creation and CRUD/auth flows, then remove or downgrade the broad `atlasAdmin` user only after successful verification.
- [ ] Validate trusted-proxy handling at the deployed ingress: confirm the hosting proxy's source CIDRs and that it strips or securely appends `X-Forwarded-For`. Application-side parsing and regression tests are implemented; staging/production ingress verification remains pending.
- [ ] Confirm the two network allowlist entries are current and necessary.
- [ ] Choose an approved backup method and produce a restorable backup copy outside the live cluster.
- [ ] Perform a restore rehearsal against an isolated cluster/database and document recovery time and data-loss window.
- [ ] Configure alerting/monitoring for database availability, storage, and connection pressure.

## Real Android device / emulator gate

These checks cannot be certified by a hosted unit-test runner alone.

- [ ] Install and launch on a physical Android 13+ device and an API 34/35 emulator.
- [ ] Verify first-run notification permission and notification channel behavior.
- [ ] Verify exact-alarm permission flow and behavior when permission is denied.
- [ ] Verify destination alarms after app process death and device reboot.
- [ ] Verify behavior under Doze, battery saver, and OEM battery optimization.
- [ ] Verify notification tap/deep-link navigation to the correct journey.
- [ ] Verify permission-denied, offline, stale-data, rate-limited, and unavailable-provider states.
- [ ] Verify background location remains opt-in and is not required for core scheduled alerts.
- [ ] Verify logout/session expiry removes access to private journey data.

## End-to-end and operational gate

- [ ] Run a staging journey: train search → journey creation → tracking → alert recalculation → destination reminder.
- [ ] Run family sharing: owner creates link → recipient sees only permitted journey fields → revoke/expiry blocks access.
- [ ] Run saved places: create/list/delete and cross-user isolation.
- [ ] Verify emergency flow displays the correct official contact guidance for the target region; do not represent the app as an emergency dispatch service.
- [ ] Inspect logs for tokens, passwords, PNRs, personal location, and MongoDB credentials.
- [ ] Verify provider quota behavior and confirm no background polling occurs without user intent.
- [ ] Review MongoDB Atlas backups, access controls, network allowlist, and alerting.
- [ ] Configure uptime monitoring, error reporting, and a rollback procedure.
- [ ] Record a release owner, build SHA, deployment timestamp, and rollback target.

## Release decision

Release is **NO-GO** until all automated gates and all applicable real-device, staging, security, and operational checks above have evidence recorded. Do not infer a passing result from a code review or a local test report.
