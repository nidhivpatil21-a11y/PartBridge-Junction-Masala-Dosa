
from datetime import datetime, timezone

from app.analytics import (
    calculate_downtime_cost,
    calculate_supplier_savings
)

from app.inventory_intelligence import (
    get_stock_freshness,
    get_verification_status
)

from app.emergency_broadcast import (
    prepare_emergency_broadcast
)


def test_downtime_calculation():
    result = calculate_downtime_cost(5000, 3)
    assert result["total_downtime_cost"] == 15000


def test_supplier_savings():
    result = calculate_supplier_savings(1200, 950, 10)
    assert result["total_savings"] == 2500


def test_stock_freshness():
    now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    updated = "2026-12-18T10:00:00+00:00"

    assert get_stock_freshness(updated, now) == "Fresh"


def test_supplier_verification():
    assert get_verification_status(True) == "Verified"
    assert get_verification_status(False) == "Unverified"


def test_emergency_broadcast():
    suppliers = [
        {"id": 1, "name": "ABC Industries", "phone": "9876543210"},
        {"id": 2, "name": "XYZ Components", "phone": "9876543211"}
    ]

    result = prepare_emergency_broadcast(
        "Nagpur Factory",
        "Industrial Bearing",
        10,
        suppliers
    )

    assert result["status"] == "prepared"
    assert result["total_recipients"] == 2
    assert result["recipients"][0]["response_status"] == "pending"
