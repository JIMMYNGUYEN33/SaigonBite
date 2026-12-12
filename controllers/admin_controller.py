# Author: Nguyen Gia Phuc - 524K0011
import sqlite3
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from dal.db import get_connection
from controllers.auth_controller import require_roles
from models.schemas import BrandCreate, BrandUpdate, HubCreate, HubUpdate, MenuItemCreate, MenuItemUpdate

router = APIRouter(prefix="/api/admin", tags=["1. Admin & Reports (UC1, UC2 - Phuc)"])

@router.post("/hubs")
def create_hub(hub: HubCreate, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Hub (HubName, Location, CapacityThreshold, MaxDeliveryDistanceKm) VALUES (?, ?, ?, ?)",
        (hub.hub_name.strip(), hub.location.strip(), hub.capacity_threshold, hub.max_delivery_distance_km)
    )
    conn.commit()
    hub_id = cur.lastrowid
    conn.close()
    return {"message": "Them Hub thanh cong!", "hub_id": hub_id}

@router.put("/hubs/{hub_id}")
def update_hub(hub_id: int, update: HubUpdate, _admin=Depends(require_roles("Admin"))):
    fields = {
        "HubName": update.hub_name.strip() if update.hub_name is not None else None,
        "Location": update.location.strip() if update.location is not None else None,
        "CapacityThreshold": update.capacity_threshold,
        "MaxDeliveryDistanceKm": update.max_delivery_distance_km
    }
    changes = {column: value for column, value in fields.items() if value is not None}
    if not changes:
        raise HTTPException(status_code=400, detail="No hub fields were provided.")

    conn = get_connection()
    current = conn.execute(
        "SELECT ActiveOrders FROM Hub WHERE HubID = ?", (hub_id,)
    ).fetchone()
    if not current:
        conn.close()
        raise HTTPException(status_code=404, detail="Hub not found.")
    if "CapacityThreshold" in changes:
        changes["IsBusy"] = int(current["ActiveOrders"] >= changes["CapacityThreshold"])
    assignments = ", ".join(f"{column} = ?" for column in changes)
    conn.execute(
        f"UPDATE Hub SET {assignments} WHERE HubID = ?",
        (*changes.values(), hub_id)
    )
    conn.commit()
    conn.close()
    return {"message": "Hub updated.", "hub_id": hub_id}

@router.delete("/hubs/{hub_id}")
def delete_hub(hub_id: int, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    hub = conn.execute("SELECT ActiveOrders FROM Hub WHERE HubID = ?", (hub_id,)).fetchone()
    if not hub:
        conn.close()
        raise HTTPException(status_code=404, detail="Hub not found.")
    order_count = conn.execute("SELECT COUNT(*) AS Count FROM Orders WHERE HubID = ?", (hub_id,)).fetchone()["Count"]
    if order_count or hub["ActiveOrders"]:
        conn.close()
        raise HTTPException(status_code=409, detail="Hub has order history or active workload and cannot be deleted.")
    conn.execute("DELETE FROM MenuItem WHERE HubID = ?", (hub_id,))
    conn.execute("DELETE FROM Hub WHERE HubID = ?", (hub_id,))
    conn.commit()
    conn.close()
    return {"message": "Hub deleted.", "hub_id": hub_id}

@router.put("/menu/{item_id}/availability")
def toggle_menu_availability(item_id: int, is_available: bool, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE MenuItem SET IsAvailable = ? WHERE ItemID = ? AND IsActive = 1",
        (1 if is_available else 0, item_id)
    )
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Menu item not found.")
    conn.commit()
    conn.close()
    return {"message": "Da mo ban lai mon!" if is_available else "Da bao HET MON!"}

@router.get("/menu")
def list_menu_items(_admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    rows = conn.execute("""
        SELECT m.ItemID, m.HubID, h.HubName, m.BrandName, m.ItemName, m.Price,
               m.IsAvailable, m.IsActive
        FROM MenuItem m
        LEFT JOIN Hub h ON h.HubID = m.HubID
        ORDER BY h.HubName, m.BrandName, m.ItemName
    """).fetchall()
    conn.close()
    return [
        {
            "ItemID": row["ItemID"],
            "HubID": row["HubID"],
            "HubName": row["HubName"],
            "BrandName": row["BrandName"],
            "ItemName": row["ItemName"],
            "Price": row["Price"],
            "IsAvailable": bool(row["IsAvailable"]),
            "IsActive": bool(row["IsActive"])
        }
        for row in rows
    ]

@router.post("/menu", status_code=201)
def create_menu_item(item: MenuItemCreate, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    hub = conn.execute("SELECT 1 FROM Hub WHERE HubID = ?", (item.hub_id,)).fetchone()
    brand = conn.execute(
        "SELECT 1 FROM VirtualBrand WHERE BrandName = ? COLLATE NOCASE",
        (item.brand_name.strip(),)
    ).fetchone()
    if not hub:
        conn.close()
        raise HTTPException(status_code=404, detail="Hub not found.")
    if not brand:
        conn.close()
        raise HTTPException(status_code=404, detail="Brand not found.")
    cursor = conn.execute("""
        INSERT INTO MenuItem (HubID, BrandName, ItemName, Price, IsAvailable, IsActive)
        VALUES (?, ?, ?, ?, 1, 1)
    """, (item.hub_id, item.brand_name.strip(), item.item_name.strip(), item.price))
    conn.commit()
    item_id = cursor.lastrowid
    conn.close()
    return {"ItemID": item_id, "HubID": item.hub_id, "BrandName": item.brand_name.strip(),
            "ItemName": item.item_name.strip(), "Price": item.price, "IsAvailable": True, "IsActive": True}

@router.put("/menu/{item_id}")
def update_menu_item(item_id: int, update: MenuItemUpdate, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    current = conn.execute("SELECT * FROM MenuItem WHERE ItemID = ?", (item_id,)).fetchone()
    if not current:
        conn.close()
        raise HTTPException(status_code=404, detail="Menu item not found.")

    fields = {
        "HubID": update.hub_id,
        "BrandName": update.brand_name.strip() if update.brand_name is not None else None,
        "ItemName": update.item_name.strip() if update.item_name is not None else None,
        "Price": update.price,
        "IsAvailable": int(update.is_available) if update.is_available is not None else None,
        "IsActive": int(update.is_active) if update.is_active is not None else None
    }
    changes = {column: value for column, value in fields.items() if value is not None}
    if not changes:
        conn.close()
        raise HTTPException(status_code=400, detail="No menu item fields were provided.")
    if "HubID" in changes and not conn.execute(
        "SELECT 1 FROM Hub WHERE HubID = ?", (changes["HubID"],)
    ).fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Hub not found.")
    if "BrandName" in changes and not conn.execute(
        "SELECT 1 FROM VirtualBrand WHERE BrandName = ? COLLATE NOCASE",
        (changes["BrandName"],)
    ).fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Brand not found.")

    assignments = ", ".join(f"{column} = ?" for column in changes)
    conn.execute(
        f"UPDATE MenuItem SET {assignments} WHERE ItemID = ?",
        (*changes.values(), item_id)
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM MenuItem WHERE ItemID = ?", (item_id,)).fetchone()
    conn.close()
    return {
        "ItemID": item_id,
        "HubID": updated["HubID"],
        "BrandName": updated["BrandName"],
        "ItemName": updated["ItemName"],
        "Price": updated["Price"],
        "IsAvailable": bool(updated["IsAvailable"]),
        "IsActive": bool(updated["IsActive"])
    }

@router.delete("/menu/{item_id}")
def archive_menu_item(item_id: int, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE MenuItem SET IsActive = 0, IsAvailable = 0 WHERE ItemID = ?",
        (item_id,)
    )
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Menu item not found.")
    conn.commit()
    conn.close()
    return {"message": "Menu item archived."}

@router.get("/brands")
def list_brands(_admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    rows = conn.execute("""
        SELECT b.BrandID, b.BrandName, b.Description, COUNT(m.ItemID) AS ItemCount
        FROM VirtualBrand b
        LEFT JOIN MenuItem m ON m.BrandName = b.BrandName
        GROUP BY b.BrandID, b.BrandName, b.Description
        ORDER BY b.BrandName COLLATE NOCASE
    """).fetchall()
    conn.close()
    return [
        {
            "BrandID": row["BrandID"],
            "BrandName": row["BrandName"],
            "Description": row["Description"],
            "ItemCount": row["ItemCount"]
        }
        for row in rows
    ]

@router.post("/brands", status_code=201)
def create_brand(brand: BrandCreate, _admin=Depends(require_roles("Admin"))):
    name = brand.brand_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Brand name cannot be empty.")
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO VirtualBrand (BrandName, Description) VALUES (?, ?)",
            (name, brand.description.strip())
        )
        conn.commit()
        brand_id = cursor.lastrowid
    except sqlite3.IntegrityError as error:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=409, detail="A brand with this name already exists.") from error
    conn.close()
    return {"BrandID": brand_id, "BrandName": name, "Description": brand.description.strip(), "ItemCount": 0}

@router.put("/brands/{brand_id}")
def update_brand(brand_id: int, update: BrandUpdate, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    existing = conn.execute(
        "SELECT BrandName, Description FROM VirtualBrand WHERE BrandID = ?", (brand_id,)
    ).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Brand not found.")
    name = update.brand_name.strip() if update.brand_name is not None else existing["BrandName"]
    description = update.description.strip() if update.description is not None else existing["Description"]
    if not name:
        conn.close()
        raise HTTPException(status_code=400, detail="Brand name cannot be empty.")
    try:
        if name != existing["BrandName"]:
            conn.execute("UPDATE MenuItem SET BrandName = ? WHERE BrandName = ?", (name, existing["BrandName"]))
        conn.execute(
            "UPDATE VirtualBrand SET BrandName = ?, Description = ? WHERE BrandID = ?",
            (name, description, brand_id)
        )
        conn.commit()
    except sqlite3.IntegrityError as error:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=409, detail="A brand with this name already exists.") from error
    item_count = conn.execute(
        "SELECT COUNT(*) AS Count FROM MenuItem WHERE BrandName = ?", (name,)
    ).fetchone()["Count"]
    conn.close()
    return {"BrandID": brand_id, "BrandName": name, "Description": description, "ItemCount": item_count}

@router.delete("/brands/{brand_id}")
def delete_brand(brand_id: int, _admin=Depends(require_roles("Admin"))):
    conn = get_connection()
    brand = conn.execute("SELECT BrandName FROM VirtualBrand WHERE BrandID = ?", (brand_id,)).fetchone()
    if not brand:
        conn.close()
        raise HTTPException(status_code=404, detail="Brand not found.")
    if brand["BrandName"].casefold() == "uncategorized":
        conn.close()
        raise HTTPException(status_code=400, detail="The Uncategorized brand cannot be deleted.")
    conn.execute(
        "INSERT OR IGNORE INTO VirtualBrand (BrandName, Description) VALUES ('Uncategorized', 'Menu items not assigned to a virtual brand.')"
    )
    cursor = conn.execute("UPDATE MenuItem SET BrandName = 'Uncategorized' WHERE BrandName = ?", (brand["BrandName"],))
    moved_items = cursor.rowcount
    conn.execute("DELETE FROM VirtualBrand WHERE BrandID = ?", (brand_id,))
    conn.commit()
    conn.close()
    return {"message": "Brand deleted; its menu items were moved to Uncategorized.", "moved_items": moved_items}

@router.get("/reports")
def get_reports(
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    hub_id: Optional[int] = None,
    brand: Optional[str] = None,
    _manager=Depends(require_roles("Admin", "Manager"))
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=400, detail="Start date must be on or before end date.")

    filters = []
    params = []
    if from_date:
        filters.append("date(o.CreatedAt) >= date(?)")
        params.append(from_date.isoformat())
    if to_date:
        filters.append("date(o.CreatedAt) <= date(?)")
        params.append(to_date.isoformat())
    if hub_id is not None:
        filters.append("o.HubID = ?")
        params.append(hub_id)
    if brand:
        filters.append("m.BrandName = ?")
        params.append(brand)
    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""

    conn = get_connection()
    rows = conn.execute(f"""
        SELECT o.OrderID, o.CustomerID, o.HubID, h.HubName, m.BrandName, m.ItemName,
               c.FullName AS CustomerName, o.Quantity, o.DeliveryAddress, o.ShippingFee,
               o.Discount, o.TotalAmount, o.PaymentMethod, o.OrderStatus, o.CreatedAt
        FROM Orders o
        LEFT JOIN Hub h ON h.HubID = o.HubID
        LEFT JOIN MenuItem m ON m.ItemID = o.ItemID
        LEFT JOIN Customer c ON c.CustomerID = o.CustomerID
        {where_clause}
        ORDER BY o.CreatedAt DESC, o.OrderID DESC
    """, params).fetchall()
    total_revenue = sum(row["TotalAmount"] for row in rows if row["OrderStatus"] == "Completed")
    completed_orders = sum(row["OrderStatus"] == "Completed" for row in rows)
    status_counts = {}
    revenue_by_hub = {}
    for row in rows:
        status_counts[row["OrderStatus"]] = status_counts.get(row["OrderStatus"], 0) + 1
        hub_key = row["HubID"]
        if hub_key not in revenue_by_hub:
            revenue_by_hub[hub_key] = {
                "HubID": hub_key, "HubName": row["HubName"],                 "Revenue": 0, "Orders": 0
            }
            if row["OrderStatus"] == "Completed":
                revenue_by_hub[hub_key]["Revenue"] += row["TotalAmount"]
        revenue_by_hub[hub_key]["Orders"] += 1

    delivery_rows = conn.execute(f"""
        SELECT dt.DeliveryStatus, dt.CODAmount
        FROM DeliveryTask dt
        JOIN Orders o ON o.OrderID = dt.OrderID
        LEFT JOIN MenuItem m ON m.ItemID = o.ItemID
        {where_clause}
    """, params).fetchall()
    delivered = sum(row["DeliveryStatus"] == "Completed" for row in delivery_rows)
    failed = sum(row["DeliveryStatus"] == "Failed" for row in delivery_rows)
    resolved_deliveries = delivered + failed
    success_rate = round(delivered / resolved_deliveries * 100, 1) if resolved_deliveries else 0
    cod_total = sum(
        row["CODAmount"] or 0
        for row in delivery_rows
        if row["DeliveryStatus"] == "Completed"
    )

    hub_params = (hub_id,) if hub_id is not None else ()
    hub_filter = "WHERE HubID = ?" if hub_id is not None else ""
    hubs = conn.execute(
        f"SELECT HubID, HubName, ActiveOrders, CapacityThreshold, IsBusy FROM Hub {hub_filter}",
        hub_params
    ).fetchall()
    conn.close()
    return {
        "TotalRevenue": total_revenue,
        "TotalOrders": len(rows),
        "CompletedOrders": completed_orders,
        "DeliverySuccessRate": success_rate,
        "TotalCOD": cod_total,
        "NoData": not rows,
        "Orders": [
            {
                "OrderID": row["OrderID"],
                "CustomerID": row["CustomerID"],
                "HubID": row["HubID"],
                "HubName": row["HubName"],
                "BrandName": row["BrandName"],
                "ItemName": row["ItemName"],
                "CustomerName": row["CustomerName"],
                "Quantity": row["Quantity"],
                "DeliveryAddress": row["DeliveryAddress"],
                "ShippingFee": row["ShippingFee"],
                "Discount": row["Discount"],
                "TotalAmount": row["TotalAmount"],
                "PaymentMethod": row["PaymentMethod"],
                "OrderStatus": row["OrderStatus"],
                "CreatedAt": row["CreatedAt"]
            }
            for row in rows
        ],
        "OrderStatusCounts": status_counts,
        "RevenueByHub": list(revenue_by_hub.values()),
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