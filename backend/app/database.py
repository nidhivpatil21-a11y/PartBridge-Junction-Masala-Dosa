import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# Set PARTBRIDGE_DB to a path on a persistent disk when deploying.
DB_PATH = Path(os.environ.get("PARTBRIDGE_DB") or
               Path(__file__).resolve().parent.parent / "partbridge.db")


def get_connection():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _ensure_column(conn, table, column, definition):
    existing = {
        row["name"] for row in conn.execute(f"PRAGMA table_info({table})")
    }
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def initialize_database():
    conn = get_connection()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                location TEXT
            );

            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                part_number TEXT NOT NULL,
                part_name TEXT NOT NULL,
                category TEXT,
                specifications TEXT NOT NULL DEFAULT '{}',
                quantity INTEGER NOT NULL DEFAULT 0,
                supplier_id INTEGER NOT NULL,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
            );

            CREATE TABLE IF NOT EXISTS part_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factory_name TEXT NOT NULL,
                part_name TEXT NOT NULL,
                part_number TEXT,
                specifications TEXT NOT NULL DEFAULT '{}',
                quantity INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'pending'
            );
        """)
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS broadcasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factory_name TEXT NOT NULL,
                part_name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                urgency TEXT NOT NULL DEFAULT 'urgent',
                message TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS broadcast_responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                broadcast_id INTEGER NOT NULL,
                supplier_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                price REAL,
                quantity_available INTEGER,
                eta_hours REAL,
                note TEXT,
                responded_at TEXT,
                UNIQUE (broadcast_id, supplier_id),
                FOREIGN KEY (broadcast_id) REFERENCES broadcasts(id),
                FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
            );
        """)
        # Safe migrations for databases created by earlier versions.
        _ensure_column(conn, "inventory", "last_updated", "TEXT")
        _ensure_column(conn, "inventory", "is_verified", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "inventory", "unit_price", "REAL")
        _ensure_column(conn, "suppliers", "latitude", "REAL")
        _ensure_column(conn, "suppliers", "longitude", "REAL")
        _ensure_column(conn, "suppliers", "supplier_type", "TEXT")
        _ensure_column(conn, "part_requests", "urgency", "TEXT NOT NULL DEFAULT 'normal'")
        _ensure_column(conn, "part_requests", "factory_location", "TEXT")
        _ensure_column(conn, "part_requests", "matched_count", "INTEGER")
        _ensure_column(conn, "part_requests", "discovery_ms", "INTEGER")
        _ensure_column(conn, "part_requests", "created_at", "TEXT")
        # Older sample data stored names like "Demo Hingna Bearings"; show clean names.
        conn.execute(
            "UPDATE suppliers SET name = TRIM(SUBSTR(name, 6)) "
            "WHERE name LIKE 'Demo %' AND LENGTH(TRIM(SUBSTR(name, 6))) >= 2"
        )
        conn.commit()
    finally:
        conn.close()


def add_supplier(data):
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO suppliers
               (name, email, phone, location, latitude, longitude, supplier_type)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (data.name, data.email, data.phone, data.location,
             getattr(data, "latitude", None), getattr(data, "longitude", None),
             getattr(data, "supplier_type", None))
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_supplier(supplier_id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_suppliers():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM suppliers ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def add_inventory(data):
    conn = get_connection()
    try:
        now = datetime.now(timezone.utc).isoformat()
        cursor = conn.execute(
            """INSERT INTO inventory
               (part_number, part_name, category, specifications,
                quantity, supplier_id, last_updated, is_verified)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data.part_number, data.part_name, data.category,
                json.dumps(data.specifications), data.quantity,
                data.supplier_id, now, int(data.is_verified)
            )
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def _norm_key(value):
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())


def bulk_import_inventory(supplier_id, items, replace=False):
    """Insert cleaned inventory records for a supplier in one transaction.

    Existing rows with the same normalised part number are updated (quantity is
    set to the uploaded value) instead of duplicated. With replace=True the
    supplier's rows that are absent from the upload are removed.
    Returns dict(created, updated, removed).
    """
    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM suppliers WHERE id = ?", (supplier_id,)).fetchone() is None:
            raise LookupError("Supplier does not exist")
        now = datetime.now(timezone.utc).isoformat()
        existing = {}
        for row in conn.execute(
                "SELECT id, part_number FROM inventory WHERE supplier_id = ?", (supplier_id,)):
            existing.setdefault(_norm_key(row["part_number"]), row["id"])
        created = updated = removed = 0
        touched = set()
        for item in items:
            key = _norm_key(item["part_number"])
            if key in existing:
                conn.execute(
                    """UPDATE inventory SET part_name = ?, category = ?, specifications = ?,
                       quantity = ?, unit_price = COALESCE(?, unit_price),
                       last_updated = ? WHERE id = ?""",
                    (item["part_name"], item.get("category"),
                     json.dumps(item.get("specifications") or {}), item["quantity"],
                     item.get("unit_price"), now, existing[key]))
                touched.add(existing[key])
                updated += 1
            else:
                cur = conn.execute(
                    """INSERT INTO inventory (part_number, part_name, category, specifications,
                       quantity, supplier_id, last_updated, is_verified, unit_price)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                    (item["part_number"], item["part_name"], item.get("category"),
                     json.dumps(item.get("specifications") or {}), item["quantity"],
                     supplier_id, now, item.get("unit_price")))
                existing[key] = cur.lastrowid
                touched.add(cur.lastrowid)
                created += 1
        if replace:
            for row_id in set(existing.values()) - touched:
                conn.execute("DELETE FROM inventory WHERE id = ?", (row_id,))
                removed += 1
        conn.commit()
        return {"created": created, "updated": updated, "removed": removed}
    finally:
        conn.close()


def update_inventory_item(item_id, quantity=None, is_verified=None, unit_price=None):
    """Update stock details. Any update refreshes last_updated (stock confirmation)."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM inventory WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            return False
        new_qty = row["quantity"] if quantity is None else quantity
        new_ver = row["is_verified"] if is_verified is None else int(is_verified)
        new_price = row["unit_price"] if unit_price is None else unit_price
        conn.execute(
            """UPDATE inventory SET quantity = ?, is_verified = ?, unit_price = ?,
               last_updated = ? WHERE id = ?""",
            (new_qty, new_ver, new_price, datetime.now(timezone.utc).isoformat(), item_id))
        conn.commit()
        return True
    finally:
        conn.close()


def delete_inventory_item(item_id):
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM inventory WHERE id = ?", (item_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def _inventory_rows(query=None):
    conn = get_connection()
    try:
        base = """SELECT inventory.*,
                         suppliers.name AS supplier_name,
                         suppliers.location AS supplier_location
                  FROM inventory
                  JOIN suppliers ON inventory.supplier_id = suppliers.id"""
        if query is None:
            rows = conn.execute(base + " ORDER BY inventory.id DESC").fetchall()
        else:
            like = f"%{query}%"
            rows = conn.execute(
                base + """ WHERE inventory.part_name LIKE ?
                           OR inventory.part_number LIKE ?
                           OR inventory.category LIKE ?
                           ORDER BY inventory.id DESC""",
                (like, like, like)
            ).fetchall()

        from .inventory_intelligence import get_inventory_intelligence
        results = []
        for row in rows:
            item = dict(row)
            item["specifications"] = json.loads(item["specifications"] or "{}")
            item["is_verified"] = bool(item.get("is_verified", 0))
            item.update(get_inventory_intelligence(
                item.get("last_updated"), item["is_verified"]
            ))
            results.append(item)
        return results
    finally:
        conn.close()


def get_inventory():
    return _inventory_rows()


def search_inventory(query):
    return _inventory_rows(query)


def add_request(data, matched_count=None, discovery_ms=None, status="pending"):
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO part_requests
               (factory_name, part_name, part_number, specifications, quantity, status,
                urgency, factory_location, matched_count, discovery_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data.factory_name, data.part_name, data.part_number,
                json.dumps(data.specifications), data.quantity, status,
                getattr(data, "urgency", None) or "normal",
                getattr(data, "factory_location", None),
                matched_count, discovery_ms,
                datetime.now(timezone.utc).isoformat()
            )
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


REQUEST_STATUSES = ("pending", "matched", "no_match", "contacted", "fulfilled", "cancelled")


def update_request_status(request_id, status):
    conn = get_connection()
    try:
        cur = conn.execute("UPDATE part_requests SET status = ? WHERE id = ?",
                           (status, request_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_requests():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM part_requests ORDER BY id DESC"
        ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["specifications"] = json.loads(item["specifications"] or "{}")
            results.append(item)
        return results
    finally:
        conn.close()


# ---------------------------------------------------------------- broadcasts

def create_broadcast(factory_name, part_name, quantity, urgency, message, supplier_ids):
    conn = get_connection()
    try:
        cur = conn.execute(
            """INSERT INTO broadcasts (factory_name, part_name, quantity, urgency, message,
               status, created_at) VALUES (?, ?, ?, ?, ?, 'open', ?)""",
            (factory_name, part_name, quantity, urgency, message,
             datetime.now(timezone.utc).isoformat()))
        broadcast_id = cur.lastrowid
        for sid in supplier_ids:
            conn.execute(
                "INSERT INTO broadcast_responses (broadcast_id, supplier_id) VALUES (?, ?)",
                (broadcast_id, sid))
        conn.commit()
        return broadcast_id
    finally:
        conn.close()


def _broadcast_responses(conn, broadcast_id):
    rows = conn.execute(
        """SELECT r.*, s.name AS supplier_name, s.phone AS phone, s.location AS location
           FROM broadcast_responses r JOIN suppliers s ON r.supplier_id = s.id
           WHERE r.broadcast_id = ? ORDER BY r.id""", (broadcast_id,)).fetchall()
    return [dict(r) for r in rows]


def get_broadcast(broadcast_id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM broadcasts WHERE id = ?", (broadcast_id,)).fetchone()
        if row is None:
            return None
        data = dict(row)
        responses = _broadcast_responses(conn, broadcast_id)
        data["responses"] = responses
        data["summary"] = {
            "total": len(responses),
            "pending": sum(r["status"] == "pending" for r in responses),
            "accepted": sum(r["status"] == "accepted" for r in responses),
            "rejected": sum(r["status"] == "rejected" for r in responses),
        }
        return data
    finally:
        conn.close()


def list_broadcasts(limit=20):
    conn = get_connection()
    try:
        ids = [r["id"] for r in conn.execute(
            "SELECT id FROM broadcasts ORDER BY id DESC LIMIT ?", (limit,))]
    finally:
        conn.close()
    return [get_broadcast(i) for i in ids]


def respond_to_broadcast(broadcast_id, supplier_id, status, price=None,
                         quantity_available=None, eta_hours=None, note=None):
    """Record a supplier's answer. Returns 'ok', 'no_broadcast', 'no_recipient' or 'closed'."""
    conn = get_connection()
    try:
        b = conn.execute("SELECT status FROM broadcasts WHERE id = ?", (broadcast_id,)).fetchone()
        if b is None:
            return "no_broadcast"
        if b["status"] != "open":
            return "closed"
        cur = conn.execute(
            """UPDATE broadcast_responses SET status = ?, price = ?, quantity_available = ?,
               eta_hours = ?, note = ?, responded_at = ?
               WHERE broadcast_id = ? AND supplier_id = ?""",
            (status, price, quantity_available, eta_hours, note,
             datetime.now(timezone.utc).isoformat(), broadcast_id, supplier_id))
        conn.commit()
        return "ok" if cur.rowcount else "no_recipient"
    finally:
        conn.close()


def close_broadcast(broadcast_id):
    conn = get_connection()
    try:
        cur = conn.execute("UPDATE broadcasts SET status = 'closed' WHERE id = ?", (broadcast_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def supplier_inbox(supplier_id):
    """Broadcasts addressed to one supplier, newest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT b.*, r.status AS my_status, r.price AS my_price,
                      r.quantity_available AS my_quantity, r.eta_hours AS my_eta_hours,
                      r.note AS my_note
               FROM broadcast_responses r JOIN broadcasts b ON r.broadcast_id = b.id
               WHERE r.supplier_id = ? ORDER BY b.id DESC""", (supplier_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ------------------------------------------------------------------- metrics

def pilot_metrics():
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) c FROM part_requests").fetchone()["c"]
        searched = conn.execute(
            "SELECT COUNT(*) c FROM part_requests WHERE matched_count IS NOT NULL").fetchone()["c"]
        with_match = conn.execute(
            "SELECT COUNT(*) c FROM part_requests WHERE matched_count > 0").fetchone()["c"]
        avg_ms = conn.execute(
            "SELECT AVG(discovery_ms) a FROM part_requests WHERE discovery_ms IS NOT NULL"
        ).fetchone()["a"]
        b_total = conn.execute("SELECT COUNT(*) c FROM broadcasts").fetchone()["c"]
        b_resp = conn.execute(
            """SELECT COUNT(DISTINCT broadcast_id) c FROM broadcast_responses
               WHERE status = 'accepted'""").fetchone()["c"]
        return {
            "suppliers": conn.execute("SELECT COUNT(*) c FROM suppliers").fetchone()["c"],
            "inventory_items": conn.execute("SELECT COUNT(*) c FROM inventory").fetchone()["c"],
            "requests_total": total,
            "requests_searched": searched,
            "requests_with_suitable_match": with_match,
            "match_rate_percent": round(100 * with_match / searched, 1) if searched else None,
            "avg_discovery_ms": round(avg_ms, 1) if avg_ms is not None else None,
            "broadcasts_total": b_total,
            "broadcasts_with_accepted_response": b_resp,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------- demo

def reset_all_data():
    conn = get_connection()
    try:
        for table in ("broadcast_responses", "broadcasts", "part_requests",
                      "inventory", "suppliers"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
    finally:
        conn.close()


def insert_demo_inventory(supplier_id, part_number, part_name, category, specs, quantity,
                          unit_price, verified, last_updated):
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO inventory (part_number, part_name, category, specifications, quantity,
               supplier_id, last_updated, is_verified, unit_price)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (part_number, part_name, category, json.dumps(specs), quantity, supplier_id,
             last_updated, int(verified), unit_price))
        conn.commit()
    finally:
        conn.close()
