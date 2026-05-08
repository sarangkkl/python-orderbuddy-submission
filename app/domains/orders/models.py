from datetime import datetime, UTC
from typing import Optional
from beanie import Document, before_event, Replace, Insert
from pydantic import BaseModel, Field


class CartItem(BaseModel):
    menuItemId: str
    quantity: int
    variantId: Optional[str] = None
    modifiers: list[dict] = []
    unitPriceCents: int = 0


class CustomerInfo(BaseModel):
    name: str
    phone: Optional[str] = None


class Order(Document):
    originId: str
    restaurantId: str
    locationId: str
    menuId: str
    items: list[CartItem]
    paymentMethod: str
    customerInfo: CustomerInfo
    status: str = "pending"
    subtotalCents: int = 0
    taxCents: int = 0
    discountCents: int = 0
    totalPriceCents: int = 0
    createdAt: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updatedAt: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @before_event(Replace, Insert)
    def update_timestamp(self):
        self.updatedAt = datetime.now(UTC)

    class Settings:
        name = "orders"
        indexes = ["status", "originId", "menuId"]
