from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from merchdrop_api.core.exceptions import (
    InsufficientStockError,
    InvalidOrderStateError,
    NotFoundError,
)
from merchdrop_api.models.catalog import Product, ProductVariant
from merchdrop_api.models.order import Order, OrderItem, OrderStatus
from merchdrop_api.schemas.order import OrderCreate


class OrderService:
    @staticmethod
    async def create_order(db: AsyncSession, payload: OrderCreate) -> Order:
        # 1. Сортуємо ID варіантів у зростаючому порядку, щоб уникнути deadlocks
        requested_by_id = {item.variant_id: item.quantity for item in payload.items}
        sorted_variant_ids = sorted(requested_by_id.keys())

        # 2. Песимістичне блокування рядків product_variants (SELECT ... FOR UPDATE)
        stmt = (
            select(ProductVariant)
            .where(ProductVariant.id.in_(sorted_variant_ids))
            .options(selectinload(ProductVariant.product).selectinload(Product.drop))
            .order_by(ProductVariant.id)
            .with_for_update(of=ProductVariant)
        )
        result = await db.execute(stmt)
        variants = list(result.scalars().all())

        # 3. Перевіряємо, що всі запитані варіанти існують
        if len(variants) != len(sorted_variant_ids):
            found_ids = {v.id for v in variants}
            missing_ids = set(sorted_variant_ids) - found_ids
            raise NotFoundError(f"Product variants not found: {sorted(missing_ids)}")

        order_items: list[OrderItem] = []
        total_amount = Decimal("0.00")

        # 4. Перевіряємо активність дропу, залишки та списуємо stock_quantity
        for variant in variants:
            if not variant.product.drop.is_active:
                raise InvalidOrderStateError(
                    f"Drop '{variant.product.drop.slug}' is currently inactive."
                )

            qty = requested_by_id[variant.id]
            if variant.stock_quantity < qty:
                raise InsufficientStockError(
                    f"Insufficient stock for SKU '{variant.sku}': "
                    f"requested {qty}, available {variant.stock_quantity}."
                )

            variant.stock_quantity -= qty

            unit_price = (
                variant.price_override
                if variant.price_override is not None
                else variant.product.base_price
            )
            total_amount += unit_price * qty

            order_items.append(
                OrderItem(
                    variant_id=variant.id,
                    quantity=qty,
                    unit_price=unit_price,
                )
            )

        # 5. Створюємо замовлення разом із позиціями в одній транзакції
        order = Order(
            customer_email=payload.customer_email,
            customer_name=payload.customer_name,
            shipping_address=payload.shipping_address,
            status=OrderStatus.PENDING,
            total_amount=total_amount,
            items=order_items,
        )
        db.add(order)
        await db.commit()

        # 6. Повертаємо збережене замовлення з підвантаженими позиціями
        stmt_created = select(Order).where(Order.id == order.id).options(selectinload(Order.items))
        created_result = await db.execute(stmt_created)
        return created_result.scalar_one()

    @staticmethod
    async def get_order_by_id(db: AsyncSession, order_id: int) -> Order:
        stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.items))
        result = await db.execute(stmt)
        order = result.scalar_one_or_none()
        if order is None:
            raise NotFoundError(f"Order with id={order_id} not found.")
        return order

    @staticmethod
    async def get_orders_by_email(db: AsyncSession, email: str) -> list[Order]:
        stmt = (
            select(Order)
            .where(Order.customer_email == email)
            .options(selectinload(Order.items))
            .order_by(Order.created_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())