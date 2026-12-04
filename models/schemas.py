# Author: Nguyen Gia Phuc - 524K0011
from pydantic import BaseModel
from typing import Optional

class HubCreate(BaseModel):
    hub_name: str
    location: str
    capacity_threshold: int = 5

class CustomerRegister(BaseModel):
    full_name: str
    customer_type: str  # 'Local' hoac 'Tourist'
    phone_or_passport: str
    email: Optional[str] = ""

class OrderRequest(BaseModel):
    customer_id: int = 1
    hub_id: int = 1
    item_id: int = 1
    quantity: int = 2
    delivery_address: str = "123 Le Loi, Quan 1"
    voucher_code: Optional[str] = "SAIGON10"
    payment_method: str = "COD"  # 'COD' hoac 'Online'