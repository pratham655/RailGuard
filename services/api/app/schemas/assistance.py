from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class SeatDisputeType(str, Enum):
    OCCUPIED_RESERVED_BERTH = "OCCUPIED_RESERVED_BERTH"
    REFUSAL_TO_VACATE = "REFUSAL_TO_VACATE"
    UNAUTHORIZED_COACH_OCCUPANT = "UNAUTHORIZED_COACH_OCCUPANT"
    PASSENGER_THREAT_OR_HARASSMENT = "PASSENGER_THREAT_OR_HARASSMENT"
    OTHER_COACH_DISPUTE = "OTHER_COACH_DISPUTE"


class SeatDisputeRequest(BaseModel):
    train_number: str = Field(..., min_length=3)
    journey_date: str
    coach: str = Field(..., min_length=1, description="e.g. 'B4'")
    berth: str = Field(..., min_length=1, description="e.g. '34'")
    dispute_type: SeatDisputeType
    pnr: Optional[str] = None
    current_station_or_location: Optional[str] = None
    description: str = Field(..., min_length=3)


class AssistanceRoadmap(BaseModel):
    reference_id: str
    dispute_type: SeatDisputeType
    safety_directive: str
    immediate_actions: List[str]
    railmadad_helpline: str = "139"
    security_emergency: str = "112"
    railmadad_portal_url: str = "https://railmadad.indianrailways.gov.in"
    tte_assistance_advice: str
    created_at_utc: str
