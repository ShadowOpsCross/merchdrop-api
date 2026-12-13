import asyncio

from httpx import AsyncClient
from sqlalchemy import delete, select

from merchdrop_api.core.database import AsyncSessionLocal
from merchdrop_api.core.exceptions import InsufficientStockError
from merchdrop_api.models.catalog import Drop, Product, ProductVariant
from merchdrop_api.models.order import Order, OrderItem
from merchdrop_api.schemas.catalog import (
    DropCreate,
    ProductCreate,
    ProductVariantCreate,
)
from merchdrop_api.schemas.order import OrderCreate, OrderItemCreate
from merchdrop_api.services.catalog import CatalogService
from merchdrop_api.services.order import OrderService


async def test_create_order_and_deduct_stock(client: AsyncClient) -> None:
    drop_resp = await client.post(
        "/api/v1/catalog/drops",
        json={
            "title": "Order Flow Drop",
            "slug": "order-flow-drop",
            "starts_at": "2026-12-15T12:00:00Z",
            "is_active": True,
        },
    )
    assert drop_resp.status_code == 201
    drop_id = drop_resp.json()["id"]

    prod_resp = await client.post(
        "/api/v1/catalog/products",
        json={
            "drop_id": drop_id,
            "name": "Cyber Jacket",
            "slug": "cyber-jacket",
            "base_price": "3000.00",
            "variants": [
                {"sku": "CYB-JKT-M", "size": "M", "stock_quantity": 5},
                {
                    "sku": "CYB-JKT-XL",
                    "size": "XL",
                    "stock_quantity": 2,
                    "price_override": "3250.00",
                },
            ],
        },
    )
    assert prod_resp.status_code == 201
    variants = prod_resp.json()["variants"]
    variant_m = next(v for v in variants if v["size"] == "M")
    variant_xl = next(v for v in variants if v["size"] == "XL")

    order_resp = await client.post(
        "/api/v1/orders",
        json={
            "customer_email": "arsenii@example.com",
            "customer_name": "Arsenii",
            "shipping_address": "Sumy, Nova Poshta #1",
            "items": [
                {"variant_id": variant_m["id"], "quantity": 2},
                {"variant_id": variant_xl["id"], "quantity": 1},
            ],
        },
    )
    assert order_resp.status_code == 201
    order_data = order_resp.json()
    assert order_data["status"] == "pending"
    assert order_data["total_amount"] == "9250.00"
    assert len(order_data["items"]) == 2

    detail_resp = await client.get("/api/v1/catalog/drops/order-flow-drop")
    updated_variants = detail_resp.json()["products"][0]["variants"]
    updated_m = next(v for v in updated_variants if v["size"] == "M")
    updated_xl = next(v for v in updated_variants if v["size"] == "XL")
    assert updated_m["stock_quantity"] == 3
    assert updated_xl["stock_quantity"] == 1

    over_resp = await client.post(
        "/api/v1/orders",
        json={
            "customer_email": "buyer2@example.com",
            "customer_name": "Buyer Two",
            "shipping_address": "Kyiv, Nova Poshta #15",
            "items": [{"variant_id": variant_xl["id"], "quantity": 2}],
        },
    )
    assert over_resp.status_code == 409


async def test_prevent_overselling_on_concurrent_orders() -> None:
    """Перевірка SELECT ... FOR UPDATE: 2 одночасні запити на 1 останній товар."""
    drop_slug = "race-condition-drop-test"
    created_drop_id: int | None = None
    variant_id: int | None = None

    try:
        async with AsyncSessionLocal() as setup_db:
            drop = await CatalogService.create_drop(
                setup_db,
                DropCreate(
                    title="Race Drop",
                    slug=drop_slug,
                    starts_at="2026-12-15T12:00:00Z",
                    is_active=True,
                ),
            )
            created_drop_id = drop.id
            product = await CatalogService.create_product(
                setup_db,
                ProductCreate(
                    drop_id=drop.id,
                    name="Last Limited Cap",
                    slug="last-limited-cap",
                    base_price="999.00",
                    variants=[
                        ProductVariantCreate(
                            sku="RACE-CAP-ONE",
                            size="ONE",
                            stock_quantity=1,
                        )
                    ],
                ),
            )
            variant_id = product.variants[0].id

        assert variant_id is not None

        async def place_concurrent_order(buyer_email: str) -> Order:
            async with AsyncSessionLocal() as session:
                payload = OrderCreate(
                    customer_email=buyer_email,
                    customer_name="Fast Buyer",
                    shipping_address="Lviv, Nova Poshta #5",
                    items=[OrderItemCreate(variant_id=variant_id, quantity=1)],
                )
                return await OrderService.create_order(session, payload)

        results = await asyncio.gather(
            place_concurrent_order("fast1@example.com"),
            place_concurrent_order("fast2@example.com"),
            return_exceptions=True,
        )

        successes = [r for r in results if isinstance(r, Order)]
        errors = [r for r in results if isinstance(r, InsufficientStockError)]

        assert len(successes) == 1
        assert len(errors) == 1

        async with AsyncSessionLocal() as check_db:
            stock = await check_db.scalar(
                select(ProductVariant.stock_quantity).where(ProductVariant.id == variant_id)
            )
            assert stock == 0

    finally:
        if created_drop_id is not None:
            async with AsyncSessionLocal() as cleanup_db:
                if variant_id is not None:
                    order_ids_subq = select(OrderItem.order_id).where(
                        OrderItem.variant_id == variant_id
                    )
                    await cleanup_db.execute(delete(Order).where(Order.id.in_(order_ids_subq)))
                    await cleanup_db.execute(
                        delete(ProductVariant).where(ProductVariant.id == variant_id)
                    )
                await cleanup_db.execute(delete(Product).where(Product.drop_id == created_drop_id))
                await cleanup_db.execute(delete(Drop).where(Drop.id == created_drop_id))
                await cleanup_db.commit()
