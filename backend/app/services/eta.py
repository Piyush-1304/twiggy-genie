import math
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.constants import CITY_DEFAULT_COORDS


@dataclass(frozen=True)
class DeliveryLocation:
    lat: float
    lng: float
    used_default_city_coords: bool
    note: str | None


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance between two lat/lng coordinates in kilometres."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return earth_radius_km * c


def resolve_user_location(
    *,
    city: str,
    address_lat: float | None,
    address_lng: float | None,
) -> DeliveryLocation:
    """Return user delivery coordinates or a documented deterministic city-level test location."""
    if address_lat is not None and address_lng is not None:
        return DeliveryLocation(
            lat=float(address_lat),
            lng=float(address_lng),
            used_default_city_coords=False,
            note=None,
        )
    default_lat, default_lng = CITY_DEFAULT_COORDS.get(city, CITY_DEFAULT_COORDS["Bengaluru"])
    return DeliveryLocation(
        lat=default_lat,
        lng=default_lng,
        used_default_city_coords=True,
        note=(
            f"Using deterministic city-center coordinates for {city} "
            f"({default_lat:.4f}, {default_lng:.4f}) because no exact address coordinates are saved."
        ),
    )


def calculate_travel_minutes(distance_km: float) -> int:
    """Compute travel time from distance using configurable urban delivery speed & traffic factor."""
    settings = get_settings()
    speed_kmh = max(1.0, settings.travel_speed_kmh)
    raw_minutes = (max(0.0, distance_km) / speed_kmh) * 60.0 * settings.traffic_multiplier
    return max(2, math.ceil(raw_minutes))


def calculate_eta(
    *,
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float,
    user_lng: float,
    prep_minutes: int,
) -> tuple[float, int]:
    """Return (distance_km, total_eta_minutes) where ETA = prep_minutes + buffer + travel_time."""
    settings = get_settings()
    distance = haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng)
    travel_min = calculate_travel_minutes(distance)
    total_eta = max(1, int(prep_minutes)) + settings.prep_buffer_minutes + travel_min
    return round(distance, 2), int(total_eta)
