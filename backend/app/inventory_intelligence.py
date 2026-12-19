
from datetime import datetime, timezone, timedelta


def get_stock_freshness(last_updated, current_time=None):
    """
    Classify inventory freshness using its last updated timestamp.

    Expected timestamp format:
    2026-12-18T10:30:00+00:00
    """

    if not last_updated:
        return "Unknown"

    try:
        updated_time = datetime.fromisoformat(
            last_updated.replace("Z", "+00:00")
        )

        if updated_time.tzinfo is None:
            updated_time = updated_time.replace(
                tzinfo=timezone.utc
            )

        now = current_time or datetime.now(timezone.utc)

        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        age = now - updated_time

        if age < timedelta(0):
            return "Invalid timestamp"

        if age <= timedelta(hours=24):
            return "Fresh"

        elif age <= timedelta(days=7):
            return "Recent"

        else:
            return "Stale"

    except (ValueError, TypeError, AttributeError):
        return "Invalid timestamp"


def get_verification_status(is_verified):
    """
    Return supplier verification status.
    """

    if is_verified is True:
        return "Verified"

    return "Unverified"


def get_inventory_intelligence(
    last_updated,
    is_verified
):
    """
    Return freshness and verification information together.
    """

    return {
        "stock_freshness": get_stock_freshness(last_updated),
        "verification_status": get_verification_status(
            is_verified
        )
    }
