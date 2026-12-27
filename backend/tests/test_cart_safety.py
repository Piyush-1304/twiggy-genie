from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.catalog import Dish, Restaurant


def _find_dish(**filters) -> Dish:
    with SessionLocal() as db:
        stmt = select(Dish).join(Restaurant).where(Restaurant.is_open.is_(True))
        if "veg_type" in filters:
            stmt = stmt.where(Dish.veg_type == filters["veg_type"])
        if "jain_friendly" in filters:
            stmt = stmt.where(Dish.jain_friendly.is_(filters["jain_friendly"]))
        dishes = db.scalars(stmt).all()
        for d in dishes:
            if "has_allergen" in filters and filters["has_allergen"] not in (d.allergens or []):
                continue
            if "no_allergen" in filters and filters["no_allergen"] in (d.allergens or []):
                continue
            return d
    raise AssertionError(f"No dish found for filters: {filters}")


def test_diet_enforcement_in_cart(client, make_eval_user):
    nonveg_dish = _find_dish(veg_type="nonveg")
    egg_dish = _find_dish(veg_type="egg")
    non_jain_veg = _find_dish(veg_type="veg", jain_friendly=False)
    jain_dish = _find_dish(veg_type="veg", jain_friendly=True)

    # Veg rejects egg and nonveg
    veg_user = make_eval_user(diet="veg")
    assert (
        client.post("/api/cart/items", headers=veg_user["headers"], json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code
        == 422
    )
    assert (
        client.post("/api/cart/items", headers=veg_user["headers"], json={"dish_id": egg_dish.id, "quantity": 1}).status_code
        == 422
    )
    assert (
        client.post("/api/cart/items", headers=veg_user["headers"], json={"dish_id": non_jain_veg.id, "quantity": 1}).status_code
        == 200
    )

    # Jain rejects non-jain veg, accepts jain
    jain_user = make_eval_user(diet="jain")
    assert (
        client.post("/api/cart/items", headers=jain_user["headers"], json={"dish_id": non_jain_veg.id, "quantity": 1}).status_code
        == 422
    )
    assert (
        client.post("/api/cart/items", headers=jain_user["headers"], json={"dish_id": jain_dish.id, "quantity": 1}).status_code
        == 200
    )

    # Eggetarian allows egg, rejects nonveg
    egg_user = make_eval_user(diet="eggetarian")
    assert (
        client.post("/api/cart/items", headers=egg_user["headers"], json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code
        == 422
    )
    assert (
        client.post("/api/cart/items", headers=egg_user["headers"], json={"dish_id": egg_dish.id, "quantity": 1}).status_code
        == 200
    )


def test_allergen_enforcement_case_insensitive_and_implicit_egg(client, make_eval_user):
    peanut_dish = _find_dish(has_allergen="peanut")
    shellfish_dish = _find_dish(has_allergen="shellfish")
    egg_dish = _find_dish(veg_type="egg")

    u_peanut = make_eval_user(diet="nonveg", allergens=["Peanuts"])
    assert (
        client.post("/api/cart/items", headers=u_peanut["headers"], json={"dish_id": peanut_dish.id, "quantity": 1}).status_code
        == 422
    )

    u_shellfish = make_eval_user(diet="nonveg", allergens=["prawns"])
    assert (
        client.post("/api/cart/items", headers=u_shellfish["headers"], json={"dish_id": shellfish_dish.id, "quantity": 1}).status_code
        == 422
    )

    u_egg_allergy = make_eval_user(diet="nonveg", allergens=["EGG"])
    assert (
        client.post("/api/cart/items", headers=u_egg_allergy["headers"], json={"dish_id": egg_dish.id, "quantity": 1}).status_code
        == 422
    )


def test_closed_restaurants_reject_cart_additions(client, make_eval_user):
    u = make_eval_user(diet="nonveg")
    closed_ids = ["R013", "R026", "R039", "R052", "R065", "R078", "R091", "R104", "R117"]
    with SessionLocal() as db:
        for rid in closed_ids:
            closed_rest = db.get(Restaurant, rid)
            assert closed_rest is not None and closed_rest.is_open is False
            dish = db.scalars(select(Dish).where(Dish.restaurant_id == rid)).first()
            assert dish is not None
            resp = client.post("/api/cart/items", headers=u["headers"], json={"dish_id": dish.id, "quantity": 1})
            assert resp.status_code == 409, f"{rid} unexpectedly allowed cart add"
            assert resp.json()["error"]["code"] == "RESTAURANT_CLOSED"


def test_mixed_restaurant_conflict_and_replacement(client, make_eval_user):
    u = make_eval_user(diet="nonveg")
    with SessionLocal() as db:
        d1 = db.scalars(select(Dish).where(Dish.restaurant_id == "R001")).first()
        d2 = db.scalars(select(Dish).where(Dish.restaurant_id == "R002")).first()
    assert d1 and d2

    assert client.post("/api/cart/items", headers=u["headers"], json={"dish_id": d1.id, "quantity": 1}).status_code == 200
    conflict = client.post("/api/cart/items", headers=u["headers"], json={"dish_id": d2.id, "quantity": 1})
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "MIXED_RESTAURANT_CART"

    replaced = client.post(
        "/api/cart/items",
        headers=u["headers"],
        json={"dish_id": d2.id, "quantity": 1, "clear_previous_restaurant": True},
    )
    assert replaced.status_code == 200
    assert replaced.json()["restaurant"]["id"] == "R002"
    assert replaced.json()["item_count"] == 1
