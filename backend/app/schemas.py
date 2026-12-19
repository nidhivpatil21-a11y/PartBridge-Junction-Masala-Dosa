from pydantic import BaseModel, Field
from typing import Optional, Any


class SupplierCreate(BaseModel):
    name: str = Field(min_length=2)
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    supplier_type: Optional[str] = None


class InventoryCreate(BaseModel):
    part_number: str
    part_name: str
    category: Optional[str] = None
    specifications: dict[str, Any] = Field(default_factory=dict)
    quantity: int = Field(ge=0)
    supplier_id: int = Field(gt=0)
    is_verified: bool = False


class InventoryUpdate(BaseModel):
    quantity: Optional[int] = Field(default=None, ge=0)
    is_verified: Optional[bool] = None
    unit_price: Optional[float] = Field(default=None, ge=0)


class InventoryUpload(BaseModel):
    supplier_id: int = Field(gt=0)
    filename: str = Field(min_length=1)
    content_base64: str = Field(min_length=1)
    replace: bool = False
    preview_only: bool = False


class PartRequestCreate(BaseModel):
    factory_name: str = Field(min_length=1)
    part_name: str = Field(min_length=1)
    part_number: Optional[str] = None
    specifications: dict[str, Any] = Field(default_factory=dict)
    quantity: int = Field(default=1, ge=1)
    urgency: Optional[str] = "normal"
    factory_location: Optional[str] = None
    factory_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    factory_lng: Optional[float] = Field(default=None, ge=-180, le=180)


class RequestStatusUpdate(BaseModel):
    status: str
