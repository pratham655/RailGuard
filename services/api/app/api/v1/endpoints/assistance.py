import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.schemas.assistance import AssistanceRoadmap, SeatDisputeRequest, SeatDisputeType

router = APIRouter()


def get_current_user_id(x_passenger_id: Optional[str] = Header(None)) -> str:
    return x_passenger_id.strip() if x_passenger_id and x_passenger_id.strip() else "passenger_default"


@router.post(
    "/seat-dispute",
    response_model=AssistanceRoadmap,
    status_code=status.HTTP_201_CREATED,
    summary="Register unauthorized seat or berth dispute",
    description="Logs dispute details and provides immediate safety guidance and official escalation channels.",
)
async def report_seat_dispute(
    payload: SeatDisputeRequest,
    user_id: str = Depends(get_current_user_id),
) -> AssistanceRoadmap:
    ref_id = f"DISP-{uuid.uuid4().hex[:8].upper()}"
    now_utc = datetime.now(timezone.utc).isoformat()

    actions = [
        f"Verify your allocated coach ({payload.coach}) and berth ({payload.berth}) against your official PNR ticket.",
        "Locate the Travelling Ticket Examiner (TTE) in your coach or adjacent coaches.",
        "Dial Indian Railways RailMadad Helpline at 139 for immediate onboard staff intervention.",
        "Submit an official complaint on the RailMadad Portal with your PNR reference.",
    ]

    if payload.dispute_type == SeatDisputeType.PASSENGER_THREAT_OR_HARASSMENT:
        actions.insert(0, "IMMEDIATE DANGER: Move to a safe area and dial National Emergency Police at 112.")

    safety_directive = (
        "CRITICAL SAFETY DIRECTIVE: Do not physically confront or engage in aggressive verbal arguments with any individual. "
        "Allow authorized railway staff (TTE or RPF) to inspect tickets and enforce seat reservations."
    )

    advice = (
        f"Present your confirmed ticket for Coach {payload.coach}, Berth {payload.berth} to the TTE. "
        "Under Indian Railway rules, TTEs carry the authority to inspect identity and re-allot or clear occupied accommodation."
    )

    return AssistanceRoadmap(
        reference_id=ref_id,
        dispute_type=payload.dispute_type,
        safety_directive=safety_directive,
        immediate_actions=actions,
        railmadad_helpline="139",
        security_emergency="112",
        railmadad_portal_url="https://railmadad.indianrailways.gov.in",
        tte_assistance_advice=advice,
        created_at_utc=now_utc,
    )
