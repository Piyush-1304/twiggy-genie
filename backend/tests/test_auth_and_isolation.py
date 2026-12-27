import uuid


def test_register_login_and_profile_update(client):
    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Priya Nair",
            "email": email,
            "password": "securepassword123",
            "city": "Mumbai",
            "diet": "jain",
            "allergens": ["peanuts", "Tree Nuts"],
            "address": "Bandra West, Mumbai",
            "default_budget": 450,
        },
    )
    assert reg.status_code == 201, reg.text
    reg_data = reg.json()
    assert reg_data["user"]["profile"]["diet"] == "jain"
    assert sorted(reg_data["user"]["profile"]["allergens"]) == ["peanut", "tree_nut"]

    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "securepassword123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert bad_login.status_code == 401

    # Profile update
    upd = client.put(
        "/api/profile",
        headers=headers,
        json={"city": "Pune", "diet": "veg", "allergens": ["dairy"], "default_budget": 600},
    )
    assert upd.status_code == 200
    prof = upd.json()["profile"]
    assert prof["city"] == "Pune"
    assert prof["diet"] == "veg"
    assert prof["allergens"] == ["dairy"]
    assert prof["default_budget"] == 600


def test_eval_token_creates_isolated_users_for_all_diets(client, make_eval_user):
    seen_ids = set()
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        u = make_eval_user(diet=diet, allergens=["peanut"], city="Bengaluru", budget=500)
        assert u["token"]
        assert u["user_id"] not in seen_ids
        seen_ids.add(u["user_id"])

        prof = client.get("/api/profile", headers=u["headers"])
        assert prof.status_code == 200
        assert prof.json()["profile"]["diet"] == diet
        assert prof.json()["profile"]["allergens"] == ["peanut"]


def test_eval_token_validates_inputs(client):
    r1 = client.post("/api/eval/token", json={"diet": "carnivore", "city": "Bengaluru"})
    assert r1.status_code == 422
    r2 = client.post("/api/eval/token", json={"diet": "veg", "city": "Atlantis"})
    assert r2.status_code == 422


def test_cross_user_cart_and_order_isolation(client, make_eval_user):
    u1 = make_eval_user(diet="nonveg", city="Bengaluru", budget=1000)
    u2 = make_eval_user(diet="nonveg", city="Bengaluru", budget=1000)

    # User 1 adds D0001 (from R001, open)
    add = client.post("/api/cart/items", headers=u1["headers"], json={"dish_id": "D0001", "quantity": 1})
    assert add.status_code == 200
    cart1 = add.json()
    assert cart1["item_count"] == 1

    # User 2's cart must still be empty
    cart2 = client.get("/api/cart", headers=u2["headers"]).json()
    assert cart2["item_count"] == 0

    # User 1 previews and places order
    prev = client.post("/api/orders/preview", headers=u1["headers"]).json()
    conf_id = prev["confirmation_id"]

    # User 2 CANNOT use User 1's confirmation ID
    steal = client.post("/api/orders", headers=u2["headers"], json={"confirmation_id": conf_id})
    assert steal.status_code == 403

    # User 1 places order legitimately
    placed = client.post("/api/orders", headers=u1["headers"], json={"confirmation_id": conf_id})
    assert placed.status_code == 201
    order_id = placed.json()["id"]

    # User 2 CANNOT track or cancel User 1's order
    assert client.get(f"/api/orders/{order_id}", headers=u2["headers"]).status_code == 403
    assert client.post(f"/api/orders/{order_id}/cancel", headers=u2["headers"]).status_code == 403
    assert client.post(f"/api/orders/{order_id}/advance", headers=u2["headers"]).status_code == 403
