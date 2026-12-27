import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AuthorizationError, NotFoundError
from app.models.conversation import Conversation, ConversationMessage
from app.schemas.agent import (
    ConversationDetailResponse,
    ConversationMessageResponse,
    ConversationSummaryResponse,
    ToolTraceItem,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_conversation(
    db: Session,
    *,
    user_id: str,
    conversation_id: str | None = None,
    initial_title: str = "New Order Chat",
) -> Conversation:
    if conversation_id:
        stmt = (
            select(Conversation)
            .options(joinedload(Conversation.messages))
            .where(Conversation.id == conversation_id)
        )
        conv = db.scalars(stmt).unique().first()
        if conv is None:
            raise NotFoundError(f"Conversation '{conversation_id}' not found.")
        if conv.user_id != user_id:
            raise AuthorizationError("You do not have access to this conversation.")
        return conv

    conv = Conversation(
        id=str(uuid.uuid4()),
        user_id=user_id,
        title=initial_title[:200],
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def list_conversations(db: Session, *, user_id: str) -> list[ConversationSummaryResponse]:
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
    )
    rows = db.scalars(stmt).all()
    return [
        ConversationSummaryResponse(
            id=c.id,
            title=c.title,
            selected_restaurant_id=c.selected_restaurant_id,
            selected_dish_id=c.selected_dish_id,
            pending_confirmation_id=c.pending_confirmation_id,
            active_budget_limit=c.active_budget_limit,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in rows
    ]


def get_conversation_detail(db: Session, *, user_id: str, conversation_id: str) -> ConversationDetailResponse:
    conv = get_or_create_conversation(db, user_id=user_id, conversation_id=conversation_id)
    messages = [
        ConversationMessageResponse(
            id=m.id,
            role=m.role,
            content=m.content,
            tool_traces=[ToolTraceItem(**t) for t in m.tool_traces] if m.tool_traces else None,
            metadata_json=m.metadata_json,
            created_at=m.created_at,
        )
        for m in conv.messages
    ]
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        selected_restaurant_id=conv.selected_restaurant_id,
        selected_dish_id=conv.selected_dish_id,
        pending_confirmation_id=conv.pending_confirmation_id,
        active_budget_limit=conv.active_budget_limit,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=messages,
    )


def append_message(
    db: Session,
    *,
    conversation: Conversation,
    role: str,
    content: str,
    tool_traces: list[dict] | None = None,
    metadata_json: dict | None = None,
) -> ConversationMessage:
    msg = ConversationMessage(
        id=str(uuid.uuid4()),
        conversation_id=conversation.id,
        role=role,
        content=content,
        tool_traces=tool_traces,
        metadata_json=metadata_json,
    )
    conversation.updated_at = _utcnow()
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def delete_conversation(db: Session, *, user_id: str, conversation_id: str) -> None:
    conv = get_or_create_conversation(db, user_id=user_id, conversation_id=conversation_id)
    db.delete(conv)
    db.commit()
