from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(..., description="'user', 'assistant', 'system'")
    content: str


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Passenger question or query")
    conversation_history: List[ChatMessage] = Field(default_factory=list)
    journey_id: Optional[str] = None
    language_code: str = Field(default="en")


class AssistantChatResponse(BaseModel):
    response: str
    model_used: str
    tools_called: List[str] = Field(default_factory=list)
    verified_facts_used: Dict[str, Any] = Field(default_factory=dict)
    timestamp_utc: str
