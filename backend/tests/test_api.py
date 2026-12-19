
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200


def test_create_supplier():
    response = client.post(
        "/suppliers",
        json={
            "name": "Test Supplier",
            "email": "test@example.com",
            "phone": "1234567890",
            "location": "Pune"
        }
    )

    assert response.status_code == 201
    assert "supplier_id" in response.json()


def test_create_factory_request():
    response = client.post(
        "/requests",
        json={
            "factory_name": "Test Factory",
            "part_name": "Ball Bearing",
            "part_number": "6205 ZZ",
            "specifications": {
                "bore_mm": 25
            },
            "quantity": 2
        }
    )

    assert response.status_code == 201
    assert "request_id" in response.json()


def test_negative_quantity_rejected():
    response = client.post(
        "/requests",
        json={
            "factory_name": "Test Factory",
            "part_name": "Bearing",
            "quantity": -5
        }
    )

    assert response.status_code == 422



def test_analytics_downtime_endpoint():
    response = client.post(
        "/analytics/downtime",
        json={"hourly_loss": 5000, "downtime_hours": 3}
    )
    assert response.status_code == 200
    assert response.json()["total_downtime_cost"] == 15000


def test_analytics_savings_endpoint():
    response = client.post(
        "/analytics/savings",
        json={"original_price": 1200, "alternative_price": 950, "quantity": 10}
    )
    assert response.status_code == 200
    assert response.json()["total_savings"] == 2500


def test_emergency_broadcast_no_suppliers():
    response = client.post(
        "/broadcast/emergency",
        json={"factory_name": "Nagpur Factory", "part_name": "Bearing", "quantity": 4}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "no_suppliers"


def test_emergency_broadcast_with_supplier():
    created = client.post(
        "/suppliers",
        json={"name": "Nagpur Components", "phone": "9876543210", "location": "Nagpur"}
    )
    assert created.status_code == 201
    response = client.post(
        "/broadcast/emergency",
        json={"factory_name": "Nagpur Factory", "part_name": "Bearing", "quantity": 4}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "prepared"
    assert response.json()["total_recipients"] == 1


def test_inventory_includes_freshness_and_verification():
    supplier = client.post(
        "/suppliers",
        json={"name": "Verified Components", "location": "Nagpur"}
    ).json()
    created = client.post(
        "/inventory",
        json={
            "part_number": "6205-2RS",
            "part_name": "Ball Bearing",
            "category": "Bearing",
            "quantity": 12,
            "supplier_id": supplier["supplier_id"],
            "is_verified": True
        }
    )
    assert created.status_code == 201
    inventory = client.get("/inventory").json()
    assert inventory[0]["stock_freshness"] == "Fresh"
    assert inventory[0]["verification_status"] == "Verified"
    assert inventory[0]["is_verified"] is True
