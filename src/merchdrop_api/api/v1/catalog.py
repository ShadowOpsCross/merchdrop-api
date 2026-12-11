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