"""Persistencia local (SQLite): días, tareas, planes y cache de integraciones.

Este módulo es también el respaldo: si Google Calendar o Notion fallan,
los planes y el historial siguen disponibles localmente.
"""
import json
from datetime import date, datetime, timedelta

from ..models.db import get_conn


# ------------------------------------------------- días / cierre de noche


def save_day(day: str, reflection_text: str, logros: list[str], notas_manana: str) -> dict:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO days (date, reflection_text, logros, notas_manana, created_at)
               VALUES (?, ?, ?, ?, datetime('now'))
               ON CONFLICT(date) DO UPDATE SET
                 reflection_text = excluded.reflection_text,
                 logros = excluded.logros,
                 notas_manana = excluded.notas_manana""",
            (day, reflection_text, json.dumps(logros, ensure_ascii=False), notas_manana),
        )
        row = conn.execute("SELECT * FROM days WHERE date = ?", (day,)).fetchone()
    return _day_row(row)


def get_day(day: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM days WHERE date = ?", (day,)).fetchone()
    return _day_row(row) if row else None


def get_last_days(n: int = 7, before: str | None = None) -> list[dict]:
    """Últimos n días guardados, opcionalmente anteriores a `before` (ISO)."""
    with get_conn() as conn:
        if before:
            rows = conn.execute(
                """SELECT * FROM days WHERE date < ?
                   ORDER BY date DESC LIMIT ?""",
                (before, n),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM days ORDER BY date DESC LIMIT ?", (n,)
            ).fetchall()
    return [_day_row(r) for r in rows]


def get_history(limit: int = 7) -> list[dict]:
    """Días + resumen de tareas/plan, para la sección de historial.

    El cierre de la noche del día X genera el plan del día X+1,
    así que el plan se atribuye al día en que se escribió el cierre.
    """
    days = get_last_days(limit)
    out = []
    for d in days:
        plan_day = _next_day(d["date"])
        with get_conn() as conn:
            pending = conn.execute(
                "SELECT COUNT(*) c FROM tasks WHERE status = 'pending' AND (planned_date = ? OR planned_date IS NULL)",
                (d["date"],),
            ).fetchone()["c"]
            blocks = conn.execute(
                """SELECT COUNT(*) c FROM plan_blocks b
                   JOIN plans p ON p.id = b.plan_id WHERE p.date = ?""",
                (plan_day,),
            ).fetchone()["c"]
        out.append(
            {
                "date": d["date"],
                "reflection_text": d["reflection_text"],
                "logros": d["logros"],
                "notas_manana": d["notas_manana"],
                "tasks_pending": pending,
                "blocks_count": blocks,
                "has_plan": blocks > 0,
            }
        )
    return out


def _next_day(iso: str) -> str:
    return (date.fromisoformat(iso) + timedelta(days=1)).isoformat()


def _day_row(row) -> dict:
    return {
        "date": row["date"],
        "reflection_text": row["reflection_text"] or "",
        "logros": json.loads(row["logros"] or "[]"),
        "notas_manana": row["notas_manana"] or "",
        "created_at": row["created_at"] if "created_at" in row.keys() else None,
    }


# ------------------------------------------------- tareas


def list_tasks(status: str | None = None) -> list[dict]:
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def add_task(title: str, priority: str = "media", origin: str = "manual",
             planned_date: str | None = None, carried_from_date: str | None = None) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO tasks (title, status, origin, priority, carried_from_date, planned_date, updated_at)
               VALUES (?, 'pending', ?, ?, ?, ?, datetime('now'))""",
            (title, origin, priority, carried_from_date, planned_date),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def update_task(task_id: int, **fields) -> dict | None:
    allowed = {k: v for k, v in fields.items() if v is not None}
    if not allowed:
        return get_task(task_id)
    sets = ", ".join(f"{k} = ?" for k in allowed)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE tasks SET {sets}, updated_at = datetime('now') WHERE id = ?",
            (*allowed.values(), task_id),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None


def get_task(task_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None


def replace_ai_tasks(day: str, nuevas: list[dict], completadas: list[str],
                     reprogramadas: list[dict]) -> None:
    """Aplica las actualizaciones de tareas que decidió el modelo."""
    with get_conn() as conn:
        for t in completadas:
            conn.execute(
                "UPDATE tasks SET status = 'completed', updated_at = datetime('now') WHERE lower(trim(title)) = lower(trim(?))",
                (t,),
            )
        for r in reprogramadas:
            conn.execute(
                """UPDATE tasks SET status = 'reprogrammed', planned_date = ?,
                   updated_at = datetime('now') WHERE lower(trim(title)) = lower(trim(?))""",
                (day, r["titulo"]),
            )
        for n in nuevas:
            exists = conn.execute(
                "SELECT id FROM tasks WHERE lower(trim(title)) = lower(trim(?))",
                (n["titulo"],),
            ).fetchone()
            if not exists:
                conn.execute(
                    """INSERT INTO tasks (title, status, origin, priority, planned_date, updated_at)
                       VALUES (?, 'pending', 'ai', ?, ?, datetime('now'))""",
                    (n["titulo"], n.get("prioridad", "media"), day),
                )
        # lo no tocado por el modelo se arrastra al siguiente día
        for row in conn.execute(
            "SELECT id FROM tasks WHERE status = 'pending' AND date(planned_date) < date(?)",
            (day,),
        ).fetchall():
            conn.execute(
                "UPDATE tasks SET planned_date = ?, carried_from_date = COALESCE(carried_from_date, planned_date), updated_at = datetime('now') WHERE id = ?",
                (day, row["id"]),
            )


# ------------------------------------------------- planes


def save_plan(day: str, raw_response: dict, ajuste_realista: str,
              calendar_blocks: list[dict], ai_blocks: list[dict]) -> dict:
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM plans WHERE date = ?", (day,)).fetchone()
        if existing:
            plan_id = existing["id"]
            conn.execute(
                "UPDATE plans SET raw_model_response = ?, ajuste_realista = ?, generated_at = datetime('now') WHERE id = ?",
                (json.dumps(raw_response, ensure_ascii=False), ajuste_realista, plan_id),
            )
            conn.execute("DELETE FROM plan_blocks WHERE plan_id = ?", (plan_id,))
        else:
            cur = conn.execute(
                "INSERT INTO plans (date, raw_model_response, ajuste_realista, generated_at) VALUES (?, ?, ?, datetime('now'))",
                (day, json.dumps(raw_response, ensure_ascii=False), ajuste_realista),
            )
            plan_id = cur.lastrowid

        position = 0
        for source, blocks in (("calendar", calendar_blocks), ("ai", ai_blocks)):
            for b in blocks:
                conn.execute(
                    """INSERT INTO plan_blocks
                       (plan_id, start, end, activity, priority, source, reason, done, position)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                    (plan_id, b["start"], b["end"], b["activity"],
                     b.get("priority", "media"), source, b.get("motivo", ""), position),
                )
                position += 1
    return get_plan(day) or {"date": day, "blocks": []}


def get_plan(day: str) -> dict | None:
    with get_conn() as conn:
        plan = conn.execute("SELECT * FROM plans WHERE date = ?", (day,)).fetchone()
        if not plan:
            return None
        blocks = conn.execute(
            "SELECT * FROM plan_blocks WHERE plan_id = ? ORDER BY start ASC, position ASC",
            (plan["id"],),
        ).fetchall()
    return {
        "date": plan["date"],
        "generated_at": plan["generated_at"],
        "ajuste_realista": plan["ajuste_realista"] or "",
        "blocks": [
            {
                "id": b["id"],
                "start": b["start"],
                "end": b["end"],
                "activity": b["activity"],
                "priority": b["priority"],
                "source": b["source"],
                "reason": b["reason"] or "",
                "done": bool(b["done"]),
                "position": b["position"],
            }
            for b in blocks
        ],
    }


def update_block(block_id: int, **fields) -> dict | None:
    allowed = {k: v for k, v in fields.items() if v is not None}
    if not allowed:
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM plan_blocks WHERE id = ?", (block_id,)).fetchone()
        return dict(row) if row else None
    sets = ", ".join(f"{k} = ?" for k in allowed)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE plan_blocks SET {sets} WHERE id = ?", (*allowed.values(), block_id)
        )
        row = conn.execute("SELECT * FROM plan_blocks WHERE id = ?", (block_id,)).fetchone()
    return dict(row) if row else None


# ------------------------------------------------- cache de integraciones (respaldo)


def set_cache(source: str, payload, ok: bool = True) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO integration_cache (source, payload, fetched_at, ok)
               VALUES (?, ?, datetime('now'), ?)
               ON CONFLICT(source) DO UPDATE SET
                 payload = excluded.payload, fetched_at = excluded.fetched_at, ok = excluded.ok""",
            (source, json.dumps(payload, ensure_ascii=False), int(ok)),
        )


def get_cache(source: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM integration_cache WHERE source = ?", (source,)
        ).fetchone()
    if not row or not row["payload"]:
        return None
    return {
        "payload": json.loads(row["payload"]),
        "fetched_at": row["fetched_at"],
        "ok": bool(row["ok"]),
    }


# ------------------------------------------------- utilidades de fecha


def today_iso() -> str:
    return date.today().isoformat()


def tomorrow_iso() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
