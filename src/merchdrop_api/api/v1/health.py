from fastapi import APIRouter

from merchdrop_api.core.config import settings

router = APIRouter(tags=["System"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
    }
