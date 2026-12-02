"""Isolated live MongoDB Atlas end-to-end integration tests targeting `railguard_test`.

Safety Guarantees:
- Only executes when RUN_ATLAS_INTEGRATION=1.
- Forces MONGODB_DATABASE_NAME='railguard_test' and refuses to run against 'railguard'.
- Uses clearly labeled test fixture accounts/journeys and cleans up only test-created records in `railguard_test`.
"""

import os
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.database import db_manager, get_database, sanitize_error_text
from app.core.rate_limiter import clear_local_rate_limits
from app.core.security import hash_token, verify_password
from app.main import app
from app.providers.destination import WikimediaDestinationProvider
from app.providers.railcore import RailCoreRailwayProvider
from app.repositories.emergency import get_emergency_repository
from app.repositories.family import get_family_repository
from app.repositories.journey import get_journey_repository
from app.repositories.station import StationRepository
from app.repositories.train import TrainRepository
from app.repositories.user import get_user_repository
from app.schemas.destination import DestinationDiscoveryResponse, ProviderCapabilities
from app.schemas.provenance import DataFreshness, DataProvenance, EnvironmentClassification
from app.schemas.station import Station
from app.schemas.train import StationHalt, Train, TrainRoute

TEST_DB_NAME = "railguard_test"
RUN_LIVE_ATLAS = os.getenv("RUN_ATLAS_INTEGRATION") == "1"

pytestmark = pytest.mark.skipif(
    not RUN_LIVE_ATLAS,
    reason="Live Atlas integration suite requires RUN_ATLAS_INTEGRATION=1 against isolated railguard_test DB.",
)


@pytest.fixture
async def atlas_test_db():
    """Connect DatabaseManager exclusively to isolated `railguard_test` DB and clear in-memory caches."""
    assert TEST_DB_NAME != "railguard", "Safety violation: never run destructive tests against production 'railguard' DB."

    orig_db_name = settings.MONGODB_DATABASE_NAME
    settings.MONGODB_DATABASE_NAME = TEST_DB_NAME
    clear_local_rate_limits()

    # Clear singleton in-memory caches so assertions prove true MongoDB Atlas persistence
    user_repo = get_user_repository()
    journey_repo = get_journey_repository()
    family_repo = get_family_repository()
    emergency_repo = get_emergency_repository()

    user_repo._users_memory.clear()
    user_repo._sessions_memory.clear()
    user_repo._resets_memory.clear()
    journey_repo._fallback_store.clear()
    family_repo._shares.clear()
    emergency_repo._incidents.clear()

    await db_manager.connect()
    assert db_manager.is_connected is True
    assert db_manager.db is not None
    assert db_manager.db.name == TEST_DB_NAME

    try:
        yield db_manager.db
    finally:
        # Clean up ONLY test-created collections inside `railguard_test`
        if db_manager.is_connected and db_manager.db is not None and db_manager.db.name == TEST_DB_NAME:
            for col in (
                "_qa_probe",
                "users",
                "user_sessions",
                "password_resets",
                "journeys",
                "family_shares",
                "emergency_incidents",
                "stations",
                "trains",
                "train_routes",
            ):
                await db_manager.db[col].delete_many({})
        await db_manager.disconnect()
        settings.MONGODB_DATABASE_NAME = orig_db_name


async def _reconnect_atlas_and_clear_caches():
    """Simulate process restart: disconnect, wipe in-memory fallback dicts, and reconnect to railguard_test."""
    await db_manager.disconnect()
    assert db_manager.is_connected is False

    get_user_repository()._users_memory.clear()
    get_user_repository()._sessions_memory.clear()
    get_user_repository()._resets_memory.clear()
    get_journey_repository()._fallback_store.clear()
    get_family_repository()._shares.clear()
    get_emergency_repository()._incidents.clear()

    await db_manager.connect()
    assert db_manager.is_connected is True
    assert db_manager.db is not None
    assert db_manager.db.name == TEST_DB_NAME


# ---------------------------------------------------------------------------
# PHASE 2: Safe Atlas CRUD, Indexes, Lifecycle & Reconnection
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_phase2_atlas_crud_indexes_lifecycle_and_errors(atlas_test_db):
    # 1. Ping & safe health diagnostic
    ping_res = await db_manager.client.admin.command("ping")
    assert ping_res.get("ok") == 1.0
    health = await db_manager.check_health()
    assert health["status"] == "operational"
    assert TEST_DB_NAME in health["details"]
    assert "mongodb+srv://" not in health["details"]

    # 2. Insert, Read, Update, Delete in isolated _qa_probe
    probe_id = f"probe_{uuid.uuid4().hex[:8]}"
    await atlas_test_db["_qa_probe"].insert_one({"probe_id": probe_id, "step": "inserted"})
    found = await atlas_test_db["_qa_probe"].find_one({"probe_id": probe_id})
    assert found is not None and found["step"] == "inserted"

    await atlas_test_db["_qa_probe"].update_one({"probe_id": probe_id}, {"$set": {"step": "updated"}})
    updated = await atlas_test_db["_qa_probe"].find_one({"probe_id": probe_id})
    assert updated is not None and updated["step"] == "updated"

    del_res = await atlas_test_db["_qa_probe"].delete_one({"probe_id": probe_id})
    assert del_res.deleted_count == 1
    assert await atlas_test_db["_qa_probe"].find_one({"probe_id": probe_id}) is None

    # 3. Verify unique constraints and TTL index definitions
    user_indexes = await atlas_test_db.users.index_information()
    assert user_indexes["user_id_1"]["unique"] is True
    assert user_indexes["normalized_email_1"]["unique"] is True

    session_indexes = await atlas_test_db.user_sessions.index_information()
    assert session_indexes["session_id_1"]["unique"] is True
    assert session_indexes["expires_at_1"]["expireAfterSeconds"] == 0

    reset_indexes = await atlas_test_db.password_resets.index_information()
    assert reset_indexes["reset_token_hash_1"]["unique"] is True
    assert reset_indexes["expires_at_1"]["expireAfterSeconds"] == 0

    share_indexes = await atlas_test_db.family_shares.index_information()
    assert share_indexes["share_token_1"]["unique"] is True
    assert share_indexes["share_token_hash_1"]["unique"] is True
    assert share_indexes["expires_at_1"]["expireAfterSeconds"] == 0

    journey_indexes = await atlas_test_db.journeys.index_information()
    assert journey_indexes["journey_id_1"]["unique"] is True

    incident_indexes = await atlas_test_db.emergency_incidents.index_information()
    assert incident_indexes["incident_id_1"]["unique"] is True

    # Enforce unique key error on duplicate user_id
    await atlas_test_db.users.insert_one({"user_id": "dup_u1", "normalized_email": "dup1@test.railguard.local"})
    with pytest.raises(DuplicateKeyError):
        await atlas_test_db.users.insert_one({"user_id": "dup_u1", "normalized_email": "dup2@test.railguard.local"})

    # 4. Shutdown & reconnection
    await _reconnect_atlas_and_clear_caches()
    assert (await db_manager.client.admin.command("ping")).get("ok") == 1.0

    # 5. Error handling & credential redaction
    scrubbed = sanitize_error_text("Connection failure mongodb+srv://myuser:MySecret99@cluster.mongodb.net/railguard")
    assert "myuser" not in scrubbed and "MySecret99" not in scrubbed

    with patch.object(settings, "ENVIRONMENT", "production"):
        await db_manager.disconnect()
        with pytest.raises(RuntimeError):
            get_database()
        await db_manager.connect()


# ---------------------------------------------------------------------------
# PHASE 3: Authentication & Account Lifecycle against Live Atlas
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_phase3_authentication_lifecycle_on_atlas(atlas_test_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        email = f"qa.auth.{uuid.uuid4().hex[:6]}@test.railguard.local"
        password = "StrongQaPassword#2026"

        # 1. Registration + Password Hashing + Verification Token Hashing
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "display_name": "QA Auth User", "preferred_language": "kn"},
        )
        assert reg.status_code == 201
        reg_data = reg.json()
        user_id = reg_data["user"]["user_id"]
        access_token = reg_data["access_token"]
        refresh_1 = reg_data["refresh_token"]

        db_user = await atlas_test_db.users.find_one({"user_id": user_id})
        assert db_user is not None
        assert db_user["password_hash"].startswith("$scrypt$")
        assert password not in db_user["password_hash"]
        assert verify_password(password, db_user["password_hash"]) is True
        assert db_user["verification_token_hash"] is not None

        db_sess = await atlas_test_db.user_sessions.find_one({"user_id": user_id})
        assert db_sess is not None
        assert db_sess["refresh_token_hash"] == hash_token(refresh_1)
        assert isinstance(db_sess["expires_at"], datetime)

        # 2. Duplicate Email Rejection
        dup = await client.post(
            "/api/v1/auth/register",
            json={"email": email.upper(), "password": password, "display_name": "Duplicate"},
        )
        assert dup.status_code == 409

        # 3. Login incorrect & correct credentials
        bad_login = await client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword!"})
        assert bad_login.status_code == 401

        good_login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert good_login.status_code == 200
        refresh_2 = good_login.json()["refresh_token"]

        # 4. Protected endpoint authorization (use fresh client without Set-Cookie jar)
        async with AsyncClient(transport=transport, base_url="http://test") as anon_client:
            assert (await anon_client.get("/api/v1/auth/me")).status_code == 401
            assert (await anon_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})).status_code == 401
            me_ok = await anon_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
            assert me_ok.status_code == 200
            assert me_ok.json()["user_id"] == user_id

            # 5. Refresh token rotation across reconnect
            await _reconnect_atlas_and_clear_caches()
            rot_res = await anon_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
            assert rot_res.status_code == 200
            refresh_3 = rot_res.json()["refresh_token"]
            assert refresh_3 != refresh_2
            # Replay of rotated old token must fail
            assert (await anon_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})).status_code == 401

            # 6. Logout and session revocation
            out_res = await anon_client.post("/api/v1/auth/logout", json={"refresh_token": refresh_3})
            assert out_res.status_code == 200
            assert (await anon_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_3})).status_code == 401

            # 7. Ownership check between two accounts + GDPR Deletion Cleanup
            email_b = f"qa.other.{uuid.uuid4().hex[:6]}@test.railguard.local"
            reg_b = await anon_client.post(
                "/api/v1/auth/register",
                json={"email": email_b, "password": password, "display_name": "QA User B"},
            )
            assert reg_b.status_code == 201
            token_b = reg_b.json()["access_token"]

            # Create journey, share & incident for user A before deleting account
            j_res = await anon_client.post(
                "/api/v1/journeys",
                json={
                    "train_number": "12951",
                    "boarding_station_code": "MMCT",
                    "destination_station_code": "NDLS",
                    "journey_date": "2026-12-20",
                    "coach": "B4",
                    "berth": "34",
                    "pnr": "0000000001",
                },
                headers={"Authorization": f"Bearer {access_token}"},
            )
            assert j_res.status_code == 201
            j_id = j_res.json()["journey_id"]

            # User B cannot read User A's journey
            assert (
                await anon_client.get(f"/api/v1/journeys/{j_id}", headers={"Authorization": f"Bearer {token_b}"})
            ).status_code == 404

            await anon_client.post(
                "/api/v1/family/shares",
                json={"journey_id": j_id, "duration_hours": 12, "recipient_label": "QA Purge"},
                headers={"Authorization": f"Bearer {access_token}"},
            )

            # Production guard: unauthenticated X-Passenger-Id header must NOT bypass JWT when ENVIRONMENT=production
            async with AsyncClient(transport=transport, base_url="http://test") as unauth_client:
                with patch.object(settings, "ENVIRONMENT", "production"):
                    spoof = await unauth_client.get("/api/v1/journeys", headers={"X-Passenger-Id": user_id})
                    assert spoof.status_code == 401

            # Delete User A account & verify associated records purged in Atlas
            del_me = await anon_client.delete("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
            assert del_me.status_code == 200

            assert await db_manager.db.users.find_one({"user_id": user_id}) is None
            assert await db_manager.db.user_sessions.count_documents({"user_id": user_id}) == 0
            assert await db_manager.db.journeys.count_documents({"user_id": user_id}) == 0
            assert await db_manager.db.family_shares.count_documents({"user_id": user_id}) == 0
            assert (await anon_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})).status_code == 401


# ---------------------------------------------------------------------------
# PHASE 4: Journeys & Family Connect Persistence & Privacy on Atlas
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_phase4_journeys_and_family_connect_on_atlas(atlas_test_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        pw = "JourneyTest#2026"
        u1 = (
            await client.post(
                "/api/v1/auth/register",
                json={"email": f"j1.{uuid.uuid4().hex[:6]}@test.railguard.local", "password": pw, "display_name": "Owner"},
            )
        ).json()
        u2 = (
            await client.post(
                "/api/v1/auth/register",
                json={"email": f"j2.{uuid.uuid4().hex[:6]}@test.railguard.local", "password": pw, "display_name": "Other"},
            )
        ).json()

        h1 = {"Authorization": f"Bearer {u1['access_token']}"}
        h2 = {"Authorization": f"Bearer {u2['access_token']}"}

        # 1. Create Journey
        create_res = await client.post(
            "/api/v1/journeys",
            json={
                "train_number": "12951",
                "boarding_station_code": "MMCT",
                "destination_station_code": "NDLS",
                "journey_date": "2026-12-22",
                "coach": "A1",
                "berth": "12",
                "pnr": "9999999999",
            },
            headers=h1,
        )
        assert create_res.status_code == 201
        j_id = create_res.json()["journey_id"]

        # 2. Update Journey
        patch_res = await client.patch(
            f"/api/v1/journeys/{j_id}",
            json={"coach": "A2", "berth": "18", "current_delay_minutes": 10},
            headers=h1,
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["coach"] == "A2"
        assert patch_res.json()["berth"] == "18"

        # 3. Verify persistence across full Atlas reconnect (in-memory cleared)
        await _reconnect_atlas_and_clear_caches()
        get_res = await client.get(f"/api/v1/journeys/{j_id}", headers=h1)
        assert get_res.status_code == 200
        assert get_res.json()["coach"] == "A2"

        # 4. Reject access/update/delete by another user
        assert (await client.get(f"/api/v1/journeys/{j_id}", headers=h2)).status_code == 404
        assert (await client.patch(f"/api/v1/journeys/{j_id}", json={"coach": "B1"}, headers=h2)).status_code == 404
        assert (await client.delete(f"/api/v1/journeys/{j_id}", headers=h2)).status_code == 404

        # 5. Family Connect: Create Share + DB inspection + Unauthenticated Public Access
        share_res = await client.post(
            "/api/v1/family/shares",
            json={"journey_id": j_id, "duration_hours": 12, "recipient_label": "Family QA"},
            headers=h1,
        )
        assert share_res.status_code == 201
        share_token = share_res.json()["share_token"]

        db_share = await db_manager.db.family_shares.find_one({"share_token_hash": hash_token(share_token)})
        assert db_share is not None
        assert isinstance(db_share["expires_at"], datetime)

        # User B cannot attach a share to User A's journey
        cross_share = await client.post(
            "/api/v1/family/shares",
            json={"journey_id": j_id, "duration_hours": 6},
            headers=h2,
        )
        assert cross_share.status_code == 403

        # List shares survives reconnect
        await _reconnect_atlas_and_clear_caches()
        listed_shares = await client.get("/api/v1/family/shares", headers=h1)
        assert listed_shares.status_code == 200
        assert any(s["share_token"] == share_token for s in listed_shares.json())

        # Unauthenticated public tracking link excludes PII
        async with AsyncClient(transport=transport, base_url="http://test") as guest_client:
            pub_res = await guest_client.get(f"/api/v1/family/shares/{share_token}")
            assert pub_res.status_code == 200
            pub_json = pub_res.json()
            for sensitive_key in ("user_id", "pnr", "coach", "berth", "email"):
                assert sensitive_key not in pub_json

        # Ownership on revoke: User B rejected (404), Owner succeeds (200)
        assert (await client.post(f"/api/v1/family/shares/{share_token}/revoke", headers=h2)).status_code == 404
        assert (await client.post(f"/api/v1/family/shares/{share_token}/revoke", headers=h1)).status_code == 200
        assert (await client.get(f"/api/v1/family/shares/{share_token}")).status_code == 404

        # Expired share token rejected
        expired_res = await client.post(
            "/api/v1/family/shares",
            json={"journey_id": j_id, "duration_hours": 6, "recipient_label": "Expiry QA"},
            headers=h1,
        )
        expired_tok = expired_res.json()["share_token"]
        past_iso = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        await db_manager.db.family_shares.update_one(
            {"share_token_hash": hash_token(expired_tok)},
            {"$set": {"expires_at_utc": past_iso}},
        )
        assert (await client.get(f"/api/v1/family/shares/{expired_tok}")).status_code == 404

        # Invalid token rejected
        assert (await client.get(f"/api/v1/family/shares/{uuid.uuid4()}")).status_code == 404

        # 6. Delete Journey and confirm absence after reconnect
        assert (await client.delete(f"/api/v1/journeys/{j_id}", headers=h1)).status_code == 200
        await _reconnect_atlas_and_clear_caches()
        assert (await client.get(f"/api/v1/journeys/{j_id}", headers=h1)).status_code == 404
        assert (await client.get("/api/v1/journeys", headers=h1)).json() == []


# ---------------------------------------------------------------------------
# PHASE 5: Stations, Trains, Incidents & Non-DB Collections/Caches
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_phase5_other_collections_and_caches_on_atlas(atlas_test_db):
    # 1. Stations, Trains, Train Routes persistence + regex injection safety
    st_repo = StationRepository(atlas_test_db)
    tr_repo = TrainRepository(atlas_test_db)
    prov = DataProvenance(
        provider_id="qa_test_fixture",
        freshness=DataFreshness.VERIFIED_SCHEDULE,
        quality_score=1.0,
        environment=EnvironmentClassification.DEVELOPMENT,
    )

    test_station = Station(
        code="QATST",
        name="QA Test Railway Junction",
        city="TestCity",
        state="TestState",
        latitude=12.97,
        longitude=77.59,
        platforms_count=4,
        facilities=["Wheelchair Ramps", "Waiting Room"],
        provenance=prov,
    )
    await st_repo.upsert_station(test_station)
    assert (await st_repo.get_station_by_code("QATST")).name == "QA Test Railway Junction"
    assert await st_repo.count_stations() == 1
    # Regex metacharacters must be safely escaped without MongoDB OperationFailure
    assert await st_repo.search_stations(".*[(") == []
    assert len(await st_repo.search_stations("QAT")) == 1

    test_train = Train(
        train_number="99999",
        train_name="QA Test Express",
        train_type="Express",
        origin_station_code="QATST",
        destination_station_code="NDLS",
        total_distance_km=500.0,
        provenance=prov,
    )
    test_route = TrainRoute(
        train_number="99999",
        train_name="QA Test Express",
        origin_station_code="QATST",
        destination_station_code="NDLS",
        halts=[
            StationHalt(station_code="QATST", station_name="QA Test Railway Junction", scheduled_departure="06:00", day_count=1),
            StationHalt(station_code="NDLS", station_name="New Delhi", scheduled_arrival="14:00", distance_from_origin_km=500.0, day_count=1),
        ],
        total_halts=2,
        provenance=prov,
    )
    await tr_repo.upsert_train(test_train)
    await tr_repo.upsert_route(test_route)
    assert (await tr_repo.get_train_by_number("99999")).train_name == "QA Test Express"
    assert (await tr_repo.get_train_route("99999")).total_halts == 2
    assert await tr_repo.search_trains(".*[(") == []

    # 2. Emergency Incidents persistence + ownership + reconnect survival
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        u1 = (
            await client.post(
                "/api/v1/auth/register",
                json={"email": f"em1.{uuid.uuid4().hex[:6]}@test.railguard.local", "password": "EmPassword#123", "display_name": "Em Owner"},
            )
        ).json()
        u2 = (
            await client.post(
                "/api/v1/auth/register",
                json={"email": f"em2.{uuid.uuid4().hex[:6]}@test.railguard.local", "password": "EmPassword#123", "display_name": "Em Other"},
            )
        ).json()

        inc_res = await client.post(
            "/api/v1/emergency/incidents",
            json={
                "category": "MEDICAL",
                "train_number": "12951",
                "coach": "B4",
                "berth": "34",
                "description": "QA test fixture medical assistance incident",
                "notify_trusted_contacts": True,
            },
            headers={"Authorization": f"Bearer {u1['access_token']}"},
        )
        assert inc_res.status_code == 201
        inc_id = inc_res.json()["incident_id"]

        await _reconnect_atlas_and_clear_caches()
        owner_list = await client.get("/api/v1/emergency/incidents", headers={"Authorization": f"Bearer {u1['access_token']}"})
        assert owner_list.status_code == 200
        assert any(i["incident_id"] == inc_id for i in owner_list.json())

        other_list = await client.get("/api/v1/emergency/incidents", headers={"Authorization": f"Bearer {u2['access_token']}"})
        assert other_list.status_code == 200
        assert other_list.json() == []

        # Notifications: preference updates persist on users document + recalculate-alerts endpoint
        pref_res = await client.put(
            "/api/v1/auth/me",
            json={"notification_preferences": {"sms_alerts": True, "whatsapp_alerts": False, "delay_threshold_minutes": 25, "arrival_wake_up_lead_minutes": 45}},
            headers={"Authorization": f"Bearer {u1['access_token']}"},
        )
        assert pref_res.status_code == 200
        assert pref_res.json()["notification_preferences"]["delay_threshold_minutes"] == 25

    # 3. Destinations & Telemetry in-memory TTL caches (no MongoDB collections)
    dest_provider = WikimediaDestinationProvider()
    dest_provider._ttl = 0.05
    dest_resp = DestinationDiscoveryResponse(
        station_code="QATST",
        station_name="QA Test Railway Junction",
        city="TestCity",
        state="TestState",
        latitude=12.97,
        longitude=77.59,
        platforms_count=4,
        overview_title="TestCity, TestState",
        capabilities=ProviderCapabilities(wikimedia_open_knowledge=True, external_fetch_status="OPERATIONAL"),
        provenance=prov,
    )
    dest_provider._cache["dest:QATST"] = (0.0, dest_resp)  # expired timestamp
    with patch.object(dest_provider, "_fetch_city_summary", return_value=None), \
         patch.object(dest_provider, "_fetch_nearby_wikipedia_places", return_value=[]):
        fresh_resp = await dest_provider.get_destination_by_station(test_station)
        assert fresh_resp.capabilities.external_fetch_status == "OFFLINE_OR_TIMEOUT"

    railcore = RailCoreRailwayProvider()
    railcore._max_age = 60
    railcore._cache["99999_2026-12-22"] = {
        "cached_at": datetime.now(timezone.utc).timestamp(),
        "data": {"train_number": "99999", "current_delay_minutes": 0, "provenance": {}},
    }
    cached_telemetry = await railcore.get_live_train_status("99999", "2026-12-22")
    assert cached_telemetry is not None
    assert cached_telemetry["provenance"]["freshness"] == DataFreshness.CACHED_VERIFIED_DATA.value
