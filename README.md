# PartBridge 2.0 — Industrial Spare Parts Platform (Nagpur Pilot)

PartBridge connects factories that urgently need spare parts with nearby suppliers. It helps factories identify suitable suppliers and decide who to contact first through explainable matching and ranking.

## What Is Included

| Area | Features |
|---|---|
| **Matching Engine (Member 3)** | Part-number normalisation, alias recognition, bearing dimensions, specification comparison, explainable 0–100 compatibility score, exact / compatible / possible classification, stock and distance ranking. |
| **Inventory Ingestion (Member 3)** | Upload messy Excel (.xlsx) and CSV files, flexible column recognition, part-number cleaning, duplicate merging, invalid-row reporting and preview before import. |
| **Business Impact (Member 4)** | Downtime cost estimates, downtime cost avoided estimates, supplier savings and pilot metrics. |
| **Emergency Broadcast (Member 4)** | Send stored emergency broadcasts to suppliers, receive accept/reject responses, compare price, quantity and ETA, and track updates. |
| **Trust (Member 4)** | Inventory freshness indicators, verification flags and stock confirmation functionality. |
| **Supplier Map (Member 4)** | Leaflet map showing registered suppliers, approximate locations and listed inventory. |
| **Backend (Member 2)** | FastAPI and SQLite, request tracking, supplier and inventory management, and database migrations. |
| **Frontend (Member 1)** | Single-page dashboard with search, results, inventory upload, requests, broadcasts, supplier portal and analytics. |
| **Demo Data** | Fictional Nagpur supplier network with 5 dealers, 3 repair shops and approximately 60 inventory records. |

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, FastAPI
- **Database:** SQLite
- **Mapping:** Leaflet and OpenStreetMap
- **Data Processing:** Pandas and Excel/CSV processing
- **Deployment:** Docker-compatible hosting platforms such as Render

## Run Locally (Windows)

### 1. Start the Backend

Open PowerShell:

```powershell
cd path\to\prototype_junction2027\backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Backend API: `http://127.0.0.1:8000`

API documentation: `http://127.0.0.1:8000/docs`

Health check: `http://127.0.0.1:8000/health`

### 2. Open the Frontend

The backend also serves the dashboard.

Open:

`http://127.0.0.1:8000/app/`

Alternatively, run the frontend separately in another PowerShell terminal:

```powershell
cd path\to\prototype_junction2027\frontend
python -m http.server 5500
```

Then open `http://127.0.0.1:5500`.

### 3. Run Tests

```powershell
cd path\to\prototype_junction2027\backend
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Demonstration Workflow

1. Open the dashboard and click **Load Sample Data**.
2. Navigate to **Find a Spare Part**.
3. Enter a part number, quantity, factory area and urgency.
4. Review matching suppliers, compatibility scores and recommendations.
5. Navigate to **Supplier Inventory** and upload `sample_data/messy_inventory.csv`.
6. Preview the cleaned inventory and import it.
7. Navigate to **Emergency Broadcast** and create an emergency request.
8. Open the **Supplier Portal** and submit supplier responses.
9. Review the results in **Impact & Analytics**.
10. Open the **Supplier Map** to view supplier locations.

## Key API Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /match` | Find matching spare parts |
| `POST /inventory/upload` | Upload and process supplier inventory |
| `PATCH /inventory/{id}` | Update inventory |
| `POST /inventory/{id}/confirm` | Confirm stock |
| `POST /broadcast/emergency` | Create emergency broadcast |
| `GET /broadcast/{id}` | Retrieve broadcast details |
| `POST /broadcast/{id}/respond` | Submit supplier response |
| `GET /broadcast/supplier/{id}` | Retrieve supplier broadcasts |
| `POST /broadcast/{id}/close` | Close a broadcast |
| `POST /analytics/downtime-avoided` | Calculate estimated downtime avoided |
| `GET /analytics/pilot-metrics` | Retrieve pilot metrics |
| `PATCH /requests/{id}/status` | Update request status |
| `POST /demo/seed` | Load demonstration data |

## Project Limitations

- **No login or role-based authentication:** Anyone can currently act as any supplier. Authentication, authorization and ownership checks are required before real-world deployment.
- **PDF inventory uploads are not supported:** Excel and CSV files are supported.
- **Compatibility scores are heuristic estimates:** Possible matches should always be confirmed with suppliers.
- **Limited bearing specifications:** Built-in standard dimensions cover common 60xx, 62xx and 63xx deep-groove bearings.
- **Approximate distances:** Distances use straight-line calculations multiplied by 1.3, rather than actual road routing.
- **Emergency notifications:** Broadcasts are managed inside the application. No SMS, WhatsApp or email notifications are sent.
- **Fictional demo data:** Sample suppliers and inventory are fictional and should not be presented as real businesses.
- **Map connectivity:** Leaflet and OpenStreetMap tiles require internet access.
- **Database:** SQLite is created on first startup and existing databases are migrated automatically.

## Deployment

The repository includes a root-level `Dockerfile` and `Procfile`.

The Docker deployment is designed to run the FastAPI backend and frontend dashboard together as one service.

For Render:

1. Create a new Web Service.
2. Connect the GitHub repository.
3. Select Docker as the runtime.
4. Deploy using the repository's Dockerfile.
5. Open the generated service URL.
6. Access the dashboard and load sample data.

### Environment Variables

| Variable | Purpose |
|---|---|
| `PARTBRIDGE_DB` | SQLite database file path |
| `PARTBRIDGE_CORS_ORIGINS` | Additional allowed frontend origins |
| `PARTBRIDGE_DISABLE_RESET` | Set to `1` to disable demo-data reset functionality |

**Deployment note:** SQLite data requires persistent storage to survive service restarts. Configure a persistent disk mounted at `/data` if the database path is `/data/partbridge.db`. Render persistent disks require an eligible paid service.

## Future Improvements

- Secure login and role-based access control.
- Real-time supplier notifications through SMS, WhatsApp or email.
- PDF inventory extraction.
- Advanced part compatibility and specification matching.
- Road-distance and travel-time calculations.
- Integration with supplier ERP and inventory systems.

## Project Goal

PartBridge aims to reduce spare-part discovery time, improve supplier coordination and help factories make faster, more informed procurement decisions during urgent maintenance situations.