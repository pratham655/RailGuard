# ==============================================================================
# RAILGUARD ENVIRONMENT CONFIGURATION TEMPLATE
# ==============================================================================
# Copy this file to .env in local development. Never commit real secrets.

# ------------------------------------------------------------------------------
# 1. APPLICATION & RUNTIME SETTINGS
# ------------------------------------------------------------------------------
ENVIRONMENT=development
LOG_LEVEL=INFO
SECRET_KEY=change_this_to_a_secure_random_64_char_secret_key_in_production
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# ------------------------------------------------------------------------------
# 2. FASTAPI BACKEND CONFIGURATION
# ------------------------------------------------------------------------------
API_HOST=0.0.0.0
API_PORT=8000
API_V1_PREFIX=/api/v1

# ------------------------------------------------------------------------------
# 3. DATABASE (MONGODB ATLAS)
# ------------------------------------------------------------------------------
# Example: mongodb+srv://<user>:<password>@cluster0.example.mongodb.net/railguard?retryWrites=true&w=majority
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE_NAME=railguard_dev

# ------------------------------------------------------------------------------
# 4. CACHE & BACKGROUND JOBS (REDIS)
# ------------------------------------------------------------------------------
REDIS_URL=redis://localhost:6379/0

# ------------------------------------------------------------------------------
# 5. TEXT AI PROVIDER (LOCAL-FIRST; OPTIONAL CLOUD CHAT)
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_TIMEOUT_SECONDS=45.0

# Optional cloud text-chat provider (only used when AI_PROVIDER=openrouter)
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
AI_PRIMARY_MODEL=anthropic/claude-3.5-sonnet
AI_FALLBACK_MODEL=deepseek/deepseek-chat
AI_TIMEOUT_SECONDS=15.0
AI_MAX_TOKENS=700

# ------------------------------------------------------------------------------
# 6. RAILWAY DATA PROVIDER INTEGRATION
# ------------------------------------------------------------------------------
# Provider mode: 'sandbox' (dev only), 'database' (verified MongoDB cache), 'live_rapidapi' (authorized IRCTC gateway)
RAILWAY_DATA_PROVIDER=sandbox
# CRITICAL SAFETY: In production, USE_MOCK_RAILWAY_PROVIDER MUST be false.
USE_MOCK_RAILWAY_PROVIDER=true
PRIMARY_RAILWAY_API_URL=https://irctc1.p.rapidapi.com/api/v1
PRIMARY_RAILWAY_API_HOST=irctc1.p.rapidapi.com
PRIMARY_RAILWAY_API_KEY=your_authorized_railway_rapidapi_key_here
RAILWAY_PROVIDER_TIMEOUT_SECONDS=5.0
RAILWAY_PROVIDER_MAX_RETRIES=2
RAILWAY_CACHE_TTL_SECONDS=60

# ------------------------------------------------------------------------------
# 7. FIREBASE CLOUD MESSAGING (PUSH NOTIFICATIONS)
# ------------------------------------------------------------------------------
FIREBASE_CREDENTIALS_PATH=
FIREBASE_PROJECT_ID=railguard-app

# ------------------------------------------------------------------------------
# 8. AUTHENTICATION, GOOGLE OAUTH & DESTINATION DISCOVERY
# ------------------------------------------------------------------------------
PUBLIC_WEB_URL=http://localhost:3000
GOOGLE_CLIENT_ID=
GOOGLE_PLACES_API_KEY=
OPENTRIPMAP_API_KEY=

# ------------------------------------------------------------------------------
# 9. SENTRY & MONITORING
# ------------------------------------------------------------------------------
SENTRY_DSN=
NEXT_PUBLIC_SENTRY_DSN=

# ------------------------------------------------------------------------------
# 9. WEB CLIENT CONFIGURATION (NEXT.JS)
# ------------------------------------------------------------------------------
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
NEXT_PUBLIC_MAP_STYLE_URL=https://demotiles.maplibre.org/style.json
