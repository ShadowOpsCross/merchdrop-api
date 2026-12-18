from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from merchdrop_api.core.database import get_db
from merchdrop_api.core.exceptions import (
    InsufficientStockError,
    InvalidOrderStateError,
    NotFoundError,
)
from merchdrop_api.models.order import Order
from merchdrop_api.schemas.order import OrderCreate, OrderRead
from merchdrop_api.services.order import OrderService
from merchdrop_api.services.payment import PaymentService

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def create_order(payload: OrderCreate, db: AsyncSession = Depends(get_db)) -> Order:
    try:
        return await OrderService.create_order(db, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (InsufficientStockError, InvalidOrderStateError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)) -> Order:
    try:
        return await OrderService.get_order_by_id(db, order_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{order_id}/cancel", response_model=OrderRead)
async def cancel_order(order_id: int, db: AsyncSession = Depends(get_db)) -> Order:
    try:
        return await PaymentService.cancel_order(db, order_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidOrderStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

@router.get("", response_model=list[OrderRead])
async def list_orders_by_email(
    email: EmailStr,
    db: AsyncSession = Depends(get_db),
) -> list[Order]:
    return await OrderService.get_orders_by_email(db=db, email=str(email))