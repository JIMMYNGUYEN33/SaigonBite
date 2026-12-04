# Author: Nguyen Gia Phuc - 524K0011
from fastapi import APIRouter
from dal.db import get_connection
from models.schemas import HubCreate

router = APIRouter(prefix="/api/admin", tags=["1. Admin & Reports (UC1, UC2 - Phuc)"])

@router.post("/hubs")
def create_hub(hub: HubCreate):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Hub (HubName, Location, CapacityThreshold) VALUES (?, ?, ?)",
        (hub.hub_name, hub.location, hub.capacity_threshold)
    )
    conn.commit()
    hub_id = cur.lastrowid
    conn.close()
    return {"message": "Them Hub thanh cong!", "hub_id": hub_id}

@router.put("/menu/{item_id}/availability")
def toggle_menu_availability(item_id: int, is_available: bool):
    conn = get_connection()
    conn.execute("UPDATE MenuItem SET IsAvailable = ? WHERE ItemID = ?", (1 if is_available else 0, item_id))
    conn.commit()
    conn.close()
    return {"message": "Da mo ban lai mon!" if is_available else "Da bao HET MON!"}

@router.get("/reports")
def get_reports():
    conn = get_connection()
    rev = conn.execute("SELECT IFNULL(SUM(TotalAmount), 0) AS TotalRevenue, COUNT(*) AS TotalOrders FROM Orders").fetchone()
    hubs = conn.execute("SELECT HubID, HubName, ActiveOrders, CapacityThreshold, IsBusy FROM Hub").fetchall()
    conn.close()
    return {
        "TotalRevenue": rev["TotalRevenue"],
        "TotalOrders": rev["TotalOrders"],
        "HubWorkload": [
            {
                "HubID": h["HubID"],
                "HubName": h["HubName"],
                "ActiveOrders": h["ActiveOrders"],
                "CapacityThreshold": h["CapacityThreshold"],
                "Status": "BUSY (Overloaded)" if h["IsBusy"] else "Available"
            } for h in hubs
        ]
    }