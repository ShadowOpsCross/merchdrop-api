from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from merchdrop_api.models.order import OrderStatus


class OrderItemCreate(BaseModel):
    variant_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0, le=10)


class OrderCreate(BaseModel):
    customer_email: EmailStr
    customer_name: str = Field(..., min_length=2, max_length=120)
    shipping_address: str = Field(..., min_length=5, max_length=500)
    items: list[OrderItemCreate] = Field(..., min_length=1)

    @field_validator("items")
    @classmethod
    def validate_unique_variants(cls, items: list[OrderItemCreate]) -> list[OrderItemCreate]:
        variant_ids = [item.variant_id for item in items]
        if len(variant_ids) != len(set(variant_ids)):
            raise ValueError("Duplicate variant_id items are not allowed in a single order.")
        return items


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    variant_id: int
    quantity: int
    unit_price: Decimal


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_email: str
    customer_name: str
    shipping_address: str
    status: OrderStatus
    total_amount: Decimal
    payment_intent_id: str | None
    created_at: datetime
    items: list[OrderItemRead]
