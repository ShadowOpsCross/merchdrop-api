from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class CheckoutSessionRead(BaseModel):
    order_id: int
    payment_intent_id: str
    amount: Decimal
    currency: str = "UAH"
    checkout_url: str


class PaymentWebhookPayload(BaseModel):
    event_id: str = Field(..., min_length=4, max_length=128)
    event_type: Literal["payment_intent.succeeded", "payment_intent.payment_failed"]
    payment_intent_id: str = Field(..., min_length=4, max_length=128)
