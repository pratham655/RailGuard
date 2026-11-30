# RailGuard Engineering Implementation Plan

This document establishes the roadmap, engineering milestones, vertical slices, and verification criteria for **RailGuard**.

---

## Milestone 0: Foundation & Core Initialization (Completed)
- [x] Monorepo folder hierarchy & git configuration.
- [x] Architectural documentation (`ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `DATA_STRATEGY.md`, `SECURITY_AND_PRIVACY.md`).
- [x] Environment configuration template (`.env.example`).
- [x] FastAPI modular monolith setup with versioned `/api/v1` routes and `/health` probes.
- [x] Next.js 16.4.6 + React 19 + Tailwind CSS v4 responsive application skeleton.
- [x] Android Jetpack Compose project scaffolding (build scripts, architecture layers, Room schema foundation).
- [x] Automated test harness setup (Pytest, Vitest) with initial tests passing.

---

## Milestone 1: Train Discovery, Halt Route Timetables & Journey Guardian Slice (Completed)
- [x] MongoDB Atlas async integration (`motor 3.7.1`) with resilient fallback and index definitions.
- [x] Data provenance schemas (`DataProvenance`, `DataFreshness`, `quality_score`, `environment`).
- [x] `BaseRailwayProvider` interface and deterministic `SandboxRailwayProvider`.
- [x] Discovery endpoints (`/api/v1/trains/search`, `/api/v1/trains/{train_number}`, `/api/v1/trains/{train_number}/route`, `/api/v1/stations/search`, `/api/v1/stations/{station_code}`).
- [x] Journey creation and validation endpoints (`POST /api/v1/journeys`, `GET /api/v1/journeys`, `GET /api/v1/journeys/{id}`).
- [x] Interactive web Train Discovery with station selectors, direction validation, and DEMO/SANDBOX banners.
- [x] Android Navigation, Discovery screen, Dashboard, and Room `JourneyDao` reactive persistence.
- [x] 14 Pytest backend tests and 5 Vitest web tests passing 100%.

---

## Milestone 2: Multilingual Architecture, Emergency Centre & Voice Ecosystem (Current)
**Goal:** Build the complete safety, emergency, multilingual (12 Indian languages), and voice assistance ecosystem.

1. **Emergency & Safety Centre:**
   - Centrally managed emergency contact directory with official sources, verification dates, and nationwide vs. state scopes (139 RailMadad, 112 ERSS, 102 Ambulance, 101 Fire, 181 Women's Helpline, 1091 Women's Police, 1098 Childline).
   - Emergency endpoints: `GET /api/v1/emergency/contacts`, `GET /api/v1/emergency/contacts/{id}`, `POST /api/v1/emergency/incidents`, `GET /api/v1/emergency/incidents`.
   - Dedicated Emergency Mode in Web and Android with telephone confirmation dialogs (`tel:139`, `tel:112`) and offline cached access.
2. **Unauthorized Seat & Berth Dispute Workflow:**
   - Dedicated assistance workflow for occupied berths, wrong coach occupants, or harassment.
   - Escalation options: Onboard TTE, 139 RailMadad portal, 112 Security dispatch.
   - Non-confrontational safety guidance.
3. **Multilingual Internationalization (12 Indian Languages):**
   - Initial support for: English (`en`), Hindi (`hi`), Kannada (`kn`), Tamil (`ta`), Telugu (`te`), Malayalam (`ml`), Marathi (`mr`), Bengali (`bn`), Gujarati (`gu`), Punjabi (`pa`), Odia (`or`), Urdu (`ur`).
   - Strict preservation of technical identifiers (train numbers, station codes, PNRs).
   - Validated emergency instructions in regional scripts with English fallback.
   - API endpoints: `GET /api/v1/languages`, `GET /api/v1/users/me/language`, `PATCH /api/v1/users/me/language`.
4. **Voice Assistant & Intent Engine:**
   - Speech-to-text / Web Speech API / Android SpeechRecognizer integration.
   - Deterministic Emergency Intent Parser (bypasses LLM for immediate safety dispatch).
   - Conversational train and journey voice search.
   - API endpoint: `POST /api/v1/voice/interpret`.
5. **Strict Persistence Rule:**
   - Disallow silent in-memory fallback for writes when running in production mode with MongoDB offline (return 503). Preserve offline writes locally in Room on Android.

---

## Milestone 3: Real Railway Ingestion, Live Tracking & Family Connect
- Ingestion adapters for official railway APIs and licensed feeds.
- Tracking poller with exponential backoff and jitter.
- Ephemeral Family Connect sharing links with instant revocation.

---

## Milestone 4: OpenRouter Conversational Intelligence with Verified Tools
- OpenRouter integration with multi-model fallback (Claude 3.5 Sonnet / DeepSeek / Mistral).
- Strict tool-calling guardrails querying only verified railway database records.

---

## Milestone 5: 3D Train & Berth Explorer
- Modular 3D coach models (.glb) in Blender.
- React Three Fiber interactive train exterior and interior walk-around.
- "Find My Berth" passenger focus animation with accessible 2D fallback.

---

## Milestone 6: Hardening, Observability, Admin Suite & Launch Prep
- Administrative portal for data coverage, provider health, and emergency contact verification.
- Sentry telemetry and OWASP Top 10 security audits.
