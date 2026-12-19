"""Location helpers for the Nagpur industrial pilot (standard library only)."""
import math

# Approximate area centres (latitude, longitude). Used only when a supplier or
# factory has a text location but no exact coordinates. They are area centroids,
# NOT street addresses, and the API labels them as approximate.
AREA_COORDS = {
    "nagpur": (21.1458, 79.0882),
    "mihan": (21.0220, 79.0470),
    "mihan sez": (21.0220, 79.0470),
    "hingna": (21.1000, 78.9850),
    "hingna midc": (21.1000, 78.9850),
    "butibori": (20.9450, 79.0150),
    "butibori midc": (20.9450, 79.0150),
    "wadi": (21.1680, 78.9980),
    "kalmeshwar": (21.2300, 78.9200),
    "kamptee": (21.2250, 79.1980),
    "kapsi": (21.0700, 79.0900),
    "sitabuldi": (21.1420, 79.0820),
    "umred": (20.8500, 79.3270),
    "katol road": (21.1900, 79.0300),
    "khapri": (21.0500, 79.0200),
    "empress mill": (21.1600, 79.1000),
    "ambazari": (21.1300, 79.0400),
    "mankapur": (21.1800, 79.0700),
}


def lookup_area(text):
    """Return (lat, lng) for a known area mentioned in text, else None."""
    if not text:
        return None
    lowered = str(text).lower()
    best = None
    for name in sorted(AREA_COORDS, key=len, reverse=True):
        if name in lowered:
            best = AREA_COORDS[name]
            break
    return best


def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def road_estimate_km(straight_km):
    """Rough road distance: straight line x 1.3. An estimate, not routing."""
    return straight_km * 1.3


def supplier_point(supplier):
    """(lat, lng, is_approximate) for a supplier dict, or None."""
    lat, lng = supplier.get("latitude"), supplier.get("longitude")
    if lat is not None and lng is not None:
        return float(lat), float(lng), False
    found = lookup_area(supplier.get("location"))
    if found:
        return found[0], found[1], True
    return None
