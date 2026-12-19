import base64
import binascii

from fastapi import APIRouter, HTTPException

from . import database
from .inventory_ingestion import IngestionError, MAX_BYTES, parse_inventory_file
from .schemas import InventoryUpdate, InventoryUpload

router = APIRouter(prefix="/inventory", tags=["Inventory Intelligence"])


@router.post("/upload")
def upload_inventory(data: InventoryUpload):
    """Parse a messy Excel/CSV inventory file, clean it and add it to a supplier's stock.

    The file is sent as base64 JSON so no extra multipart dependency is needed.
    Use preview_only=true to see the cleaned result without saving.
    """
    if database.get_supplier(data.supplier_id) is None:
        raise HTTPException(status_code=404, detail="Supplier does not exist")
    try:
        raw = base64.b64decode(data.content_base64, validate=False)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="File content is not valid base64")
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File is too large (limit 5 MB)")
    try:
        parsed = parse_inventory_file(data.filename, raw)
    except IngestionError as error:
        raise HTTPException(status_code=400, detail=str(error))

    outcome = {"created": 0, "updated": 0, "removed": 0}
    if not data.preview_only and parsed["items"]:
        outcome = database.bulk_import_inventory(
            data.supplier_id, parsed["items"], replace=data.replace)
    return {
        "saved": not data.preview_only and bool(parsed["items"]),
        "preview_only": data.preview_only,
        "summary": parsed["summary"],
        "database": outcome,
        "items": parsed["items"][:50],
        "changes": parsed["changes"][:100],
        "rejected": parsed["rejected"][:100],
    }


@router.patch("/{item_id}")
def update_inventory(item_id: int, data: InventoryUpdate):
    if data.quantity is None and data.is_verified is None and data.unit_price is None:
        raise HTTPException(status_code=400, detail="Nothing to update")
    if not database.update_inventory_item(
            item_id, data.quantity, data.is_verified, data.unit_price):
        raise HTTPException(status_code=404, detail="Inventory item not found")
    return {"message": "Inventory updated", "item_id": item_id}


@router.post("/{item_id}/confirm")
def confirm_stock(item_id: int):
    """Supplier confirms the listed stock is physically available now."""
    if not database.update_inventory_item(item_id, is_verified=True):
        raise HTTPException(status_code=404, detail="Inventory item not found")
    return {"message": "Stock confirmed", "item_id": item_id}


@router.delete("/{item_id}")
def delete_inventory(item_id: int):
    if not database.delete_inventory_item(item_id):
        raise HTTPException(status_code=404, detail="Inventory item not found")
    return {"message": "Inventory item deleted", "item_id": item_id}
