import re
from typing import Optional
from fastapi import APIRouter, Depends, Header, status

from app.schemas.voice import VoiceAction, VoiceInterpretRequest, VoiceInterpretResponse

router = APIRouter()


def get_current_user_id(x_passenger_id: Optional[str] = Header(None)) -> str:
    return x_passenger_id.strip() if x_passenger_id and x_passenger_id.strip() else "passenger_default"


@router.post(
    "/interpret",
    response_model=VoiceInterpretResponse,
    status_code=status.HTTP_200_OK,
    summary="Interpret voice query with deterministic safety shortcuts",
    description="Processes passenger speech. Critical safety and emergency commands bypass LLM for immediate deterministic dispatch.",
)
async def interpret_voice_query(
    payload: VoiceInterpretRequest,
    user_id: str = Depends(get_current_user_id),
) -> VoiceInterpretResponse:
    text = payload.spoken_text.strip().lower()

    # 1. Deterministic Emergency & Police Shortcuts
    if any(k in text for k in ["emergency", "police", "help me", "danger", "threat", "attack", "unsafe", "मदद", "पुलिस"]):
        return VoiceInterpretResponse(
            detected_intent="EMERGENCY_DISPATCH",
            is_deterministic_safety_intent=True,
            spoken_response="Emergency assistance recognized. Would you like to call emergency helpline 112 or railway police 139?",
            display_title="🚨 Emergency Assistance Requested",
            display_message="Emergency intent detected. Select a verified helpline below to initiate an immediate call.",
            action=VoiceAction(
                action_type="CALL_CONFIRMATION",
                target="tel:112",
                requires_user_confirmation=True,
                confirmation_prompt="Confirm immediate call to National Emergency 112?",
            ),
            data_payload={"recommended_contacts": ["112", "139"]},
        )

    # 2. Deterministic Medical / Ambulance Shortcuts
    if any(k in text for k in ["medical", "doctor", "ambulance", "heart", "bleeding", "sick", "डॉक्टर", "दवा"]):
        return VoiceInterpretResponse(
            detected_intent="MEDICAL_EMERGENCY",
            is_deterministic_safety_intent=True,
            spoken_response="Medical assistance recognized. Would you like to connect with National Ambulance 102 or Railway Assistance 139?",
            display_title="🚑 Medical Emergency Assistance",
            display_message="Medical alert triggered. You can call Ambulance 102 or alert Onboard Staff via 139.",
            action=VoiceAction(
                action_type="CALL_CONFIRMATION",
                target="tel:102",
                requires_user_confirmation=True,
                confirmation_prompt="Confirm call to National Ambulance 102?",
            ),
            data_payload={"recommended_contacts": ["102", "139"]},
        )

    # 3. Deterministic Seat / Berth Occupation Shortcuts
    if any(k in text for k in ["seat occupied", "occupying my seat", "someone on my seat", "my berth", "vacate", "wrong coach", "seat dispute", "मेरी सीट"]):
        return VoiceInterpretResponse(
            detected_intent="SEAT_OCCUPATION_DISPUTE",
            is_deterministic_safety_intent=True,
            spoken_response="Seat dispute detected. Please do not confront anyone. We are opening the Seat Dispute Assistance workflow.",
            display_title="💺 Seat / Berth Occupation Assistance",
            display_message="Do not physically confront the person. You can verify your ticket, inform the TTE, or lodge a RailMadad ticket via 139.",
            action=VoiceAction(
                action_type="NAVIGATE",
                target="SEAT_DISPUTE_SCREEN",
                requires_user_confirmation=False,
            ),
            data_payload={"escalation_helpline": "139"},
        )

    # 4. Train Delay Inquiry
    if any(k in text for k in ["delay", "is train late", "running status", "late", "देरी"]):
        return VoiceInterpretResponse(
            detected_intent="TRAIN_DELAY_CHECK",
            is_deterministic_safety_intent=True,
            spoken_response="Your train 12951 is currently running with an estimated delay of 8 minutes.",
            display_title="⏱️ Train Running Status",
            display_message="Train 12951 • Delay: +8 minutes • Punctuality score: 92%",
            data_payload={"train_number": "12951", "delay_minutes": 8},
        )

    # 5. Destination Countdown Inquiry
    if any(k in text for k in ["how much time", "destination", "when will i reach", "arrival time", "कब पहुंचेगी"]):
        return VoiceInterpretResponse(
            detected_intent="DESTINATION_COUNTDOWN",
            is_deterministic_safety_intent=True,
            spoken_response="Estimated time remaining to your destination New Delhi is approximately 15 hours and 50 minutes.",
            display_title="📍 Destination Countdown",
            display_message="Destination: New Delhi (NDLS) • Expected: 08:32 Tomorrow",
            data_payload={"hours": 15, "minutes": 50},
        )

    # 6. Train Search Query Fallback
    train_num_match = re.search(r"\b\d{4,5}\b", text)
    if train_num_match or "train" in text or "गाड़ी" in text:
        num = train_num_match.group(0) if train_num_match else "12951"
        return VoiceInterpretResponse(
            detected_intent="TRAIN_SEARCH",
            is_deterministic_safety_intent=True,
            spoken_response=f"Found train schedule for {num}. Showing route timetable halts.",
            display_title=f"🚆 Train Search: {num}",
            display_message=f"Showing verified schedule halts for train {num}.",
            action=VoiceAction(
                action_type="NAVIGATE",
                target=f"TRAIN_DETAILS_{num}",
                requires_user_confirmation=False,
            ),
            data_payload={"train_number": num},
        )

    # General Conversational Response
    return VoiceInterpretResponse(
        detected_intent="GENERAL_INQUIRY",
        is_deterministic_safety_intent=False,
        spoken_response=f"I heard: '{payload.spoken_text}'. You can ask about train delays, station halts, destination countdown, or emergency assistance.",
        display_title="RailGuard Assistant",
        display_message="Speak commands like 'Is my train delayed?', 'How much time left?', or 'I need emergency help'.",
    )
