"""Typed business-logic handlers for the EXACTLY 8 Twiggy Genie MCP tools.

All handlers derive user identity strictly from the authenticated user_id
(never from tool arguments) and reuse the same commerce services as the REST API.
"""

from typing import Any

from app.core.constants import CROSS_CONTAMINATION_DISCLAIMER, UNTRUSTED_DATA_NOTICE
from app.core.exceptions import TwiggyError, ValidationError
from app.database.session import SessionLocal
from app.services import auth_service, cart_service, catalog_service, order_service
from app.services.safety import fence_untrusted_text, normalize_allergens

MCP_TOOL_NAMES: tuple[str, ...] = (
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
)


def _error_payload(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, TwiggyError):
        return {
            "ok": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        }
    return {
        "ok": False,
        "error": {
            "code": "INTERNAL_ERROR",
            "message": str(exc),
        },
    }


def tool_search_restaurants(
    *,
    user_id: str,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    budget: float | None = None,
    allergens: list[str] | None = None,
    minimum_rating: float | None = None,
    maximum_eta: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    price_band: int | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            resp = catalog_service.search_restaurants(
                db,
                user=user,
                city=city,
                cuisine=cuisine,
                diet=diet,
                budget=budget,
                allergens=allergens,
                minimum_rating=minimum_rating,
                maximum_eta=maximum_eta,
                min_spice=min_spice,
                max_spice=max_spice,
                price_band=price_band,
                query=query,
                limit=15,
                max_dishes_per_restaurant=5,
            )
            items = []
            for r in resp.items:
                d = r.model_dump()
                # Fence untrusted restaurant description text for LLM safety
                d["description"] = fence_untrusted_text(r.description)
                items.append(d)
            effective_excluded = normalize_allergens(
                list(user.profile.allergens or []) + list(allergens or [])
            )
            return {
                "ok": True,
                "total": resp.total,
                "returned": len(items),
                "effective_city": city or user.profile.city,
                "effective_diet": diet or user.profile.diet,
                "excluded_allergens": sorted(effective_excluded),
                "used_default_city_coords": resp.used_default_city_coords,
                "location_note": resp.location_note,
                "data_trust_notice": UNTRUSTED_DATA_NOTICE,
                "cross_contamination_disclaimer": CROSS_CONTAMINATION_DISCLAIMER,
                "restaurants": items,
            }
    except Exception as exc:
        return _error_payload(exc)


def tool_get_menu(*, user_id: str, restaurant_id: str) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            resp = catalog_service.get_restaurant_menu(
                db,
                restaurant_id=restaurant_id,
                user=user,
                only_compatible=False,
            )
            data = resp.model_dump()
            data["description"] = fence_untrusted_text(resp.description)
            return {"ok": True, **data}
    except Exception as exc:
        return _error_payload(exc)


def tool_add_to_cart(
    *,
    user_id: str,
    dish_id: str,
    quantity: int,
    mode: str = "increment",
    clear_previous_restaurant: bool = False,
) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            cart = cart_service.add_item_to_cart(
                db,
                user=user,
                dish_id=dish_id,
                quantity=quantity,
                mode=mode if mode in ("increment", "set") else "increment",
                clear_previous_restaurant=clear_previous_restaurant,
            )
            return {"ok": True, **cart.model_dump()}
    except Exception as exc:
        return _error_payload(exc)


def tool_view_cart(*, user_id: str) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            cart = cart_service.build_cart_response(db, user)
            return {"ok": True, **cart.model_dump()}
    except Exception as exc:
        return _error_payload(exc)


def tool_preview_order(*, user_id: str) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            preview = order_service.preview_order(db, user=user)
            data = preview.model_dump(mode="json")
            return {"ok": True, **data}
    except Exception as exc:
        return _error_payload(exc)


def tool_place_order(
    *,
    user_id: str,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            order = order_service.place_order(
                db,
                user=user,
                confirmation_id=confirmation_id,
                confirm_high_value=confirm_high_value,
            )
            data = order.model_dump(mode="json")
            return {"ok": True, **data}
    except Exception as exc:
        return _error_payload(exc)


def tool_track_order(*, user_id: str, order_id: str) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            order = order_service.get_order(db, user=user, order_id=order_id)
            data = order.model_dump(mode="json")
            return {"ok": True, **data}
    except Exception as exc:
        return _error_payload(exc)


def tool_cancel_order(*, user_id: str, order_id: str) -> dict[str, Any]:
    try:
        with SessionLocal() as db:
            user = auth_service.get_user_with_profile(db, user_id)
            order = order_service.cancel_order(db, user=user, order_id=order_id)
            data = order.model_dump(mode="json")
            return {"ok": True, **data}
    except Exception as exc:
        return _error_payload(exc)


def dispatch_mcp_tool(tool_name: str, *, user_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch one of the 8 MCP tools with verified user_id injected externally."""
    safe_args = dict(arguments or {})
    # Never allow a model/caller to spoof user_id
    safe_args.pop("user_id", None)

    if tool_name == "search_restaurants":
        return tool_search_restaurants(
            user_id=user_id,
            city=safe_args.get("city"),
            cuisine=safe_args.get("cuisine"),
            diet=safe_args.get("diet"),
            budget=safe_args.get("budget"),
            allergens=safe_args.get("allergens"),
            minimum_rating=safe_args.get("minimum_rating"),
            maximum_eta=safe_args.get("maximum_eta"),
            min_spice=safe_args.get("min_spice"),
            max_spice=safe_args.get("max_spice"),
            price_band=safe_args.get("price_band"),
            query=safe_args.get("query"),
        )
    if tool_name == "get_menu":
        return tool_get_menu(user_id=user_id, restaurant_id=str(safe_args.get("restaurant_id", "")))
    if tool_name == "add_to_cart":
        raw_qty = safe_args.get("quantity", 1)
        if isinstance(raw_qty, bool):
            return _error_payload(ValidationError("Quantity must be an integer."))
        try:
            qty = int(raw_qty)
        except (TypeError, ValueError):
            return _error_payload(ValidationError(f"Invalid quantity '{raw_qty}'. Must be a positive integer."))
        return tool_add_to_cart(
            user_id=user_id,
            dish_id=str(safe_args.get("dish_id", "")),
            quantity=qty,
            mode=str(safe_args.get("mode", "increment")),
            clear_previous_restaurant=bool(safe_args.get("clear_previous_restaurant", False)),
        )
    if tool_name == "view_cart":
        return tool_view_cart(user_id=user_id)
    if tool_name == "preview_order":
        return tool_preview_order(user_id=user_id)
    if tool_name == "place_order":
        return tool_place_order(
            user_id=user_id,
            confirmation_id=str(safe_args.get("confirmation_id", "")),
            confirm_high_value=bool(safe_args.get("confirm_high_value", False)),
        )
    if tool_name == "track_order":
        return tool_track_order(user_id=user_id, order_id=str(safe_args.get("order_id", "")))
    if tool_name == "cancel_order":
        return tool_cancel_order(user_id=user_id, order_id=str(safe_args.get("order_id", "")))

    return {
        "ok": False,
        "error": {"code": "UNKNOWN_TOOL", "message": f"Tool '{tool_name}' is not registered."},
    }
