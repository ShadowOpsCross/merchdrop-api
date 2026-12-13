from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from merchdrop_api.core.database import get_db
from merchdrop_api.core.exceptions import (
    InvalidOrderStateError,
    InvalidSignatureError,
    NotFoundError,
)
from merchdrop_api.models.order import Order
from merchdrop_api.schemas.order import OrderRead
from merchdrop_api.schemas.payment import CheckoutSessionRead, PaymentWebhookPayload
from merchdrop_api.services.payment import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/checkout/{order_id}", response_model=CheckoutSessionRead)
async def create_checkout(
    order_id: int,
    db: AsyncSession = Depends(get_db),
) -> CheckoutSessionRead:
    try:
        return await PaymentService.create_checkout_session(db, order_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidOrderStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/webhook", response_model=OrderRead)
async def payment_webhook(
    request: Request,
    x_webhook_signature: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> Order:
    raw_body = await request.body()
    try:
        PaymentService.verify_signature(raw_body, x_webhook_signature)
        payload = PaymentWebhookPayload.model_validate_json(raw_body)
        return await PaymentService.handle_webhook(db, payload)
    except InvalidSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

@router.post("/demo-simulate/{order_id}", response_model=OrderRead)
async def simulate_payment_gateway(
    order_id: int,
    outcome: str = "succeeded",
    db: AsyncSession = Depends(get_db),
) -> Order:
    """Серверна імітація платіжного шлюзу для демонстрації на вітрині."""
    import hashlib
    import hmac
    import json
    import uuid

    from merchdrop_api.core.config import settings
    from merchdrop_api.services.order import OrderService

    order = await OrderService.get_order_by_id(db, order_id)
    if not order.payment_intent_id:
        session = await PaymentService.create_checkout_session(db, order_id)
        intent_id = session.payment_intent_id
    else:
        intent_id = order.payment_intent_id

    event_type = (
        "payment_intent.succeeded"
        if outcome == "succeeded"
        else "payment_intent.payment_failed"
    )
    raw_body = json.dumps(
        {
            "event_id": f"evt_demo_{uuid.uuid4().hex[:12]}",
            "event_type": event_type,
            "payment_intent_id": intent_id,
        }
    ).encode("utf-8")

    signature = hmac.new(
        key=settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()

    PaymentService.verify_signature(raw_body, signature)
    payload = PaymentWebhookPayload.model_validate_json(raw_body)
    return await PaymentService.handle_webhook(db, payload)
