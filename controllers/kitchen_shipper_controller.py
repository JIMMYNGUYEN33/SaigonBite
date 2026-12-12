# Author: Phan Nguyen Thao Nhu - 524V0007
from fastapi import APIRouter, Body, Depends, HTTPException

from controllers.auth_controller import require_roles
from dal.db import get_connection
from models.schemas import DeliveryCompleteRequest, DeliveryFailureRequest, KitchenRejectRequest

router = APIRouter(prefix="/api", tags=["3. Kitchen & Shipper (UC3, UC4 - Nhu)"])


@router.get("/shipper/tasks")
def list_delivery_tasks(_user=Depends(require_roles("Shipper", "Admin", "Manager"))):
    conn = get_connection()
    rows = conn.execute("""
        SELECT dt.TaskID, dt.OrderID, dt.ShipperName, dt.CODAmount, dt.DeliveryStatus,
               dt.CompletedAt, dt.FailureReason, dt.PhotoProofUrl,
               o.DeliveryAddress, o.TotalAmount, o.PaymentMethod, o.OrderStatus,
               h.HubName, h.Location AS HubLocation, c.FullName AS CustomerName
        FROM DeliveryTask dt
        JOIN Orders o ON o.OrderID = dt.OrderID
        LEFT JOIN Hub h ON h.HubID = o.HubID
        LEFT JOIN Customer c ON c.CustomerID = o.CustomerID
        ORDER BY CASE WHEN dt.DeliveryStatus IN ('Assigned', 'Delivering') THEN 0 ELSE 1 END,
                 dt.TaskID DESC
    """).fetchall()
    daily_cod = conn.execute("""
        SELECT IFNULL(SUM(Amount), 0) AS TotalCOD
        FROM ShipperCODLedger
        WHERE date(CollectedAt) = date('now', 'localtime')
    """).fetchone()["TotalCOD"]
    conn.close()
    return {
        "DailyCOD": daily_cod,
        "Tasks": [
            {
                "TaskID": row["TaskID"],
                "OrderID": row["OrderID"],
                "ShipperName": row["ShipperName"],
                "CODAmount": row["CODAmount"] or 0,
                "DeliveryStatus": row["DeliveryStatus"],
                "CompletedAt": row["CompletedAt"],
                "FailureReason": row["FailureReason"],
                "PhotoProofUrl": row["PhotoProofUrl"],
                "DeliveryAddress": row["DeliveryAddress"],
                "TotalAmount": row["TotalAmount"],
                "PaymentMethod": row["PaymentMethod"],
                "OrderStatus": row["OrderStatus"],
                "HubName": row["HubName"],
                "HubLocation": row["HubLocation"],
                "CustomerName": row["CustomerName"]
            }
            for row in rows
        ]
    }


@router.put("/kitchen/accept/{order_id}")
def accept_order(order_id: int, _user=Depends(require_roles("Kitchen", "Admin"))):
    conn = get_connection()
    order = conn.execute(
        "SELECT OrderStatus FROM Orders WHERE OrderID = ?", (order_id,)
    ).fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found.")
    if order["OrderStatus"] != "Pending":
        conn.close()
        raise HTTPException(status_code=409, detail="Only pending orders can be accepted.")

    conn.execute(
        "UPDATE KitchenTicket SET KitchenStatus = 'Cooking', UpdatedAt = CURRENT_TIMESTAMP "
        "WHERE OrderID = ? AND KitchenStatus = 'Pending'",
        (order_id,)
    )
    conn.execute("UPDATE Orders SET OrderStatus = 'Cooking' WHERE OrderID = ?", (order_id,))
    conn.commit()
    conn.close()
    return {"message": "Order accepted and moved to cooking.", "OrderID": order_id}


@router.put("/kitchen/reject/{order_id}")
def reject_order(
    order_id: int,
    request: KitchenRejectRequest,
    _user=Depends(require_roles("Kitchen", "Admin"))
):
    conn = get_connection()
    order = conn.execute(
        "SELECT HubID, ItemID, OrderStatus FROM Orders WHERE OrderID = ?", (order_id,)
    ).fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found.")
    if order["OrderStatus"] != "Pending":
        conn.close()
        raise HTTPException(status_code=409, detail="Only pending orders can be rejected.")

    conn.execute(
        "UPDATE KitchenTicket SET KitchenStatus = 'Rejected', RejectReason = ?, UpdatedAt = CURRENT_TIMESTAMP "
        "WHERE OrderID = ?",
        (request.reason.strip(), order_id)
    )
    conn.execute("UPDATE Orders SET OrderStatus = 'Rejected' WHERE OrderID = ?", (order_id,))
    if request.mark_item_unavailable:
        conn.execute("UPDATE MenuItem SET IsAvailable = 0 WHERE ItemID = ?", (order["ItemID"],))
    conn.execute(
        "UPDATE Hub SET ActiveOrders = MAX(0, ActiveOrders - 1), "
        "IsBusy = CASE WHEN MAX(0, ActiveOrders - 1) >= CapacityThreshold THEN 1 ELSE 0 END "
        "WHERE HubID = ?",
        (order["HubID"],)
    )
    conn.commit()
    conn.close()
    return {"message": "Order rejected.", "OrderID": order_id, "reason": request.reason.strip()}


@router.put("/kitchen/ready/{order_id}")
def mark_order_ready(order_id: int, _user=Depends(require_roles("Kitchen", "Admin"))):
    conn = get_connection()
    order = conn.execute(
        "SELECT HubID, OrderStatus, PaymentMethod, TotalAmount FROM Orders WHERE OrderID = ?",
        (order_id,)
    ).fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found.")
    if order["OrderStatus"] != "Cooking":
        conn.close()
        raise HTTPException(status_code=409, detail="Only cooking orders can be marked ready.")
    existing_task = conn.execute(
        "SELECT 1 FROM DeliveryTask WHERE OrderID = ?", (order_id,)
    ).fetchone()
    if existing_task:
        conn.close()
        raise HTTPException(status_code=409, detail="A delivery task already exists for this order.")

    conn.execute(
        "UPDATE KitchenTicket SET KitchenStatus = 'Ready', UpdatedAt = CURRENT_TIMESTAMP WHERE OrderID = ?",
        (order_id,)
    )
    conn.execute("UPDATE Orders SET OrderStatus = 'Ready' WHERE OrderID = ?", (order_id,))
    conn.execute(
        "UPDATE Hub SET ActiveOrders = MAX(0, ActiveOrders - 1), "
        "IsBusy = CASE WHEN MAX(0, ActiveOrders - 1) >= CapacityThreshold THEN 1 ELSE 0 END "
        "WHERE HubID = ?",
        (order["HubID"],)
    )
    cod = order["TotalAmount"] if order["PaymentMethod"] == "COD" else 0
    conn.execute(
        "INSERT INTO DeliveryTask (OrderID, CODAmount, DeliveryStatus) VALUES (?, ?, 'Assigned')",
        (order_id, cod)
    )
    conn.commit()
    conn.close()
    return {"message": "Kitchen order is ready; delivery task assigned.", "OrderID": order_id, "CODToCollect": cod}


@router.put("/shipper/pickup/{order_id}")
def confirm_pickup(order_id: int, _user=Depends(require_roles("Shipper", "Admin"))):
    conn = get_connection()
    task = conn.execute(
        "SELECT TaskID FROM DeliveryTask WHERE OrderID = ? AND DeliveryStatus = 'Assigned' "
        "ORDER BY TaskID DESC LIMIT 1",
        (order_id,)
    ).fetchone()
    if not task:
        conn.close()
        raise HTTPException(status_code=404, detail="Assigned delivery task not found.")

    conn.execute(
        "UPDATE DeliveryTask SET DeliveryStatus = 'Delivering', PickedUpAt = CURRENT_TIMESTAMP WHERE TaskID = ?",
        (task["TaskID"],)
    )
    conn.execute("UPDATE Orders SET OrderStatus = 'Delivering' WHERE OrderID = ?", (order_id,))
    conn.commit()
    conn.close()
    return {"message": "Pickup confirmed.", "OrderID": order_id}


@router.put("/shipper/deliver/{order_id}")
def complete_delivery(
    order_id: int,
    request: DeliveryCompleteRequest = Body(default=DeliveryCompleteRequest()),
    _user=Depends(require_roles("Shipper", "Admin"))
):
    conn = get_connection()
    task = conn.execute("""
        SELECT TaskID, ShipperName, CODAmount
        FROM DeliveryTask
        WHERE OrderID = ? AND DeliveryStatus = 'Delivering'
        ORDER BY TaskID DESC LIMIT 1
    """, (order_id,)).fetchone()
    if not task:
        conn.close()
        raise HTTPException(status_code=404, detail="No delivery task is currently being delivered.")

    order = conn.execute(
        "SELECT PaymentMethod FROM Orders WHERE OrderID = ?", (order_id,)
    ).fetchone()
    if order["PaymentMethod"] == "COD" and not request.cod_collected:
        conn.close()
        raise HTTPException(status_code=400, detail="Confirm COD cash collection before completing delivery.")

    conn.execute(
        "UPDATE DeliveryTask SET DeliveryStatus = 'Completed', CompletedAt = CURRENT_TIMESTAMP WHERE TaskID = ?",
        (task["TaskID"],)
    )
    conn.execute("UPDATE Orders SET OrderStatus = 'Completed' WHERE OrderID = ?", (order_id,))
    if task["CODAmount"] > 0:
        conn.execute(
            "INSERT INTO ShipperCODLedger (TaskID, ShipperName, Amount) VALUES (?, ?, ?)",
            (task["TaskID"], task["ShipperName"], task["CODAmount"])
        )
    daily_cod = conn.execute("""
        SELECT IFNULL(SUM(Amount), 0) AS TotalCOD
        FROM ShipperCODLedger
        WHERE ShipperName = ? AND date(CollectedAt) = date('now', 'localtime')
    """, (task["ShipperName"],)).fetchone()["TotalCOD"]
    conn.commit()
    conn.close()
    return {
        "message": "Delivery completed.",
        "OrderID": order_id,
        "DailyCOD": daily_cod,
        "Alert": "CANH BAO: Vuot han muc giu tien mat!" if daily_cod > 2000000 else "Trong han muc an toan"
    }


@router.put("/shipper/fail/{order_id}")
def report_failed_delivery(
    order_id: int,
    request: DeliveryFailureRequest,
    _user=Depends(require_roles("Shipper", "Admin"))
):
    conn = get_connection()
    task = conn.execute("""
        SELECT TaskID FROM DeliveryTask
        WHERE OrderID = ? AND DeliveryStatus IN ('Assigned', 'Delivering')
        ORDER BY TaskID DESC LIMIT 1
    """, (order_id,)).fetchone()
    if not task:
        conn.close()
        raise HTTPException(status_code=404, detail="Active delivery task not found.")

    conn.execute("""
        UPDATE DeliveryTask
        SET DeliveryStatus = 'Failed', FailureReason = ?, PhotoProofUrl = ?, CompletedAt = CURRENT_TIMESTAMP
        WHERE TaskID = ?
    """, (request.reason.strip(), request.photo_proof_url.strip(), task["TaskID"]))
    conn.execute("UPDATE Orders SET OrderStatus = 'Failed' WHERE OrderID = ?", (order_id,))
    conn.execute("""
        INSERT INTO OfficeAlert (TaskID, AlertType, Message)
        VALUES (?, 'FailedDelivery', ?)
    """, (task["TaskID"], f"Order {order_id}: {request.reason.strip()}"))
    conn.commit()
    conn.close()
    return {"message": "Failed delivery recorded and office alert created.", "OrderID": order_id}


@router.get("/office/alerts")
def list_office_alerts(_user=Depends(require_roles("Admin", "Manager"))):
    conn = get_connection()
    rows = conn.execute("""
        SELECT AlertID, TaskID, AlertType, Message, CreatedAt, IsRead
        FROM OfficeAlert ORDER BY CreatedAt DESC, AlertID DESC
    """).fetchall()
    conn.close()
    return [
        {
            "AlertID": row["AlertID"],
            "TaskID": row["TaskID"],
            "AlertType": row["AlertType"],
            "Message": row["Message"],
            "CreatedAt": row["CreatedAt"],
            "IsRead": bool(row["IsRead"])
        }
        for row in rows
    ]
