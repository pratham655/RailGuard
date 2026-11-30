# RailGuard Security & Privacy Architecture

## 1. Core Security & Privacy Philosophy

RailGuard handles sensitive passenger data: real-time geographical coordinates, travel itineraries, PNR documents, and emergency contacts. The system adheres to **Privacy by Design** (GDPR, Digital Personal Data Protection Act compliance):

1. **Explicit Passenger Consent**: Geolocation tracking and family sharing are disabled by default. They require explicit, granular user activation.
2. **Zero Covert Tracking**: Visual indicators (persistent Android notification and web status badge) are always active when location sharing is enabled.
3. **Strict Ephemerality**: Live location breadcrumbs are not stored indefinitely. Only the latest valid coordinate ping is kept during an active journey, and all location history is purged within 24 hours of journey arrival.
4. **No Direct Database Exposure**: Clients communicate solely through authenticated, rate-limited REST/WebSocket API endpoints. MongoDB is strictly bound to internal VPC subnets.

---

## 2. Authentication & Session Management

- **Passwords**: Hashed using `argon2id` (or `bcrypt` with cost factor 12). Plaintext passwords never touch logs or persistent storage.
- **Tokens**:
  - Short-lived Access Tokens (JWT, RS256 or HS256 with 256-bit entropy, 15-minute expiration).
  - Long-lived Refresh Tokens (Opaque UUIDv4 stored in HTTP-only, Secure, SameSite=Strict cookies on web; secure Android EncryptedSharedPreferences/KeyStore).
  - Instant token revocation via Redis token blocklist on password change or logout.
- **Mobile OTP / 2FA**: Rate-limited to max 3 attempts per 10-minute window with cryptographically random OTP generation.

---

## 3. Family Connect: Privacy-Preserving Journey Sharing

Family Connect allows passengers to share their live journey progress with trusted contacts without exposing persistent access or personal accounts.

```mermaid
sequenceDiagram
    autonumber
    actor Passenger as Passenger (App)
    participant API as RailGuard Backend
    participant Redis as Redis Cache
    actor Family as Family Member (Browser)

    Passenger->>API: POST /api/v1/family/shares (Duration: Journey + 1h)
    API->>Redis: Generate Ephemeral Token (UUIDv4, TTL=Journey+1h)
    API-->>Passenger: Shareable Link (https://railguard.app/track/{token})
    Passenger->>Family: Send link via WhatsApp/SMS
    Family->>API: GET /api/v1/family/shares/{token}
    API->>Redis: Validate Token & TTL
    API-->>Family: Sanitized Journey State (ETA, Current Station, Last Known Coords)
    
    opt Revocation
        Passenger->>API: POST /api/v1/family/shares/{token}/revoke
        API->>Redis: Invalidate Token Immediately
        Family->>API: GET /api/v1/family/shares/{token}
        API-->>Family: HTTP 404 (Share Expired or Revoked)
    end
```

### Privacy Safeguards:
- **No Account Required for Family Viewers**: Viewers access only the specific journey via cryptographic token.
- **Sanitized Projection**: Family viewers see train progress, current station, and estimated arrival. They cannot access passenger profile, tickets, payment data, or other journeys.
- **Instant Revocation**: Passenger can kill the share token at any moment with a single tap.
- **Automatic Expiration**: Tokens expire automatically 2 hours after scheduled or actual destination arrival.

---

## 4. API Security, Rate Limiting & Input Validation

- **Pydantic v2 Validation**: Every inbound JSON payload is strictly validated against schemas before reaching business logic handlers. Extraneous fields are stripped (`extra = 'forbid'`).
- **Distributed Rate Limiting**: Redis Token Bucket algorithm:
  - Auth endpoints (`/login`, `/register`, `/otp`): 5 requests / minute / IP.
  - Tracking & search endpoints: 60 requests / minute / IP.
  - AI Assistant endpoints: 15 requests / minute / authenticated user.
- **CORS Policy**: Restricted strictly to authorized web domains (`https://railguard.app`, `http://localhost:3000` in development). Wildcard `*` origins are forbidden.
- **Security Headers**: Standard OWASP recommendations enforced on every response:
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains`
  - `Content-Security-Policy: default-src 'self' ...`

---

## 5. Android Native Safety & Permission Principles

- **Android 14+ / 15 Exact Alarm Permissions**: Requests `SCHEDULE_EXACT_ALARM` / `USE_EXACT_ALARM` with clear in-app justification for destination wake-up alarms.
- **Location Permissions**:
  - Requests `ACCESS_COARSE_LOCATION` and `ACCESS_FINE_LOCATION` only when the user explicitly begins an active journey.
  - Background location (`ACCESS_BACKGROUND_LOCATION`) is accompanied by an unambiguous educational dialog explaining that geofence alerts require background station checks.
- **Foreground Service Transparency**: A sticky system notification displays current journey status, next station ETA, and an immediate "Stop Journey Tracking" action button.
- **Local Storage Encryption**: Android Room database secured using SQLCipher where sensitive passenger itineraries are cached.

---

## 6. Audit Logging & Compliance

- Sensitive operations (admin actions, share token creation, password changes, account deletions) append an immutable record to the `admin_audit_logs` MongoDB collection.
- Logs omit sensitive PII (passwords, complete national identity numbers, full payment details).
- Account deletion fully purges user profile, saved passengers, past journey records, and cached preferences within 72 hours.
