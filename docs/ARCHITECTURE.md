# RailGuard Architecture Specification

## 1. System Overview & Vision

**RailGuard** is a production-grade, AI-powered railway journey intelligence, passenger assistance, and safety ecosystem for Indian Railways and international railway networks. Its core differentiator is:

> *"A journey-aware railway assistant that actively protects and assists passengers throughout their train journey rather than merely displaying railway information."*

The architecture is built upon five foundational principles:
1. **Deterministic Critical Core**: Safety-critical alerts (destination wake-up alarms, missed-station detection, station geofencing) and emergency shortcuts are evaluated deterministically on the passenger's local device and the backend. LLMs are never in the critical path of alarm firing, emergency dispatch, or legal safety decisions.
2. **Resilient Offline Autonomy**: When network connectivity fails across rural railway segments, client applications (particularly Android) maintain full journey context, local database snapshots, and alarm timers using OS-native alarms (`AlarmManager`, `WorkManager`). Critical emergency numbers and cached train details remain instantly accessible offline.
3. **Provider-Agnostic Railway Ingestion**: Railway data is integrated via decoupled provider adapters with explicit data provenance, quality scoring, freshness tracking, and circuit-broken fallbacks.
4. **Zero-Hallucination AI Boundary**: Generative AI (via OpenRouter) serves strictly as an interpretive and conversational layer, conditioned on validated railway database records and strict system schemas. It never invents live train status, platform numbers, emergency contacts, or complaint references.
5. **Privacy & Passenger Protection by Design**: Geolocation tracking and family sharing require explicit user consent, use ephemeral tokens, and automatically expire. Emergency modes offer immediate verified telephone links and structured reporting without covert tracking or unverified claims.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Clients["Client Layer"]
        A[Android Native App\nKotlin / Jetpack Compose\nRoom DB / AlarmManager / SpeechRecognizer]
        W[Web Application\nNext.js 16 / React 19 / TS\nTailwind CSS v4 / Web Speech API]
    end

    subgraph Gateway["Edge & API Gateway"]
        E[API Gateway / Reverse Proxy\nSSL Termination / Rate Limiting]
    end

    subgraph CoreBackend["RailGuard API Service (Modular Monolith)"]
        RT["FastAPI App (/api/v1)"]
        
        subgraph Modules["Domain Modules"]
            M_Auth["Authentication & RBAC"]
            M_Train["Trains, Routes & Normalization"]
            M_Journey["Journey Guardian (Deterministic Alert Engine)"]
            M_Tracking["Live Tracking & Aggregator"]
            M_Emergency["Emergency & Safety Centre (139 / 112 / Directory)"]
            M_Seat["Seat/Berth Dispute Assistance"]
            M_Voice["Voice Assistant & Intent Engine"]
            M_I18n["Multilingual Localization Engine (12 Languages)"]
            M_Family["Family Connect (Privacy-Preserving)"]
            M_AI["AI Railway Assistant & Tool Gateway"]
            M_Station["Smart Station Assistant"]
            M_Coach["3D Coach & Berth Explorer"]
        end
    end

    subgraph Integration["Railway Integration Layer"]
        AD_Prim["Primary Railway Adapter\n(Authorized/Official API)"]
        AD_Sec["Secondary Railway Adapter\n(Alternative Authorized Provider)"]
        AD_Mock["Sandbox Adapter\n(Dev & CI Tests - Explicitly Tagged)"]
        CB["Circuit Breaker & Sync Engine"]
    end

    subgraph AI_Gateway["External AI Gateway"]
        OR["OpenRouter API\n(Claude 3.5 Sonnet / DeepSeek / Mistral)\nModel Fallback & Routing"]
    end

    subgraph DataPersistence["Data & Cache Layer"]
        MDB[("MongoDB Atlas\nDocument Model / 2dsphere / Compound Indexes")]
        RD[("Redis\nSession Cache / Geofence Cache / Rate Limits")]
        CEL["Celery / Background Workers\nPeriodic Pollers & Push Notifications"]
    end

    A -->|HTTPS / WSS| E
    W -->|HTTPS / WSS| E
    E --> RT
    RT --> Modules
    M_Tracking --> CB
    CB --> AD_Prim
    CB --> AD_Sec
    CB --> AD_Mock
    M_AI --> OR
    Modules --> MDB
    Modules --> RD
    Modules --> CEL
```

---

## 3. Core Subsystems

### 3.1. Verified Emergency & Safety Ecosystem
- **Centrally Managed Contact Directory**: All emergency numbers are managed in the database with strict metadata:
  - Service slug (e.g. `railmadad_139`, `erss_112`, `ambulance_102`, `fire_101`, `women_helpline_181`, `women_police_1091`, `childline_1098`).
  - National vs. State-specific coverage indicators.
  - Official government/railway source, last verification date, and operating hours.
  - Channels supported (Phone call, SMS, RailMadad Web portal).
- **Accidental Call Prevention**: Every emergency call action requires explicit confirmation dialog before invoking system telephone links (`tel:139`).
- **Emergency Mode**: A high-contrast, one-tap interface providing immediate access to 139, 112, women's safety, medical assistance, and consent-based trusted contact dispatch.
- **Offline Emergency Availability**: Contact numbers and passenger coach/berth details are cached locally in Android Room and client storage for instant display during complete cellular internet blackouts.

### 3.2. Unauthorized Seat & Berth Dispute Workflow
- Designed for scenarios where a reserved seat or berth is occupied by an unauthorized passenger, someone refuses to vacate, or harassment occurs.
- **De-escalation & Safety First**: Explicitly instructs passengers not to confront offenders physically or engage in verbal hostility.
- **Structured Escalation Protocol**:
  1. Internal ticket/coach verification from passenger's recorded ticket details.
  2. Direct prompt to inform the travelling Ticket Examiner (TTE) or onboard RPF escort.
  3. Official RailMadad 139 hotline shortcut or complaint registration portal.
  4. Immediate 112 / RPF Security escalation if threats, intimidation, or violence are present.
- **Integrity**: Never promises a complaint is submitted or resolved unless confirmed by an official service reference.

### 3.3. Multilingual Localization Architecture
- **Language Scope**: Initial tier covering 12 major Indian languages:
  - English (`en`), Hindi (`hi`), Kannada (`kn`), Tamil (`ta`), Telugu (`te`), Malayalam (`ml`),
  - Marathi (`mr`), Bengali (`bn`), Gujarati (`gu`), Punjabi (`pa`), Odia (`or`), Urdu (`ur`).
- **Technical Identifier Invariance**: Station IR codes (e.g. `NDLS`, `MMCT`), train numbers (`12951`), PNR strings (`2458910243`), and coach identifiers (`B4`) are strictly preserved in their canonical formats and never translated.
- **Emergency Content Integrity**: Emergency instructions and safety directives use validated translations with English fallback.
- **Persistence**: User language preference is stored in MongoDB/Room and synchronized across sessions.

### 3.4. Voice Assistant & Intent Engine
- **Hybrid Intent Processing**:
  - **Deterministic Safety Intents**: Commands matching emergency keywords ("call police", "medical help", "emergency", "seat occupied", "unsafe") immediately trigger dedicated safety UI workflows without routing through an LLM.
  - **Conversational Queries**: General inquiries ("where is my train", "how late is 12951", "next station") are routed through OpenRouter with structured tool responses containing verified database facts.
- **Privacy Safeguards**: Voice recording is strictly opt-in and push-to-talk. No persistent background audio recording; no raw audio persisted on servers.

### 3.5. Real Railway Data & Production Persistence Rule
- **Normalization Engine**: Normalizes diverse train types (Rajdhani, Shatabdi, Mail/Express, Superfast, MEMU, DEMU, Suburban Locals, Special, Cancelled, Diverted).
- **Strict Database Persistence Rule**: In production mode, writes to `journeys`, `emergency_incidents`, and `complaints` must successfully commit to MongoDB Atlas. If MongoDB is unavailable:
  - Database health reports `degraded`.
  - Write APIs return HTTP 503 Service Unavailable with a clean error message.
  - Android client saves the operation locally in Room and queues it for synchronization upon reconnection.
  - The system **never** silently reports an unpersisted journey or complaint as successfully saved in production.
