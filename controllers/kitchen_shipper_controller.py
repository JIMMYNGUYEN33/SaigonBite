# Author: Phan Nguyen Thao Nhu - 524V0007
from fastapi import APIRouter, HTTPException
from dal.db import get_connection

router = APIRouter(prefix="/api", tags=["3. Kitchen & Shipper (UC5, UC6 - Nhu)"])

@router.put("/kitchen/ready/{order_id}")
def mark_order_ready(order_id: int):
    conn = get_connection()
    order = conn.execute("SELECT * FROM Orders WHERE OrderID = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Khong tim thay don hang!")

    conn.execute("UPDATE KitchenTicket SET KitchenStatus = 'Ready', UpdatedAt = CURRENT_TIMESTAMP WHERE OrderID = ?", (order_id,))
    conn.execute("UPDATE Orders SET OrderStatus = 'Delivering' WHERE OrderID = ?", (order_id,))
    conn.execute("UPDATE Hub SET ActiveOrders = MAX(0, ActiveOrders - 1), IsBusy = 0 WHERE HubID = ?", (order["HubID"],))

    cod = order["TotalAmount"] if order["PaymentMethod"] == "COD" else 0
    conn.execute("INSERT INTO DeliveryTask (OrderID, CODAmount, DeliveryStatus) VALUES (?, ?, 'Assigned')", (order_id, cod))

    conn.commit()
    conn.close()
    return {"message": "Bep da nau xong! Da dieu phoi cho Shipper.", "OrderID": order_id, "CODToCollect": cod}

@router.put("/shipper/deliver/{order_id}")
def complete_delivery(order_id: int):
    conn = get_connection()
    conn.execute("UPDATE DeliveryTask SET DeliveryStatus = 'Delivered', CompletedAt = CURRENT_TIMESTAMP WHERE OrderID = ?", (order_id,))
    conn.execute("UPDATE Orders SET OrderStatus = 'Completed' WHERE OrderID = ?", (order_id,))
    conn.commit()

    row = conn.execute("SELECT IFNULL(SUM(CODAmount), 0) AS TotalCOD FROM DeliveryTask WHERE DeliveryStatus = 'Delivered'").fetchone()
    total_cod = row["TotalCOD"]
    conn.close()

    return {
        "message": "Giao hang thanh cong!",
        "TotalCumulativeCOD": total_cod,
        "Alert": "CANH BAO: Vuot han muc giu tien mat!" if total_cod > 2000000 else "Trong han muc an toan"
    }