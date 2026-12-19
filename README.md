# PartBridge 2.0 — Industrial Spare Parts Platform (Nagpur pilot)

PartBridge connects factories that urgently need a spare part with nearby suppliers, and helps them
decide **who to contact first** with an explainable ranking.

## What is included

| Area | Features |
|---|---|
| **Matching engine** (Member 3) | Part-number normalisation (`6205-2RS` = `6205 2rs`), alias/seal recognition, standard bearing dimensions, spec comparison, explainable 0–100 compatibility score, **exact / compatible / possible** classification, stock + distance + verification ranking, plain-language recommendation |
| **Inventory ingestion** (Member 3) | Upload messy `.xlsx` / `.csv`; flexible column names, title rows, `;`/tab delimiters; cleans part numbers & names, infers category, merges duplicates, rejects bad rows with reasons; preview before import |
| **Business impact** (Member 4) | Downtime cost, **downtime cost avoided** (estimate), supplier savings, measured pilot metrics |
| **Emergency broadcast** (Member 4) | Stored broadcast → every supplier gets it in their **Supplier Portal** → accept (price/qty/ETA) or reject → factory sees live updates (3 s polling) → close |
| **Trust** (Member 4) | Freshness (Fresh/Recent/Stale), verification flag, “Confirm stock” button (refreshes timestamp) |
| **Map** (Member 4) | Leaflet map of registered suppliers (stored lat/lng, or approximate area centre), listed stock per supplier, distance from your factory area |
| **Backend** (Member 2) | FastAPI + SQLite, request status tracking, supplier/inventory management, safe DB migrations |
| **Frontend** (Member 1) | Single-page dashboard: search, results, upload, requests, broadcast, supplier portal, analytics |
| **Demo data** | “Load sample data” button seeds a **fictional** Nagpur network: 5 dealers + 3 repair shops, ~60 inventory records |

## Run locally (Windows PowerShell)

### 1. Backend
```powershell
cd path\to\prototype_junction2027\backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```
API: `http://127.0.0.1:8000` · docs: `http://127.0.0.1:8000/docs` · health: `/health`

### 2. Frontend (second terminal)
```powershell
cd path\to\prototype_junction2027\frontend
python -m http.server 5500
```
Open `http://127.0.0.1:5500`. The sidebar menu switches between screens (Home, Find Spare Parts, Supplier Inventory, Factory Requests, Emergency Broadcast, Supplier Portal, Impact & Analytics).

### 3. Tests
```powershell
cd path\to\prototype_junction2027\backend
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## 3-minute demo script
1. Click **Load sample data** (fictional Nagpur network).
2. **Find a Spare Part**: factory area `MIHAN`, part `Deep Groove Bearing 6205 Rubber Sealed`, qty 4, urgency *Critical*. Show exact vs possible matches, distances, reasons and warnings.
3. **Inventory → Upload**: pick a supplier and upload `sample_data/messy_inventory.csv` → *Preview cleaning* → *Import*.
4. **Emergency Broadcast**: send it, then in **Supplier Portal** switch suppliers and accept with different prices; watch the factory table update.
5. **Impact & Analytics**: downtime-cost-avoided estimate and pilot metrics. Open **Supplier Map**.

## Key API endpoints
`POST /match` · `POST /inventory/upload` (base64 JSON, `preview_only`) · `PATCH /inventory/{id}` · `POST /inventory/{id}/confirm` ·
`POST /broadcast/emergency` · `GET /broadcast/{id}` · `POST /broadcast/{id}/respond` · `GET /broadcast/supplier/{id}` · `POST /broadcast/{id}/close` ·
`POST /analytics/downtime-avoided` · `GET /analytics/pilot-metrics` · `PATCH /requests/{id}/status` · `POST /demo/seed[?reset=true]`

## Honest limitations (say these to the judges before they ask)
- **No login / roles.** Anyone can act as any supplier. Password hashing, role-based authorization, ownership checks and inventory reservation must be added before real deployment.
- **PDF inventory upload is not supported** (Excel/CSV only).
- Compatibility scores are **heuristic estimates**; “possible” matches always carry a “confirm with supplier” warning. Built-in standard dimensions cover common 60xx/62xx/63xx deep-groove bearings only.
- Distances are straight-line × 1.3 between area centres or stored coordinates, not road routing. Area-centre positions are approximate.
- Emergency broadcast is an in-app workflow; **no SMS/WhatsApp/email is sent**. Responses refresh by polling, not websockets.
- Sample suppliers and inventory are **fictional**; do not present them as real businesses. Pilot metrics reflect searches actually run in this database.
- The map needs internet access for Leaflet and OpenStreetMap tiles (the supplier table below the map works offline).
- SQLite database `backend/partbridge.db` is created on first start; existing databases are migrated automatically.

## One-server run (no second terminal)
After starting the backend, open `http://127.0.0.1:8000/app/` — the backend also serves the dashboard.
For a separate frontend host, set `window.PARTBRIDGE_API_URL = "https://your-api"` before `script.js` loads.

## Deploying (Render / Railway / Fly / any Docker host)
The repository root contains a `Dockerfile` (and a `Procfile`). One service runs the API **and** the dashboard.

1. Create a web service from this folder using the Dockerfile (or start command in `Procfile`).
2. Open `https://<your-host>/` — browsers are sent to the dashboard at `/app/`. Health check: `/health`.
3. Click **Load sample data** once, then run the demo script above.

Environment variables (all optional):

| Variable | Purpose |
|---|---|
| `PARTBRIDGE_DB` | Path of the SQLite file. Point it at a persistent disk (the Docker image uses `/data/partbridge.db`) or data is lost on restart on free hosts. |
| `PARTBRIDGE_CORS_ORIGINS` | Comma-separated extra origins, only needed if the dashboard is hosted on a different domain than the API. |
| `PARTBRIDGE_DISABLE_RESET` | Set to `1` after loading the sample data so nobody can wipe it with "Load sample data" → replace. |

Before presenting: load the sample data, run a search, send one emergency broadcast and answer it in the Supplier Portal.
