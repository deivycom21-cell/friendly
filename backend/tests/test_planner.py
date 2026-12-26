"""Tests sin red ni API key: parseo del JSON del modelo y plan de respaldo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.schemas import PlanRespuesta  # noqa: E402
from app.services import planner_service  # noqa: E402

SAMPLE = """
```json
{
  "habit_detectados": {
    "cumplidos_hoy": ["Correr"],
    "pendientes_hoy": ["Leer"],
    "sugeridos_manana": [{"nombre": "Leer", "hueco_sugerido": "21:00-21:30", "motivo": "Racha de 3 días"}]
  },
  "tareas_actualizadas": {
    "nuevas": [{"titulo": "Enviar propuesta", "prioridad": "alta"}],
    "completadas": ["Pagar factura"],
    "reprogramadas": [{"titulo": "Llamar al dentista", "motivo": "Hoy no quedó hueco"}]
  },
  "bloques_manana": [
    {"inicio": "08:00", "fin": "09:00", "actividad": "Trabajo profundo", "prioridad": "alta", "motivo": "Hueco libre de Calendar"}
  ],
  "ajuste_realista": "Recorté el bloque de gym porque Calendar tenía una reunión."
}
```
"""


def test_parse_plan_accepts_fenced_json():
    plan = planner_service.parse_plan(SAMPLE)
    assert isinstance(plan, PlanRespuesta)
    assert plan.bloques_manana[0].inicio == "08:00"
    assert plan.tareas_actualizadas.completadas == ["Pagar factura"]


def test_fallback_plan_fills_free_gaps():
    context = {
        "fecha_objetivo": "2026-12-26",
        "google_calendar": {
            "tomorrow": {
                "date": "2026-12-26",
                "events": [],
                "free_gaps": [{"start": "07:00", "end": "12:00"}],
            }
        },
        "notion_habitos": [
            {"nombre": "Meditar", "cumplido": False, "racha": 10},
            {"nombre": "Escribir", "cumplido": True, "racha": 4},
        ],
        "tareas_pendientes": [{"titulo": "Terminar informe", "prioridad": "alta"}],
    }
    plan = planner_service.fallback_plan(context)
    assert plan.bloques_manana, "debería proponer al menos un bloque"
    for b in plan.bloques_manana:
        assert b.inicio >= "07:00" and b.fin <= "12:00"
    assert any("Meditar" in b.actividad for b in plan.bloques_manana)
    assert plan.ajuste_realista


def test_gaps_discount_busy_events():
    from app.services.calendar_service import compute_free_gaps

    events = [
        {"start": "09:00", "end": "10:30", "all_day": False,
         "start_iso": "2026-12-26T09:00", "end_iso": "2026-12-26T10:30"},
    ]
    gaps = compute_free_gaps(events, "2026-12-26")
    assert gaps[0]["start"] == "07:00" and gaps[0]["end"] == "09:00"
    assert gaps[1]["start"] == "10:30" and gaps[1]["end"] == "22:00"
