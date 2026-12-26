"""Orquestación del planificador:

1. Recopila contexto local (7 días + tareas) + Google Calendar + Notion.
2. Llama a OpenRouter con contrato JSON estricto (reintenta 1 vez).
3. Si OpenRouter falla, usa un plan heurístico local para no bloquear al usuario.
4. Persiste el plan (eventos de Calendar como bloques fijos + bloques de IA).
"""
import json
from datetime import date, datetime, timedelta

import requests

from ..config import settings
from ..models.schemas import BloqueManana, PlanRespuesta
from ..prompts import SYSTEM_PROMPT, build_user_context
from . import calendar_service, notion_service, storage


# --------------------------------------------------------------- contexto


def build_context(reflection_text: str = "") -> dict:
    days = storage.get_last_days(7)
    pending = storage.list_tasks("pending")
    calendar = calendar_service.get_context()
    habits = notion_service.get_context()

    return {
        "fecha_objetivo": storage.tomorrow_iso(),
        "cierre_de_noche": reflection_text,
        "ultimos_7_dias": days,
        "tareas_pendientes": [
            {"titulo": t["title"], "prioridad": t["priority"],
             "arrastrada_desde": t["carried_from_date"]}
            for t in pending
        ],
        "google_calendar": calendar["data"],
        "google_calendar_estado": {"conectado": calendar["ok"], "detalle": calendar["detail"]},
        "notion_habitos": habits["data"],
        "notion_estado": {"conectado": habits["ok"], "detalle": habits["detail"]},
    }


# --------------------------------------------------------------- OpenRouter


class _ModelUnavailable(Exception):
    """El modelo no respondió (429/404/5xx): probar el siguiente de la cascada."""


def _chat_once(model: str, messages: list[dict], headers: dict, url: str) -> str:
    base_body = {
        "model": model,
        "messages": messages,
        "temperature": 0.4,
    }
    # 1er intento con JSON estricto; algunos modelos gratuitos no lo soportan
    for body in (
        {**base_body, "response_format": {"type": "json_object"}},
        base_body,
    ):
        resp = requests.post(url, headers=headers, json=body, timeout=90)
        if resp.ok:
            content = resp.json()["choices"][0]["message"]["content"]
            if content:
                return content
            raise _ModelUnavailable(f"{model}: respuesta vacía")
        if resp.status_code in (400, 404, 422) and "response_format" in body:
            continue  # no soporta response_format → reintento sin él
        if resp.status_code in (429, 404, 500, 502, 503, 529):
            raise _ModelUnavailable(f"{model}: HTTP {resp.status_code} {resp.text[:180]}")
        raise RuntimeError(f"OpenRouter {resp.status_code}: {resp.text[:300]}")
    raise _ModelUnavailable(f"{model}: sin respuesta utilizable")


def call_openrouter(messages: list[dict]) -> str:
    """Llama a OpenRouter probando el modelo principal y luego los de respaldo.

    Los modelos gratuitos suelen estar rate-limited (429) o retirados (404);
    la cascada evita que un fallo puntual deje al usuario sin plan.
    """
    if not settings.openrouter_api_key or settings.openrouter_api_key.startswith("sk-or-v1-xxx"):
        raise RuntimeError("OPENROUTER_API_KEY no configurada en backend/.env")

    url = settings.openrouter_base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
    }
    models = [settings.openrouter_model] + [
        m.strip()
        for m in settings.openrouter_fallback_models.split(",")
        if m.strip() and m.strip() != settings.openrouter_model
    ]

    errors: list[str] = []
    for model in models:
        try:
            return _chat_once(model, messages, headers, url)
        except _ModelUnavailable as exc:
            errors.append(str(exc))
    raise RuntimeError(" · ".join(errors) if errors else "Sin modelos disponibles")


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No se encontró JSON en la respuesta")
    return json.loads(raw[start : end + 1])


def parse_plan(raw: str) -> PlanRespuesta:
    return PlanRespuesta.model_validate(_extract_json(raw))


def generate_plan(reflection_text: str) -> tuple[PlanRespuesta, str, dict, dict]:
    """Devuelve (plan_validado, modo, respuesta_cruda, contexto_usado).

    modo: "modelo" si respondió OpenRouter, "fallback" si se usó el heurístico local.
    """
    context = build_context(reflection_text)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_context(context)},
    ]
    try:
        raw = call_openrouter(messages)
        try:
            return parse_plan(raw), "modelo", {"raw": raw}, context
        except Exception:  # noqa: BLE001 - reintento con instrucción de reparación
            repair = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": "Tu respuesta no es JSON válido. Devuelve SOLO el objeto JSON corregido, sin nada más."},
            ]
            raw2 = call_openrouter(repair)
            return parse_plan(raw2), "modelo", {"raw": raw2}, context
    except Exception as exc:  # noqa: BLE001 - respaldo local
        plan = fallback_plan(context)
        return plan, "fallback", {"raw": None, "error": str(exc)}, context


# --------------------------------------------------------------- fallback heurístico


def fallback_plan(context: dict) -> PlanRespuesta:
    """Plan local básico cuando OpenRouter no está disponible.

    Llena los huecos libres de mañana con: hábitos pendientes primero,
    luego tareas pendientes por prioridad, dejando aire entre bloques.
    """
    tomorrow = context["fecha_objetivo"]
    gaps = context["google_calendar"].get("tomorrow", {}).get("free_gaps", [])
    # Sin Calendar conectado asumimos la ventana laboral por defecto
    if not gaps and not context.get("google_calendar_estado", {}).get("conectado", False):
        gaps = [{"start": "07:00", "end": "22:00"}]
    habits = [h for h in context["notion_habitos"] if not h.get("cumplido")]
    tasks = context["tareas_pendientes"]

    blocks: list[BloqueManana] = []
    queue: list[tuple[str, str, str]] = []  # (actividad, prioridad, motivo)
    for h in habits:
        queue.append((f"Hábito: {h['nombre']}", "alta", f"Racha de {h.get('racha', 0)} días en Notion"))
    prio_rank = {"alta": 0, "media": 1, "baja": 2}
    for t in sorted(tasks, key=lambda x: prio_rank.get(x["prioridad"], 1)):
        queue.append((t["titulo"], t["prioridad"], "Tarea pendiente arrastrada"))
    if not queue:
        queue.append((
            "Bloque de enfoque libre",
            "media",
            "Sin tareas ni hábitos pendientes: día despejado, elige tú la prioridad",
        ))

    i = 0
    for gap in gaps:
        cursor = _to_min(gap["start"])
        end = _to_min(gap["end"])
        while i < len(queue) and cursor + 45 <= end:
            actividad, prioridad, motivo = queue[i]
            i += 1
            blocks.append(
                BloqueManana(
                    inicio=_to_hhmm(cursor),
                    fin=_to_hhmm(cursor + 45),
                    actividad=actividad,
                    prioridad=prioridad,
                    motivo=motivo,
                )
            )
            cursor += 55  # 45 de trabajo + 10 de respiro
        if i >= len(queue):
            break

    cumplidos = [h["nombre"] for h in context["notion_habitos"] if h.get("cumplido")]
    pendientes = [h["nombre"] for h in context["notion_habitos"] if not h.get("cumplido")]
    plan = PlanRespuesta(
        habit_detectados={
            "cumplidos_hoy": cumplidos,
            "pendientes_hoy": pendientes,
            "sugeridos_manana": [
                {"nombre": h["nombre"], "hueco_sugerido": "", "motivo": "Pendiente hoy; conviene meterlo mañana"}
                for h in habits
            ],
        },
        tareas_actualizadas={"nuevas": [], "completadas": [], "reprogramadas": []},
        bloques_manana=blocks,
        ajuste_realista=(
            "Plan de respaldo local (OpenRouter no respondió): llené los huecos libres "
            f"de {tomorrow} con hábitos pendientes y tareas por prioridad, en bloques de "
            "45 minutos con respiro entre ellos. Cuando conectes la API key, la IA afinará motivos y ajustes."
        ),
    )
    return plan


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(mins: int) -> str:
    return f"{mins // 60:02d}:{mins % 60:02d}"


# --------------------------------------------------------------- guardado


def calendar_blocks_for(context: dict) -> list[dict]:
    """Eventos fijos de mañana como bloques de tipo 'calendar'."""
    out = []
    for ev in context["google_calendar"].get("tomorrow", {}).get("events", []):
        out.append(
            {
                "start": ev["start"][11:16] if len(ev["start"]) > 5 else ev["start"],
                "end": ev["end"][11:16] if len(ev["end"]) > 5 else ev["end"],
                "activity": f"📌 {ev['title']}",
                "priority": "alta",
                "motivo": "Evento fijo de Google Calendar",
            }
        )
    return out


def persist_plan(day: str, plan: PlanRespuesta, context: dict) -> dict:
    ai_blocks = [
        {
            "start": b.inicio,
            "end": b.fin,
            "activity": b.actividad,
            "priority": b.prioridad,
            "motivo": b.motivo,
        }
        for b in plan.bloques_manana
    ]
    # se guardan con offset horario para que el calendario los ordene bien
    return storage.save_plan(
        day=day,
        raw_response=plan.model_dump(),
        ajuste_realista=plan.ajuste_realista,
        calendar_blocks=calendar_blocks_for(context),
        ai_blocks=ai_blocks,
    )
