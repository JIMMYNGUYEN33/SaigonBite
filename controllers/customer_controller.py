# Author: Hong Bao Nhi - 523V0005
from fastapi import APIRouter, HTTPException
from dal.db import get_connection
from models.schemas import CustomerRegister, OrderRequest

router = APIRouter(prefix="/api/customer", tags=["2. Customer & Order (UC3, UC4 - Nhi)"])

@router.post("/register")
def register_customer(cus: CustomerRegister):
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
def place_order(req: OrderRequest):
    conn = get_connection()
    hub = conn.execute("SELECT * FROM Hub WHERE HubID = ?", (req.hub_id,)).fetchone()
    if not hub:
        conn.close()
        raise HTTPException(status_code=404, detail="Khong tim thay Hub!")
    if hub["IsBusy"] == 1:
        conn.close()
        raise HTTPException(status_code=400, detail="Hub dang qua tai (BUSY)! Vui long chon Hub lan can.")

    item = conn.execute("SELECT * FROM MenuItem WHERE ItemID = ?", (req.item_id,)).fetchone()
    if not item or item["IsAvailable"] == 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Mon an da het hang!")

    shipping_fee = 15000
    discount = 10000 if req.voucher_code == "SAIGON10" else 0
    total_amount = (item["Price"] * req.quantity) + shipping_fee - discount

    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Orders (CustomerID, HubID, ItemID, Quantity, DeliveryAddress, ShippingFee, Discount, TotalAmount, PaymentMethod, OrderStatus)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Cooking')
    """, (req.customer_id, req.hub_id, req.item_id, req.quantity, req.delivery_address, shipping_fee, discount, total_amount, req.payment_method))
    new_order_id = cur.lastrowid

    # Tu dong sinh KitchenTicket cho Bep
    cur.execute("INSERT INTO KitchenTicket (OrderID, HubID, KitchenStatus) VALUES (?, ?, 'Cooking')", (new_order_id, req.hub_id))

    # Tang tai Hub va tu dong bat IsBusy neu cham nguong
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