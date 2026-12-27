from app.database.seed import parse_allergens, seed_database, verify_seed
from app.database.session import SessionLocal


def test_seed_verification_exact_counts_and_integrity(client):
    with SessionLocal() as db:
        report = verify_seed(db)
    assert report["ok"] is True, report
    assert report["counts"]["restaurants"] == 120
    assert report["counts"]["dishes"] == 3000
    assert report["counts"]["intents"] == 40
    assert report["counts"]["cities"] == 6
    assert report["orphan_dishes"] == 0
    assert report["wrong_menu_sizes"] == []
    assert report["csv_allergen_mismatches"] == 0
    assert report["checks"]["exact_boundary_ids_present"] is True


def test_seed_is_idempotent(client):
    with SessionLocal() as db:
        summary = seed_database(db)
        assert summary["restaurants_inserted"] == 0
        assert summary["dishes_inserted"] == 0
        report = verify_seed(db)
        assert report["ok"] is True


def test_parse_allergens_json_and_csv():
    assert parse_allergens(["Peanut", "dairy", "peanut"]) == ["peanut", "dairy"]
    assert parse_allergens("peanut;tree_nut; dairy ;") == ["peanut", "tree_nut", "dairy"]
    assert parse_allergens("") == []
    assert parse_allergens(None) == []
