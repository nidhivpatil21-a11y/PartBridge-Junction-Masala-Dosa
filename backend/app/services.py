"""Glue between the database and the matching engine."""
import time

from . import database
from .geo import haversine_km, lookup_area, road_estimate_km, supplier_point
from .part_matching import build_recommendation, rank_suppliers, score_match

URGENCY_LEVELS = ("normal", "urgent", "critical")


def resolve_factory_point(factory_lat=None, factory_lng=None, factory_location=None):
    """Return (lat, lng, approximate) for the requesting factory, or None."""
    if factory_lat is not None and factory_lng is not None:
        return float(factory_lat), float(factory_lng), False
    found = lookup_area(factory_location)
    if found:
        return found[0], found[1], True
    return None


def supplier_distances(point, suppliers):
    """{supplier_id: estimated road km} for suppliers whose position is known."""
    if point is None:
        return {}
    out = {}
    for sup in suppliers:
        sp = supplier_point(sup)
        if sp:
            out[sup["id"]] = road_estimate_km(haversine_km(point[0], point[1], sp[0], sp[1]))
    return out


def run_match(data, save=True):
    """Find and rank suppliers for a PartRequestCreate-like object.

    Returns a JSON-serialisable dict. Raises LookupError if there is no inventory.
    """
    started = time.perf_counter()
    inventory = database.get_inventory()
    if not inventory:
        raise LookupError("No supplier inventory available")
    suppliers = database.get_suppliers()
    urgency = (getattr(data, "urgency", None) or "normal").lower()
    if urgency not in URGENCY_LEVELS:
        urgency = "normal"
    specs = dict(data.specifications or {})
    request = {
        "part_name": data.part_name, "part_number": data.part_number,
        "category": specs.get("category"), "specifications": specs,
        "quantity": data.quantity,
    }
    point = resolve_factory_point(getattr(data, "factory_lat", None),
                                  getattr(data, "factory_lng", None),
                                  getattr(data, "factory_location", None))
    distances = supplier_distances(point, suppliers)
    results = rank_suppliers(request, inventory, distances, urgency)
    recommendation = build_recommendation(results, data.quantity, urgency)
    elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
    request_id = None
    if save:
        request_id = database.add_request(
            data, matched_count=len(results), discovery_ms=elapsed_ms,
            status="matched" if results else "no_match")
    return {
        "request_id": request_id,
        "query": {"part_name": data.part_name, "part_number": data.part_number,
                  "quantity": data.quantity, "urgency": urgency},
        "count": len(results),
        "exact_matches": sum(r["match_type"] == "exact" for r in results),
        "possible_alternatives": sum(r["match_type"] in ("compatible", "possible") for r in results),
        "distance_note": (None if point else
                          "No factory location given - distance was not used in ranking."),
        "distance_is_approximate": True if point else None,
        "elapsed_ms": elapsed_ms,
        "recommendation": recommendation,
        "suppliers": results,
    }


def supplier_has_stock_for(part_name, part_number, inventory):
    """Best match per supplier id for the broadcast recipient list."""
    best = {}
    req = {"part_name": part_name, "part_number": part_number, "specifications": {}}
    for item in inventory:
        m = score_match(req, item)
        if m["match_type"] == "none":
            continue
        cur = best.get(item["supplier_id"])
        if cur is None or m["score"] > cur["score"]:
            best[item["supplier_id"]] = {"score": m["score"], "match_type": m["match_type"],
                                         "part_number": item["part_number"],
                                         "quantity": item["quantity"]}
    return best
