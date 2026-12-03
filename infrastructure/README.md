# RailGuard Infrastructure

## Current deployment shape

- Web: Next.js in apps/web; root npm workspace commands are npm run web:build, npm run web:test, and npm run web:dev.
- API: FastAPI in services/api; services/api/Dockerfile is the container entry point.
- Database: existing MongoDB Atlas deployment.
- Android: native Kotlin/Jetpack Compose app built separately from web/API deployment.

## Production environment

Configure secrets in the hosting provider secret manager, not in Git:

- ENVIRONMENT=production
- SECRET_KEY: unique random secret, at least 32 characters
- ALLOWED_ORIGINS: exact deployed HTTPS web origin(s), comma-separated
- PUBLIC_WEB_URL: deployed HTTPS web URL
- MONGODB_URI and MONGODB_DATABASE_NAME: production Atlas database
- USE_MOCK_RAILWAY_PROVIDER=false
- RAILWAY_DATA_PROVIDER=database for catalogue/schedule-only mode, or railcore with a valid authorized RAILCORE_KEY
- AI_PROVIDER=ollama only when Ollama is reachable from the API container; localhost on a developer laptop is not reachable from a cloud host. Optional OpenRouter use requires its own key and billing review.

The API validates critical production settings before opening its database connection. It requires a reachable non-local MongoDB database.

## Deployment sequence

1. Deploy the API container and configure its environment variables.
2. Verify /health, /api/v1/health, and /api/v1/health/ops.
3. Deploy the web app with NEXT_PUBLIC_API_URL pointing to the deployed API URL.
4. Set API ALLOWED_ORIGINS to the deployed web origin and PUBLIC_WEB_URL to that same origin.
5. Run staging smoke tests for sign-in, train search, journey creation, tracking (including unavailable/stale cases), family sharing, saved places, and chatbot.
6. Deploy Android separately after device testing and release signing.

A successful CI run is not a production deployment approval. Use docs/PHASE_8_PRODUCTION_READINESS.md as the release gate.
