
from contextlib import asynccontextmanager
from pathlib import Path

import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .analytics_routes import router as analytics_router
from .broadcast_routes import router as broadcast_router
from .inventory_routes import router as inventory_router
from .demo_routes import router as demo_router
from . import services
import sqlite3

from .database import (
    initialize_database,
    add_supplier,
    get_suppliers,
    add_inventory,
    get_inventory,
    search_inventory,
    add_request,
    get_requests,
    update_request_status,
    REQUEST_STATUSES
)

from .schemas import (
    SupplierCreate,
    InventoryCreate,
    PartRequestCreate,
    RequestStatusUpdate
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


# Dashboard files live next to the backend folder (served at /app/).
_FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

app = FastAPI(
    title="PartBridge Backend",
    description="Industrial Spare Parts Marketplace API",
    version="2.0",
    lifespan=lifespan
)

app.include_router(analytics_router)

app.include_router(broadcast_router)

# NOTE: the fixed /inventory/search and /inventory routes below are declared
# before this router so they take priority over /inventory/{item_id}.

# Allow the React frontend to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5500",
        "http://127.0.0.1:5500"
    ] + [o.strip() for o in os.environ.get("PARTBRIDGE_CORS_ORIGINS", "").split(",") if o.strip()],
    # any local port (python -m http.server, Live Server, Vite, ...)
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# HOME
@app.get("/", include_in_schema=False)
def home(request: Request):
    # A person opening the site in a browser lands on the dashboard;
    # API clients (and the tests) still get the JSON status.
    if "text/html" in request.headers.get("accept", "") and _FRONTEND_DIR.is_dir():
        return RedirectResponse("/app/")
    return {
        "message": "PartBridge Backend Running",
        "status": "success"
    }


# HEALTH CHECK
@app.get("/health")
def health():
    return {"status": "healthy"}


# REGISTER SUPPLIER
@app.post("/suppliers", status_code=201)
def create_supplier(supplier: SupplierCreate):

    supplier_id = add_supplier(supplier)

    return {
        "message": "Supplier registered successfully",
        "supplier_id": supplier_id
    }


# GET ALL SUPPLIERS
@app.get("/suppliers")
def list_suppliers():
    return get_suppliers()


# ADD INVENTORY
@app.post("/inventory", status_code=201)
def create_inventory(item: InventoryCreate):

    try:
        item_id = add_inventory(item)

        return {
            "message": "Inventory added successfully",
            "item_id": item_id
        }

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=404,
            detail="Supplier does not exist"
        )


# GET INVENTORY
@app.get("/inventory")
def list_inventory():
    return get_inventory()


# SEARCH INVENTORY
@app.get("/inventory/search")
def search_parts(q: str):

    if not q.strip():
        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty"
        )

    results = search_inventory(q)

    return {
        "query": q,
        "count": len(results),
        "results": results
    }


# SUBMIT FACTORY REQUEST
@app.post("/requests", status_code=201)
def create_part_request(request: PartRequestCreate):

    request_id = add_request(request)

    return {
        "message": "Part request submitted successfully",
        "request_id": request_id
    }


# GET ALL FACTORY REQUESTS
@app.get("/requests")
def list_part_requests():
    return get_requests()


# UPDATE REQUEST STATUS
@app.patch("/requests/{request_id}/status")
def change_request_status(request_id: int, body: RequestStatusUpdate):
    if body.status not in REQUEST_STATUSES:
        raise HTTPException(
            status_code=400,
            detail="Status must be one of: " + ", ".join(REQUEST_STATUSES)
        )
    if not update_request_status(request_id, body.status):
        raise HTTPException(status_code=404, detail="Request not found")
    return {"message": "Request status updated", "request_id": request_id,
            "status": body.status}


# MATCHING ENDPOINT - Member 3's compatibility engine (PartBridge Intelligence)
@app.post("/match")
def match_parts(request: PartRequestCreate):

    try:
        return services.run_match(request, save=True)
    except LookupError:
        raise HTTPException(
            status_code=404,
            detail="No supplier inventory available"
        )


# Registered last so /inventory/search and /inventory (GET) keep priority.
app.include_router(inventory_router)
app.include_router(demo_router)

if _FRONTEND_DIR.is_dir():
    app.mount("/app", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
