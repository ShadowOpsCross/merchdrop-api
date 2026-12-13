from fastapi import FastAPI

from merchdrop_api.api.v1.catalog import router as catalog_router
from merchdrop_api.api.v1.health import router as health_router
from merchdrop_api.api.v1.orders import router as orders_router
from merchdrop_api.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
)

app.include_router(health_router, prefix=settings.API_V1_PREFIX)
app.include_router(catalog_router, prefix=settings.API_V1_PREFIX)
app.include_router(orders_router, prefix=settings.API_V1_PREFIX)