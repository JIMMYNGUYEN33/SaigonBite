# Author: Hong Bao Nhi - 523V0005
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from dal.db import get_connection
from controllers.auth_controller import require_roles
from models.schemas import AddressCreate, AddressUpdate, CustomerRegister, OrderRequest

router = APIRouter(prefix="/api/customer", tags=["2. Customer & Order (UC3, UC4 - Nhi)"])
DELIVERY_FEE_PER_KM = 6000

@router.get("/hubs")
def list_hubs(_user=Depends(require_roles("Customer", "Kitchen", "Shipper", "Admin", "Manager"))):
    conn = get_connection()
    rows = conn.execute(
        "SELECT HubID, HubName, Location, CapacityThreshold, ActiveOrders, IsBusy, MaxDeliveryDistanceKm "
        "FROM Hub ORDER BY HubID"
    ).fetchall()
    conn.close()
    return [
        {
            "HubID": row["HubID"],
            "HubName": row["HubName"],
            "Location": row["Location"],
            "CapacityThreshold": row["CapacityThreshold"],
            "ActiveOrders": row["ActiveOrders"],
            "IsBusy": bool(row["IsBusy"]),
            "MaxDeliveryDistanceKm": row["MaxDeliveryDistanceKm"]
        }
        for row in rows
    ]

@router.get("/menu")
def list_menu(
    hub_id: Optional[int] = None,
    _user=Depends(require_roles("Customer", "Kitchen", "Shipper", "Admin", "Manager"))
):
    conn = get_connection()
    query = """
        SELECT ItemID, HubID, BrandName, ItemName, Price, IsAvailable, IsActive
        FROM MenuItem WHERE IsActive = 1
    """
    params = ()
    if hub_id is not None:
        query += " AND HubID = ?"
        params = (hub_id,)
    rows = conn.execute(query + " ORDER BY BrandName, ItemID", params).fetchall()
    conn.close()
    return [
        {
            "ItemID": row["ItemID"],
            "HubID": row["HubID"],
            "BrandName": row["BrandName"],
            "ItemName": row["ItemName"],
            "Price": row["Price"],
            "IsAvailable": bool(row["IsAvailable"]),
            "IsActive": bool(row["IsActive"])
        }
        for row in rows
    ]

@router.get("/addresses/{customer_id}")
def list_customer_addresses(customer_id: int, user=Depends(require_roles("Customer", "Admin"))):
    if user["Role"] == "Customer" and user["CustomerID"] != customer_id:
        raise HTTPException(status_code=403, detail="You can only view your own saved addresses.")
    conn = get_connection()
    rows = conn.execute(
        "SELECT AddressID, StreetAddress, DistanceKm FROM Address WHERE CustomerID = ? ORDER BY AddressID",
        (customer_id,)
    ).fetchall()
    conn.close()
    return [
        {
            "AddressID": row["AddressID"],
            "StreetAddress": row["StreetAddress"],
            "DistanceKm": row["DistanceKm"]
        }
        for row in rows
    ]

@router.post("/addresses", status_code=201)
def create_customer_address(address: AddressCreate, user=Depends(require_roles("Customer"))):
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO Address (CustomerID, StreetAddress, DistanceKm) VALUES (?, ?, ?)",
            (user["CustomerID"], address.street_address.strip(), address.distance_km)
        )
        conn.commit()
        address_id = cursor.lastrowid
    finally:
        conn.close()
    return {
        "AddressID": address_id,
        "StreetAddress": address.street_address.strip(),
        "DistanceKm": address.distance_km
    }

@router.put("/addresses/{address_id}")
def update_customer_address(
    address_id: int,
    update: AddressUpdate,
    user=Depends(require_roles("Customer", "Admin"))
):
    if update.street_address is None and update.distance_km is None:
        raise HTTPException(status_code=400, detail="Provide at least one address field to update.")
    conn = get_connection()
    owner_filter = "" if user["Role"] == "Admin" else " AND CustomerID = ?"
    params = (address_id,) if user["Role"] == "Admin" else (address_id, user["CustomerID"])
    current = conn.execute(
        f"SELECT StreetAddress, DistanceKm FROM Address WHERE AddressID = ?{owner_filter}",
        params
    ).fetchone()
    if not current:
        conn.close()
        raise HTTPException(status_code=404, detail="Address not found.")

    values = {
        "StreetAddress": update.street_address.strip() if update.street_address is not None else current["StreetAddress"],
        "DistanceKm": update.distance_km if update.distance_km is not None else current["DistanceKm"]
    }
    conn.execute(
        f"UPDATE Address SET StreetAddress = ?, DistanceKm = ? WHERE AddressID = ?{owner_filter}",
        (values["StreetAddress"], values["DistanceKm"], *params)
    )
    conn.commit()
    conn.close()
    return {"AddressID": address_id, **values}

@router.delete("/addresses/{address_id}")
def delete_customer_address(address_id: int, user=Depends(require_roles("Customer", "Admin"))):
    conn = get_connection()
    owner_filter = "" if user["Role"] == "Admin" else " AND CustomerID = ?"
    params = (address_id,) if user["Role"] == "Admin" else (address_id, user["CustomerID"])
    current = conn.execute(
        f"SELECT AddressID FROM Address WHERE AddressID = ?{owner_filter}",
        params
    ).fetchone()
    if not current:
        conn.close()
        raise HTTPException(status_code=404, detail="Address not found.")
    linked_orders = conn.execute(
        "SELECT COUNT(*) AS Count FROM Orders WHERE AddressID = ?", (address_id,)
    ).fetchone()["Count"]
    if linked_orders:
        conn.close()
        raise HTTPException(status_code=409, detail="Address is linked to order history and cannot be deleted.")
    conn.execute("DELETE FROM Address WHERE AddressID = ?", (address_id,))
    conn.commit()
    conn.close()
    return {"message": "Address deleted."}

@router.get("/orders")
def list_orders(user=Depends(require_roles("Customer", "Kitchen", "Shipper", "Admin", "Manager"))):
    customer_filter = "WHERE o.CustomerID = ?" if user["Role"] == "Customer" else ""
    params = (user["CustomerID"],) if user["Role"] == "Customer" else ()
    conn = get_connection()
    rows = conn.execute(f"""
        SELECT o.OrderID, o.CustomerID, o.HubID, h.HubName, o.ItemID, m.BrandName, m.ItemName,
               c.FullName AS CustomerName, o.Quantity, o.DeliveryAddress, o.ShippingFee,
               o.Discount, o.TotalAmount, o.PaymentMethod, o.PaymentOption, o.OrderStatus, o.CreatedAt,
               kt.KitchenStatus, kt.RejectReason, dt.DeliveryStatus, dt.CODAmount,
               dt.FailureReason, dt.PhotoProofUrl
        FROM Orders o
        LEFT JOIN Hub h ON h.HubID = o.HubID
        LEFT JOIN MenuItem m ON m.ItemID = o.ItemID
        LEFT JOIN Customer c ON c.CustomerID = o.CustomerID
        LEFT JOIN KitchenTicket kt ON kt.TicketID = (
            SELECT MAX(kt2.TicketID) FROM KitchenTicket kt2 WHERE kt2.OrderID = o.OrderID
        )
        LEFT JOIN DeliveryTask dt ON dt.TaskID = (
            SELECT MAX(dt2.TaskID) FROM DeliveryTask dt2 WHERE dt2.OrderID = o.OrderID
        )
        {customer_filter}
        ORDER BY o.CreatedAt DESC, o.OrderID DESC
    """, params).fetchall()
    conn.close()
    return [
        {
            "OrderID": row["OrderID"],
            "CustomerID": row["CustomerID"],
            "HubID": row["HubID"],
            "HubName": row["HubName"],
            "ItemID": row["ItemID"],
            "BrandName": row["BrandName"],
            "ItemName": row["ItemName"],
            "CustomerName": row["CustomerName"],
            "Quantity": row["Quantity"],
            "DeliveryAddress": row["DeliveryAddress"],
            "ShippingFee": row["ShippingFee"],
            "Discount": row["Discount"],
            "TotalAmount": row["TotalAmount"],
            "PaymentMethod": row["PaymentMethod"],
            "PaymentOption": row["PaymentOption"],
            "OrderStatus": row["OrderStatus"],
            "CreatedAt": row["CreatedAt"],
            "KitchenStatus": row["KitchenStatus"],
            "RejectReason": row["RejectReason"],
            "DeliveryStatus": row["DeliveryStatus"],
            "CODAmount": row["CODAmount"] or 0,
            "FailureReason": row["FailureReason"],
            "PhotoProofUrl": row["PhotoProofUrl"]
        }
        for row in rows
    ]

@router.post("/register")
def register_customer(cus: CustomerRegister, _admin=Depends(require_roles("Admin"))):
    if cus.customer_type == "Local" and len(cus.phone_or_passport) < 10:
        raise HTTPException(status_code=400, detail="Khach Local phai nhap SDT hop le (>=10 so)!")
    if cus.customer_type == "Tourist" and not cus.phone_or_passport:
        raise HTTPException(status_code=400, detail="Khach Tourist phai nhap so Passport!")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO Customer (FullName, CustomerType, PhoneOrPassport, Email) VALUES (?, ?, ?, ?)",
            (cus.full_name, cus.customer_type, cus.phone_or_passport, cus.email)
        )
        conn.commit()
        cid = cur.lastrowid
    except Exception:
        conn.close()
        raise HTTPException(status_code=400, detail="SDT hoac Passport da ton tai!")
    conn.close()
    return {"message": f"Dang ky thanh cong tai khoan {cus.customer_type}!", "customer_id": cid}

@router.post("/order")
def place_order(req: OrderRequest, user=Depends(require_roles("Customer", "Admin"))):
    customer_id = user["CustomerID"] if user["Role"] == "Customer" else req.customer_id
    if not customer_id:
        raise HTTPException(status_code=400, detail="A customer account is required to place an order.")
    conn = get_connection()
    hub = conn.execute("SELECT * FROM Hub WHERE HubID = ?", (req.hub_id,)).fetchone()
    if not hub:
        conn.close()
        raise HTTPException(status_code=404, detail="Khong tim thay Hub!")
    if hub["IsBusy"] == 1 or hub["ActiveOrders"] >= hub["CapacityThreshold"]:
        alternatives = conn.execute(
            "SELECT HubID, HubName FROM Hub WHERE HubID != ? AND IsBusy = 0 AND ActiveOrders < CapacityThreshold",
            (req.hub_id,)
        ).fetchall()
        conn.close()
        raise HTTPException(status_code=409, detail={
            "message": "Hub dang qua tai (BUSY)! Vui long chon Hub lan can.",
            "alternatives": [{"HubID": row["HubID"], "HubName": row["HubName"]} for row in alternatives]
        })

    item = conn.execute(
        "SELECT * FROM MenuItem WHERE ItemID = ? AND HubID = ? AND IsActive = 1",
        (req.item_id, req.hub_id)
    ).fetchone()
    if not item or item["IsAvailable"] == 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Mon an khong co tai Hub nay hoac da het hang!")

    address = None
    if req.address_id is not None:
        address = conn.execute(
            "SELECT AddressID, StreetAddress, DistanceKm FROM Address WHERE AddressID = ? AND CustomerID = ?",
            (req.address_id, customer_id)
        ).fetchone()
    elif req.delivery_address:
        address = conn.execute(
            "SELECT AddressID, StreetAddress, DistanceKm FROM Address WHERE CustomerID = ? AND StreetAddress = ?",
            (customer_id, req.delivery_address.strip())
        ).fetchone()
    if not address:
        conn.close()
        raise HTTPException(status_code=400, detail="Choose or save one of your delivery addresses before ordering.")
    if address["DistanceKm"] > hub["MaxDeliveryDistanceKm"]:
        conn.close()
        raise HTTPException(status_code=400, detail={
            "message": "Delivery address is outside this hub's service range.",
            "maximum_distance_km": hub["MaxDeliveryDistanceKm"]
        })

    customer = conn.execute(
        "SELECT CustomerType FROM Customer WHERE CustomerID = ?", (customer_id,)
    ).fetchone()
    if not customer:
        conn.close()
        raise HTTPException(status_code=404, detail="Customer account not found.")
    allowed_options = {
        "Local": {"MoMo", "VNPay", "ZaloPay"},
        "Tourist": {"InternationalCard"}
    }
    if req.payment_method == "Online":
        if not req.payment_option or req.payment_option not in allowed_options[customer["CustomerType"]]:
            conn.close()
            raise HTTPException(status_code=400, detail="Choose an online payment option supported for this customer type.")

    shipping_fee = round(address["DistanceKm"] * DELIVERY_FEE_PER_KM)
    discounts = {"SAIGON10": 10000, "WELCOME20K": 20000}
    discount = discounts.get((req.voucher_code or "").upper(), 0)
    total_amount = (item["Price"] * req.quantity) + shipping_fee - discount
    if total_amount < 0:
        total_amount = 0

    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Orders (
            CustomerID, HubID, ItemID, AddressID, Quantity, DeliveryAddress, ShippingFee,
            Discount, TotalAmount, PaymentMethod, PaymentOption, OrderStatus
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
    """, (
        customer_id, req.hub_id, req.item_id, address["AddressID"], req.quantity,
        address["StreetAddress"], shipping_fee, discount, total_amount,
        req.payment_method, req.payment_option
    ))
    new_order_id = cur.lastrowid

    cur.execute("INSERT INTO KitchenTicket (OrderID, HubID, KitchenStatus) VALUES (?, ?, 'Pending')", (new_order_id, req.hub_id))

    # Count pending orders in the hub's workload until the kitchen completes them.
    new_active = hub["ActiveOrders"] + 1
    will_be_busy = 1 if new_active >= hub["CapacityThreshold"] else 0
    cur.execute("UPDATE Hub SET ActiveOrders = ?, IsBusy = ? WHERE HubID = ?", (new_active, will_be_busy, req.hub_id))

    conn.commit()
    conn.close()
    return {
        "message": "Dat hang thanh cong! Da chuyen phieu xuong Bep.",
        "OrderID": new_order_id,
        "TotalAmount": total_amount,
        "HubBusyTriggered": will_be_busy == 1
    }