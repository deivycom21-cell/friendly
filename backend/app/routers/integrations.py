"""Estado de las integraciones (para los indicadores del frontend)."""
from fastapi import APIRouter

from ..config import settings
from ..models.schemas import AppStatus, HabitsOut, HealthOut, IntegrationStatus
from ..services import calendar_service, notion_service

router = APIRouter(prefix="/api", tags=["integrations"])


@router.get("/health", response_model=HealthOut)
def health():
    return HealthOut()


@router.get("/status", response_model=AppStatus)
def status():
    or_ok = bool(settings.openrouter_api_key) and not settings.openrouter_api_key.endswith("xxx")
    return AppStatus(
        openrouter=IntegrationStatus(
            connected=or_ok,
            detail="Configurada" if or_ok else "Falta OPENROUTER_API_KEY en .env",
        ),
        google_calendar=IntegrationStatus(**calendar_service.get_status()),
        notion=IntegrationStatus(**notion_service.get_status()),
        model=settings.openrouter_model,
    )


@router.get("/habits", response_model=HabitsOut)
def habits():
    """Hábitos de Notion con respaldo local si la API falla."""
    ctx = notion_service.get_context()
    return HabitsOut(habits=ctx["data"], cached=ctx.get("cached", False), detail=ctx["detail"])
