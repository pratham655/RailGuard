from fastapi import APIRouter
from app.api.v1.endpoints import (
    assistance,
    assistant,
    coach,
    emergency,
    family,
    health,
    journeys,
    languages,
    stations,
    tracking,
    trains,
    voice,
)

api_v1_router = APIRouter()

api_v1_router.include_router(health.router, tags=["Health & Diagnostics"])
api_v1_router.include_router(languages.router, prefix="/languages", tags=["Multilingual & Languages"])
api_v1_router.include_router(trains.router, prefix="/trains", tags=["Trains"])
api_v1_router.include_router(stations.router, prefix="/stations", tags=["Stations"])
api_v1_router.include_router(journeys.router, prefix="/journeys", tags=["Journeys & Guardian"])
api_v1_router.include_router(tracking.router, prefix="/tracking", tags=["Live Tracking & Dynamic Alerts"])
api_v1_router.include_router(emergency.router, prefix="/emergency", tags=["Emergency & Safety"])
api_v1_router.include_router(family.router, prefix="/family", tags=["Family Connect"])
api_v1_router.include_router(assistant.router, prefix="/assistant", tags=["AI Railway Assistant"])
api_v1_router.include_router(coach.router, prefix="/coach", tags=["3D Coach & Berth Explorer"])
api_v1_router.include_router(voice.router, prefix="/voice", tags=["Voice Assistant"])
api_v1_router.include_router(assistance.router, prefix="/assistance", tags=["Passenger Assistance & Seat Dispute"])
