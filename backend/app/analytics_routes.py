
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .analytics import (
    calculate_downtime_cost,
    calculate_downtime_avoided,
    calculate_supplier_savings
)

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


class DowntimeRequest(BaseModel):
    hourly_loss: float = Field(ge=0)
    downtime_hours: float = Field(ge=0)


class SavingsRequest(BaseModel):
    original_price: float = Field(ge=0)
    alternative_price: float = Field(ge=0)
    quantity: int = Field(gt=0)


@router.post("/downtime")
def downtime_calculator(data: DowntimeRequest):
    try:
        return calculate_downtime_cost(
            data.hourly_loss,
            data.downtime_hours
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.post("/savings")
def savings_calculator(data: SavingsRequest):
    try:
        return calculate_supplier_savings(
            data.original_price,
            data.alternative_price,
            data.quantity
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )



class DowntimeAvoidedRequest(BaseModel):
    hourly_loss: float = Field(ge=0)
    hours_without_local: float = Field(ge=0)
    hours_with_local: float = Field(ge=0)
    part_cost: float = Field(default=0, ge=0)


@router.post("/downtime-avoided")
def downtime_avoided_calculator(data: DowntimeAvoidedRequest):
    try:
        return calculate_downtime_avoided(
            data.hourly_loss,
            data.hours_without_local,
            data.hours_with_local,
            data.part_cost
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/pilot-metrics")
def pilot_metrics_endpoint():
    """Measured pilot metrics from requests actually searched in this database."""
    from .database import pilot_metrics
    return pilot_metrics()
