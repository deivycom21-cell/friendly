"""Notion (integración interna, solo lectura).

Consulta la base de hábitos: estado de hoy y rachas.
Tolerante a campos que no existan; si falla, usa el cache local como respaldo.
"""
import requests

from ..config import settings
from . import storage

NOTION_VERSION = "2022-06-28"
API = "https://api.notion.com/v1"


def _headers() -> dict:
    if not settings.notion_api_key:
        raise RuntimeError("NOTION_API_KEY no configurado")
    return {
        "Authorization": f"Bearer {settings.notion_api_key}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


def _title_of(page: dict) -> str:
    props = page.get("properties", {})
    for prop in props.values():
        if prop.get("type") == "title":
            parts = [t.get("plain_text", "") for t in prop.get("title", [])]
            name = "".join(parts).strip()
            if name:
                return name
    return "(sin nombre)"


def _prop(page: dict, *names: str):
    """Busca una propiedad por nombre exacto o insensible a mayúsculas."""
    props = page.get("properties", {})
    lower = {k.lower(): k for k in props}
    for name in names:
        key = name if name in props else lower.get(name.lower())
        if key:
            return props[key]
    return None


def _rich_text(prop: dict) -> str:
    return "".join(t.get("plain_text", "") for t in prop.get("rich_text", []))


def _normalize(page: dict) -> dict:
    # Estado: status | select | checkbox
    estado = "pendiente"
    state_prop = _prop(page, "Estado", "State", "Status")
    if state_prop:
        t = state_prop.get("type")
        if t == "status" and state_prop.get("status"):
            estado = state_prop["status"].get("name", estado)
        elif t == "select" and state_prop.get("select"):
            estado = state_prop["select"].get("name", estado)
        elif t == "checkbox":
            estado = "hecho" if state_prop.get("checkbox") else "pendiente"

    # "Hecho hoy": checkbox explícito o estado que indique completado
    done_prop = _prop(page, "Hoy", "Hecho hoy", "Done", "Completado")
    cumplido = False
    if done_prop and done_prop.get("type") == "checkbox":
        cumplido = bool(done_prop.get("checkbox"))
    if estado.strip().lower() in {"hecho", "hecha", "completado", "completada", "done", "✅"}:
        cumplido = True

    # Racha: number
    racha = 0
    racha_prop = _prop(page, "Racha", "Streak", "Días")
    if racha_prop and racha_prop.get("type") == "number" and racha_prop.get("number") is not None:
        racha = int(racha_prop["number"])

    # Activo: checkbox (si no existe, se asume activo)
    activo = True
    activo_prop = _prop(page, "Activo", "Hábito activo", "Active")
    if activo_prop and activo_prop.get("type") == "checkbox":
        activo = bool(activo_prop.get("checkbox"))

    return {
        "nombre": _title_of(page),
        "estado": estado,
        "racha": racha,
        "activo": activo,
        "cumplido": cumplido,
    }


def fetch_habits() -> list[dict]:
    """Hábitos activos con su estado de hoy y racha. Lanza excepción si falla."""
    if not settings.notion_habits_database_id:
        raise RuntimeError("NOTION_HABITS_DATABASE_ID no configurado")

    habits, cursor = [], None
    while True:
        body: dict = {"page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        resp = requests.post(
            f"{API}/databases/{settings.notion_habits_database_id}/query",
            headers=_headers(),
            json=body,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        habits.extend(_normalize(p) for p in data.get("results", []))
        if not data.get("has_more"):
            break
        cursor = data.get("next_cursor")

    return [h for h in habits if h["activo"]]


def get_status() -> dict:
    try:
        if not settings.notion_api_key or not settings.notion_habits_database_id:
            raise RuntimeError("Faltan NOTION_API_KEY o NOTION_HABITS_DATABASE_ID en .env")
        resp = requests.get(
            f"{API}/databases/{settings.notion_habits_database_id}",
            headers=_headers(),
            timeout=10,
        )
        resp.raise_for_status()
        title = "".join(
            t.get("plain_text", "")
            for t in resp.json().get("title", [])
        )
        return {"connected": True, "detail": f"Base accesible: {title or 'hábitos'}"}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "detail": str(exc)}


def get_context() -> dict:
    """Hábitos activos; cache local como respaldo si Notion falla."""
    try:
        habits = fetch_habits()
        storage.set_cache("notion", habits, ok=True)
        return {"ok": True, "cached": False, "detail": "", "data": habits}
    except Exception as exc:  # noqa: BLE001
        cached = storage.get_cache("notion")
        detail = f"Notion no disponible: {exc}"
        if cached:
            return {"ok": False, "cached": True, "detail": detail + " (usando respaldo local)", "data": cached["payload"]}
        return {"ok": False, "cached": False, "detail": detail, "data": []}
