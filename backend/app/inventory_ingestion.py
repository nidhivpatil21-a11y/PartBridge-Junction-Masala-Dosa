"""Member 3 - Excel/CSV inventory ingestion and normalisation.

Reads messy supplier spreadsheets, maps inconsistent column headings to the
PartBridge schema, cleans part numbers / names / quantities and reports every
row that had to be changed or rejected.
"""
import csv
import io
import re

from .part_matching import (
    build_profile, extract_bearing_code, normalize_seal, extract_seal, NUMERIC_SPECS,
)

MAX_ROWS = 5000
MAX_BYTES = 5 * 1024 * 1024

HEADER_ALIASES = {
    "part_number": ["part number", "part no", "part no.", "partno", "part_no", "p/n", "pn",
                    "item code", "item no", "code", "model", "model no", "sku", "bearing no",
                    "part code", "article no"],
    "part_name": ["part name", "name", "description", "item", "item name", "item description",
                  "product", "product name", "particulars", "material", "material description"],
    "category": ["category", "type", "item type", "group", "class", "product type"],
    "quantity": ["quantity", "qty", "qty.", "stock", "stock qty", "available", "available qty",
                 "nos", "no of pcs", "balance", "closing stock", "units", "on hand"],
    "bore_mm": ["bore", "bore mm", "bore (mm)", "id", "inner diameter", "inner dia", "d"],
    "outer_diameter_mm": ["outer diameter", "od", "outer dia", "outside diameter", "od mm",
                          "outer diameter (mm)"],
    "width_mm": ["width", "width mm", "width (mm)", "thickness", "b"],
    "seal_type": ["seal", "seal type", "sealing", "shield"],
    "manufacturer": ["manufacturer", "brand", "make", "company"],
    "unit_price": ["price", "unit price", "rate", "mrp", "unit rate", "price inr", "cost",
                   "price (inr)", "rate (inr)", "rate (rs)", "price per unit"],
}
_ALIAS_LOOKUP = {}
for canonical, names in HEADER_ALIASES.items():
    for n in names + [canonical, canonical.replace("_", " ")]:
        _ALIAS_LOOKUP[re.sub(r"[^a-z0-9]", "", n.lower())] = canonical


class IngestionError(ValueError):
    """Raised when a file cannot be read at all."""


def _clean_header(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def map_headers(headers):
    """Return {column_index: canonical_name} for recognised headings."""
    mapping = {}
    used = set()
    for idx, header in enumerate(headers):
        canon = _ALIAS_LOOKUP.get(_clean_header(header))
        if canon and canon not in used:
            mapping[idx] = canon
            used.add(canon)
    return mapping


def _decode(data):
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise IngestionError("Could not decode the file text.")


def read_table(filename, data):
    """Return list of rows (lists of cell values) from CSV/XLSX bytes."""
    if not data:
        raise IngestionError("The uploaded file is empty.")
    if len(data) > MAX_BYTES:
        raise IngestionError("File is too large (limit 5 MB).")
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")):
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover
            raise IngestionError("Excel support needs 'openpyxl' (pip install openpyxl).") from exc
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as exc:
            raise IngestionError("Could not read this Excel file. Is it a valid .xlsx?") from exc
        try:
            ws = wb.active
            return [list(row) for row in ws.iter_rows(values_only=True)]
        finally:
            wb.close()
    if name.endswith((".csv", ".tsv", ".txt")):
        text = _decode(data)
        lines = [ln for ln in text.splitlines()[:30] if ln.strip()]
        delimiter = "\t" if name.endswith(".tsv") else ","
        best = 0
        for cand in (",", ";", "\t", "|"):
            # delimiter that appears on the most lines (title lines may have none)
            hits = sum(1 for ln in lines if cand in ln)
            if hits > best:
                best, delimiter = hits, cand
        return [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    if name.endswith(".pdf"):
        raise IngestionError("PDF inventory is not supported yet. Please export it as Excel (.xlsx) or CSV.")
    raise IngestionError("Unsupported file type. Upload .xlsx or .csv.")


def clean_part_number(value):
    """Tidy a part number for storage: trim, uppercase, collapse separators."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # Excel stores 6205 as 6205.0
    text = re.sub(r"\s+", " ", str(value)).strip().upper()
    text = re.sub(r"\s*-\s*", "-", text)
    # Standard bearing designation: '6205 2RS' / '6205_2RS' -> '6205-2RS'
    m = re.fullmatch(r"(6[0-3]\d{2})[ _-]?(2RS1?|2RSH|2RZ|ZZ|2Z|RS|Z|DDU|LLU|DD)", text)
    if m:
        text = f"{m.group(1)}-{m.group(2)}"
    return text


def clean_part_name(value):
    if value is None:
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    if text.isupper() or text.islower():
        text = text.title()
    return text


def parse_quantity(value):
    """Return (int|None, note|None). Accepts '12', '12 pcs', 12.0, '1,200'."""
    if value is None or str(value).strip() == "":
        return None, "missing quantity"
    if isinstance(value, bool):
        return None, "invalid quantity"
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        m = re.search(r"-?\d[\d,]*\.?\d*", str(value))
        if not m:
            return None, f"invalid quantity '{value}'"
        number = float(m.group(0).replace(",", ""))
    if number < 0:
        return None, "negative quantity"
    return int(round(number)), None


def _num(value):
    if value in (None, ""):
        return None
    try:
        return float(str(value).lower().replace("mm", "").replace(",", "").strip())
    except ValueError:
        return None


def normalize_inventory_rows(rows):
    """Convert raw table rows into clean inventory records.

    Returns dict(items, rejected, changes, summary).
    """
    # keep each row's real spreadsheet line number for error reports
    numbered = [(i + 1, r) for i, r in enumerate(rows)
                if r and any(str(c).strip() for c in r if c is not None)]
    rows = [r for _, r in numbered]
    if not rows:
        raise IngestionError("No data found in the file.")
    # The header is the first row (within the top 10) that maps >= 2 known columns.
    header_idx, mapping = None, {}
    for i, row in enumerate(rows[:10]):
        m = map_headers(row)
        if len(m) >= 2 and ("part_name" in m.values() or "part_number" in m.values()):
            header_idx, mapping = i, m
            break
    if header_idx is None:
        raise IngestionError(
            "Could not find column headings. Include at least a part name or part number "
            "column and a quantity column.")
    if "quantity" not in mapping.values():
        raise IngestionError("No quantity column found (try 'Qty', 'Stock' or 'Quantity').")
    data_rows = rows[header_idx + 1:]
    if len(data_rows) > MAX_ROWS:
        raise IngestionError(f"Too many rows ({len(data_rows)}); limit is {MAX_ROWS}.")

    items, rejected, changes = [], [], []
    seen = {}
    for offset, row in enumerate(data_rows):
        line_no = numbered[header_idx + 1 + offset][0]  # 1-based spreadsheet row number
        raw = {canon: (row[idx] if idx < len(row) else None) for idx, canon in mapping.items()}
        part_number = clean_part_number(raw.get("part_number"))
        part_name = clean_part_name(raw.get("part_name"))
        if not part_number and not part_name:
            rejected.append({"row": line_no, "reason": "no part name or part number"})
            continue
        qty, note = parse_quantity(raw.get("quantity"))
        if qty is None:
            rejected.append({"row": line_no, "reason": note})
            continue
        if not part_name:
            part_name = part_number
        if not part_number:
            code = extract_bearing_code(part_name)
            part_number = code or part_name[:40].upper()
            changes.append({"row": line_no, "note": f"part number inferred as '{part_number}'"})
        category = clean_part_name(raw.get("category")) or None
        price = _num(raw.get("unit_price"))
        if price is not None and price < 0:
            price = None
        specs = {}
        for key in NUMERIC_SPECS:
            val = _num(raw.get(key))
            if val is not None:
                specs[key] = val
        seal = normalize_seal(raw.get("seal_type")) or extract_seal(part_number) or extract_seal(part_name)
        if seal:
            specs["seal_type"] = seal
        if raw.get("manufacturer"):
            specs["manufacturer"] = str(raw["manufacturer"]).strip()
        profile = build_profile(part_name, part_number, category, specs)
        if not category and profile["specs"].get("category"):
            category = profile["specs"]["category"].title()
            changes.append({"row": line_no, "note": f"category inferred as '{category}'"})
        orig_pn = str(raw.get("part_number") or "").strip()
        if orig_pn and orig_pn != part_number and orig_pn.replace(".0", "") != part_number:
            changes.append({"row": line_no, "note": f"part number '{orig_pn}' -> '{part_number}'"})
        key = (re.sub(r"[^A-Z0-9]", "", part_number.upper()), )
        if key in seen:
            first = items[seen[key]]
            first["quantity"] += qty
            if first.get("unit_price") is None:
                first["unit_price"] = price
            changes.append({"row": line_no, "note": f"duplicate of '{part_number}' merged (quantities added)"})
            continue
        seen[key] = len(items)
        items.append({"part_number": part_number, "part_name": part_name,
                      "category": category, "specifications": specs, "quantity": qty,
                      "unit_price": price})
    summary = {"rows_read": len(data_rows), "rows_imported": len(items),
               "rows_rejected": len(rejected), "rows_cleaned": len(changes),
               "columns_recognised": sorted(set(mapping.values()))}
    return {"items": items, "rejected": rejected, "changes": changes, "summary": summary}


def parse_inventory_file(filename, data):
    return normalize_inventory_rows(read_table(filename, data))
