"""Generación y consulta del plan diario."""
from fastapi import APIRouter, HTTPException

from ..models.schemas import BlockPatch, BlockOut, GenerateIn, PlanOut
from ..services import planner_service, storage

router = APIRouter(prefix="/api/plan", tags=["plan"])


@router.post("/generate")
def generate(payload: GenerateIn | None = None):
    """Recolecta contexto (7 días + Calendar + Notion) y genera el plan de mañana."""
    text = (payload.reflection_text if payload else None) or ""
    if not text:
        today = storage.get_day(storage.today_iso())
        text = (today or {}).get("reflection_text", "")

    plan, modo, raw, context = planner_service.generate_plan(text)
    saved = planner_service.persist_plan(storage.tomorrow_iso(), plan, context)
    return {
        "plan": PlanOut(**saved),
        "modo": modo,
        "detalle": raw.get("error", "") if modo == "fallback" else "",
        "ajuste_realista": plan.ajuste_realista,
        "habit_detectados": plan.habit_detectados.model_dump(),
        "tareas_actualizadas": plan.tareas_actualizadas.model_dump(),
    }


@router.get("/{day}", response_model=PlanOut)
def get_plan(day: str):
    plan = storage.get_plan(day)
    if not plan:
        raise HTTPException(status_code=404, detail="Todavía no hay plan para ese día.")
    return PlanOut(**plan)


@router.patch("/blocks/{block_id}", response_model=BlockOut)
def patch_block(block_id: int, patch: BlockPatch):
    row = storage.update_block(
        block_id,
        start=patch.start,
        end=patch.end,
        activity=patch.activity,
        priority=patch.priority,
        done=(int(patch.done) if patch.done is not None else None),
    )
    if not row:
        raise HTTPException(status_code=404, detail="Bloque no encontrado.")
    row["done"] = bool(row["done"])
    return BlockOut(**row)
