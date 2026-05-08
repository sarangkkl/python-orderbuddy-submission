from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class PaymentMethod(str, Enum):
    CARD = "card"
    WALLET = "wallet"


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    ACCEPTED = "accepted"
    READY = "ready"
    PICKED_UP = "picked_up"
    CANCELLED = "cancelled"


class OrderItemModifierOptionSchema(BaseModel):
    id: str

    @field_validator("id")
    @classmethod
    def id_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Modifier option id must not be empty")
        return v


class OrderItemModifierSchema(BaseModel):
    id: str
    options: list[OrderItemModifierOptionSchema] = Field(min_length=1)

    @field_validator("id")
    @classmethod
    def id_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Modifier id must not be empty")
        return v


class OrderItemSchema(BaseModel):
    menuItemId: str
    quantity: int = Field(ge=1)
    variantId: str | None = None
    modifiers: list[OrderItemModifierSchema] | None = None

    @field_validator("menuItemId")
    @classmethod
    def menuItemId_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("menuItemId must not be empty")
        return v

    @field_validator("variantId")
    @classmethod
    def variantId_not_empty(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("variantId must not be empty if provided")
        return v


class CustomerInfoSchema(BaseModel):
    name: str
    phone: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Customer name must not be empty")
        return v


class CheckoutRequest(BaseModel):
    originId: str
    menuId: str
    items: list[OrderItemSchema] = Field(min_length=1)
    paymentMethod: PaymentMethod
    customerInfo: CustomerInfoSchema

    @model_validator(mode="after")
    def validate_no_duplicate_items_with_same_variant(self) -> "CheckoutRequest":
        seen = set()
        for item in self.items:
            key = (item.menuItemId, item.variantId)
            if key in seen:
                raise ValueError(
                    f"Duplicate item '{item.menuItemId}' with same variant in checkout"
                )
            seen.add(key)
        return self


class OrderConfirmationResponse(BaseModel):
    orderId: str
    createdAt: str
    status: OrderStatus
    totalPriceCents: int
