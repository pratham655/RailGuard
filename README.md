# RailGuard 🛡️🚆

> **AI-assisted railway journey intelligence and passenger assistance for Indian Railways.**

RailGuard brings train discovery, route information, provider-sourced live tracking, journey reminders, and consent-based family sharing into one web and Android experience.

## Product capabilities

- **Train discovery:** Search the railway catalogue by train and station, inspect route halts, and distinguish historical timetable records from current verified schedules.
- **Live tracking:** Display provider-sourced train status, delay, position, next-stop information, and destination ETA when available. Stale and unavailable telemetry are explicitly identified; missing values are not fabricated.
- **Journey Guardian:** Create passenger journeys and schedule destination reminders. Reminder times can be recalculated when a live destination ETA is available. Android uses AlarmManager, with permission-aware exact/inexact scheduling and reboot recovery.
- **Family Connect:** Share a journey through a passenger-controlled, revocable, expiring link. Public views expose limited journey information and preserve telemetry provenance.
- **Saved places:** Authenticated passengers can save places with user-scoped backend persistence; guest preferences can remain local.
- **Station and destination discovery:** Explore stations and destinations using the railway catalogue, with historical-data labels where applicable.
- **Railway assistant:** Ask questions about railway schedules, station facilities, destinations, and passenger safety through the text-based AI chatbot. Voice input and generated speech are not currently offered.
- **Train and coach exploration:** Explore train/coach information with clear distinctions between verified information and schematic visualizations.

## Architecture

RailGuard is a monorepo:

```text
RailGuard/
├── apps/
│   ├── android/       # Kotlin, Jetpack Compose, Room, AlarmManager
│   └── web/           # Next.js, React, TypeScript, Tailwind CSS
├── services/
│   └── api/           # Python, FastAPI, Pydantic, MongoDB Atlas
├── docs/              # Architecture, data strategy and security documentation
└── scripts/           # Development and data utilities
```

### Main technologies

| Layer | Technologies |
|---|---|
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS v4 |
| Android | Kotlin, Jetpack Compose, Room, AlarmManager |
| Backend | Python, FastAPI, Pydantic |
| Database | MongoDB Atlas |
| Railway data | Curated verified records, DataMeet station baseline, archival timetable baseline, and optional RailCore live lookup |
| Local AI | Ollama, faster-whisper and Piper when locally installed/configured |
| Testing | Pytest, Vitest, Gradle/JUnit and Robolectric |

### Railway data integrity

Railway information is labelled by its source and freshness. The timetable baseline includes archival 2017 records and must not be interpreted as a current operating schedule. Live telemetry may be unavailable, stale, rate-limited, or unsupported for a train/date. In those cases RailGuard should show the limitation instead of inventing a position, speed, delay, platform, or ETA.

## API overview

The API is versioned under `/api/v1`. Interactive documentation is available from a running backend at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/health` | API health |
| GET | `/api/v1/health/ops` | Sanitized operational diagnostics |
| GET | `/api/v1/trains/search` | Train search |
| GET | `/api/v1/trains/{train_number}/route` | Train route and halt sequence |
| GET | `/api/v1/stations/search` | Station search |
| GET | `/api/v1/destinations/{station_code}/discover` | Destination discovery |
| GET | `/api/v1/tracking/{train_number}` | Live train tracking when available |
| POST | `/api/v1/journeys` | Create a passenger journey |
| GET | `/api/v1/journeys` | List the authenticated user's journeys |
| POST | `/api/v1/tracking/journeys/{journey_id}/recalculate-alerts` | Recalculate journey reminders from available live ETA |
| POST | `/api/v1/family/shares` | Create a consent-based family share |
| GET | `/api/v1/family/shares/{token}` | Read a public family-share view |
| GET/POST | `/api/v1/saved-places` | List or save authenticated user's places |
| DELETE | `/api/v1/saved-places/{place_id}` | Remove an authenticated user's saved place |

Refer to the FastAPI OpenAPI schema for request parameters, authentication requirements, and response models.

## Getting started

### Prerequisites

- Node.js compatible with the web app's package configuration
- Python 3.12+
- JDK 17 and Android SDK for Android development
- MongoDB Atlas account or a compatible local MongoDB setup

### 1. Clone the repository

```bash
git clone https://github.com/pratham655/RailGuard.git
cd RailGuard
```

### 2. Backend API

From `services/api`, create and activate a virtual environment, install the pinned requirements, configure the backend environment variables, then start the API:

```powershell
cd services/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation: `http://127.0.0.1:8000/docs`

Keep secrets in local environment files. Never commit database credentials, API keys, access tokens, or private signing keys.

### 3. Web application

From the repository root:

```powershell
npm install
npm run web:test
npm run web:dev
```

Web app: `http://localhost:3000`

For a production build:

```powershell
npm run web:build
```

### 4. Android application

Open `apps/android` in Android Studio, allow Gradle to sync, then run the app on an emulator or physical Android device. The debug API base URL must point to the backend reachable from that device (for the standard Android emulator, the host machine is commonly reachable at `10.0.2.2`).

Build and run local unit tests with:

```powershell
.\gradlew.bat testDebugUnitTest assembleDebug --no-daemon
```

Real-device/emulator testing is required for notification permission UX, exact/inexact alarm behavior, Doze behavior, and reboot recovery. A successful JVM test or APK build alone does not verify those device behaviors.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Railway data strategy](docs/DATA_STRATEGY.md)
- [Security and privacy](docs/SECURITY_AND_PRIVACY.md)

## Production readiness

Use [the Phase 8 production-readiness gate](docs/PHASE_8_PRODUCTION_READINESS.md) before deployment. CI success proves automated checks only; it does not replace production configuration, staging smoke tests, security review, Android device verification, monitoring, backups, or rollback validation. The API container build uses `services/api/Dockerfile`.

## License

Proprietary. All rights reserved.
