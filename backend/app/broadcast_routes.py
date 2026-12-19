from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import database
from .database import get_suppliers
from .emergency_broadcast import prepare_emergency_broadcast
from .services import supplier_has_stock_for

router = APIRouter(prefix="/broadcast", tags=["Emergency Broadcast"])


class BroadcastRequest(BaseModel):
    factory_name: str = Field(min_length=1)
    part_name: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    part_number: Optional[str] = None
    urgency: str = "urgent"


class BroadcastResponseIn(BaseModel):
    supplier_id: int = Field(gt=0)
    status: str  # accepted | rejected
    price: Optional[float] = Field(default=None, ge=0)
    quantity_available: Optional[int] = Field(default=None, ge=0)
    eta_hours: Optional[float] = Field(default=None, ge=0)
    note: Optional[str] = None


@router.post("/emergency")
def emergency_broadcast(data: BroadcastRequest):
    """Create an emergency request addressed to all suppliers.

    The request is stored and suppliers answer through /broadcast/{id}/respond.
    No SMS, WhatsApp or email is sent by this prototype.
    """
    try:
        suppliers = get_suppliers()
        result = prepare_emergency_broadcast(
            factory_name=data.factory_name,
            part_name=data.part_name,
            quantity=data.quantity,
            suppliers=suppliers
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    if result["status"] != "prepared":
        return result

    urgency = data.urgency if data.urgency in ("normal", "urgent", "critical") else "urgent"
    broadcast_id = database.create_broadcast(
        data.factory_name, data.part_name, data.quantity, urgency,
        result["message"], [s["id"] for s in suppliers]
    )
    stock = supplier_has_stock_for(data.part_name, data.part_number, database.get_inventory())
    for recipient in result["recipients"]:
        hit = stock.get(recipient["supplier_id"])
        recipient["has_matching_stock"] = hit is not None
        recipient["best_match"] = hit
    result["recipients"].sort(key=lambda r: not r["has_matching_stock"])
    result["broadcast_id"] = broadcast_id
    result["urgency"] = urgency
    return result


@router.get("")
def list_all_broadcasts():
    return database.list_broadcasts()


@router.get("/supplier/{supplier_id}")
def supplier_inbox(supplier_id: int):
    if database.get_supplier(supplier_id) is None:
        raise HTTPException(status_code=404, detail="Supplier does not exist")
    return database.supplier_inbox(supplier_id)


@router.get("/{broadcast_id}")
def get_broadcast(broadcast_id: int):
    data = database.get_broadcast(broadcast_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Broadcast not found")
    return data


@router.post("/{broadcast_id}/respond")
def respond(broadcast_id: int, data: BroadcastResponseIn):
    if data.status not in ("accepted", "rejected"):
        raise HTTPException(status_code=400, detail="Status must be 'accepted' or 'rejected'")
    if data.status == "accepted" and data.price is None:
        raise HTTPException(status_code=400, detail="Please give a price when accepting")
    outcome = database.respond_to_broadcast(
        broadcast_id, data.supplier_id, data.status, data.price,
        data.quantity_available, data.eta_hours, data.note
    )
    if outcome == "no_broadcast":
        raise HTTPException(status_code=404, detail="Broadcast not found")
    if outcome == "no_recipient":
        raise HTTPException(status_code=404, detail="This supplier was not part of the broadcast")
    if outcome == "closed":
        raise HTTPException(status_code=409, detail="This broadcast is closed")
    return database.get_broadcast(broadcast_id)


@router.post("/{broadcast_id}/close")
def close(broadcast_id: int):
    if not database.close_broadcast(broadcast_id):
        raise HTTPException(status_code=404, detail="Broadcast not found")
    return database.get_broadcast(broadcast_id)
