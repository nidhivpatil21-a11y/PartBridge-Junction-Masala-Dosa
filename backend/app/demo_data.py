"""Clearly labelled SIMULATED data for the Nagpur Industrial Network Pilot.

None of these businesses are real. Locations are approximate area centres.
"""
from datetime import datetime, timedelta, timezone

from . import database

SUPPLIERS = [
    ("Hingna Bearings & Tools", "dealer", "Hingna MIDC, Nagpur", 21.1010, 78.9860, "9000000001"),
    ("Butibori Industrial Supply", "dealer", "Butibori MIDC, Nagpur", 20.9460, 79.0140, "9000000002"),
    ("MIHAN Spares Hub", "dealer", "MIHAN, Nagpur", 21.0230, 79.0480, "9000000003"),
    ("Wadi Power Transmission", "dealer", "Wadi, Nagpur", 21.1690, 78.9990, "9000000004"),
    ("Kalmeshwar Engineering Stores", "dealer", "Kalmeshwar, Nagpur", 21.2310, 78.9210, "9000000005"),
    ("Sitabuldi Repair Works", "repair shop", "Sitabuldi, Nagpur", 21.1425, 79.0825, "9000000006"),
    ("Kamptee Road Motor Rewinding", "repair shop", "Kamptee, Nagpur", 21.2240, 79.1970, "9000000007"),
    ("Khapri Hydraulics Repair", "repair shop", "Khapri, Nagpur", 21.0510, 79.0210, "9000000008"),
]

# (part_number, display name as a supplier might write it, category, specs, price)
CATALOG = [
    ("6205-2RS", "Deep Groove Bearing 6205 Rubber Sealed", "Bearing", {"seal_type": "2RS"}, 180),
    ("6205-ZZ", "SKF Ball Bearing 6205 ZZ Metal Shield", "Bearing", {"seal_type": "ZZ", "manufacturer": "SKF"}, 210),
    ("6204-2RS", "Ball Bearing 6204 2RS", "Bearing", {"seal_type": "2RS"}, 150),
    ("6206-2RS", "NSK Bearing 6206-2RS", "Bearing", {"seal_type": "2RS", "manufacturer": "NSK"}, 260),
    ("6305-2RS", "Ball Bearing 6305 2RS", "Bearing", {"seal_type": "2RS"}, 320),
    ("6203-ZZ", "Bearing 6203 ZZ", "Bearing", {"seal_type": "ZZ"}, 120),
    ("6308-2RS", "Heavy Duty Bearing 6308", "Bearing", {"seal_type": "2RS"}, 540),
    ("A42", "V Belt A42", "Belt", {}, 140),
    ("B55", "V Belt B55 Industrial", "Belt", {}, 190),
    ("SPA-1250", "Wedge Belt SPA 1250", "Belt", {}, 230),
    ("TL-60", "Tyre Coupling TL 60", "Coupling", {}, 780),
    ("JC-3", "Jaw Coupling Insert JC 3", "Coupling", {}, 260),
    ("MTR-1HP-4P", "1 HP 4 Pole Induction Motor", "Motor", {"power_hp": 1}, 6800),
    ("MTR-3HP-4P", "3 HP 4 Pole Induction Motor", "Motor", {"power_hp": 3}, 12400),
    ("SOL-24V-12", "Solenoid Valve 1/2 inch 24V DC", "Valve", {}, 1450),
    ("PRX-M18", "Inductive Proximity Sensor M18 NPN", "Sensor", {}, 620),
    ("CNT-32A", "Contactor 32A 3 Pole", "Electrical", {}, 980),
    ("OIL-SEAL-35527", "Oil Seal 35x52x7", "Seal", {}, 45),
    ("HYD-HOSE-1/2", "Hydraulic Hose 1/2 inch 3 m", "Hydraulics", {}, 1600),
    ("GBX-RW-40", "Worm Gearbox RW 40", "Gearbox", {}, 5200),
]

SPEC_FOR_CODE = {"6205": (25, 52, 15), "6204": (20, 47, 14), "6206": (30, 62, 16),
                 "6305": (25, 62, 17), "6203": (17, 40, 12), "6308": (40, 90, 23)}


def seed(reset=False):
    """Create the simulated pilot network. Returns counts."""
    if database.get_suppliers():
        if not reset:
            raise FileExistsError("Data already exists. Use reset=true to replace it with demo data.")
        database.reset_all_data()
    now = datetime.now(timezone.utc)
    rng_state = 7  # tiny deterministic generator so results are reproducible

    def rnd(n):
        nonlocal rng_state
        rng_state = (rng_state * 1103515245 + 12345) & 0x7FFFFFFF
        return rng_state % n

    supplier_ids = []
    for name, stype, location, lat, lng, phone in SUPPLIERS:
        class S:  # lightweight object with the attributes add_supplier reads
            pass
        s = S()
        s.name, s.email, s.phone, s.location = name, None, phone, location
        s.latitude, s.longitude, s.supplier_type = lat, lng, stype
        supplier_ids.append(database.add_supplier(s))

    count = 0
    for index, sid in enumerate(supplier_ids):
        picks = {(index * 3 + k * 7 + i) % len(CATALOG) for i in range(7) for k in (1,)}
        picks.add(0 if index in (0, 2, 3) else 1)  # make sure 6205 variants exist in several places
        for ci in sorted(picks):
            pn, name, cat, specs, price = CATALOG[ci]
            specs = dict(specs)
            code = pn[:4]
            if code in SPEC_FOR_CODE:
                bore, od, width = SPEC_FOR_CODE[code]
                specs.update({"bore_mm": bore, "outer_diameter_mm": od, "width_mm": width})
            hours_old = [2, 10, 30, 100, 300][rnd(5)]
            verified = rnd(3) != 0
            database.insert_demo_inventory(
                sid, pn, name, cat, specs, 2 + rnd(25), price + rnd(30), verified,
                (now - timedelta(hours=hours_old)).isoformat())
            count += 1
    return {"suppliers": len(supplier_ids), "inventory_items": count,
            "note": "Sample data - fictional suppliers for demonstration."}
