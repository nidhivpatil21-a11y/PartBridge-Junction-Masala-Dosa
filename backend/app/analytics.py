
def calculate_downtime_cost(hourly_loss, downtime_hours):
    """
    Calculate factory financial loss due to machine downtime.
    """
    if hourly_loss < 0 or downtime_hours < 0:
        raise ValueError("Inputs cannot be negative")

    total_cost = hourly_loss * downtime_hours

    return {
        "hourly_loss": hourly_loss,
        "downtime_hours": downtime_hours,
        "total_downtime_cost": round(total_cost, 2)
    }


def calculate_supplier_savings(
    original_price,
    alternative_price,
    quantity
):
    """
    Calculate savings when purchasing from an alternative supplier.
    """
    if original_price < 0 or alternative_price < 0:
        raise ValueError("Prices cannot be negative")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    savings_per_unit = original_price - alternative_price
    total_savings = savings_per_unit * quantity

    return {
        "original_price": original_price,
        "alternative_price": alternative_price,
        "quantity": quantity,
        "savings_per_unit": round(savings_per_unit, 2),
        "total_savings": round(total_savings, 2)
    }



def calculate_downtime_avoided(
    hourly_loss,
    hours_without_local,
    hours_with_local,
    part_cost=0.0,
):
    """Estimate downtime loss avoided by sourcing a part locally.

    hours_without_local: expected wait if the part must come from far away.
    hours_with_local:    expected wait using a nearby supplier.
    This is an ESTIMATE based on the numbers the factory enters, not a
    guaranteed saving.
    """
    if min(hourly_loss, hours_without_local, hours_with_local, part_cost) < 0:
        raise ValueError("Inputs cannot be negative")

    hours_saved = max(0.0, hours_without_local - hours_with_local)
    loss_without = hourly_loss * hours_without_local
    loss_with = hourly_loss * hours_with_local
    avoided = hourly_loss * hours_saved

    return {
        "hourly_loss": hourly_loss,
        "hours_without_local_supplier": hours_without_local,
        "hours_with_local_supplier": hours_with_local,
        "hours_saved": round(hours_saved, 2),
        "downtime_cost_without_local": round(loss_without, 2),
        "downtime_cost_with_local": round(loss_with, 2),
        "estimated_downtime_cost_avoided": round(avoided, 2),
        "part_cost": round(part_cost, 2),
        "estimated_net_benefit": round(avoided - part_cost, 2),
        "is_estimate": True,
        "disclaimer": "Estimate based on the values you entered; actual savings are not guaranteed.",
    }
