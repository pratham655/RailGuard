from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(..., description="'user', 'assistant', 'system'")
    content: str


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Passenger question or query")
    conversation_history: List[ChatMessage] = Field(default_factory=list)
    journey_id: Optional[str] = None
    language_code: str = Field(default="en", max_length=10)


class AssistantChatResponse(BaseModel):
    response: str
    model_used: str
    provider_id: str = "railguard_verified_grounding_engine"
    used_external_llm: bool = False
    used_local_llm: bool = False
    fallback_reason: Optional[str] = None
    tools_called: List[str] = Field(default_factory=list)
    verified_facts_used: Dict[str, Any] = Field(default_factory=dict)
    timestamp_utc: str
