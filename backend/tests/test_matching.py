from app.part_matching import (
    normalize_part_number, score_match, rank_suppliers, build_recommendation,
)


def item(**kw):
    base = {"id": 1, "supplier_id": 1, "supplier_name": "S", "part_number": "",
            "part_name": "", "category": "Bearing", "specifications": {}, "quantity": 10}
    base.update(kw)
    return base


REQ = {"part_name": "6205-2RS", "part_number": "6205-2RS", "quantity": 10, "specifications": {}}


def test_part_number_normalisation():
    assert normalize_part_number("6205-2RS") == normalize_part_number("6205 2rs") == "62052RS"


def test_exact_match_by_part_number():
    r = score_match(REQ, item(part_number="6205 2rs", part_name="Ball Bearing"))
    assert r["match_type"] == "exact"
    assert r["score"] >= 90
    assert any("Exact part-number" in x for x in r["reasons"])


def test_description_only_match_is_not_exact():
    # Different wording, no part number: found, explained, but never "exact".
    r = score_match(REQ, item(part_number="", part_name="Deep Groove Bearing 6205 Rubber Sealed"))
    assert r["match_type"] in ("compatible", "possible")
    assert r["match_type"] != "exact"
    assert r["score"] > 50


def test_seal_difference_is_not_called_compatible():
    r = score_match(REQ, item(part_number="6205-ZZ", part_name="Ball bearing 6205 ZZ"))
    assert r["match_type"] == "possible"
    assert any("Seal type differs" in w for w in r["warnings"])
    assert any("confirm" in w.lower() or "interchangeable" in w.lower() for w in r["warnings"])


def test_different_size_bearing_excluded():
    r = score_match(REQ, item(part_number="6305-2RS", part_name="Ball bearing 6305 2RS"))
    assert r["match_type"] == "none"


def test_unrelated_part_excluded():
    r = score_match(REQ, item(part_number="A42", part_name="V Belt A42", category="Belt"))
    assert r["match_type"] == "none"


def test_explicit_spec_conflict_blocks_exact():
    req = {"part_name": "Bearing", "part_number": "X-1", "specifications": {"bore_mm": 25}}
    r = score_match(req, item(part_number="X-1", specifications={"bore_mm": 30}))
    assert r["match_type"] == "possible"
    assert any("Bore differs" in w for w in r["warnings"])


def test_ranking_prefers_exact_nearby_verified():
    inv = [
        item(id=1, supplier_id=1, supplier_name="A", part_number="6205-2RS", is_verified=True,
             stock_freshness="Fresh", verification_status="Verified"),
        item(id=2, supplier_id=2, supplier_name="B", part_number="", quantity=15,
             part_name="SKF Bearing 6205 metal shield"),
    ]
    ranked = rank_suppliers(REQ, inv, {1: 3.2, 2: 7.5}, "critical")
    assert ranked[0]["supplier_name"] == "A"
    assert ranked[0]["match_type"] == "exact"
    assert ranked[0]["distance_km"] == 3.2
    rec = build_recommendation(ranked, 10, "critical")
    assert "A" in rec["headline"] and rec["disclaimer"]


def test_insufficient_stock_is_flagged():
    inv = [item(part_number="6205-2RS", quantity=3)]
    ranked = rank_suppliers(REQ, inv)
    assert ranked[0]["sufficient_quantity"] is False
    assert any("Only 3" in w for w in ranked[0]["warnings"])


def test_no_results_recommendation():
    rec = build_recommendation([], 5)
    assert "No suitable" in rec["headline"]


def test_each_supplier_appears_once_with_best_item():
    inv = [
        item(id=1, supplier_id=1, supplier_name="A", part_number="6205-ZZ", quantity=20),
        item(id=2, supplier_id=1, supplier_name="A", part_number="6205-2RS", quantity=20),
        item(id=3, supplier_id=2, supplier_name="B", part_number="6205-2RS", quantity=20),
    ]
    ranked = rank_suppliers(REQ, inv)
    ids = [r["supplier_id"] for r in ranked]
    assert sorted(ids) == [1, 2]
    assert next(r for r in ranked if r["supplier_id"] == 1)["part_number"] == "6205-2RS"
