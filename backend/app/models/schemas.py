"""Esquemas Pydantic: contrato entre React y FastAPI + JSON estricto del modelo."""
from datetime import date as date_cls, timedelta
from typing import Literal

from pydantic import BaseModel, Field

Prioridad = Literal["alta", "media", "baja"]

# ---------------------------------------------------------------
# Entrada de cierre de noche
# ---------------------------------------------------------------


class JournalIn(BaseModel):
    date: str | None = None  # por defecto hoy
    reflection_text: str = ""
    logros: list[str] = []
    notas_manana: str = ""


class JournalOut(BaseModel):
    date: str
    reflection_text: str
    logros: list[str]
    notas_manana: str
    created_at: str | None = None


class DaySummary(BaseModel):
    date: str
    reflection_text: str = ""
    logros: list[str] = []
    notas_manana: str = ""
    tasks_pending: int = 0
    blocks_count: int = 0
    has_plan: bool = False


# ---------------------------------------------------------------
# Tareas
# ---------------------------------------------------------------


class TaskIn(BaseModel):
    title: str
    priority: Prioridad = "media"
    planned_date: str | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    status: str
    origin: str
    priority: str
    carried_from_date: str | None = None
    planned_date: str | None = None


class TaskPatch(BaseModel):
    title: str | None = None
    status: Literal["pending", "completed", "reprogrammed"] | None = None
    priority: Prioridad | None = None
    planned_date: str | None = None


# ---------------------------------------------------------------
# Contrato JSON estricto que debe devolver OpenRouter
# ---------------------------------------------------------------


class SugerenciaHabito(BaseModel):
    nombre: str
    hueco_sugerido: str = ""
    motivo: str = ""


class HabitDetectados(BaseModel):
    cumplidos_hoy: list[str] = []
    pendientes_hoy: list[str] = []
    sugeridos_manana: list[SugerenciaHabito] = []


class TareaNueva(BaseModel):
    titulo: str
    prioridad: Prioridad = "media"


class TareaReprogramada(BaseModel):
    titulo: str
    motivo: str = ""


class TareasActualizadas(BaseModel):
    nuevas: list[TareaNueva] = []
    completadas: list[str] = []
    reprogramadas: list[TareaReprogramada] = []


class BloqueManana(BaseModel):
    inicio: str  # HH:MM
    fin: str  # HH:MM
    actividad: str
    prioridad: Prioridad = "media"
    motivo: str = ""


class PlanRespuesta(BaseModel):
    """JSON estricto que el modelo debe devolver."""

    habit_detectados: HabitDetectados
    tareas_actualizadas: TareasActualizadas
    bloques_manana: list[BloqueManana] = []
    ajuste_realista: str = ""


# ---------------------------------------------------------------
# Plan persistido / devuelto a React
# ---------------------------------------------------------------


class BlockOut(BaseModel):
    id: int
    start: str
    end: str
    activity: str
    priority: str
    source: Literal["calendar", "ai", "manual"]
    reason: str = ""
    done: bool = False
    position: int = 0


class PlanOut(BaseModel):
    date: str
    generated_at: str | None = None
    ajuste_realista: str = ""
    blocks: list[BlockOut] = []


class BlockPatch(BaseModel):
    start: str | None = None
    end: str | None = None
    activity: str | None = None
    priority: Prioridad | None = None
    done: bool | None = None


class GenerateIn(BaseModel):
    reflection_text: str | None = None  # si no viene, se usa el cierre guardado hoy


# ---------------------------------------------------------------
# Integraciones / estado
# ---------------------------------------------------------------


class IntegrationStatus(BaseModel):
    connected: bool
    detail: str = ""


class AppStatus(BaseModel):
    openrouter: IntegrationStatus
    google_calendar: IntegrationStatus
    notion: IntegrationStatus
    model: str = ""
    today: str = Field(default_factory=lambda: date_cls.today().isoformat())
    tomorrow: str = Field(
        default_factory=lambda: (date_cls.today() + timedelta(days=1)).isoformat()
    )


class HabitOut(BaseModel):
    nombre: str
    estado: str = "pendiente"
    racha: int = 0
    activo: bool = True
    cumplido: bool = False


class HabitsOut(BaseModel):
    habits: list[HabitOut]
    cached: bool = False
    detail: str = ""


class HealthOut(BaseModel):
    status: str = "ok"
    date: str = Field(default_factory=lambda: date_cls.today().isoformat())
