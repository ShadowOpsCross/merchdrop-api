from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from merchdrop_api.api.v1.catalog import router as catalog_router
from merchdrop_api.api.v1.health import router as health_router
from merchdrop_api.api.v1.orders import router as orders_router
from merchdrop_api.api.v1.payment import router as payment_router
from merchdrop_api.core.config import settings

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
)

app.include_router(health_router, prefix=settings.API_V1_PREFIX)
app.include_router(catalog_router, prefix=settings.API_V1_PREFIX)
app.include_router(orders_router, prefix=settings.API_V1_PREFIX)
app.include_router(payment_router, prefix=settings.API_V1_PREFIX)


@app.get("/", include_in_schema=False)
async def storefront() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")