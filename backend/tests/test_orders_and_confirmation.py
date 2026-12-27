from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.models.commerce import OrderConfirmation


def test_preview_required_and_single_use_and_expiry(client, make_eval_user):
    u = make_eval_user(diet="nonveg", budget=1000)

    # Cannot place without preview confirmation
    bad = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": "FAKE-123"})
    assert bad.status_code == 409

    # Add D0001 and preview
    assert client.post("/api/cart/items", headers=u["headers"], json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    prev = client.post("/api/orders/preview", headers=u["headers"]).json()
    cid = prev["confirmation_id"]
    assert prev["status"] == "PREVIEW_ONLY"

    # Cart still has item (preview is NOT an order)
    assert client.get("/api/cart", headers=u["headers"]).json()["item_count"] == 1
    assert client.get("/api/orders", headers=u["headers"]).json()["total"] == 0

    # Mutating cart invalidates old confirmation_id
    assert client.post("/api/cart/items", headers=u["headers"], json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    stale = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid})
    assert stale.status_code == 409

    # Fresh preview -> expire it -> rejected
    prev2 = client.post("/api/orders/preview", headers=u["headers"]).json()
    cid2 = prev2["confirmation_id"]
    with SessionLocal() as db:
        row = db.get(OrderConfirmation, cid2)
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    expired = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid2})
    assert expired.status_code == 409

    # Fresh preview -> place once succeeds, replay rejected
    prev3 = client.post("/api/orders/preview", headers=u["headers"]).json()
    cid3 = prev3["confirmation_id"]
    ok = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid3})
    assert ok.status_code == 201
    replay = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid3})
    assert replay.status_code == 409


def test_high_value_order_requires_double_confirmation(client, make_eval_user):
    u = make_eval_user(diet="veg", budget=500)
    # D0001 is ₹343 -> quantity 8 = ₹2744 (> ₹2000)
    add = client.post("/api/cart/items", headers=u["headers"], json={"dish_id": "D0001", "quantity": 8})
    assert add.status_code == 200
    assert add.json()["total"] > 2000

    prev = client.post("/api/orders/preview", headers=u["headers"]).json()
    assert prev["requires_high_value_reconfirm"] is True
    assert prev["exceeds_budget"] is True
    cid = prev["confirmation_id"]

    # Blocked without confirm_high_value=true
    blocked = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid, "confirm_high_value": False})
    assert blocked.status_code == 422
    assert blocked.json()["error"]["code"] == "HIGH_VALUE_RECONFIRM_REQUIRED"

    # Succeeds once explicitly re-confirmed
    ok = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid, "confirm_high_value": True})
    assert ok.status_code == 201


def test_order_lifecycle_and_cancellation_rules(client, make_eval_user):
    u = make_eval_user(diet="nonveg")
    client.post("/api/cart/items", headers=u["headers"], json={"dish_id": "D0001", "quantity": 1})
    cid = client.post("/api/orders/preview", headers=u["headers"]).json()["confirmation_id"]
    order_id = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid}).json()["id"]

    expected_sequence = ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    for st in expected_sequence:
        adv = client.post(f"/api/orders/{order_id}/advance", headers=u["headers"])
        assert adv.status_code == 200
        assert adv.json()["status"] == st
        if st in ("PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"):
            # Cannot cancel once preparing or later
            c_fail = client.post(f"/api/orders/{order_id}/cancel", headers=u["headers"])
            assert c_fail.status_code == 409

    # Advancing past DELIVERED rejected
    assert client.post(f"/api/orders/{order_id}/advance", headers=u["headers"]).status_code == 409

    # Second order cancelled while PLACED succeeds
    client.post("/api/cart/items", headers=u["headers"], json={"dish_id": "D0001", "quantity": 1})
    cid2 = client.post("/api/orders/preview", headers=u["headers"]).json()["confirmation_id"]
    order_id2 = client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid2}).json()["id"]
    cancelled = client.post(f"/api/orders/{order_id2}/cancel", headers=u["headers"])
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"


def test_atomic_confirmation_prevents_concurrent_double_order(client, make_eval_user):
    u = make_eval_user(diet="nonveg")
    client.post("/api/cart/items", headers=u["headers"], json={"dish_id": "D0001", "quantity": 1})
    cid = client.post("/api/orders/preview", headers=u["headers"]).json()["confirmation_id"]

    def _try_place():
        return client.post("/api/orders", headers=u["headers"], json={"confirmation_id": cid}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _try_place(), range(2)))

    assert results.count(201) == 1
    assert results.count(409) == 1
