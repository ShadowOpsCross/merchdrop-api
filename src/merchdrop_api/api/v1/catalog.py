from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from merchdrop_api.core.database import get_db
from merchdrop_api.models.catalog import Drop, Product, ProductVariant
from merchdrop_api.schemas.catalog import (
    DropCreate,
    DropDetailRead,
    DropRead,
    ProductCreate,
    ProductRead,
)

router = APIRouter(prefix="/catalog", tags=["Catalog"])


@router.post("/drops", response_model=DropRead, status_code=status.HTTP_201_CREATED)
async def create_drop(payload: DropCreate, db: AsyncSession = Depends(get_db)) -> Drop:
    drop = Drop(**payload.model_dump())
    db.add(drop)
    try:
        await db.commit()
        await db.refresh(drop)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Drop with slug '{payload.slug}' already exists.",
        )
    return drop


@router.get("/drops", response_model=list[DropRead])
async def list_drops(
    active_only: bool = True,
    db: AsyncSession = Depends(get_db),
) -> list[Drop]:
    stmt = select(Drop).order_by(Drop.starts_at.desc())
    if active_only:
        stmt = stmt.where(Drop.is_active.is_(True))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/drops/{slug}", response_model=DropDetailRead)
async def get_drop_by_slug(slug: str, db: AsyncSession = Depends(get_db)) -> Drop:
    stmt = (
        select(Drop)
        .where(Drop.slug == slug)
        .options(selectinload(Drop.products).selectinload(Product.variants))
    )
    result = await db.execute(stmt)
    drop = result.scalar_one_or_none()
    if drop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Drop '{slug}' not found.",
        )
    return drop


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(payload: ProductCreate, db: AsyncSession = Depends(get_db)) -> Product:
    # Перевіряємо, чи існує вказаний дроп
    drop_exists = await db.scalar(select(Drop.id).where(Drop.id == payload.drop_id))
    if drop_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Drop with id={payload.drop_id} does not exist.",
        )

    product_data = payload.model_dump(exclude={"variants"})
    product = Product(**product_data)
    product.variants = [ProductVariant(**v.model_dump()) for v in payload.variants]

    db.add(product)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product slug, SKU, or (product_id, size) combination already exists.",
        )

    # Повторно завантажуємо товар разом із варіантами для серіалізації відповіді
    stmt = select(Product).where(Product.id == product.id).options(selectinload(Product.variants))
    result = await db.execute(stmt)
    return result.scalar_one()