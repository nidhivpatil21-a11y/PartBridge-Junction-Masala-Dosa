"""Member 3 - Intelligent part compatibility engine.

Pure Python (standard library only). Compares a requested part with inventory
items and returns an explainable score plus a classification:

    exact      - same normalised part number (or same bearing code)
    compatible - key technical specifications agree, part number differs
    possible   - partial evidence; MUST be confirmed with the supplier
    none       - not a match

Names that merely look similar are never reported as interchangeable.
"""
import re
from difflib import SequenceMatcher

# Common aliases -> canonical term
SYNONYMS = {
    "brg": "bearing", "bearings": "bearing", "brng": "bearing",
    "dgbb": "deep groove ball bearing",
    "sealed": "seal", "seals": "seal",
    "mtr": "motor", "motors": "motor",
    "vbelt": "belt", "belts": "belt",
    "cplg": "coupling", "couplings": "coupling",
    "pcs": "", "pc": "", "nos": "", "no": "", "the": "", "of": "", "and": "", "for": "",
}

# Seal designations -> canonical seal type
SEAL_ALIASES = {
    "2rs": "2RS", "2rs1": "2RS", "2rsh": "2RS", "rs": "RS", "rubber sealed": "2RS",
    "rubber seal": "2RS", "2rz": "2RS", "ddu": "2RS", "dd": "2RS", "llu": "2RS",
    "zz": "ZZ", "2z": "ZZ", "z": "Z", "metal shield": "ZZ", "shielded": "ZZ",
    "open": "OPEN",
}

# Standard 62xx / 60xx / 63xx deep-groove bearing dimensions: code -> (bore, od, width)
BEARING_DIMS = {
    "6000": (10, 26, 8), "6001": (12, 28, 8), "6002": (15, 32, 9), "6003": (17, 35, 10),
    "6004": (20, 42, 12), "6005": (25, 47, 12), "6006": (30, 55, 13), "6007": (35, 62, 14),
    "6200": (10, 30, 9), "6201": (12, 32, 10), "6202": (15, 35, 11), "6203": (17, 40, 12),
    "6204": (20, 47, 14), "6205": (25, 52, 15), "6206": (30, 62, 16), "6207": (35, 72, 17),
    "6208": (40, 80, 18), "6209": (45, 85, 19), "6210": (50, 90, 20),
    "6300": (10, 35, 11), "6301": (12, 37, 12), "6302": (15, 42, 13), "6303": (17, 47, 14),
    "6304": (20, 52, 15), "6305": (25, 62, 17), "6306": (30, 72, 19), "6307": (35, 80, 21),
}

BEARING_CODE_RE = re.compile(r"(?<![0-9])(6[0-3][0-9]{2})(?![0-9])")
SPEC_ALIASES = {
    "bore": "bore_mm", "bore_mm": "bore_mm", "id": "bore_mm", "inner_diameter": "bore_mm",
    "inner_diameter_mm": "bore_mm",
    "outer_diameter": "outer_diameter_mm", "outer_diameter_mm": "outer_diameter_mm",
    "od": "outer_diameter_mm", "outside_diameter": "outer_diameter_mm",
    "width": "width_mm", "width_mm": "width_mm", "thickness": "width_mm", "b": "width_mm",
    "seal": "seal_type", "seal_type": "seal_type", "sealing": "seal_type",
    "category": "category", "type": "category",
    "manufacturer": "manufacturer", "brand": "manufacturer", "make": "manufacturer",
}
NUMERIC_SPECS = ("bore_mm", "outer_diameter_mm", "width_mm")
KNOWN_BRANDS = {"skf", "fag", "nsk", "ntn", "timken", "koyo", "nbc", "tata", "fag", "ina",
                "siemens", "abb", "gates", "bosch"}


def normalize_part_number(value):
    """'6205-2RS' / '6205 2rs' / '6205_2RS' -> '62052RS'."""
    if value is None:
        return ""
    return re.sub(r"[^A-Z0-9]", "", str(value).upper())


def normalize_text(value):
    """Lowercase, strip punctuation, expand known aliases."""
    if value is None:
        return ""
    text = re.sub(r"[^a-z0-9 ]+", " ", str(value).lower())
    words = []
    for word in text.split():
        mapped = SYNONYMS.get(word, word)
        if mapped:
            words.append(mapped)
    return " ".join(words)


def normalize_seal(value):
    if value is None:
        return None
    key = re.sub(r"[^a-z0-9 ]", "", str(value).lower()).strip()
    if not key:
        return None
    return SEAL_ALIASES.get(key) or SEAL_ALIASES.get(key.replace(" ", ""))


def extract_seal(text):
    """Find a seal designation inside free text or a part number."""
    if not text:
        return None
    lowered = str(text).lower()
    for phrase in ("rubber sealed", "rubber seal", "metal shield", "shielded"):
        if phrase in lowered:
            return SEAL_ALIASES[phrase]
    tokens = re.findall(r"[a-z0-9]+", lowered)
    for tok in tokens:
        m = re.fullmatch(r"6[0-3]\d{2}(2rs1?|2rsh|2rz|zz|2z|rs|z|ddu|llu|dd)?", tok)
        if m and m.group(1):
            return SEAL_ALIASES.get(m.group(1))
    for tok in tokens:
        if tok in ("2rs", "2rs1", "2rsh", "zz", "2z", "2rz", "ddu", "llu", "rs"):
            return SEAL_ALIASES[tok]
    if "open" in tokens:
        return "OPEN"
    return None


def extract_bearing_code(*texts):
    for text in texts:
        if not text:
            continue
        m = BEARING_CODE_RE.search(str(text).upper().replace("-", " "))
        if m:
            return m.group(1)
    return None


def _to_float(value):
    try:
        if value is None or value == "":
            return None
        return float(str(value).lower().replace("mm", "").strip())
    except (TypeError, ValueError):
        return None


def normalize_specs(specs):
    """Map spec keys to canonical names and coerce values."""
    result = {}
    for key, value in (specs or {}).items():
        canon = SPEC_ALIASES.get(re.sub(r"[^a-z_]", "", str(key).lower().replace(" ", "_")))
        if not canon or value in (None, ""):
            continue
        if canon in NUMERIC_SPECS:
            number = _to_float(value)
            if number is not None:
                result[canon] = number
        elif canon == "seal_type":
            seal = normalize_seal(value)
            if seal:
                result[canon] = seal
        else:
            result[canon] = str(value).strip().lower()
    return result


def build_profile(part_name, part_number=None, category=None, specifications=None):
    """Create a normalised description of a part from whatever is known."""
    specs = normalize_specs(specifications)
    if category and "category" not in specs:
        specs["category"] = str(category).strip().lower()
    number_norm = normalize_part_number(part_number)
    code = extract_bearing_code(part_number, part_name)
    seal = specs.get("seal_type") or extract_seal(part_number) or extract_seal(part_name)
    if seal and "seal_type" not in specs:
        specs["seal_type"] = seal
    # Fill in standard dimensions for known bearing codes (marked as derived).
    derived = {}
    if code in BEARING_DIMS:
        for name, val in zip(NUMERIC_SPECS, BEARING_DIMS[code]):
            if name not in specs:
                specs[name] = float(val)
                derived[name] = True
        if "category" not in specs:
            specs["category"] = "bearing"
    brand = specs.get("manufacturer")
    if not brand:
        for word in normalize_text(f"{part_name} {part_number or ''}").split():
            if word in KNOWN_BRANDS:
                brand = word
                break
    return {
        "name_norm": normalize_text(part_name),
        "number_norm": number_norm,
        "bearing_code": code,
        "specs": specs,
        "derived": derived,
        "manufacturer": brand,
    }


def _number_base(number_norm, code):
    """Part number without seal suffix, e.g. 62052RS -> 6205."""
    if code and number_norm.startswith(code):
        return code
    return number_norm


def score_match(request, item):
    """Compare a requested part with one inventory item.

    request / item: dicts with part_name, part_number, category, specifications.
    Returns dict: score (0-100), match_type, reasons, warnings.
    """
    req = build_profile(request.get("part_name"), request.get("part_number"),
                        request.get("category"), request.get("specifications"))
    inv = build_profile(item.get("part_name"), item.get("part_number"),
                        item.get("category"), item.get("specifications"))
    reasons, warnings = [], []
    score = 0.0

    # --- 1. Part number (max 45) ---
    exact_number = bool(req["number_norm"]) and req["number_norm"] == inv["number_norm"]
    same_base = False
    if exact_number:
        score += 45
        reasons.append(f"Exact part-number match ({item.get('part_number')})")
    elif req["number_norm"] and inv["number_norm"]:
        rb = _number_base(req["number_norm"], req["bearing_code"])
        ib = _number_base(inv["number_norm"], inv["bearing_code"])
        if rb and rb == ib:
            same_base = True
            score += 30
            reasons.append(f"Same base part number {rb}; suffix differs "
                           f"({req['number_norm']} vs {inv['number_norm']})")
        else:
            ratio = SequenceMatcher(None, req["number_norm"], inv["number_norm"]).ratio()
            if ratio >= 0.85:
                score += 8
                warnings.append("Part numbers are only similar, not identical - verify before ordering")
    elif req["bearing_code"] and req["bearing_code"] == inv["bearing_code"]:
        same_base = True
        score += 30
        reasons.append(f"Same bearing code {req['bearing_code']} found in the description")

    # --- 2. Technical specifications (max 40) ---
    comparable, matched, conflicts = 0, 0, []
    labels = {"bore_mm": "Bore", "outer_diameter_mm": "Outer diameter", "width_mm": "Width"}
    for spec in NUMERIC_SPECS:
        a, b = req["specs"].get(spec), inv["specs"].get(spec)
        if a is None or b is None:
            continue
        comparable += 1
        if abs(a - b) < 0.05:
            matched += 1
            src = " (standard dimension for this code)" if inv["derived"].get(spec) else ""
            reasons.append(f"{labels[spec]} matches: {a:g} mm{src}")
        else:
            conflicts.append(f"{labels[spec]} differs: requested {a:g} mm, listed {b:g} mm")
    rs, is_ = req["specs"].get("seal_type"), inv["specs"].get("seal_type")
    if rs and is_:
        comparable += 1
        if rs == is_:
            matched += 1
            reasons.append(f"Seal type matches: {rs}")
        else:
            conflicts.append(f"Seal type differs: requested {rs}, listed {is_}")
    if comparable:
        score += 40 * matched / comparable
    warnings.extend(conflicts)

    # --- 3. Category / name similarity (max 10) ---
    rc, ic = req["specs"].get("category"), inv["specs"].get("category")
    if rc and ic:
        if rc in ic or ic in rc:
            score += 5
            reasons.append(f"Same category: {ic}")
        else:
            score -= 10
            warnings.append(f"Different category: requested {rc}, listed {ic}")
    name_ratio = 0.0
    if req["name_norm"] and inv["name_norm"]:
        name_ratio = SequenceMatcher(None, req["name_norm"], inv["name_norm"]).ratio()
        req_words, inv_words = set(req["name_norm"].split()), set(inv["name_norm"].split())
        overlap = len(req_words & inv_words) / max(1, len(req_words))
        name_ratio = max(name_ratio, overlap)
        score += 5 * name_ratio
        if name_ratio >= 0.6:
            reasons.append(f"Part description similar ({round(name_ratio * 100)}% text overlap)")

    # --- 4. Manufacturer (max 5) ---
    if req["manufacturer"] and inv["manufacturer"]:
        if req["manufacturer"] == inv["manufacturer"]:
            score += 5
            reasons.append(f"Same manufacturer: {inv['manufacturer'].upper()}")
        else:
            warnings.append(f"Different manufacturer: {inv['manufacturer'].upper()} "
                            f"instead of {req['manufacturer'].upper()}")

    score = max(0.0, min(100.0, score))
    hard_conflict = bool(conflicts)

    # --- classification: never "exact" or "compatible" with a spec conflict ---
    if exact_number and not hard_conflict:
        match_type = "exact"
    elif hard_conflict:
        match_type = "possible" if score >= 45 and not any(
            c.startswith(("Bore", "Outer", "Width")) for c in conflicts) else "none"
        if match_type == "possible":
            warnings.append("Specification difference - do NOT treat as interchangeable without confirmation")
    elif (same_base or comparable >= 2) and comparable and matched == comparable and score >= 55:
        match_type = "compatible"
    elif score >= 35:
        match_type = "possible"
    else:
        match_type = "none"
    if exact_number and hard_conflict:
        match_type = "possible"
        warnings.append("Part number matches but specifications conflict - verify with supplier")
    if match_type == "possible":
        warnings.append("Possible alternative only - confirm interchangeability with the supplier")
    if match_type == "exact":
        score = max(score, 90.0)
    elif match_type == "compatible":
        score = min(score, 89.0)
    elif match_type == "possible":
        score = min(score, 69.0)
    elif match_type == "none":
        score = min(score, 34.0)
    # de-duplicate warnings, keep order
    seen, uniq = set(), []
    for w in warnings:
        if w not in seen:
            seen.add(w)
            uniq.append(w)
    return {"score": round(score, 1), "match_type": match_type,
            "reasons": reasons, "warnings": uniq}


# ------------------------------------------------------------------ ranking

URGENCY_WEIGHT = {"normal": 0.0, "urgent": 1.0, "critical": 2.0}


def supplier_trust_points(item):
    """0-10 points from verification and freshness."""
    points = 0
    if item.get("is_verified"):
        points += 6
    fresh = item.get("stock_freshness")
    points += {"Fresh": 4, "Recent": 2}.get(fresh, 0)
    return points


def rank_suppliers(request, inventory, distances=None, urgency="normal", max_results=20):
    """Score every inventory item and return ranked recommendations.

    distances: optional {supplier_id: km}. Ranking combines match score
    (70%), stock sufficiency (10%), distance (10%) and trust (10%); with
    higher urgency distance and trust matter more.
    """
    distances = distances or {}
    needed = max(1, int(request.get("quantity") or 1))
    weight = URGENCY_WEIGHT.get(str(urgency).lower(), 0.0)
    w_match = 0.70 - 0.05 * weight
    w_stock, w_dist, w_trust = 0.10, 0.10 + 0.03 * weight, 0.10 + 0.02 * weight
    results = []
    for item in inventory:
        m = score_match(request, item)
        if m["match_type"] == "none":
            continue
        qty = int(item.get("quantity") or 0)
        sufficient = qty >= needed
        stock_pts = 100 if sufficient else (100 * qty / needed if qty > 0 else 0)
        dist = distances.get(item.get("supplier_id"))
        dist_pts = 50 if dist is None else max(0.0, 100 - dist * 2)  # 0 km=100, 50 km=0
        trust_pts = supplier_trust_points(item) * 10
        combined = (w_match * m["score"] + w_stock * stock_pts +
                    w_dist * dist_pts + w_trust * trust_pts)
        reasons = list(m["reasons"])
        warnings = list(m["warnings"])
        if sufficient:
            reasons.append(f"{qty} unit(s) available (need {needed})")
        elif qty > 0:
            warnings.append(f"Only {qty} unit(s) in stock, need {needed}")
        else:
            warnings.append("Listed with zero stock")
        if dist is not None:
            reasons.append(f"{dist:.1f} km from your factory")
        if item.get("is_verified"):
            reasons.append("Supplier stock verified")
        else:
            warnings.append("Stock not verified yet - confirm availability")
        if item.get("stock_freshness") == "Stale":
            warnings.append("Stock data is older than 7 days")
        results.append({
            "inventory_id": item.get("id"),
            "supplier_id": item.get("supplier_id"),
            "supplier_name": item.get("supplier_name"),
            "supplier_location": item.get("supplier_location"),
            "part_number": item.get("part_number"),
            "part_name": item.get("part_name"),
            "available_stock": qty,
            "sufficient_quantity": sufficient,
            "distance_km": None if dist is None else round(dist, 1),
            "match_type": m["match_type"],
            "compatibility_score": m["score"],
            "supplier_score": round(combined, 1),
            "stock_freshness": item.get("stock_freshness"),
            "verification_status": item.get("verification_status"),
            "is_compatible": m["match_type"] in ("exact", "compatible"),
            "ranking_reasons": reasons,
            "warnings": warnings,
        })
    order = {"exact": 0, "compatible": 1, "possible": 2}
    results.sort(key=lambda r: (-r["supplier_score"], order[r["match_type"]]))
    # Show each supplier once, with its best-matching item.
    seen_suppliers, unique = set(), []
    for r in results:
        if r["supplier_id"] in seen_suppliers:
            continue
        seen_suppliers.add(r["supplier_id"])
        unique.append(r)
    results = unique[:max_results]
    return results


def build_recommendation(results, quantity, urgency="normal"):
    """Plain-language, explainable recommendation for the best option."""
    if not results:
        return {"headline": "No suitable supplier found",
                "explanation": "No inventory item matched closely enough. Try the emergency "
                               "broadcast to ask all suppliers directly."}
    best = results[0]
    bits = []
    labels = {"exact": "an exact part-number match",
              "compatible": "specifications that match the request",
              "possible": "a possible alternative (needs confirmation)"}
    bits.append(labels[best["match_type"]])
    if best["sufficient_quantity"]:
        bits.append(f"sufficient quantity ({best['available_stock']} available)")
    if best["distance_km"] is not None:
        bits.append(f"{best['distance_km']} km distance")
    if best["verification_status"] == "Verified":
        bits.append("verified stock")
    text = f"Contact {best['supplier_name']} first because it has " + ", ".join(bits) + "."
    if str(urgency).lower() == "critical":
        text += " Because this is critical, also consider broadcasting to other suppliers in parallel."
    return {"headline": f"Best option: {best['supplier_name']}",
            "supplier_id": best["supplier_id"], "inventory_id": best["inventory_id"],
            "explanation": text,
            "disclaimer": "Scores are heuristic estimates, not guarantees of interchangeability. "
                          "Always confirm technical suitability with the supplier."}
