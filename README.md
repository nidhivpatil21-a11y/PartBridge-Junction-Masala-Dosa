# PartBridge 2.0 — Industrial Spare Parts Platform (Nagpur Pilot)

PartBridge connects factories that urgently need spare parts with nearby suppliers. It helps factories identify suitable suppliers and decide who to contact first through explainable matching and ranking.

## What Is Included

## Key Features

- **Smart Spare Parts Search:** Search for spare parts using part numbers or names and find matching suppliers based on compatibility, specifications, stock availability and distance.

- **Intelligent Part Matching:** Identifies exact and compatible alternatives using part-number normalisation, alias recognition, bearing dimensions and specification comparison.

- **Supplier Inventory Management:** Allows suppliers to register, upload Excel or CSV inventory files, manage their stock and update availability.

- **Inventory Data Cleaning:** Automatically recognises different column names, cleans part numbers, merges duplicate entries and reports invalid records before importing inventory.

- **Emergency Spare Parts Requests:** Send urgent requests to multiple suppliers and receive their availability, price, quantity and estimated delivery time.

- **Supplier Response Comparison:** Compare supplier responses and choose the most suitable offer based on price, quantity and delivery time.

- **Stock Verification:** Check stock availability through supplier confirmation and view inventory freshness indicators.

- **Supplier Location Map:** View registered suppliers on an interactive map along with their approximate locations and available inventory.

- **Business Impact Analytics:** Estimate potential downtime costs, downtime costs avoided, supplier savings and other pilot performance metrics.

- **Request Tracking:** Track spare part requests and monitor supplier responses and request status from one dashboard.

## Demo Environment

PartBridge includes a fictional supplier network based around Nagpur, Maharashtra, with sample dealers, repair shops and inventory records to demonstrate the platform's features.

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
