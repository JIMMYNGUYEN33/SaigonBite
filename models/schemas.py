# Author: Nguyen Gia Phuc - 524K0011
from pydantic import BaseModel
from pydantic import Field
from typing import Literal, Optional

class HubCreate(BaseModel):
    hub_name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=200)
    capacity_threshold: int = Field(default=5, ge=1)
    max_delivery_distance_km: float = Field(default=15, gt=0, le=200)

class HubUpdate(BaseModel):
    hub_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    location: Optional[str] = Field(default=None, min_length=1, max_length=200)
    capacity_threshold: Optional[int] = Field(default=None, ge=1)
    max_delivery_distance_km: Optional[float] = Field(default=None, gt=0, le=200)

class BrandCreate(BaseModel):
    brand_name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)

class BrandUpdate(BaseModel):
    brand_name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=300)

class AuthLogin(BaseModel):
    username: str
    password: str

class DemoRoleSelection(BaseModel):
    role: Literal["Customer", "Kitchen", "Shipper", "Admin", "Manager"]

class CustomerAccountCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=1, max_length=100)
    customer_type: Literal["Local", "Tourist"]
    phone_or_passport: str = Field(min_length=1, max_length=50)
    email: Optional[str] = ""

class StaffAccountCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=10, max_length=128)
    role: Literal["Kitchen", "Shipper", "Admin", "Manager"]

class CustomerRegister(BaseModel):
    full_name: str
    customer_type: str  # 'Local' hoac 'Tourist'
    phone_or_passport: str
    email: Optional[str] = ""

class AddressCreate(BaseModel):
    street_address: str = Field(min_length=3, max_length=255)
    distance_km: float = Field(gt=0, le=200)

class AddressUpdate(BaseModel):
    street_address: Optional[str] = Field(default=None, min_length=3, max_length=255)
    distance_km: Optional[float] = Field(default=None, gt=0, le=200)

class MenuItemCreate(BaseModel):
    hub_id: int = Field(gt=0)
    brand_name: str = Field(min_length=1, max_length=80)
    item_name: str = Field(min_length=1, max_length=120)
    price: float = Field(gt=0, le=100000000)

class MenuItemUpdate(BaseModel):
    hub_id: Optional[int] = Field(default=None, gt=0)
    brand_name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    item_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    price: Optional[float] = Field(default=None, gt=0, le=100000000)
    is_available: Optional[bool] = None
    is_active: Optional[bool] = None

class KitchenRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    mark_item_unavailable: bool = False

class DeliveryFailureRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    photo_proof_url: str = Field(min_length=1, max_length=1000)

class DeliveryCompleteRequest(BaseModel):
    cod_collected: bool = False

class OrderRequest(BaseModel):
    customer_id: Optional[int] = None
    hub_id: int = Field(gt=0)
    item_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=100)
    address_id: Optional[int] = Field(default=None, gt=0)
    delivery_address: Optional[str] = Field(default=None, min_length=3, max_length=255)
    voucher_code: Optional[str] = Field(default=None, max_length=40)
    payment_method: Literal["COD", "Online"] = "COD"
    payment_option: Optional[Literal["MoMo", "VNPay", "ZaloPay", "InternationalCard"]] = None