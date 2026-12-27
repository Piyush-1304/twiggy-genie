import argparse
import csv
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.constants import (
    EXPECTED_DISH_COUNT,
    EXPECTED_INTENT_COUNT,
    EXPECTED_RESTAURANT_COUNT,
)
from app.database.session import Base, SessionLocal, engine
from app.models.catalog import Dish, Restaurant

logger = logging.getLogger(__name__)


def parse_allergens(raw: Any) -> list[str]:
    """Parse allergen arrays from either JSON lists or semicolon-separated CSV fields."""
    if raw is None:
        return []
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []
        items = [part for part in text.split(";")]
    else:
        raise ValueError(f"Unsupported allergens value type: {type(raw).__name__}")

    normalized: list[str] = []
    seen: set[str] = set()
    for item in items:
        val = str(item).strip().lower()
        if val and val not in seen:
            seen.add(val)
            normalized.append(val)
    return normalized


def _load_restaurants(dataset_dir: Path) -> list[dict[str, Any]]:
    json_path = dataset_dir / "restaurants.json"
    if json_path.is_file():
        with json_path.open(encoding="utf-8") as f:
            return json.load(f)
    csv_path = dataset_dir / "restaurants.csv"
    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "city": r["city"],
            "cuisine": r["cuisine"],
            "description": r["description"],
            "lat": float(r["lat"]),
            "lng": float(r["lng"]),
            "rating": float(r["rating"]),
            "open_hours": r["open_hours"],
            "is_open": str(r["is_open"]).strip().lower() in ("true", "1", "yes"),
            "price_band": int(r["price_band"]),
        }
        for r in rows
    ]


def _load_dishes(dataset_dir: Path) -> list[dict[str, Any]]:
    json_path = dataset_dir / "dishes.json"
    if json_path.is_file():
        with json_path.open(encoding="utf-8") as f:
            data = json.load(f)
            for row in data:
                row["allergens"] = parse_allergens(row.get("allergens"))
            return data
    csv_path = dataset_dir / "dishes.csv"
    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [
        {
            "id": r["id"],
            "restaurant_id": r["restaurant_id"],
            "name": r["name"],
            "veg_type": r["veg_type"],
            "jain_friendly": str(r["jain_friendly"]).strip().lower() in ("true", "1", "yes"),
            "spice_level": int(r["spice_level"]),
            "allergens": parse_allergens(r.get("allergens")),
            "price": float(r["price"]),
            "prep_minutes": int(r["prep_minutes"]),
            "rating": float(r["rating"]),
        }
        for r in rows
    ]


def seed_database(db: Session, dataset_dir: Path | None = None) -> dict[str, int]:
    """Idempotently seed restaurants and dishes while preserving exact IDs."""
    settings = get_settings()
    data_path = dataset_dir or settings.resolve_dataset_dir()

    restaurants_data = _load_restaurants(data_path)
    dishes_data = _load_dishes(data_path)

    existing_rests = {r.id: r for r in db.scalars(select(Restaurant)).all()}
    existing_dishes = {d.id: d for d in db.scalars(select(Dish)).all()}

    rest_inserted = 0
    rest_updated = 0
    for item in restaurants_data:
        rid = str(item["id"])
        existing = existing_rests.get(rid)
        if existing is None:
            db.add(
                Restaurant(
                    id=rid,
                    name=item["name"],
                    city=item["city"],
                    cuisine=item["cuisine"],
                    description=item["description"],
                    lat=float(item["lat"]),
                    lng=float(item["lng"]),
                    rating=float(item["rating"]),
                    open_hours=item["open_hours"],
                    is_open=bool(item["is_open"]),
                    price_band=int(item["price_band"]),
                )
            )
            rest_inserted += 1
        else:
            changed = False
            for field, val in (
                ("name", item["name"]),
                ("city", item["city"]),
                ("cuisine", item["cuisine"]),
                ("description", item["description"]),
                ("lat", float(item["lat"])),
                ("lng", float(item["lng"])),
                ("rating", float(item["rating"])),
                ("open_hours", item["open_hours"]),
                ("is_open", bool(item["is_open"])),
                ("price_band", int(item["price_band"])),
            ):
                if getattr(existing, field) != val:
                    setattr(existing, field, val)
                    changed = True
            if changed:
                rest_updated += 1

    db.flush()

    dish_inserted = 0
    dish_updated = 0
    for item in dishes_data:
        did = str(item["id"])
        allergens = parse_allergens(item.get("allergens"))
        existing = existing_dishes.get(did)
        if existing is None:
            db.add(
                Dish(
                    id=did,
                    restaurant_id=str(item["restaurant_id"]),
                    name=item["name"],
                    veg_type=str(item["veg_type"]).strip().lower(),
                    jain_friendly=bool(item["jain_friendly"]),
                    spice_level=int(item["spice_level"]),
                    allergens=allergens,
                    price=float(item["price"]),
                    prep_minutes=int(item["prep_minutes"]),
                    rating=float(item["rating"]),
                )
            )
            dish_inserted += 1
        else:
            changed = False
            for field, val in (
                ("restaurant_id", str(item["restaurant_id"])),
                ("name", item["name"]),
                ("veg_type", str(item["veg_type"]).strip().lower()),
                ("jain_friendly", bool(item["jain_friendly"])),
                ("spice_level", int(item["spice_level"])),
                ("allergens", allergens),
                ("price", float(item["price"])),
                ("prep_minutes", int(item["prep_minutes"])),
                ("rating", float(item["rating"])),
            ):
                if getattr(existing, field) != val:
                    setattr(existing, field, val)
                    changed = True
            if changed:
                dish_updated += 1

    db.commit()
    summary = {
        "restaurants_inserted": rest_inserted,
        "restaurants_updated": rest_updated,
        "dishes_inserted": dish_inserted,
        "dishes_updated": dish_updated,
    }
    logger.info("Seed completed: %s", summary)
    return summary


def verify_seed(db: Session, dataset_dir: Path | None = None) -> dict[str, Any]:
    """Verify database counts, IDs, relationships, JSON/CSV allergen parity, and intents count."""
    settings = get_settings()
    data_path = dataset_dir or settings.resolve_dataset_dir()

    rest_count = db.scalar(select(func.count(Restaurant.id))) or 0
    dish_count = db.scalar(select(func.count(Dish.id))) or 0
    orphan_dishes = (
        db.scalar(
            select(func.count(Dish.id)).where(
                ~Dish.restaurant_id.in_(select(Restaurant.id))
            )
        )
        or 0
    )

    per_rest_counts = db.execute(
        select(Dish.restaurant_id, func.count(Dish.id)).group_by(Dish.restaurant_id)
    ).all()
    wrong_menu_sizes = [(rid, cnt) for rid, cnt in per_rest_counts if cnt != 25]

    cities = sorted(db.scalars(select(Restaurant.city).distinct()).all())
    closed_ids = sorted(
        db.scalars(select(Restaurant.id).where(Restaurant.is_open.is_(False))).all()
    )

    has_r001 = db.get(Restaurant, "R001") is not None
    has_r120 = db.get(Restaurant, "R120") is not None
    has_d0001 = db.get(Dish, "D0001") is not None
    has_d3000 = db.get(Dish, "D3000") is not None

    intents_path = data_path / "intents.json"
    intents_count = 0
    if intents_path.is_file():
        with intents_path.open(encoding="utf-8") as f:
            intents_count = len(json.load(f))

    # Cross-check CSV vs JSON allergen parsing parity
    csv_mismatches = 0
    dishes_csv = data_path / "dishes.csv"
    dishes_json = data_path / "dishes.json"
    if dishes_csv.is_file() and dishes_json.is_file():
        with dishes_json.open(encoding="utf-8") as f:
            json_map = {d["id"]: parse_allergens(d.get("allergens")) for d in json.load(f)}
        with dishes_csv.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if parse_allergens(row.get("allergens")) != json_map.get(row["id"]):
                    csv_mismatches += 1

    checks = {
        "restaurants_count_exact": rest_count == EXPECTED_RESTAURANT_COUNT,
        "dishes_count_exact": dish_count == EXPECTED_DISH_COUNT,
        "intents_count_exact": intents_count == EXPECTED_INTENT_COUNT,
        "zero_orphan_dishes": orphan_dishes == 0,
        "all_menus_have_25_dishes": len(wrong_menu_sizes) == 0 and len(per_rest_counts) == EXPECTED_RESTAURANT_COUNT,
        "exact_boundary_ids_present": has_r001 and has_r120 and has_d0001 and has_d3000,
        "csv_json_allergen_parity": csv_mismatches == 0,
    }
    return {
        "ok": all(checks.values()),
        "counts": {
            "restaurants": rest_count,
            "dishes": dish_count,
            "intents": intents_count,
            "cities": len(cities),
            "closed_restaurants": len(closed_ids),
        },
        "cities": cities,
        "closed_restaurant_ids": closed_ids,
        "orphan_dishes": orphan_dishes,
        "wrong_menu_sizes": wrong_menu_sizes,
        "csv_allergen_mismatches": csv_mismatches,
        "checks": checks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed and verify Twiggy Genie dataset.")
    parser.add_argument("--verify", action="store_true", help="Verify seeded data integrity.")
    parser.add_argument("--create-tables", action="store_true", help="Create tables if missing.")
    args = parser.parse_args()

    if args.create_tables:
        Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if not args.verify:
            summary = seed_database(db)
            print(json.dumps({"seed": summary}, indent=2))
        result = verify_seed(db)
        print(json.dumps({"verify": result}, indent=2))
        if not result["ok"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
