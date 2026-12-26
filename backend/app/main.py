"""Friendly API — FastAPI."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .models.db import init_db
from .routers import integrations, journal, plan, tasks


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if settings.vercel and not settings.database_url:
        print(
            "AVISO: estás en Vercel sin DATABASE_URL (Supabase). "
            "SQLite no persiste en serverless: configura la variable."
        )
    yield


app = FastAPI(title="Friendly API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    # En Vercel el frontend vive en otro dominio: se permite cualquiera
    # (la API no usa cookies, así que no hace falta credentials).
    allow_origins=(
        ["*"] if settings.vercel
        else [settings.allowed_origin, "http://127.0.0.1:5173"]
    ),
    allow_credentials=not bool(settings.vercel),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(integrations.router)
app.include_router(journal.router)
app.include_router(plan.router)
app.include_router(tasks.router)


@app.get("/health", tags=["health"])
def health_root():
    """Salud del servicio (la usa también /api/health)."""
    from .models.schemas import HealthOut

    return HealthOut()


# En producción, sirve el build de React si existe (frontend/dist)
_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=settings.port, reload=True)
