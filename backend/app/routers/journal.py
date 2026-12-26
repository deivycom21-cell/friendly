"""Cierre de noche e historial de días."""
from fastapi import APIRouter, HTTPException

from ..models.schemas import DaySummary, JournalIn, JournalOut
from ..services import storage

router = APIRouter(prefix="/api", tags=["journal"])


@router.post("/journal", response_model=JournalOut)
def save_journal(entry: JournalIn):
    day = entry.date or storage.today_iso()
    if not entry.reflection_text.strip() and not entry.logros and not entry.notas_manana.strip():
        raise HTTPException(status_code=422, detail="Escribe al menos una línea sobre tu día.")
    saved = storage.save_day(day, entry.reflection_text.strip(), entry.logros, entry.notas_manana.strip())
    return JournalOut(**saved)


@router.get("/journal/{day}", response_model=JournalOut)
def get_journal(day: str):
    saved = storage.get_day(day)
    if not saved:
        raise HTTPException(status_code=404, detail="No hay cierre guardado para ese día.")
    return JournalOut(**saved)


@router.get("/history", response_model=list[DaySummary])
def history(limit: int = 7):
    return storage.get_history(limit)
