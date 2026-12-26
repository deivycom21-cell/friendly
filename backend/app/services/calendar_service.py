"""Google Calendar (OAuth 2.0 local, solo lectura).

- Carga credenciales desde GOOGLE_CREDENTIALS_PATH / GOOGLE_TOKEN_PATH.
- Lee eventos de hoy y mañana y calcula los huecos libres reales.
- Nunca lanza excepciones hacia el caller: devuelve estado + detalle,
  y guarda un cache local como respaldo si no hay conexión.
"""
from datetime import date, datetime, time
from pathlib import Path
import json

from dateutil import parser as dateparser

from ..config import settings
from . import storage

WORK_START = time(7, 0)   # inicio del día laboral considerado
WORK_END = time(22, 0)    # fin del día laboral considerado
TIMEZONE_OFFSET = "-05:00"  # ajusta si estás en otra zona (ej. -06:00, +01:00)


# --------------------------------------------------------------- auth


def _get_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    # 1) base de datos (Supabase en producción) 2) archivo local (desarrollo)
    info = storage.get_google_token()
    if not info:
        token_path = Path(settings.google_token_path)
        if token_path.exists():
            info = json.loads(token_path.read_text(encoding="utf-8"))
        else:
            raise FileNotFoundError(
                "No existe token de Google. Ejecuta: python -m app.auth_google"
            )

    creds = Credentials.from_authorized_user_info(info, settings.google_scopes.split())
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _persist_token(creds.to_json())
    if not creds.valid:
        raise PermissionError("Token de Google inválido o expirado.")
    return creds


def _persist_token(token_json: str) -> None:
    """Guarda el token en BD (producción) y en archivo (desarrollo)."""
    info = json.loads(token_json)
    try:
        storage.save_google_token(info)
    except Exception:  # noqa: BLE001 - sin tabla/BD configurada
        pass
    try:
        token_path = Path(settings.google_token_path)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(token_json, encoding="utf-8")
    except Exception:  # noqa: BLE001 - filesystem de solo lectura en Vercel
        pass


def _service():
    from googleapiclient.discovery import build

    return build("calendar", "v3", credentials=_get_credentials(), cache_discovery=False)


# --------------------------------------------------------------- eventos


def _event_bounds(event: dict) -> tuple[datetime, datetime] | None:
    """Devuelve (inicio, fin) como datetimes locales; None si es todo el día."""
    start = event.get("start", {})
    end = event.get("end", {})
    if "date" in start:  # evento de todo el día
        return None
    try:
        s = dateparser.isoparse(start["dateTime"])
        e = dateparser.isoparse(end["dateTime"])
    except (ValueError, KeyError):
        return None
    if s.tzinfo:
        s = s.replace(tzinfo=None)
    if e.tzinfo:
        e = e.replace(tzinfo=None)
    return s, e


def fetch_events(day: str) -> list[dict]:
    """Eventos de un día concreto (formato ISO). Lanza excepción si falla."""
    service = _service()
    day_start = f"{day}T00:00:00{TIMEZONE_OFFSET}"
    day_end = f"{day}T23:59:59{TIMEZONE_OFFSET}"
    result = (
        service.events()
        .list(
            calendarId=settings.google_calendar_id,
            timeMin=day_start,
            timeMax=day_end,
            singleEvents=True,
            orderBy="startTime",
            maxResults=50,
        )
        .execute()
    )
    events = []
    for ev in result.get("items", []):
        bounds = _event_bounds(ev)
        title = ev.get("summary", "(sin título)")
        if bounds is None:
            events.append({"title": title, "all_day": True, "start": f"{day} 00:00", "end": f"{day} 23:59"})
            continue
        s, e = bounds
        events.append(
            {
                "title": title,
                "all_day": False,
                "start": s.strftime("%H:%M"),
                "end": e.strftime("%H:%M"),
                "start_iso": s.isoformat(timespec="minutes"),
                "end_iso": e.isoformat(timespec="minutes"),
            }
        )
    return events


def compute_free_gaps(events: list[dict], day: str) -> list[dict]:
    """Huecos libres entre WORK_START y WORK_END descontando los eventos ocupados."""
    day_dt = date.fromisoformat(day)
    window_start = datetime.combine(day_dt, WORK_START)
    window_end = datetime.combine(day_dt, WORK_END)

    busy: list[tuple[datetime, datetime]] = []
    for ev in events:
        if ev.get("all_day"):
            return []  # un evento de todo el día deja el día bloqueado
        try:
            s = datetime.fromisoformat(ev["start_iso"])
            e = datetime.fromisoformat(ev["end_iso"])
        except (KeyError, ValueError):
            s = datetime.combine(day_dt, datetime.strptime(ev["start"], "%H:%M").time())
            e = datetime.combine(day_dt, datetime.strptime(ev["end"], "%H:%M").time())
        busy.append((max(s, window_start), min(e, window_end)))

    busy.sort()
    merged: list[tuple[datetime, datetime]] = []
    for s, e in busy:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    gaps, cursor = [], window_start
    for s, e in merged:
        if s > cursor:
            gaps.append({"start": cursor.strftime("%H:%M"), "end": s.strftime("%H:%M")})
        cursor = max(cursor, e)
    if cursor < window_end:
        gaps.append({"start": cursor.strftime("%H:%M"), "end": window_end.strftime("%H:%M")})
    return [g for g in gaps if _minutes(g["end"]) - _minutes(g["start"]) >= 20]


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


# --------------------------------------------------------------- fachada pública


def get_status() -> dict:
    """Estado de conexión sin romper la app si algo falla."""
    try:
        _get_credentials()
        return {"connected": True, "detail": "Credenciales OAuth válidas"}
    except Exception as exc:  # noqa: BLE001 - queremos el detalle para el usuario
        return {"connected": False, "detail": str(exc)}


def get_context() -> dict:
    """Eventos de hoy y mañana + huecos libres. Usa cache como respaldo."""
    today, tomorrow = storage.today_iso(), storage.tomorrow_iso()
    try:
        payload = {}
        for label, day in (("today", today), ("tomorrow", tomorrow)):
            events = fetch_events(day)
            payload[label] = {
                "date": day,
                "events": events,
                "free_gaps": compute_free_gaps(events, day),
            }
        storage.set_cache("gcal", payload, ok=True)
        return {"ok": True, "detail": "", "data": payload}
    except Exception as exc:  # noqa: BLE001
        cached = storage.get_cache("gcal")
        detail = f"Google Calendar no disponible: {exc}"
        if cached:
            return {"ok": False, "detail": detail + " (usando respaldo local)", "data": cached["payload"]}
        return {
            "ok": False,
            "detail": detail,
            "data": {
                "today": {"date": today, "events": [], "free_gaps": []},
                "tomorrow": {"date": tomorrow, "events": [], "free_gaps": []},
            },
        }
