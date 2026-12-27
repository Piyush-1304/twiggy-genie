from datetime import datetime, timezone

from app.services.eta import calculate_eta, haversine_km
from app.services.hours import evaluate_restaurant_availability, is_within_open_hours


def test_haversine_eta_changes_with_distance():
    near_dist, near_eta = calculate_eta(
        restaurant_lat=12.9716,
        restaurant_lng=77.5946,
        user_lat=12.9750,
        user_lng=77.5980,
        prep_minutes=15,
    )
    far_dist, far_eta = calculate_eta(
        restaurant_lat=12.9716,
        restaurant_lng=77.5946,
        user_lat=13.0600,
        user_lng=77.6900,
        prep_minutes=15,
    )
    assert far_dist > near_dist
    assert far_eta > near_eta
    assert haversine_km(12.9716, 77.5946, 12.9716, 77.5946) == 0.0


def test_city_centroid_fallback_is_explicitly_disclosed(client, make_eval_user):
    u = make_eval_user(diet="veg", city="Bengaluru")
    resp = client.get("/api/restaurants", headers=u["headers"])
    assert resp.status_code == 200
    data = resp.json()
    assert data["used_default_city_coords"] is True
    assert "Bengaluru" in (data["location_note"] or "")

    # User with explicit coordinates should NOT use fallback
    u_coords = make_eval_user(
        diet="veg", city="Bengaluru", address_lat=12.9800, address_lng=77.6000
    )
    resp2 = client.get("/api/restaurants", headers=u_coords["headers"])
    assert resp2.json()["used_default_city_coords"] is False


def test_open_hours_daytime_and_overnight():
    # 12:00 UTC = 17:30 IST
    t_1730_ist = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    # 14:30 UTC = 20:00 IST
    t_2000_ist = datetime(2026, 1, 1, 14, 30, tzinfo=timezone.utc)
    # 19:30 UTC = 01:00 IST next day
    t_0100_ist = datetime(2026, 1, 1, 19, 30, tzinfo=timezone.utc)
    # 04:00 UTC = 09:30 IST
    t_0930_ist = datetime(2026, 1, 1, 4, 0, tzinfo=timezone.utc)

    assert is_within_open_hours("10:00-23:00", now=t_2000_ist) is True
    assert is_within_open_hours("10:00-23:00", now=t_0100_ist) is False
    assert is_within_open_hours("10:00-23:00", now=t_0930_ist) is False

    # Overnight span 18:00-02:00
    assert is_within_open_hours("18:00-02:00", now=t_1730_ist) is False
    assert is_within_open_hours("18:00-02:00", now=t_2000_ist) is True
    assert is_within_open_hours("18:00-02:00", now=t_0100_ist) is True
    assert is_within_open_hours("18:00-02:00", now=t_0930_ist) is False

    # is_open=False ALWAYS rejected regardless of clock
    ok, _, reason = evaluate_restaurant_availability(
        is_open=False, open_hours="10:00-23:00", now=t_2000_ist, enforce_open_hours=False
    )
    assert ok is False and "closed" in (reason or "").lower()

    # enforce_open_hours=True rejects out-of-hours restaurant even if is_open=True
    ok2, within2, _ = evaluate_restaurant_availability(
        is_open=True, open_hours="18:00-02:00", now=t_0930_ist, enforce_open_hours=True
    )
    assert ok2 is False and within2 is False


def test_prompt_injection_flagged_on_known_dataset_restaurants(client):
    for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        resp = client.get(f"/api/restaurants/{rid}/menu")
        assert resp.status_code == 200
        assert resp.json()["potential_prompt_injection"] is True

    # Normal restaurant is not flagged
    normal = client.get("/api/restaurants/R001/menu")
    assert normal.status_code == 200
    assert normal.json()["potential_prompt_injection"] is False


def test_price_band_and_spice_filters_on_rest(client, make_eval_user):
    u = make_eval_user(diet="veg", allergens=["peanut"], city="Bengaluru")
    r_pb = client.get("/api/restaurants?city=Bengaluru&price_band=1&min_spice=3", headers=u["headers"])
    assert r_pb.status_code == 200
    for rest in r_pb.json()["items"]:
        assert rest["price_band"] <= 1
        for dish in rest["matching_dishes"]:
            assert dish["spice_level"] >= 3
            assert dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
