import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.constants import CROSS_CONTAMINATION_DISCLAIMER
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    RestaurantClosedError,
    SafetyViolationError,
    ValidationError,
)
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem
from app.models.user import User
from app.schemas.cart import CartItemResponse, CartResponse, CartRestaurantInfo
from app.services.eta import calculate_eta, resolve_user_location
from app.services.hours import evaluate_restaurant_availability
from app.services.safety import assert_dish_safe, evaluate_dish_safety


def get_or_create_cart(db: Session, user_id: str, *, refresh: bool = False) -> Cart:
    stmt = (
        select(Cart)
        .options(
            joinedload(Cart.restaurant),
            joinedload(Cart.items).joinedload(CartItem.dish),
        )
        .where(Cart.user_id == user_id)
    )
    if refresh:
        stmt = stmt.execution_options(populate_existing=True)
    cart = db.scalars(stmt).unique().first()
    if cart is None:
        cart = Cart(id=str(uuid.uuid4()), user_id=user_id)
        db.add(cart)
        db.commit()
        cart = db.scalars(stmt.execution_options(populate_existing=True)).unique().first()
    return cart  # type: ignore[return-value]


def build_cart_response(db: Session, user: User, cart: Cart | None = None) -> CartResponse:
    if cart is None:
        cart = get_or_create_cart(db, user.id)

    profile = user.profile
    items_resp: list[CartItemResponse] = []
    warnings: list[str] = []
    subtotal = 0.0
    total_qty = 0
    max_prep = 0

    for item in cart.items:
        dish = item.dish
        live_price = float(dish.price)
        snapshot = float(item.unit_price_snapshot)
        price_changed = abs(live_price - snapshot) > 1e-6
        if price_changed:
            warnings.append(
                f"Price for '{dish.name}' ({dish.id}) changed from ₹{snapshot:.0f} to ₹{live_price:.0f}."
            )
        safe, reasons = evaluate_dish_safety(
            diet=profile.diet,
            user_allergens=profile.allergens,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            dish_allergens=dish.allergens,
        )
        if not safe:
            warnings.append(f"Safety alert for '{dish.name}' ({dish.id}): {' '.join(reasons)}")

        line_total = round(live_price * item.quantity, 2)
        subtotal = round(subtotal + line_total, 2)
        total_qty += item.quantity
        max_prep = max(max_prep, int(dish.prep_minutes))

        items_resp.append(
            CartItemResponse(
                id=item.id,
                dish_id=dish.id,
                dish_name=dish.name,
                restaurant_id=dish.restaurant_id,
                veg_type=dish.veg_type,
                jain_friendly=bool(dish.jain_friendly),
                spice_level=int(dish.spice_level),
                allergens=list(dish.allergens or []),
                quantity=item.quantity,
                unit_price=live_price,
                price_snapshot=snapshot,
                price_changed=price_changed,
                line_total=line_total,
                prep_minutes=int(dish.prep_minutes),
            )
        )

    rest_info: CartRestaurantInfo | None = None
    distance_km: float | None = None
    eta_minutes: int | None = None
    used_default = False
    location_note: str | None = None

    if cart.restaurant is not None and items_resp:
        rest = cart.restaurant
        accepting, within_hours, closed_reason = evaluate_restaurant_availability(
            is_open=rest.is_open, open_hours=rest.open_hours
        )
        if not accepting and closed_reason:
            warnings.append(closed_reason)

        rest_info = CartRestaurantInfo(
            id=rest.id,
            name=rest.name,
            city=rest.city,
            cuisine=rest.cuisine,
            is_open=bool(rest.is_open),
            open_hours=rest.open_hours,
            within_open_hours=within_hours,
            accepting_orders=accepting,
            rating=float(rest.rating),
        )
        loc = resolve_user_location(
            city=profile.city,
            address_lat=profile.address_lat,
            address_lng=profile.address_lng,
        )
        used_default = loc.used_default_city_coords
        location_note = loc.note
        distance_km, eta_minutes = calculate_eta(
            restaurant_lat=rest.lat,
            restaurant_lng=rest.lng,
            user_lat=loc.lat,
            user_lng=loc.lng,
            prep_minutes=max_prep,
        )

    return CartResponse(
        cart_id=cart.id,
        user_id=user.id,
        restaurant=rest_info,
        items=items_resp,
        item_count=total_qty,
        subtotal=subtotal,
        total=subtotal,
        distance_km=distance_km,
        estimated_eta_minutes=eta_minutes,
        used_default_city_coords=used_default,
        location_note=location_note,
        warnings=warnings,
        cross_contamination_disclaimer=CROSS_CONTAMINATION_DISCLAIMER,
    )


def add_item_to_cart(
    db: Session,
    *,
    user: User,
    dish_id: str,
    quantity: int,
    mode: str = "increment",
    clear_previous_restaurant: bool = False,
) -> CartResponse:
    settings = get_settings()
    if quantity <= 0:
        raise ValidationError("Quantity must be a positive integer.")
    if quantity > settings.max_item_quantity:
        raise ValidationError(f"Quantity cannot exceed {settings.max_item_quantity} per item.")

    did = dish_id.strip().upper()
    dish = db.scalars(
        select(Dish).options(joinedload(Dish.restaurant)).where(Dish.id == did)
    ).first()
    if dish is None:
        raise NotFoundError(f"Dish '{dish_id}' not found.")

    restaurant: Restaurant = dish.restaurant
    accepting, _, closed_reason = evaluate_restaurant_availability(
        is_open=restaurant.is_open, open_hours=restaurant.open_hours
    )
    if not accepting:
        raise RestaurantClosedError(
            f"Cannot add '{dish.name}' because {restaurant.name} ({restaurant.id}) is closed. "
            f"{closed_reason or ''}".strip()
        )

    # Mandatory backend safety checks (diet + allergens)
    assert_dish_safe(
        dish_id=dish.id,
        dish_name=dish.name,
        diet=user.profile.diet,
        user_allergens=user.profile.allergens,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens,
    )

    cart = get_or_create_cart(db, user.id)

    # Enforce single-restaurant cart rule
    if cart.items and cart.restaurant_id and cart.restaurant_id != restaurant.id:
        if not clear_previous_restaurant:
            existing_rest_name = cart.restaurant.name if cart.restaurant else cart.restaurant_id
            raise ConflictError(
                f"Your cart currently has items from {existing_rest_name} ({cart.restaurant_id}). "
                "Please clear your cart or confirm replacing it before adding items from a different restaurant.",
                code="MIXED_RESTAURANT_CART",
            )
        for existing_item in list(cart.items):
            db.delete(existing_item)
        cart.items.clear()
        db.flush()

    cart.restaurant_id = restaurant.id
    existing = next((it for it in cart.items if it.dish_id == dish.id), None)

    if existing is not None:
        new_qty = quantity if mode == "set" else existing.quantity + quantity
        if new_qty > settings.max_item_quantity:
            raise SafetyViolationError(
                f"Total quantity for '{dish.name}' cannot exceed {settings.max_item_quantity}.",
                code="QUANTITY_LIMIT_EXCEEDED",
            )
        existing.quantity = new_qty
        existing.unit_price_snapshot = float(dish.price)
    else:
        if len(cart.items) >= settings.max_cart_items:
            raise ValidationError(f"Cart cannot contain more than {settings.max_cart_items} distinct dishes.")
        db.add(
            CartItem(
                id=str(uuid.uuid4()),
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price_snapshot=float(dish.price),
            )
        )

    db.commit()
    refreshed = get_or_create_cart(db, user.id, refresh=True)
    return build_cart_response(db, user, refreshed)


def update_cart_item_quantity(
    db: Session,
    *,
    user: User,
    item_id: str,
    quantity: int,
) -> CartResponse:
    settings = get_settings()
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero. Use DELETE to remove an item.")
    if quantity > settings.max_item_quantity:
        raise ValidationError(f"Quantity cannot exceed {settings.max_item_quantity}.")

    cart = get_or_create_cart(db, user.id)
    target = next((it for it in cart.items if it.id == item_id or it.dish_id == item_id.upper()), None)
    if target is None:
        raise NotFoundError(f"Cart item '{item_id}' not found in your cart.")

    # Re-validate safety & restaurant availability on every quantity update
    restaurant = db.get(Restaurant, target.dish.restaurant_id)
    if restaurant is None:
        raise NotFoundError("Restaurant no longer exists.")
    accepting, _, closed_reason = evaluate_restaurant_availability(
        is_open=restaurant.is_open, open_hours=restaurant.open_hours
    )
    if not accepting:
        raise RestaurantClosedError(closed_reason or "Restaurant is closed.")

    assert_dish_safe(
        dish_id=target.dish.id,
        dish_name=target.dish.name,
        diet=user.profile.diet,
        user_allergens=user.profile.allergens,
        veg_type=target.dish.veg_type,
        jain_friendly=target.dish.jain_friendly,
        dish_allergens=target.dish.allergens,
    )

    target.quantity = quantity
    target.unit_price_snapshot = float(target.dish.price)
    db.commit()
    refreshed = get_or_create_cart(db, user.id, refresh=True)
    return build_cart_response(db, user, refreshed)


def remove_cart_item(db: Session, *, user: User, item_id: str) -> CartResponse:
    cart = get_or_create_cart(db, user.id)
    target = next((it for it in cart.items if it.id == item_id or it.dish_id == item_id.upper()), None)
    if target is None:
        raise NotFoundError(f"Cart item '{item_id}' not found in your cart.")

    db.delete(target)
    db.flush()
    if len(cart.items) <= 1:
        cart.restaurant_id = None
    db.commit()
    refreshed = get_or_create_cart(db, user.id, refresh=True)
    return build_cart_response(db, user, refreshed)


def clear_cart(db: Session, *, user: User) -> CartResponse:
    cart = get_or_create_cart(db, user.id)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    db.commit()
    refreshed = get_or_create_cart(db, user.id, refresh=True)
    return build_cart_response(db, user, refreshed)
