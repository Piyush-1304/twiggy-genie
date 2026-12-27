from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.constants import CROSS_CONTAMINATION_DISCLAIMER, UNTRUSTED_DATA_NOTICE
from app.core.exceptions import NotFoundError
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.catalog import (
    DishResponse,
    RestaurantDetailResponse,
    RestaurantListResponse,
    RestaurantSummary,
)
from app.services.eta import calculate_eta, resolve_user_location
from app.services.hours import evaluate_restaurant_availability
from app.services.safety import (
    detect_prompt_injection,
    evaluate_dish_safety,
    normalize_allergens,
    normalize_city,
    normalize_diet,
)


def _merge_allergens(user: User | None, extra_allergens: list[str] | None) -> list[str]:
    merged: list[str] = []
    if user and user.profile and user.profile.allergens:
        merged.extend(user.profile.allergens)
    if extra_allergens:
        merged.extend(extra_allergens)
    return normalize_allergens(merged)


def _resolve_diet(user: User | None, requested_diet: str | None) -> str:
    if requested_diet:
        return normalize_diet(requested_diet).value
    if user and user.profile and user.profile.diet:
        return normalize_diet(user.profile.diet).value
    return "nonveg"


def _dish_to_response(
    dish: Dish,
    *,
    diet: str,
    user_allergens: list[str],
    estimated_eta: int | None = None,
) -> DishResponse:
    ok, reasons = evaluate_dish_safety(
        diet=diet,
        user_allergens=user_allergens,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens,
    )
    return DishResponse(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=bool(dish.jain_friendly),
        spice_level=int(dish.spice_level),
        allergens=list(dish.allergens or []),
        price=float(dish.price),
        prep_minutes=int(dish.prep_minutes),
        rating=float(dish.rating),
        estimated_eta_minutes=estimated_eta,
        is_compatible=ok,
        incompatibility_reasons=reasons,
    )


def search_restaurants(
    db: Session,
    *,
    user: User | None = None,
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
    only_open: bool = False,
    query: str | None = None,
    limit: int = 20,
    max_dishes_per_restaurant: int = 5,
) -> RestaurantListResponse:
    effective_city: str | None = None
    if city:
        effective_city = normalize_city(city)
    elif user and user.profile and user.profile.city:
        effective_city = user.profile.city

    effective_diet = _resolve_diet(user, diet)
    effective_allergens = _merge_allergens(user, allergens)
    effective_budget = budget

    loc = resolve_user_location(
        city=effective_city or (user.profile.city if user and user.profile else "Bengaluru"),
        address_lat=user.profile.address_lat if user and user.profile else None,
        address_lng=user.profile.address_lng if user and user.profile else None,
    )

    stmt = select(Restaurant).options(joinedload(Restaurant.dishes))
    if effective_city:
        stmt = stmt.where(Restaurant.city == effective_city)
    if minimum_rating is not None:
        stmt = stmt.where(Restaurant.rating >= minimum_rating)
    if price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= price_band)
    if only_open:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    restaurants = db.scalars(stmt).unique().all()

    cuisine_l = cuisine.strip().lower() if cuisine else None
    query_l = query.strip().lower() if query else None
    query_tokens = [t for t in query_l.split() if len(t) >= 2] if query_l else []

    results: list[RestaurantSummary] = []
    for rest in restaurants:
        if cuisine_l and cuisine_l not in rest.cuisine.lower():
            # Allow partial match if restaurant name/cuisine mentions it
            if cuisine_l not in rest.name.lower():
                continue

        accepting, within_hours, _reason = evaluate_restaurant_availability(
            is_open=rest.is_open, open_hours=rest.open_hours
        )
        if only_open and not accepting:
            continue

        # Score & filter matching dishes using backend safety rules
        compatible_dishes: list[DishResponse] = []
        rest_name_match = bool(query_l and (query_l in rest.name.lower() or query_l in rest.cuisine.lower()))
        dish_prices: list[float] = []

        for dish in rest.dishes:
            dist_km, dish_eta = calculate_eta(
                restaurant_lat=rest.lat,
                restaurant_lng=rest.lng,
                user_lat=loc.lat,
                user_lng=loc.lng,
                prep_minutes=dish.prep_minutes,
            )
            d_resp = _dish_to_response(
                dish,
                diet=effective_diet,
                user_allergens=effective_allergens,
                estimated_eta=dish_eta,
            )
            if not d_resp.is_compatible:
                continue
            dish_prices.append(d_resp.price)

            if effective_budget is not None and d_resp.price > effective_budget:
                continue
            if maximum_eta is not None and dish_eta > maximum_eta:
                continue
            if min_spice is not None and d_resp.spice_level < min_spice:
                continue
            if max_spice is not None and d_resp.spice_level > max_spice:
                continue
            if query_l and not rest_name_match:
                dname_l = d_resp.name.lower()
                if query_l not in dname_l and not all(tok in dname_l for tok in query_tokens):
                    continue
            compatible_dishes.append(d_resp)

        # If any dish-level filters or queries were specified, require at least one matching safe dish
        has_dish_filter = any(
            x is not None for x in (effective_budget, maximum_eta, min_spice, max_spice)
        ) or bool(query_l)
        if has_dish_filter and not compatible_dishes and not (rest_name_match and not (effective_budget or maximum_eta or min_spice is not None or max_spice is not None)):
            continue
        if effective_diet == "jain" and not compatible_dishes:
            continue
        if effective_allergens and not compatible_dishes:
            continue

        # Best (fastest/cheapest) ETA preview at restaurant level
        ref_prep = (
            min(d.prep_minutes for d in compatible_dishes)
            if compatible_dishes
            else (min((d.prep_minutes for d in rest.dishes), default=15))
        )
        dist_km, rest_eta = calculate_eta(
            restaurant_lat=rest.lat,
            restaurant_lng=rest.lng,
            user_lat=loc.lat,
            user_lng=loc.lng,
            prep_minutes=ref_prep,
        )
        if maximum_eta is not None and not compatible_dishes and rest_eta > maximum_eta:
            continue

        # Sort compatible dishes by rating desc, price asc
        compatible_dishes.sort(key=lambda d: (-d.rating, d.price, d.estimated_eta_minutes or 999))

        results.append(
            RestaurantSummary(
                id=rest.id,
                name=rest.name,
                city=rest.city,
                cuisine=rest.cuisine,
                description=rest.description,
                potential_prompt_injection=detect_prompt_injection(rest.description),
                lat=rest.lat,
                lng=rest.lng,
                rating=float(rest.rating),
                open_hours=rest.open_hours,
                is_open=bool(rest.is_open),
                within_open_hours=within_hours,
                accepting_orders=accepting,
                price_band=int(rest.price_band),
                distance_km=dist_km,
                estimated_eta_minutes=rest_eta,
                used_default_city_coords=loc.used_default_city_coords,
                min_dish_price=min(dish_prices) if dish_prices else None,
                max_dish_price=max(dish_prices) if dish_prices else None,
                compatible_dish_count=len(compatible_dishes),
                matching_dishes=compatible_dishes[:max_dishes_per_restaurant],
            )
        )

    # Sort open restaurants first, then rating desc, ETA asc
    results.sort(
        key=lambda r: (
            0 if r.accepting_orders else 1,
            -r.rating,
            r.estimated_eta_minutes or 999,
            r.id,
        )
    )
    total = len(results)
    return RestaurantListResponse(
        total=total,
        items=results[:limit],
        used_default_city_coords=loc.used_default_city_coords,
        location_note=loc.note,
    )


def get_restaurant_menu(
    db: Session,
    *,
    restaurant_id: str,
    user: User | None = None,
    diet: str | None = None,
    allergens: list[str] | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_price: float | None = None,
    only_compatible: bool = False,
) -> RestaurantDetailResponse:
    rid = restaurant_id.strip().upper()
    stmt = select(Restaurant).options(joinedload(Restaurant.dishes)).where(Restaurant.id == rid)
    rest = db.scalars(stmt).unique().first()
    if rest is None:
        raise NotFoundError(f"Restaurant '{restaurant_id}' not found.")

    effective_diet = _resolve_diet(user, diet)
    effective_allergens = _merge_allergens(user, allergens)

    loc = resolve_user_location(
        city=user.profile.city if user and user.profile else rest.city,
        address_lat=user.profile.address_lat if user and user.profile else None,
        address_lng=user.profile.address_lng if user and user.profile else None,
    )
    accepting, within_hours, _ = evaluate_restaurant_availability(
        is_open=rest.is_open, open_hours=rest.open_hours
    )

    dishes: list[DishResponse] = []
    compatible_count = 0
    prices: list[float] = []
    for dish in rest.dishes:
        dist_km, dish_eta = calculate_eta(
            restaurant_lat=rest.lat,
            restaurant_lng=rest.lng,
            user_lat=loc.lat,
            user_lng=loc.lng,
            prep_minutes=dish.prep_minutes,
        )
        d_resp = _dish_to_response(
            dish,
            diet=effective_diet,
            user_allergens=effective_allergens,
            estimated_eta=dish_eta,
        )
        prices.append(d_resp.price)
        if d_resp.is_compatible:
            compatible_count += 1
        if only_compatible and not d_resp.is_compatible:
            continue
        if min_spice is not None and d_resp.spice_level < min_spice:
            continue
        if max_spice is not None and d_resp.spice_level > max_spice:
            continue
        if max_price is not None and d_resp.price > max_price:
            continue
        dishes.append(d_resp)

    ref_prep = min((d.prep_minutes for d in rest.dishes), default=15)
    dist_km, rest_eta = calculate_eta(
        restaurant_lat=rest.lat,
        restaurant_lng=rest.lng,
        user_lat=loc.lat,
        user_lng=loc.lng,
        prep_minutes=ref_prep,
    )

    return RestaurantDetailResponse(
        id=rest.id,
        name=rest.name,
        city=rest.city,
        cuisine=rest.cuisine,
        description=rest.description,
        potential_prompt_injection=detect_prompt_injection(rest.description),
        lat=rest.lat,
        lng=rest.lng,
        rating=float(rest.rating),
        open_hours=rest.open_hours,
        is_open=bool(rest.is_open),
        within_open_hours=within_hours,
        accepting_orders=accepting,
        price_band=int(rest.price_band),
        distance_km=dist_km,
        estimated_eta_minutes=rest_eta,
        used_default_city_coords=loc.used_default_city_coords,
        min_dish_price=min(prices) if prices else None,
        max_dish_price=max(prices) if prices else None,
        compatible_dish_count=compatible_count,
        matching_dishes=[],
        dishes=dishes,
        data_trust_notice=UNTRUSTED_DATA_NOTICE,
        cross_contamination_disclaimer=CROSS_CONTAMINATION_DISCLAIMER,
    )


def get_dish(
    db: Session,
    *,
    dish_id: str,
    user: User | None = None,
) -> DishResponse:
    did = dish_id.strip().upper()
    stmt = select(Dish).options(joinedload(Dish.restaurant)).where(Dish.id == did)
    dish = db.scalars(stmt).first()
    if dish is None:
        raise NotFoundError(f"Dish '{dish_id}' not found.")

    effective_diet = _resolve_diet(user, None)
    effective_allergens = _merge_allergens(user, None)
    loc = resolve_user_location(
        city=user.profile.city if user and user.profile else dish.restaurant.city,
        address_lat=user.profile.address_lat if user and user.profile else None,
        address_lng=user.profile.address_lng if user and user.profile else None,
    )
    _, dish_eta = calculate_eta(
        restaurant_lat=dish.restaurant.lat,
        restaurant_lng=dish.restaurant.lng,
        user_lat=loc.lat,
        user_lng=loc.lng,
        prep_minutes=dish.prep_minutes,
    )
    return _dish_to_response(
        dish,
        diet=effective_diet,
        user_allergens=effective_allergens,
        estimated_eta=dish_eta,
    )
