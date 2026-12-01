import pytest
from unittest.mock import patch, AsyncMock
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_discover_trains_with_filters_and_durations():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Discover all Vande Bharat trains
        res = await client.get("/api/v1/trains/discover?category=Vande%20Bharat")
        assert res.status_code == 200
        data = res.json()
        assert data["total"] >= 3
        assert all(t["train_type"] == "Vande Bharat" for t in data["results"])
        assert "departure_time" in data["results"][0]
        assert "duration_label" in data["results"][0]

        # 2. Route-based search: MAS -> MYS (20607)
        route_res = await client.get("/api/v1/trains/discover?from_station=MAS&to_station=MYS")
        assert route_res.status_code == 200
        r_data = route_res.json()
        assert r_data["total"] >= 1
        train_20607 = next((t for t in r_data["results"] if t["train_number"] == "20607"), None)
        assert train_20607 is not None
        assert train_20607["boarding_station_code"] == "MAS"
        assert train_20607["alighting_station_code"] == "MYS"
        assert train_20607["departure_time"] == "05:50"
        assert train_20607["arrival_time"] == "12:20"
        assert train_20607["duration_minutes"] == 390  # 6h 30m

        # 3. Reversed stations should return 0 results (MYS -> MAS)
        rev_res = await client.get("/api/v1/trains/discover?from_station=MYS&to_station=MAS")
        assert rev_res.status_code == 200
        assert rev_res.json()["total"] == 0


@pytest.mark.asyncio
async def test_destination_discovery_provider_graceful_offline_and_online_attribution():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Mock Wikimedia external fetches so tests run cleanly without external internet
        mock_summary = {
            "extract": "Mysuru is a historic city in Karnataka known for Mysore Palace.",
            "originalimage": {"source": "https://upload.wikimedia.org/wikipedia/commons/example_mysore.jpg"},
            "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/commons/thumb_mysore.jpg"},
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Mysore"}},
        }
        mock_places = [
            {
                "pageid": 101,
                "index": 1,
                "title": "Mysore Palace",
                "extract": "Mysore Palace is a historical palace and royal residence.",
                "coordinates": [{"lat": 12.3051, "lon": 76.6551}],
                "fullurl": "https://en.wikipedia.org/wiki/Mysore_Palace",
                "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/commons/thumb_palace.jpg"},
            }
        ]

        with patch("app.providers.destination.WikimediaDestinationProvider._fetch_city_summary", new=AsyncMock(return_value=mock_summary)), \
             patch("app.providers.destination.WikimediaDestinationProvider._fetch_nearby_wikipedia_places", new=AsyncMock(return_value=mock_places)):
            res = await client.get("/api/v1/destinations/by-station/MYS")
            assert res.status_code == 200
            data = res.json()
            assert data["station_code"] == "MYS"
            assert data["city"] == "Mysuru"
            assert data["state"] == "Karnataka"
            assert "Mysore Palace" in data["overview_summary"]
            assert data["hero_image"]["is_verified_photo"] is True
            assert data["hero_image"]["source_name"] == "Wikipedia / Wikimedia Commons"
            assert len(data["attractions"]) == 1
            palace = data["attractions"][0]
            assert palace["title"] == "Mysore Palace"
            assert palace["category"] == "heritage"
            # Verify genuine calculated distance (~1.47 km from MYS 12.3160, 76.6475)
            assert palace["straight_line_distance_km"] is not None
            assert 0.5 < palace["straight_line_distance_km"] < 3.0
            # Verify no fabricated opening hours or ticket prices
            assert palace["opening_hours"] is None
            assert palace["entry_fee"] is None
            assert data["capabilities"]["commercial_places_configured"] is False


@pytest.mark.asyncio
async def test_destination_discovery_not_found_station():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/destinations/by-station/XXXX")
        assert res.status_code == 404


@pytest.mark.asyncio
async def test_delete_journey_enforces_ownership():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # User A creates journey
        payload = {
            "train_number": "20607",
            "boarding_station_code": "MAS",
            "destination_station_code": "MYS",
            "journey_date": "2026-12-20",
        }
        create_res = await client.post("/api/v1/journeys", json=payload, headers={"X-Passenger-Id": "user_alpha"})
        assert create_res.status_code == 201
        j_id = create_res.json()["journey_id"]

        # User B tries to delete User A's journey -> must fail 404
        del_other = await client.delete(f"/api/v1/journeys/{j_id}", headers={"X-Passenger-Id": "user_beta"})
        assert del_other.status_code == 404

        # User A deletes own journey -> 200
        del_owner = await client.delete(f"/api/v1/journeys/{j_id}", headers={"X-Passenger-Id": "user_alpha"})
        assert del_owner.status_code == 200
        assert del_owner.json()["status"] == "deleted"
