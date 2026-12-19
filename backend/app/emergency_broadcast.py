
def prepare_emergency_broadcast(
    factory_name,
    part_name,
    quantity,
    suppliers
):
    """
    Prepare an emergency request for selected suppliers.
    This function prepares the broadcast but does not send messages.
    """

    if not factory_name.strip():
        raise ValueError("Factory name is required")

    if not part_name.strip():
        raise ValueError("Part name is required")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero")

    if not suppliers:
        return {
            "status": "no_suppliers",
            "message": "No suppliers available for broadcast",
            "recipients": []
        }

    recipients = []

    for supplier in suppliers:
        recipients.append({
            "supplier_id": supplier.get("id"),
            "supplier_name": supplier.get("name"),
            "phone": supplier.get("phone"),
            "response_status": "pending"
        })

    message = (
        f"URGENT PART REQUEST from {factory_name}. "
        f"Required part: {part_name}. "
        f"Quantity: {quantity}. "
        "Please respond with availability as soon as possible."
    )

    return {
        "status": "prepared",
        "priority": "emergency",
        "factory_name": factory_name,
        "part_name": part_name,
        "quantity": quantity,
        "message": message,
        "total_recipients": len(recipients),
        "recipients": recipients
    }
