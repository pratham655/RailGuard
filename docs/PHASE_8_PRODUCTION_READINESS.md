# Phase 8 — Production Readiness Gate

This checklist separates automated evidence from checks that require a real deployment or Android device. A green CI run is necessary, but it is not a production-release approval by itself.

## Automated gates

- [x] Backend unit tests pass in GitHub Actions.
- [x] Web tests pass in GitHub Actions.
- [x] Next.js production build succeeds in GitHub Actions.
- [x] Android unit tests pass in GitHub Actions.
- [x] Android debug APK assembles in GitHub Actions.
- [ ] Review all CI failures; do not skip or xfail tests to obtain a green run.

Automated CI evidence: GitHub Actions run `47057715320` completed successfully for commit `f14fedf3bd188576971f832bf37b57a154b5b824` (backend, web production build, Android unit tests/debug APK).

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
