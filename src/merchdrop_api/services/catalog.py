from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from merchdrop_api.core.exceptions import AlreadyExistsError, NotFoundError
from merchdrop_api.models.catalog import Drop, Product, ProductVariant
from merchdrop_api.schemas.catalog import DropCreate, ProductCreate


class CatalogService:
    @staticmethod
    async def create_drop(db: AsyncSession, payload: DropCreate) -> Drop:
        drop = Drop(**payload.model_dump())
        db.add(drop)
        try:
            await db.commit()
            await db.refresh(drop)
        except IntegrityError as exc:
            await db.rollback()
            raise AlreadyExistsError(f"Drop with slug '{payload.slug}' already exists.") from exc
        return drop

    @staticmethod
    async def list_drops(db: AsyncSession, active_only: bool = True) -> list[Drop]:
        stmt = select(Drop).order_by(Drop.starts_at.desc())
        if active_only:
            stmt = stmt.where(Drop.is_active.is_(True))
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_drop_by_slug(db: AsyncSession, slug: str) -> Drop:
        stmt = (
            select(Drop)
            .where(Drop.slug == slug)
            .options(selectinload(Drop.products).selectinload(Product.variants))
        )
        result = await db.execute(stmt)
        drop = result.scalar_one_or_none()
        if drop is None:
            raise NotFoundError(f"Drop '{slug}' not found.")
        return drop

    @staticmethod
    async def create_product(db: AsyncSession, payload: ProductCreate) -> Product:
        drop_exists = await db.scalar(select(Drop.id).where(Drop.id == payload.drop_id))
        if drop_exists is None:
            raise NotFoundError(f"Drop with id={payload.drop_id} does not exist.")

        product_data = payload.model_dump(exclude={"variants"})
        product = Product(**product_data)
        product.variants = [ProductVariant(**v.model_dump()) for v in payload.variants]

        db.add(product)
        try:
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise AlreadyExistsError(
                "Product slug, SKU, or (product_id, size) combination already exists."
            ) from exc

        stmt = (
            select(Product)
            .where(Product.id == product.id)
            .options(selectinload(Product.variants))
        )
        result = await db.execute(stmt)
        return result.scalar_one()