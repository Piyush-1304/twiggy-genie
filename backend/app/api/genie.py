import json
from collections.abc import Generator

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agent.orchestrator import run_genie_turn_events
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.agent import (
    ChatRequest,
    ConversationDetailResponse,
    ConversationSummaryResponse,
)
from app.services import conversation_service

router = APIRouter(prefix="/api/genie", tags=["Genie AI Agent"])


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


@router.post("/chat")
def chat_sse(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream Twiggy Genie agent responses and MCP tool traces via Server-Sent Events."""

    def event_stream() -> Generator[str, None, None]:
        for evt in run_genie_turn_events(
            db,
            user=user,
            message=payload.message,
            conversation_id=payload.conversation_id,
        ):
            yield _format_sse(evt["event"], evt["data"])

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/chat/sync")
def chat_sync(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Non-streaming convenience endpoint returning the completed agent turn JSON."""
    final_data: dict = {}
    for evt in run_genie_turn_events(
        db,
        user=user,
        message=payload.message,
        conversation_id=payload.conversation_id,
    ):
        if evt["event"] == "done":
            final_data = evt["data"]
    return final_data


@router.get("/conversations", response_model=list[ConversationSummaryResponse])
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return conversation_service.list_conversations(db, user_id=user.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return conversation_service.get_conversation_detail(
        db, user_id=user.id, conversation_id=conversation_id
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation_service.delete_conversation(db, user_id=user.id, conversation_id=conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
