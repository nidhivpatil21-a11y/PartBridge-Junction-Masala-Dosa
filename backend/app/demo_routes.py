import os

from fastapi import APIRouter, HTTPException

from . import demo_data

router = APIRouter(prefix="/demo", tags=["Demo"])


@router.post("/seed")
def seed_demo(reset: bool = False):
    """Load a sample Nagpur pilot network of fictional suppliers (8 suppliers, ~60 parts)."""
    if reset and os.environ.get("PARTBRIDGE_DISABLE_RESET") == "1":
        raise HTTPException(status_code=403, detail="Resetting data is disabled on this server")
    try:
        return demo_data.seed(reset=reset)
    except FileExistsError as error:
        raise HTTPException(status_code=409, detail=str(error))
