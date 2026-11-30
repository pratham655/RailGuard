# RailGuard 🛡️🚆

> **Production-oriented, AI-powered railway journey intelligence and passenger assistance ecosystem.**

RailGuard actively protects and assists passengers throughout their train journeys rather than merely displaying static timetable information.

---

## 🌟 Key Capabilities

- **Smart Journey Guardian**: Safety-critical, deterministic destination alerts (45m, 20m, 10m, 5m), station geofencing, dynamic rescheduling based on live delay, and offline alarm restoration.
- **Resilient Live Tracking**: Clear visual provenance distinguishing official railway telemetry from passenger GPS coordinates, backed by multi-provider circuit breakers.
- **Family Connect**: Privacy-first, passenger-controlled live journey sharing via temporary cryptographic links with automatic expiry and instant revocation.
- **AI Railway Assistant**: Context-aware conversational intelligence powered by OpenRouter (Claude 3.5 Sonnet / DeepSeek / Mistral) conditioned on verified railway database facts with zero hallucination.
- **3D Train & Berth Explorer**: Interactive 360° exterior and interior coach exploration (Blender + Three.js / React Three Fiber) with "Find My Berth" highlights and accessible 2D fallback.
- **Smart Station Assistant**: Platform information, accessibility options, amenities, and walking directions.

---

## 🏗️ Architecture & Technology Stack

RailGuard is organized as a modular monorepo:

```text
RailGuard/
├── apps/
│   ├── android/       # Native Android App (Kotlin, Jetpack Compose, Room, AlarmManager)
│   └── web/           # Modern Web App (Next.js 16, React 19, TypeScript, Tailwind CSS v4)
├── services/
│   └── api/           # Backend API (Python, FastAPI, Pydantic v2, Redis, MongoDB Atlas)
├── packages/
│   ├── api-contracts/ # Shared API contracts & generated client types
│   └── shared-docs/   # Shared specifications, tokens, and schemas
├── infrastructure/    # Container definitions, CI/CD, and deployment manifests
├── docs/              # Comprehensive architecture, data strategy, security specifications
└── scripts/           # Local environment orchestration and database seeders
```

### Approved Stack
- **Android**: Kotlin 2.1, Jetpack Compose, Room Database, AlarmManager, WorkManager, native GPS & Geofencing.
- **Web**: Next.js 16 (v16.4.6), React 19, TypeScript, Tailwind CSS v4, Three.js / React Three Fiber, MapLibre.
- **Backend**: Python 3.12+, FastAPI, Pydantic v2, Motor (MongoDB Atlas async driver), Redis.
- **Database & Cache**: MongoDB Atlas (geospatial 2dsphere & compound indexes), Redis (distributed caching & rate limits).
- **AI Gateway**: OpenRouter API with configurable model fallback and backend-only key isolation.
- **Quality & Testing**: Pytest, Vitest, JUnit, Playwright/Espresso.

---

## 📡 API Endpoints (v1)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` & `/api/v1/health` | Comprehensive API & database diagnostic health check |
| `GET` | `/api/v1/trains/search?q={query}` | Search trains by number, name, or terminal station |
| `GET` | `/api/v1/trains/{train_number}` | Retrieve train details, operating days, and classes |
| `GET` | `/api/v1/trains/{train_number}/route` | Retrieve full station halt sequence and scheduled timetable |
| `GET` | `/api/v1/stations/search?q={query}` | Search stations by code, city, name, or state |
| `GET` | `/api/v1/stations/{station_code}` | Retrieve station coordinates and amenities |
| `POST` | `/api/v1/journeys` | Create passenger journey with route validation and alert preferences |
| `GET` | `/api/v1/journeys` | List active and past passenger journeys |
| `GET` | `/api/v1/journeys/{journey_id}` | Retrieve specific passenger journey |

---

## 🚀 Getting Started

### Prerequisites
- **Node.js**: `v20+` (v24 LTS recommended)
- **Python**: `3.12+`
- **Android Studio**: Ladybug / Meerkat (for Android native build)
- **Docker** (optional, for local MongoDB & Redis): `docker compose up -d`

### 1. Repository Setup
```bash
# Clone the repository
git clone https://github.com/pratham655/RailGuard.git
cd RailGuard

# Copy environment variables
cp .env.example .env
```

### 2. Backend API Service
```bash
cd services/api

# Create and activate virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run automated tests
pytest

# Start development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Interactive API documentation will be available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health check: `http://localhost:8000/health` or `http://localhost:8000/api/v1/health`

### 3. Web Application
```bash
cd apps/web

# Install dependencies
npm install

# Run automated tests
npm test

# Start Next.js development server
npm run dev
```
Web client will be accessible at: `http://localhost:3000`

### 4. Android Application
1. Open Android Studio.
2. Select **Open** and point to `RailGuard/apps/android`.
3. Allow Gradle to sync dependencies.
4. Run on an Android Emulator or physical device (API 26+).

---

## 📖 Key Documentation
- [Architecture Blueprint](file:///C:/Users/pallavi/.gemini/antigravity/scratch/RailGuard/docs/ARCHITECTURE.md)
- [Implementation Plan & Milestones](file:///C:/Users/pallavi/.gemini/antigravity/scratch/RailGuard/docs/IMPLEMENTATION_PLAN.md)
- [Data Strategy & Provider Ingestion](file:///C:/Users/pallavi/.gemini/antigravity/scratch/RailGuard/docs/DATA_STRATEGY.md)
- [Security & Privacy Guidelines](file:///C:/Users/pallavi/.gemini/antigravity/scratch/RailGuard/docs/SECURITY_AND_PRIVACY.md)

---

## 🛡️ License & Contributing
Proprietary / RailGuard Engineering Team. All rights reserved.
