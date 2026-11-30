import pytest
from app.providers.database_provider import DatabaseRailwayProvider
from app.providers.live_rapidapi import LiveRapidAPIRailwayProvider
from app.schemas.provenance import DataFreshness


@pytest.mark.asyncio
async def test_database_provider_search_vande_bharat_and_rajdhani():
    provider = DatabaseRailwayProvider()

    # Search by train number: Vande Bharat 20901
    results_vb = await provider.search_trains("20901")
    assert len(results_vb) >= 1
    assert results_vb[0].train_number == "20901"
    assert "Vande Bharat" in results_vb[0].train_name
    assert results_vb[0].origin_station_code == "MMCT"
    assert results_vb[0].destination_station_code == "GNC"
    assert results_vb[0].provenance.freshness == DataFreshness.VERIFIED_SCHEDULE

    # Search by category / partial name: Rajdhani
    results_raj = await provider.search_trains("Rajdhani")
    assert len(results_raj) >= 2
    train_numbers = [t.train_number for t in results_raj]
    assert "12951" in train_numbers or "12301" in train_numbers

    # Search by station code: NDLS
    results_ndls = await provider.search_trains("NDLS")
    assert len(results_ndls) >= 1


@pytest.mark.asyncio
async def test_database_provider_route_halts_verification():
    provider = DatabaseRailwayProvider()

    # Fetch complete timetable route for 20901 Mumbai - Gandhinagar Vande Bharat
    route_vb = await provider.get_train_route("20901")
    assert route_vb is not None
    assert route_vb.train_number == "20901"
    assert len(route_vb.halts) == 6
    station_codes = [h.station_code for h in route_vb.halts]
    assert station_codes == ["MMCT", "BVI", "ST", "BRC", "ADI", "GNC"]

    # Origin departure is 06:00
    assert route_vb.halts[0].scheduled_departure == "06:00"
    # Destination arrival is 11:25
    assert route_vb.halts[-1].scheduled_arrival == "11:25"


@pytest.mark.asyncio
async def test_database_provider_station_search():
    provider = DatabaseRailwayProvider()

    # Search Varanasi (BSB)
    stations_bsb = await provider.search_stations("BSB")
    assert len(stations_bsb) >= 1
    assert stations_bsb[0].code == "BSB"
    assert "Varanasi" in stations_bsb[0].name

    # Search by city name: Kolkata
    stations_kolkata = await provider.search_stations("Kolkata")
    assert len(stations_kolkata) >= 1
    assert any(s.code == "HWH" for s in stations_kolkata)


@pytest.mark.asyncio
async def test_database_provider_never_fabricates_live_running_status():
    provider = DatabaseRailwayProvider()

    # Live telemetry is not fabricated by database schedule provider
    status = await provider.get_live_train_status("20901", "2026-12-01")
    assert status is None
