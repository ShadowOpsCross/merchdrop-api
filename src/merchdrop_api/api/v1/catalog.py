from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from merchdrop_api.core.database import get_db
from merchdrop_api.core.exceptions import AlreadyExistsError, NotFoundError
from merchdrop_api.models.catalog import Drop, Product
from merchdrop_api.schemas.catalog import (
    DropCreate,
    DropDetailRead,
    DropRead,
    ProductCreate,
    ProductRead,
)
from merchdrop_api.services.catalog import CatalogService

router = APIRouter(prefix="/catalog", tags=["Catalog"])


@router.post("/drops", response_model=DropRead, status_code=status.HTTP_201_CREATED)
async def create_drop(payload: DropCreate, db: AsyncSession = Depends(get_db)) -> Drop:
    try:
        return await CatalogService.create_drop(db, payload)
    except AlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/drops", response_model=list[DropRead])
async def list_drops(
    active_only: bool = True,
    db: AsyncSession = Depends(get_db),
) -> list[Drop]:
    return await CatalogService.list_drops(db, active_only=active_only)


@router.get("/drops/{slug}", response_model=DropDetailRead)
async def get_drop_by_slug(slug: str, db: AsyncSession = Depends(get_db)) -> Drop:
    try:
        return await CatalogService.get_drop_by_slug(db, slug)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(payload: ProductCreate, db: AsyncSession = Depends(get_db)) -> Product:
    try:
        return await CatalogService.create_product(db, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

@router.post("/seed", response_model=DropDetailRead, status_code=status.HTTP_201_CREATED)
async def seed_demo_drop(db: AsyncSession = Depends(get_db)) -> Drop:
    """Наповнює базу демонстраційним дропом для вітрини, якщо він ще не створений."""
    from datetime import UTC, datetime
    from decimal import Decimal

    from merchdrop_api.schemas.catalog import DropCreate, ProductCreate, ProductVariantCreate

    demo_slug = "cyber-drop-01"
    try:
        return await CatalogService.get_drop_by_slug(db, demo_slug)
    except NotFoundError:
        pass

    drop = await CatalogService.create_drop(
        db,
        DropCreate(
            title="SHADOWOPS // CYBER DROP 01",
            slug=demo_slug,
            description="Лімітована серія важкого оверсайз-мерчу. Кількість суворо обмежена.",
            starts_at=datetime.now(UTC),
            is_active=True,
        ),
    )

    demo_products = [
        ProductCreate(
            drop_id=drop.id,
            name="ShadowOps Heavyweight Hoodie",
            slug="shadowops-heavyweight-hoodie",
            description="Щільний футер 480 г/м², об'ємний крій, рефлективний принт на спині.",
            base_price=Decimal("2690.00"),
            image_url="https://images.unsplash.com/photo-1556821840-3a63f95609a7?auto=format&fit=crop&w=800&q=80",
            variants=[
                ProductVariantCreate(sku="SHDW-HD-M", size="M", stock_quantity=4),
                ProductVariantCreate(sku="SHDW-HD-L", size="L", stock_quantity=2),
                ProductVariantCreate(
                    sku="SHDW-HD-XL",
                    size="XL",
                    stock_quantity=1,
                    price_override=Decimal("2890.00"),
                ),
            ],
        ),
        ProductCreate(
            drop_id=drop.id,
            name="Protocol Oversized Tee",
            slug="protocol-oversized-tee",
            description="100% преміум бавовна 260 г/м², спущене плече, графічний принт.",
            base_price=Decimal("1290.00"),
            image_url="https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?auto=format&fit=crop&w=800&q=80",
            variants=[
                ProductVariantCreate(sku="PRTC-TEE-S", size="S", stock_quantity=5),
                ProductVariantCreate(sku="PRTC-TEE-M", size="M", stock_quantity=3),
                ProductVariantCreate(sku="PRTC-TEE-L", size="L", stock_quantity=0),
            ],
        ),
        ProductCreate(
            drop_id=drop.id,
            name="Tactical Crossbody Bag",
            slug="tactical-crossbody-bag",
            description="Водовідштовхувальна кордура, фурнітура YKK, 3 відділення.",
            base_price=Decimal("1590.00"),
            image_url="https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=800&q=80",
            variants=[
                ProductVariantCreate(sku="TACT-BAG-ONE", size="ONE SIZE", stock_quantity=2),
            ],
        ),
    ]

    for prod in demo_products:
        await CatalogService.create_product(db, prod)

    return await CatalogService.get_drop_by_slug(db, demo_slug)