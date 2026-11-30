from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class VoiceInterpretRequest(BaseModel):
    spoken_text: str = Field(..., min_length=1, description="Transcribed voice text")
    language_code: str = Field(default="en", description="Language code (e.g. 'en', 'hi')")
    current_journey_id: Optional[str] = None


class VoiceAction(BaseModel):
    action_type: str = Field(..., description="'CALL_CONFIRMATION', 'NAVIGATE', 'DISPLAY_INFO', 'ESCALATE'")
    target: str = Field(..., description="Action payload, e.g. 'tel:139', 'SEAT_DISPUTE_SCREEN'")
    requires_user_confirmation: bool = True
    confirmation_prompt: Optional[str] = None


class VoiceInterpretResponse(BaseModel):
    detected_intent: str = Field(..., description="e.g. 'EMERGENCY_DISPATCH', 'SEAT_OCCUPATION_DISPUTE', 'TRAIN_SEARCH'")
    is_deterministic_safety_intent: bool = Field(..., description="True if processed via deterministic safety engine without LLM")
    spoken_response: str = Field(..., description="Localized response for Text-To-Speech")
    display_title: str
    display_message: str
    action: Optional[VoiceAction] = None
    data_payload: Optional[Dict[str, Any]] = None
