from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: str | None = None


class ToolTraceItem(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    status: str
    duration_ms: float
    result_summary: Any
    error: str | None = None


class ConversationMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    tool_traces: list[ToolTraceItem] | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    id: str
    title: str
    selected_restaurant_id: str | None = None
    selected_dish_id: str | None = None
    pending_confirmation_id: str | None = None
    active_budget_limit: float | None = None
    updated_at: datetime
    created_at: datetime


class ConversationDetailResponse(ConversationSummaryResponse):
    messages: list[ConversationMessageResponse] = Field(default_factory=list)
