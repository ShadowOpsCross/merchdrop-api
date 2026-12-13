from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# --- ProductVariant Schemas ---
class ProductVariantBase(BaseModel):
    sku: str = Field(..., min_length=2, max_length=64, examples=["SHDW-HOODIE-XL"])
    size: str = Field(..., min_length=1, max_length=16, examples=["XL"])
    stock_quantity: int = Field(default=0, ge=0)
    price_override: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)


class ProductVariantCreate(ProductVariantBase):
    pass


class ProductVariantRead(ProductVariantBase):
    id: int
    product_id: int

    model_config = ConfigDict(from_attributes=True)


# --- Product Schemas ---
class ProductBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150, examples=["ShadowOps Heavy Hoodie"])
    slug: str = Field(..., min_length=2, max_length=170, examples=["shadowops-heavy-hoodie"])
    description: str | None = None
    base_price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2, examples=["2499.00"])
    image_url: str | None = Field(default=None, max_length=500)


class ProductCreate(ProductBase):
    drop_id: int
    variants: list[ProductVariantCreate] = Field(default_factory=list)


class ProductRead(ProductBase):
    id: int
    drop_id: int
    created_at: datetime
    variants: list[ProductVariantRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


# --- Drop Schemas ---
class DropBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=120, examples=["Winter Cyber Drop 01"])
    slug: str = Field(..., min_length=2, max_length=140, examples=["winter-cyber-drop-01"])
    description: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    is_active: bool = True


class DropCreate(DropBase):
    pass


class DropRead(DropBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DropDetailRead(DropRead):
    products: list[ProductRead] = Field(default_factory=list)
