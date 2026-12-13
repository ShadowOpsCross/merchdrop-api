import hashlib
import hmac
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from merchdrop_api.core.config import settings
from merchdrop_api.core.exceptions import (
    InvalidOrderStateError,
    InvalidSignatureError,
    NotFoundError,
)
from merchdrop_api.models.catalog import ProductVariant
from merchdrop_api.models.order import Order, OrderStatus
from merchdrop_api.schemas.payment import CheckoutSessionRead, PaymentWebhookPayload


class PaymentService:
    @staticmethod
    def verify_signature(raw_body: bytes, signature_header: str | None) -> None:
        """Перевіряє HMAC-SHA256 підпис тіла вебхука у константний час
        (захист від timing attacks).
        """
        if not signature_header:
            raise InvalidSignatureError("Missing X-Webhook-Signature header.")

        expected_sig = hmac.new(
            key=settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"),
            msg=raw_body,
            digestmod=hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected_sig, signature_header):
            raise InvalidSignatureError("Invalid webhook signature.")

    @staticmethod
    async def create_checkout_session(db: AsyncSession, order_id: int) -> CheckoutSessionRead:
        stmt = select(Order).where(Order.id == order_id).with_for_update()
        result = await db.execute(stmt)
        order = result.scalar_one_or_none()

        if order is None:
            raise NotFoundError(f"Order with id={order_id} not found.")

        if order.status != OrderStatus.PENDING:
            raise InvalidOrderStateError(
                f"Cannot create checkout session for order in status '{order.status.value}'."
            )

        # Якщо сесію вже створювали раніше — повертаємо існуючий payment_intent_id (ідемпотентність)
        if not order.payment_intent_id:
            order.payment_intent_id = f"pi_merch_{uuid.uuid4().hex[:20]}"
            await db.commit()
            await db.refresh(order)

        return CheckoutSessionRead(
            order_id=order.id,
            payment_intent_id=order.payment_intent_id,
            amount=order.total_amount,
            checkout_url=f"https://checkout.merchdrop.local/pay/{order.payment_intent_id}",
        )

    @staticmethod
    async def handle_webhook(db: AsyncSession, payload: PaymentWebhookPayload) -> Order:
        stmt = (
            select(Order)
            .where(Order.payment_intent_id == payload.payment_intent_id)
            .options(selectinload(Order.items))
            .with_for_update(of=Order)
        )
        result = await db.execute(stmt)
        order = result.scalar_one_or_none()

        if order is None:
            raise NotFoundError(
                f"Order with payment_intent_id='{payload.payment_intent_id}' not found."
            )

        # Ідемпотентність: якщо замовлення вже у фінальному стані, нічого не змінюємо повторно
        if order.status in (OrderStatus.PAID, OrderStatus.CANCELLED):
            return order

        if payload.event_type == "payment_intent.succeeded":
            order.status = OrderStatus.PAID
            await db.commit()
        elif payload.event_type == "payment_intent.payment_failed":
            await PaymentService._cancel_and_restock(db, order)
            await db.commit()

        await db.refresh(order, attribute_names=["status"])
        return order

    @staticmethod
    async def cancel_order(db: AsyncSession, order_id: int) -> Order:
        stmt = (
            select(Order)
            .where(Order.id == order_id)
            .options(selectinload(Order.items))
            .with_for_update(of=Order)
        )
        result = await db.execute(stmt)
        order = result.scalar_one_or_none()

        if order is None:
            raise NotFoundError(f"Order with id={order_id} not found.")

        if order.status != OrderStatus.PENDING:
            raise InvalidOrderStateError(
                f"Only 'pending' orders can be cancelled (current: '{order.status.value}')."
            )

        await PaymentService._cancel_and_restock(db, order)
        await db.commit()
        await db.refresh(order, attribute_names=["status"])
        return order

    @staticmethod
    async def _cancel_and_restock(db: AsyncSession, order: Order) -> None:
        """Переводить замовлення у CANCELLED і повертає зарезервований товар на склад."""
        qty_by_variant = {item.variant_id: item.quantity for item in order.items}
        sorted_variant_ids = sorted(qty_by_variant.keys())

        if sorted_variant_ids:
            variants_stmt = (
                select(ProductVariant)
                .where(ProductVariant.id.in_(sorted_variant_ids))
                .order_by(ProductVariant.id)
                .with_for_update()
            )
            variants_result = await db.execute(variants_stmt)
            for variant in variants_result.scalars().all():
                variant.stock_quantity += qty_by_variant[variant.id]

        order.status = OrderStatus.CANCELLED
