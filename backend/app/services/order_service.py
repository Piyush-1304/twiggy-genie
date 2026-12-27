import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.constants import (
    CANCELLABLE_STATUSES,
    CROSS_CONTAMINATION_DISCLAIMER,
    ORDER_LIFECYCLE,
    OrderStatus,
)
from app.core.exceptions import (
    AuthorizationError,
    ConfirmationError,
    ConflictError,
    NotFoundError,
    RestaurantClosedError,
    SafetyViolationError,
    ValidationError,
)
from app.models.catalog import Restaurant
from app.models.commerce import CartItem, Order, OrderConfirmation, OrderItem
from app.models.user import User
from app.schemas.cart import CartItemResponse, CartRestaurantInfo
from app.schemas.order import (
    OrderItemResponse,
    OrderListResponse,
    OrderPreviewResponse,
    OrderResponse,
    OrderStatusEvent,
)
from app.services.cart_service import build_cart_response, get_or_create_cart
from app.services.eta import calculate_eta, resolve_user_location
from app.services.hours import evaluate_restaurant_availability
from app.services.safety import assert_dish_safe


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _compute_cart_hash(restaurant_id: str, items: list[CartItemResponse]) -> str:
    canonical = {
        "restaurant_id": restaurant_id,
        "items": sorted(
            [
                {
                    "dish_id": it.dish_id,
                    "quantity": int(it.quantity),
                    "unit_price": round(float(it.unit_price), 2),
                }
                for it in items
            ],
            key=lambda x: x["dish_id"],
        ),
    }
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _next_status(current: str) -> str | None:
    try:
        cur = OrderStatus(current)
    except ValueError:
        return None
    if cur == OrderStatus.CANCELLED:
        return None
    idx = ORDER_LIFECYCLE.index(cur)
    if idx + 1 < len(ORDER_LIFECYCLE):
        return ORDER_LIFECYCLE[idx + 1].value
    return None


def _apply_auto_advance_if_enabled(db: Session, order: Order) -> None:
    """Optionally advance orders deterministically based on elapsed seconds when configured."""
    settings = get_settings()
    interval = settings.order_auto_advance_seconds
    if interval <= 0:
        return
    if order.status in (OrderStatus.DELIVERED.value, OrderStatus.CANCELLED.value):
        return

    elapsed = (_utcnow() - _as_utc(order.placed_at)).total_seconds()
    target_idx = min(int(elapsed // interval), len(ORDER_LIFECYCLE) - 1)
    try:
        current_idx = ORDER_LIFECYCLE.index(OrderStatus(order.status))
    except ValueError:
        return

    if target_idx <= current_idx:
        return

    history = list(order.status_history or [])
    for idx in range(current_idx + 1, target_idx + 1):
        st = ORDER_LIFECYCLE[idx].value
        ts = (_as_utc(order.placed_at) + timedelta(seconds=idx * interval)).isoformat()
        history.append({"status": st, "at": ts, "note": "Simulated automatic lifecycle progression."})
    order.status = ORDER_LIFECYCLE[target_idx].value
    order.status_history = history
    db.commit()
    db.refresh(order)


def _to_order_response(order: Order) -> OrderResponse:
    status_enum = OrderStatus(order.status)
    return OrderResponse(
        id=order.id,
        user_id=order.user_id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name if order.restaurant else order.restaurant_id,
        restaurant_city=order.restaurant.city if order.restaurant else order.delivery_city,
        confirmation_id=order.confirmation_id,
        status=order.status,
        subtotal_amount=float(order.subtotal_amount),
        total_amount=float(order.total_amount),
        eta_minutes=int(order.eta_minutes),
        distance_km=float(order.distance_km),
        delivery_address=order.delivery_address,
        delivery_city=order.delivery_city,
        used_default_city_coords=bool(order.used_default_city_coords),
        can_cancel=status_enum in CANCELLABLE_STATUSES,
        next_status=_next_status(order.status),
        items=[
            OrderItemResponse(
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                quantity=int(it.quantity),
                unit_price=float(it.unit_price),
                line_total=float(it.line_total),
                veg_type=it.veg_type,
                jain_friendly=bool(it.jain_friendly),
                allergens=list(it.allergens or []),
            )
            for it in order.items
        ],
        status_history=[OrderStatusEvent(**ev) for ev in (order.status_history or [])],
        placed_at=_as_utc(order.placed_at),
        updated_at=_as_utc(order.updated_at),
        cancelled_at=_as_utc(order.cancelled_at) if order.cancelled_at else None,
        cross_contamination_disclaimer=CROSS_CONTAMINATION_DISCLAIMER,
    )


def preview_order(db: Session, *, user: User) -> OrderPreviewResponse:
    """Validate cart & safety rules and issue a short-lived single-use confirmation_id. Does NOT place an order."""
    settings = get_settings()
    cart = get_or_create_cart(db, user.id, refresh=True)
    if not cart.items or not cart.restaurant_id:
        raise ValidationError("Your cart is empty. Add at least one dish before previewing an order.")

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if restaurant is None:
        raise NotFoundError("The restaurant in your cart no longer exists.")

    accepting, within_hours, closed_reason = evaluate_restaurant_availability(
        is_open=restaurant.is_open, open_hours=restaurant.open_hours
    )
    if not accepting:
        raise RestaurantClosedError(
            f"Cannot preview order: {restaurant.name} ({restaurant.id}) is closed. "
            f"{closed_reason or ''}".strip()
        )

    # Re-validate every item against authenticated user's diet and allergens
    for ci in cart.items:
        assert_dish_safe(
            dish_id=ci.dish.id,
            dish_name=ci.dish.name,
            diet=user.profile.diet,
            user_allergens=user.profile.allergens,
            veg_type=ci.dish.veg_type,
            jain_friendly=ci.dish.jain_friendly,
            dish_allergens=ci.dish.allergens,
        )

    cart_view = build_cart_response(db, user, cart)
    assert cart_view.restaurant is not None
    assert cart_view.distance_km is not None
    assert cart_view.estimated_eta_minutes is not None

    total = round(float(cart_view.total), 2)
    budget = float(user.profile.default_budget) if user.profile.default_budget is not None else None
    exceeds_budget = budget is not None and total > budget
    overage = round(total - budget, 2) if exceeds_budget and budget is not None else 0.0

    threshold = float(settings.high_value_order_threshold)
    requires_high_value = total > threshold
    high_value_warning = (
        f"This order total is ₹{total:.0f}, which exceeds ₹{threshold:.0f}. "
        "Please ask the user to explicitly re-confirm before calling place_order with confirm_high_value=true."
        if requires_high_value
        else None
    )

    snapshot_hash = _compute_cart_hash(restaurant.id, cart_view.items)
    confirmation_id = f"CONF-{secrets.token_hex(8).upper()}"
    expires_at = _utcnow() + timedelta(minutes=settings.confirmation_ttl_minutes)

    conf = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        cart_snapshot_hash=snapshot_hash,
        items_snapshot=[it.model_dump() for it in cart_view.items],
        subtotal_amount=cart_view.subtotal,
        total_amount=total,
        eta_minutes=cart_view.estimated_eta_minutes,
        distance_km=cart_view.distance_km,
        requires_high_value_reconfirm=requires_high_value,
        expires_at=expires_at,
        consumed_at=None,
    )
    db.add(conf)
    db.commit()

    constraints_verified = [
        f"Diet '{user.profile.diet}' verified for all {len(cart_view.items)} line item(s).",
        (
            f"Excluded allergens verified: {', '.join(user.profile.allergens)}."
            if user.profile.allergens
            else "No profile allergen exclusions configured."
        ),
        f"Restaurant '{restaurant.name}' ({restaurant.id}) is open and accepting orders.",
        "Preview only — no order has been placed yet.",
    ]
    if exceeds_budget and budget is not None:
        constraints_verified.append(
            f"WARNING: Order total ₹{total:.0f} exceeds profile budget ₹{budget:.0f} by ₹{overage:.0f}."
        )

    return OrderPreviewResponse(
        confirmation_id=confirmation_id,
        expires_at=expires_at,
        restaurant=cart_view.restaurant,
        items=cart_view.items,
        subtotal=cart_view.subtotal,
        total=total,
        distance_km=cart_view.distance_km,
        eta_minutes=cart_view.estimated_eta_minutes,
        delivery_address=user.profile.address or f"{user.profile.city} (default test address)",
        delivery_city=user.profile.city,
        used_default_city_coords=cart_view.used_default_city_coords,
        location_note=cart_view.location_note,
        budget=budget,
        exceeds_budget=exceeds_budget,
        overage_amount=overage,
        requires_high_value_reconfirm=requires_high_value,
        high_value_threshold=threshold,
        high_value_warning=high_value_warning,
        constraints_verified=constraints_verified,
        cross_contamination_disclaimer=CROSS_CONTAMINATION_DISCLAIMER,
        status="PREVIEW_ONLY",
        message=(
            f"Your order total is ₹{total:.0f}. Estimated delivery is {cart_view.estimated_eta_minutes} minutes. "
            "No order has been placed yet — explicit user confirmation is required."
        ),
    )


def place_order(
    db: Session,
    *,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> OrderResponse:
    """Atomically validate and consume confirmation_id, then create the Order."""
    settings = get_settings()
    cid = (confirmation_id or "").strip()
    if not cid:
        raise ConfirmationError("confirmation_id is required. Call preview_order first.")

    # Use SELECT ... FOR UPDATE on PostgreSQL; atomic conditional UPDATE protects both SQLite & PG.
    stmt = select(OrderConfirmation).where(OrderConfirmation.id == cid)
    if db.bind and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()

    conf = db.scalars(stmt).first()
    if conf is None:
        raise ConfirmationError("Invalid confirmation ID. Please call preview_order to get a valid confirmation.")
    if conf.user_id != user.id:
        raise AuthorizationError("Confirmation ID does not belong to the authenticated user.")
    if conf.consumed_at is not None:
        raise ConfirmationError("Confirmation ID has already been consumed.")

    now = _utcnow()
    if _as_utc(conf.expires_at) <= now:
        raise ConfirmationError("Confirmation ID has expired. Please call preview_order again.")

    # Re-read cart and validate against snapshot + live safety + restaurant status
    cart = get_or_create_cart(db, user.id, refresh=True)
    if not cart.items or not cart.restaurant_id:
        raise ValidationError("Your cart is empty.")
    if cart.restaurant_id != conf.restaurant_id:
        raise ConfirmationError("Cart restaurant changed since preview_order. Please preview again.")

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if restaurant is None:
        raise NotFoundError("Restaurant no longer exists.")

    accepting, _, closed_reason = evaluate_restaurant_availability(
        is_open=restaurant.is_open, open_hours=restaurant.open_hours
    )
    if not accepting:
        raise RestaurantClosedError(
            f"Order rejected: {restaurant.name} ({restaurant.id}) is closed. {closed_reason or ''}".strip()
        )

    for ci in cart.items:
        assert_dish_safe(
            dish_id=ci.dish.id,
            dish_name=ci.dish.name,
            diet=user.profile.diet,
            user_allergens=user.profile.allergens,
            veg_type=ci.dish.veg_type,
            jain_friendly=ci.dish.jain_friendly,
            dish_allergens=ci.dish.allergens,
        )

    cart_view = build_cart_response(db, user, cart)
    current_hash = _compute_cart_hash(restaurant.id, cart_view.items)
    current_total = round(float(cart_view.total), 2)

    if current_hash != conf.cart_snapshot_hash or abs(current_total - float(conf.total_amount)) > 0.01:
        raise ConfirmationError(
            "Your cart contents or prices changed since preview_order. Please call preview_order again."
        )

    # Enforce > ₹2,000 double-confirmation guardrail in backend logic
    threshold = float(settings.high_value_order_threshold)
    if current_total > threshold and not confirm_high_value:
        raise SafetyViolationError(
            f"Order total ₹{current_total:.0f} exceeds ₹{threshold:.0f}. "
            "Explicit secondary confirmation is required (confirm_high_value=true).",
            code="HIGH_VALUE_RECONFIRM_REQUIRED",
            details={"total": current_total, "threshold": threshold},
        )

    loc = resolve_user_location(
        city=user.profile.city,
        address_lat=user.profile.address_lat,
        address_lng=user.profile.address_lng,
    )
    max_prep = max(it.prep_minutes for it in cart_view.items)
    distance_km, eta_minutes = calculate_eta(
        restaurant_lat=restaurant.lat,
        restaurant_lng=restaurant.lng,
        user_lat=loc.lat,
        user_lng=loc.lng,
        prep_minutes=max_prep,
    )

    order_id = f"ORD-{secrets.token_hex(6).upper()}"

    # Atomic conditional UPDATE prevents duplicate orders under concurrent requests
    consume_result = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == cid,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.consumed_at.is_(None),
        )
        .values(consumed_at=now, order_id=order_id)
    )
    if consume_result.rowcount != 1:
        db.rollback()
        raise ConfirmationError("Confirmation ID was already consumed by another request.")

    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=cid,
        status=OrderStatus.PLACED.value,
        subtotal_amount=cart_view.subtotal,
        total_amount=current_total,
        eta_minutes=eta_minutes,
        distance_km=distance_km,
        delivery_address=user.profile.address or f"{user.profile.city} (default test address)",
        delivery_city=user.profile.city,
        used_default_city_coords=loc.used_default_city_coords,
        status_history=[
            {
                "status": OrderStatus.PLACED.value,
                "at": now.isoformat(),
                "note": f"Order confirmed via {cid}.",
            }
        ],
        placed_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()

    for it in cart_view.items:
        db.add(
            OrderItem(
                id=str(uuid.uuid4()),
                order_id=order.id,
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                quantity=it.quantity,
                unit_price=it.unit_price,
                line_total=it.line_total,
                veg_type=it.veg_type,
                jain_friendly=it.jain_friendly,
                allergens=it.allergens,
            )
        )

    # Clear cart atomically
    for ci in list(cart.items):
        db.delete(ci)
    cart.restaurant_id = None

    db.commit()

    return get_order(db, user=user, order_id=order.id)


def get_order(db: Session, *, user: User, order_id: str) -> OrderResponse:
    oid = order_id.strip().upper()
    stmt = (
        select(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items))
        .where(Order.id == oid)
    )
    order = db.scalars(stmt).unique().first()
    if order is None:
        raise NotFoundError(f"Order '{order_id}' not found.")
    if order.user_id != user.id:
        raise AuthorizationError("You do not have permission to access this order.")

    _apply_auto_advance_if_enabled(db, order)
    return _to_order_response(order)


def list_user_orders(db: Session, *, user: User) -> OrderListResponse:
    stmt = (
        select(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items))
        .where(Order.user_id == user.id)
        .order_by(Order.placed_at.desc())
    )
    orders = db.scalars(stmt).unique().all()
    for o in orders:
        _apply_auto_advance_if_enabled(db, o)
    return OrderListResponse(total=len(orders), items=[_to_order_response(o) for o in orders])


def cancel_order(db: Session, *, user: User, order_id: str) -> OrderResponse:
    oid = order_id.strip().upper()
    stmt = (
        select(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items))
        .where(Order.id == oid)
    )
    order = db.scalars(stmt).unique().first()
    if order is None:
        raise NotFoundError(f"Order '{order_id}' not found.")
    if order.user_id != user.id:
        raise AuthorizationError("You do not have permission to cancel this order.")

    _apply_auto_advance_if_enabled(db, order)
    current = OrderStatus(order.status)
    if current == OrderStatus.CANCELLED:
        raise ConflictError(f"Order '{order.id}' is already cancelled.")
    if current not in CANCELLABLE_STATUSES:
        raise ConflictError(
            f"Order '{order.id}' cannot be cancelled because it is already in '{order.status}' status."
        )

    now = _utcnow()
    history = list(order.status_history or [])
    history.append(
        {
            "status": OrderStatus.CANCELLED.value,
            "at": now.isoformat(),
            "note": "Cancelled by customer.",
        }
    )
    order.status = OrderStatus.CANCELLED.value
    order.cancelled_at = now
    order.updated_at = now
    order.status_history = history
    db.commit()
    db.refresh(order)
    return _to_order_response(order)


def advance_order_status(db: Session, *, user: User, order_id: str) -> OrderResponse:
    """Deterministic order lifecycle simulator: moves an order to its next state."""
    oid = order_id.strip().upper()
    stmt = (
        select(Order)
        .options(joinedload(Order.restaurant), joinedload(Order.items))
        .where(Order.id == oid)
    )
    order = db.scalars(stmt).unique().first()
    if order is None:
        raise NotFoundError(f"Order '{order_id}' not found.")
    if order.user_id != user.id:
        raise AuthorizationError("You do not have permission to update this order.")

    nxt = _next_status(order.status)
    if nxt is None:
        raise ConflictError(f"Order '{order.id}' is in terminal state '{order.status}' and cannot advance.")

    now = _utcnow()
    history = list(order.status_history or [])
    history.append(
        {
            "status": nxt,
            "at": now.isoformat(),
            "note": "Advanced via deterministic order simulator.",
        }
    )
    order.status = nxt
    order.updated_at = now
    order.status_history = history
    db.commit()
    db.refresh(order)
    return _to_order_response(order)
