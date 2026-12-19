import base64

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

CSV = (b"Description,Part No,Qty\n"
       b"Deep Groove Bearing 6205 Rubber Sealed,6205-2RS,12\n"
       b"V Belt A42,A42,6\n")


def _supplier(name="Hingna Supplier", location="Hingna MIDC, Nagpur"):
    r = client.post("/suppliers", json={"name": name, "location": location, "phone": "9000000000"})
    assert r.status_code == 201
    return r.json()["supplier_id"]


def _upload(supplier_id, data=CSV, name="stock.csv", **extra):
    body = {"supplier_id": supplier_id, "filename": name,
            "content_base64": base64.b64encode(data).decode()}
    body.update(extra)
    return client.post("/inventory/upload", json=body)


def test_upload_preview_then_save():
    sid = _supplier()
    preview = _upload(sid, preview_only=True).json()
    assert preview["saved"] is False and client.get("/inventory").json() == []
    saved = _upload(sid).json()
    assert saved["saved"] is True and saved["database"]["created"] == 2
    again = _upload(sid).json()  # re-upload updates instead of duplicating
    assert again["database"]["updated"] == 2 and len(client.get("/inventory").json()) == 2


def test_upload_errors():
    sid = _supplier()
    assert _upload(999).status_code == 404
    assert _upload(sid, name="x.pdf").status_code == 400
    assert _upload(sid, data=b"\n").status_code == 400
    bad = client.post("/inventory/upload", json={
        "supplier_id": sid, "filename": "a.csv", "content_base64": "!!!"})
    assert bad.status_code == 400


def test_match_finds_exact_and_saves_request():
    sid = _supplier()
    _upload(sid)
    r = client.post("/match", json={
        "factory_name": "MIHAN Plant", "part_name": "6205-2RS", "part_number": "6205-2RS",
        "quantity": 10, "urgency": "critical", "factory_location": "MIHAN"})
    assert r.status_code == 200
    data = r.json()
    assert data["count"] >= 1
    best = data["suppliers"][0]
    assert best["match_type"] == "exact" and best["distance_km"] is not None
    assert data["recommendation"]["headline"].startswith("Best option")
    assert client.get("/requests").json()[0]["status"] == "matched"
    metrics = client.get("/analytics/pilot-metrics").json()
    assert metrics["requests_with_suitable_match"] == 1 and metrics["match_rate_percent"] == 100.0


def test_match_without_inventory_is_404():
    r = client.post("/match", json={"factory_name": "F", "part_name": "Bearing", "quantity": 1})
    assert r.status_code == 404


def test_match_no_suitable_result_marks_request():
    sid = _supplier()
    _upload(sid)
    r = client.post("/match", json={"factory_name": "F", "part_name": "Hydraulic Pump", "quantity": 1})
    assert r.status_code == 200 and r.json()["count"] == 0
    assert client.get("/requests").json()[0]["status"] == "no_match"


def test_broadcast_response_workflow():
    a, b = _supplier("A Supplier"), _supplier("B Supplier", "Butibori MIDC")
    _upload(a)
    created = client.post("/broadcast/emergency", json={
        "factory_name": "Nagpur Factory", "part_name": "6205-2RS", "quantity": 5,
        "urgency": "critical"}).json()
    bid = created["broadcast_id"]
    assert created["total_recipients"] == 2
    assert created["recipients"][0]["supplier_id"] == a  # supplier with stock is listed first
    assert created["recipients"][0]["has_matching_stock"] is True
    assert client.post(f"/broadcast/{bid}/respond", json={
        "supplier_id": a, "status": "accepted", "price": 190, "quantity_available": 12,
        "eta_hours": 2}).status_code == 200
    assert client.post(f"/broadcast/{bid}/respond", json={
        "supplier_id": b, "status": "rejected"}).status_code == 200
    state = client.get(f"/broadcast/{bid}").json()
    assert state["summary"] == {"total": 2, "pending": 0, "accepted": 1, "rejected": 1}
    assert len(client.get(f"/broadcast/supplier/{a}").json()) == 1
    # validation + closing
    assert client.post(f"/broadcast/{bid}/respond", json={
        "supplier_id": a, "status": "accepted"}).status_code == 400
    assert client.post(f"/broadcast/{bid}/respond", json={
        "supplier_id": 999, "status": "rejected"}).status_code == 404
    assert client.post(f"/broadcast/{bid}/close").status_code == 200
    assert client.post(f"/broadcast/{bid}/respond", json={
        "supplier_id": a, "status": "rejected"}).status_code == 409
    assert client.get("/broadcast/9999").status_code == 404


def test_stock_confirm_and_update():
    sid = _supplier()
    _upload(sid)
    item = client.get("/inventory").json()[0]
    assert item["verification_status"] == "Unverified"
    assert client.post(f"/inventory/{item['id']}/confirm").status_code == 200
    updated = [i for i in client.get("/inventory").json() if i["id"] == item["id"]][0]
    assert updated["verification_status"] == "Verified" and updated["stock_freshness"] == "Fresh"
    assert client.patch(f"/inventory/{item['id']}", json={"quantity": 99}).status_code == 200
    assert client.patch(f"/inventory/{item['id']}", json={}).status_code == 400
    assert client.post("/inventory/9999/confirm").status_code == 404
    assert client.delete(f"/inventory/{item['id']}").status_code == 200


def test_request_status_update():
    rid = client.post("/requests", json={"factory_name": "F", "part_name": "P"}).json()["request_id"]
    assert client.patch(f"/requests/{rid}/status", json={"status": "fulfilled"}).status_code == 200
    assert client.patch(f"/requests/{rid}/status", json={"status": "bogus"}).status_code == 400
    assert client.patch("/requests/999/status", json={"status": "fulfilled"}).status_code == 404


def test_downtime_avoided_endpoint():
    r = client.post("/analytics/downtime-avoided", json={
        "hourly_loss": 5000, "hours_without_local": 12, "hours_with_local": 3, "part_cost": 2000})
    data = r.json()
    assert data["estimated_downtime_cost_avoided"] == 45000
    assert data["estimated_net_benefit"] == 43000 and data["is_estimate"] is True


def test_demo_seed_and_end_to_end_search():
    first = client.post("/demo/seed")
    assert first.status_code == 200 and first.json()["suppliers"] == 8
    assert client.post("/demo/seed").status_code == 409
    assert client.post("/demo/seed?reset=true").status_code == 200
    sup = client.get("/suppliers").json()
    assert all(s["latitude"] is not None for s in sup)
    r = client.post("/match", json={
        "factory_name": "MIHAN Plant", "part_name": "Deep Groove Bearing 6205 Rubber Sealed",
        "quantity": 4, "urgency": "critical", "factory_location": "MIHAN"}).json()
    assert r["count"] > 0 and r["suppliers"][0]["compatibility_score"] > 50
    assert client.get("/analytics/pilot-metrics").json()["suppliers"] == 8


def test_sample_supplier_names_have_no_demo_prefix():
    client.post("/demo/seed")
    names = [s["name"] for s in client.get("/suppliers").json()]
    assert names and not any(n.lower().startswith("demo") for n in names)


def test_home_redirects_browsers_but_returns_json_to_api_clients():
    assert client.get("/").json()["status"] == "success"
    r = client.get("/", headers={"accept": "text/html"}, follow_redirects=False)
    assert r.status_code in (200, 307)
