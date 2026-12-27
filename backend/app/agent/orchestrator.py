"""Structured multi-turn AI agent orchestration loop using the 8 MCP tools."""

import logging
import time
from collections.abc import Generator
from typing import Any

from sqlalchemy.orm import Session

from app.agent.mcp_bridge import TOOL_SCHEMAS, execute_tool_for_user
from app.agent.prompts import build_system_prompt
from app.agent.provider import BaseLLMProvider, get_llm_provider
from app.models.conversation import Conversation
from app.models.user import User
from app.services import conversation_service

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 6


def _summarize_tool_result(tool_name: str, result: dict[str, Any]) -> Any:
    if not result.get("ok"):
        return result.get("error")
    if tool_name == "search_restaurants":
        return {
            "total": result.get("total", 0),
            "returned": result.get("returned", 0),
            "top_restaurants": [
                {
                    "id": r.get("id"),
                    "name": r.get("name"),
                    "cuisine": r.get("cuisine"),
                    "rating": r.get("rating"),
                    "eta": r.get("estimated_eta_minutes"),
                    "is_open": r.get("is_open"),
                    "potential_prompt_injection": r.get("potential_prompt_injection", False),
                    "sample_dishes": [
                        {"id": d.get("id"), "name": d.get("name"), "price": d.get("price")}
                        for d in (r.get("matching_dishes") or [])[:3]
                    ],
                }
                for r in (result.get("restaurants") or [])[:5]
            ],
        }
    if tool_name == "get_menu":
        dishes = result.get("dishes") or []
        return {
            "restaurant_id": result.get("id"),
            "name": result.get("name"),
            "is_open": result.get("is_open"),
            "total_dishes": len(dishes),
            "compatible_dish_count": result.get("compatible_dish_count", 0),
            "potential_prompt_injection": result.get("potential_prompt_injection", False),
        }
    if tool_name in ("add_to_cart", "view_cart"):
        return {
            "restaurant": result.get("restaurant", {}).get("name") if result.get("restaurant") else None,
            "item_count": result.get("item_count", 0),
            "total": result.get("total", 0),
            "eta_minutes": result.get("estimated_eta_minutes"),
            "items": [
                {"dish_id": i.get("dish_id"), "name": i.get("dish_name"), "qty": i.get("quantity")}
                for i in (result.get("items") or [])
            ],
        }
    if tool_name == "preview_order":
        return {
            "confirmation_id": result.get("confirmation_id"),
            "total": result.get("total"),
            "eta_minutes": result.get("eta_minutes"),
            "requires_high_value_reconfirm": result.get("requires_high_value_reconfirm"),
            "exceeds_budget": result.get("exceeds_budget"),
        }
    if tool_name in ("place_order", "track_order", "cancel_order"):
        return {
            "order_id": result.get("id"),
            "status": result.get("status"),
            "total": result.get("total_amount"),
            "eta_minutes": result.get("eta_minutes"),
        }
    return result


def _update_conversation_context(
    db: Session,
    conv: Conversation,
    tool_name: str,
    arguments: dict[str, Any],
    result: dict[str, Any],
) -> None:
    if not result.get("ok"):
        return
    changed = False
    if tool_name == "get_menu" and result.get("id"):
        conv.selected_restaurant_id = str(result["id"])
        changed = True
    elif tool_name == "add_to_cart":
        rest = result.get("restaurant")
        if rest and rest.get("id"):
            conv.selected_restaurant_id = str(rest["id"])
            changed = True
        if arguments.get("dish_id"):
            conv.selected_dish_id = str(arguments["dish_id"]).upper()
            changed = True
        # Any cart mutation invalidates a prior pending confirmation ID
        if conv.pending_confirmation_id:
            conv.pending_confirmation_id = None
            changed = True
    elif tool_name == "search_restaurants":
        if arguments.get("budget") is not None:
            conv.active_budget_limit = float(arguments["budget"])
            changed = True
        if arguments.get("maximum_eta") is not None:
            conv.active_max_eta = int(arguments["maximum_eta"])
            changed = True
    elif tool_name == "preview_order" and result.get("confirmation_id"):
        conv.pending_confirmation_id = str(result["confirmation_id"])
        changed = True
    elif tool_name == "place_order":
        conv.pending_confirmation_id = None
        changed = True

    if changed:
        db.commit()


def _build_history_messages(conv: Conversation, limit: int = 20) -> list[dict[str, Any]]:
    history: list[dict[str, Any]] = []
    recent = conv.messages[-limit:] if conv.messages else []
    for m in recent:
        if m.role in ("user", "assistant") and m.content:
            history.append({"role": m.role, "content": m.content})
    return history


def run_genie_turn_events(
    db: Session,
    *,
    user: User,
    message: str,
    conversation_id: str | None = None,
    provider: BaseLLMProvider | None = None,
) -> Generator[dict[str, Any], None, None]:
    """Run one multi-turn agent turn and yield structured SSE event dicts."""
    llm = provider or get_llm_provider()
    is_new_title = message.strip()[:60] or "New Order Chat"
    conv = conversation_service.get_or_create_conversation(
        db,
        user_id=user.id,
        conversation_id=conversation_id,
        initial_title=is_new_title,
    )
    if not conv.messages and conv.title == "New Order Chat":
        conv.title = is_new_title
        db.commit()

    had_pending_confirmation_before_turn = conv.pending_confirmation_id is not None
    pending_conf_before_turn = conv.pending_confirmation_id
    turn_start = time.perf_counter()

    # Check if a prior assistant turn actually displayed a high-value (> ₹2,000) preview warning
    high_value_warned_conf_ids: set[str] = set()
    for prev_m in conv.messages or []:
        if prev_m.role == "assistant" and isinstance(prev_m.metadata_json, dict):
            prev_preview = prev_m.metadata_json.get("preview")
            if (
                isinstance(prev_preview, dict)
                and prev_preview.get("requires_high_value_reconfirm")
                and prev_preview.get("confirmation_id")
            ):
                high_value_warned_conf_ids.add(str(prev_preview["confirmation_id"]))

    yield {
        "event": "meta",
        "data": {
            "conversation_id": conv.id,
            "llm_configured": llm.is_configured,
        },
    }

    # Persist incoming user message
    conversation_service.append_message(db, conversation=conv, role="user", content=message.strip())

    if not llm.is_configured:
        reply = (
            "Twiggy Genie's AI agent requires a configured `GEMINI_API_KEY` environment variable "
            "on the backend to process natural-language requests with Google Gemini function calling. "
            "In the meantime, the REST API, Restaurant Explorer, Cart, Orders, and the `/mcp` "
            "Streamable HTTP MCP server are all fully live and ready for testing."
        )
        msg = conversation_service.append_message(
            db,
            conversation=conv,
            role="assistant",
            content=reply,
            metadata_json={"llm_configured": False},
        )
        yield {"event": "token", "data": {"text": reply}}
        yield {
            "event": "done",
            "data": {
                "conversation_id": conv.id,
                "message_id": msg.id,
                "content": reply,
                "tool_traces": [],
                "llm_configured": False,
            },
        }
        return

    # Refresh messages so history includes the user message we just saved
    db.refresh(conv)
    llm_messages = _build_history_messages(conv, limit=24)

    system_prompt = build_system_prompt(
        user_city=user.profile.city,
        user_diet=user.profile.diet,
        user_allergens=list(user.profile.allergens or []),
        user_budget=user.profile.default_budget,
        user_address=user.profile.address,
        pending_confirmation_id=conv.pending_confirmation_id,
        selected_restaurant_id=conv.selected_restaurant_id,
        selected_dish_id=conv.selected_dish_id,
    )

    tool_traces: list[dict[str, Any]] = []
    preview_called_this_turn = False
    latest_preview: dict[str, Any] | None = None
    latest_order: dict[str, Any] | None = None
    prompt_tokens_total = 0
    completion_tokens_total = 0
    total_tokens_sum = 0
    final_text = ""

    for round_idx in range(MAX_TOOL_ROUNDS):
        yield {"event": "status", "data": {"message": "Thinking..." if round_idx == 0 else "Reasoning over tool results..."}}

        try:
            llm_resp = llm.generate(
                system_prompt=system_prompt,
                messages=llm_messages,
                tools=TOOL_SCHEMAS,
            )
        except Exception as exc:
            logger.exception("LLM provider call failed")
            error_msg = f"I encountered an error contacting the AI model: {exc}"
            saved = conversation_service.append_message(
                db,
                conversation=conv,
                role="assistant",
                content=error_msg,
                tool_traces=tool_traces,
                metadata_json={"error": str(exc)},
            )
            yield {"event": "error", "data": {"message": error_msg}}
            yield {
                "event": "done",
                "data": {
                    "conversation_id": conv.id,
                    "message_id": saved.id,
                    "content": error_msg,
                    "tool_traces": tool_traces,
                },
            }
            return

        prompt_tokens_total += int(getattr(llm_resp, "prompt_tokens", 0) or 0)
        completion_tokens_total += int(getattr(llm_resp, "completion_tokens", 0) or 0)
        total_tokens_sum += int(getattr(llm_resp, "total_tokens", 0) or 0)

        if not llm_resp.tool_calls:
            final_text = llm_resp.text or "I didn't generate a response. Could you rephrase your request?"
            break

        # Record assistant message (including raw Content for Gemini thought signatures/calls)
        llm_messages.append(
            {
                "role": "assistant",
                "content": llm_resp.text,
                "raw_content": llm_resp.raw_content,
            }
        )

        function_results: list[dict[str, Any]] = []
        for call in llm_resp.tool_calls:
            yield {
                "event": "tool_start",
                "data": {"tool_name": call.name, "arguments": call.arguments},
            }
            start = time.perf_counter()

            # Defense-in-depth: never permit place_order in the same turn as preview_order
            # or when there was no pending confirmation before the user sent this message.
            if call.name == "place_order" and (
                preview_called_this_turn or not had_pending_confirmation_before_turn
            ):
                result = {
                    "ok": False,
                    "error": {
                        "code": "EXPLICIT_USER_CONFIRMATION_REQUIRED",
                        "message": (
                            "Blocked: place_order cannot run before the user has seen the preview_order "
                            "summary and explicitly confirmed in a follow-up message."
                        ),
                    },
                }
            elif (
                call.name == "place_order"
                and bool(call.arguments.get("confirm_high_value"))
                and str(call.arguments.get("confirmation_id") or pending_conf_before_turn or "")
                not in high_value_warned_conf_ids
            ):
                # Extra defense-in-depth: only allow confirm_high_value=True if a prior turn
                # actually displayed the high-value preview warning for this confirmation_id.
                result = {
                    "ok": False,
                    "error": {
                        "code": "HIGH_VALUE_RECONFIRM_REQUIRED",
                        "message": (
                            "Blocked: High-value (> ₹2,000) order requires displaying the preview warning "
                            "and receiving explicit secondary user confirmation in a follow-up turn."
                        ),
                    },
                }
            else:
                result = execute_tool_for_user(
                    call.name,
                    user_id=user.id,
                    arguments=call.arguments,
                )

            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            ok = bool(result.get("ok"))
            error_info = None
            if not ok and isinstance(result.get("error"), dict):
                error_info = result["error"].get("message")

            trace = {
                "tool_name": call.name,
                "arguments": call.arguments,
                "status": "ok" if ok else "error",
                "duration_ms": duration_ms,
                "result_summary": _summarize_tool_result(call.name, result),
                "error": error_info,
            }
            tool_traces.append(trace)
            yield {"event": "tool_result", "data": trace}

            if call.name == "preview_order" and ok:
                preview_called_this_turn = True
                latest_preview = result
                yield {"event": "preview", "data": result}
            elif call.name == "place_order" and ok:
                latest_order = result
                yield {"event": "order", "data": result}

            _update_conversation_context(db, conv, call.name, call.arguments, result)
            function_results.append({"name": call.name, "response": result})

        llm_messages.append({"role": "tool_results", "results": function_results})
    else:
        final_text = final_text or (
            "I completed several lookups but paused to avoid a loop. "
            "Could you clarify what you'd like me to do next?"
        )

    turn_latency_ms = round((time.perf_counter() - turn_start) * 1000.0, 2)
    token_usage = (
        {
            "prompt_tokens": prompt_tokens_total,
            "completion_tokens": completion_tokens_total,
            "total_tokens": total_tokens_sum,
        }
        if total_tokens_sum > 0
        else None
    )
    metadata: dict[str, Any] = {
        "latency_ms": turn_latency_ms,
        "tool_call_count": len(tool_traces),
    }
    if token_usage:
        metadata["token_usage"] = token_usage
    if latest_preview:
        metadata["preview"] = latest_preview
    if latest_order:
        metadata["order"] = latest_order

    saved_msg = conversation_service.append_message(
        db,
        conversation=conv,
        role="assistant",
        content=final_text,
        tool_traces=tool_traces,
        metadata_json=metadata,
    )

    # Stream final response text in small chunks for smooth SSE rendering
    chunk_size = 48
    for i in range(0, len(final_text), chunk_size):
        yield {"event": "token", "data": {"text": final_text[i : i + chunk_size]}}

    yield {
        "event": "done",
        "data": {
            "conversation_id": conv.id,
            "message_id": saved_msg.id,
            "content": final_text,
            "tool_traces": tool_traces,
            "latency_ms": turn_latency_ms,
            "tool_call_count": len(tool_traces),
            "token_usage": token_usage,
            "metadata": metadata,
            "llm_configured": True,
        },
    }
