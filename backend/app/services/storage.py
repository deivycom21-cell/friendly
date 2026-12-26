"""Persistencia local: días, tareas, planes, cache de integraciones y token OAuth.

Mismo código para SQLite (desarrollo) y Postgres/Supabase (Vercel):
- consultas con marcadores `%s` (traducidos a `?` en SQLite por db.sql())
- marcas de tiempo con db.now_expr()
- filas devueltas como dict en ambos motores

Este módulo es también el respaldo: si Google Calendar o Notion fallan,
los planes y el historial siguen disponibles.
"""
import json
from datetime import date, datetime, timedelta

from ..models.db import get_conn, now_expr, sql


# ------------------------------------------------- días / cierre de noche


def save_day(day: str, reflection_text: str, logros: list[str], notas_manana: str) -> dict:
    now = now_expr()
    with get_conn() as conn:
        conn.execute(
            sql(
                f"""INSERT INTO days (date, reflection_text, logros, notas_manana, created_at)
                    VALUES (%s, %s, %s, %s, {now})
                    ON CONFLICT(date) DO UPDATE SET
                      reflection_text = excluded.reflection_text,
                      logros = excluded.logros,
                      notas_manana = excluded.notas_manana"""
            ),
            (day, reflection_text, json.dumps(logros, ensure_ascii=False), notas_manana),
        )
        row = conn.execute(sql("SELECT * FROM days WHERE date = %s"), (day,)).fetchone()
    return _day_row(row)


def get_day(day: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(sql("SELECT * FROM days WHERE date = %s"), (day,)).fetchone()
    return _day_row(row) if row else None


def get_last_days(n: int = 7, before: str | None = None) -> list[dict]:
    """Últimos n días guardados, opcionalmente anteriores a `before` (ISO)."""
    with get_conn() as conn:
        if before:
            rows = conn.execute(
                sql("SELECT * FROM days WHERE date < %s ORDER BY date DESC LIMIT %s"),
                (before, n),
            ).fetchall()
        else:
            rows = conn.execute(
                sql("SELECT * FROM days ORDER BY date DESC LIMIT %s"), (n,)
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
                sql(
                    """SELECT COUNT(*) AS c FROM tasks
                       WHERE status = 'pending' AND (planned_date = %s OR planned_date IS NULL)"""
                ),
                (d["date"],),
            ).fetchone()["c"]
            blocks = conn.execute(
                sql(
                    """SELECT COUNT(*) AS c FROM plan_blocks b
                       JOIN plans p ON p.id = b.plan_id WHERE p.date = %s"""
                ),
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
    logros = row["logros"] or "[]"
    if isinstance(logros, str):
        logros = json.loads(logros)
    keys = row.keys()
    return {
        "date": row["date"],
        "reflection_text": row["reflection_text"] or "",
        "logros": logros,
        "notas_manana": row["notas_manana"] or "",
        "created_at": row["created_at"] if "created_at" in keys else None,
    }


# ------------------------------------------------- tareas


def list_tasks(status: str | None = None) -> list[dict]:
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                sql("SELECT * FROM tasks WHERE status = %s ORDER BY id DESC"), (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def add_task(title: str, priority: str = "media", origin: str = "manual",
             planned_date: str | None = None, carried_from_date: str | None = None) -> dict:
    now = now_expr()
    with get_conn() as conn:
        row = conn.execute(
            sql(
                f"""INSERT INTO tasks (title, status, origin, priority, carried_from_date, planned_date, updated_at)
                    VALUES (%s, 'pending', %s, %s, %s, %s, {now})
                    RETURNING *"""
            ),
            (title, origin, priority, carried_from_date, planned_date),
        ).fetchone()
    return dict(row)


def get_task(task_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(sql("SELECT * FROM tasks WHERE id = %s"), (task_id,)).fetchone()
    return dict(row) if row else None


def update_task(task_id: int, **fields) -> dict | None:
    allowed = {k: v for k, v in fields.items() if v is not None}
    if not allowed:
        return get_task(task_id)
    now = now_expr()
    sets = ", ".join(f"{k} = %s" for k in allowed)
    with get_conn() as conn:
        row = conn.execute(
            sql(f"UPDATE tasks SET {sets}, updated_at = {now} WHERE id = %s RETURNING *"),
            (*allowed.values(), task_id),
        ).fetchone()
    return dict(row) if row else None


def replace_ai_tasks(day: str, nuevas: list[dict], completadas: list[str],
                     reprogramadas: list[dict]) -> None:
    """Aplica las actualizaciones de tareas que decidió el modelo."""
    now = now_expr()
    with get_conn() as conn:
        for t in completadas:
            conn.execute(
                sql(
                    f"""UPDATE tasks SET status = 'completed', updated_at = {now}
                        WHERE lower(trim(title)) = lower(trim(%s))"""
                ),
                (t,),
            )
        for r in reprogramadas:
            conn.execute(
                sql(
                    f"""UPDATE tasks SET status = 'reprogrammed', planned_date = %s,
                        updated_at = {now} WHERE lower(trim(title)) = lower(trim(%s))"""
                ),
                (day, r["titulo"]),
            )
        for n in nuevas:
            exists = conn.execute(
                sql("SELECT id FROM tasks WHERE lower(trim(title)) = lower(trim(%s))"),
                (n["titulo"],),
            ).fetchone()
            if not exists:
                conn.execute(
                    sql(
                        f"""INSERT INTO tasks (title, status, origin, priority, planned_date, updated_at)
                            VALUES (%s, 'pending', 'ai', %s, %s, {now})"""
                    ),
                    (n["titulo"], n.get("prioridad", "media"), day),
                )
        # lo no tocado por el modelo se arrastra al siguiente día
        pending = conn.execute(
            sql(
                """SELECT id FROM tasks
                   WHERE status = 'pending' AND planned_date IS NOT NULL AND planned_date < %s"""
            ),
            (day,),
        ).fetchall()
        for row in pending:
            conn.execute(
                sql(
                    f"""UPDATE tasks SET planned_date = %s,
                        carried_from_date = COALESCE(carried_from_date, planned_date),
                        updated_at = {now} WHERE id = %s"""
                ),
                (day, row["id"]),
            )


# ------------------------------------------------- planes


def save_plan(day: str, raw_response: dict, ajuste_realista: str,
              calendar_blocks: list[dict], ai_blocks: list[dict]) -> dict:
    raw = json.dumps(raw_response, ensure_ascii=False)
    now = now_expr()
    with get_conn() as conn:
        existing = conn.execute(sql("SELECT id FROM plans WHERE date = %s"), (day,)).fetchone()
        if existing:
            plan_id = existing["id"]
            conn.execute(
                sql(f"UPDATE plans SET raw_model_response = %s, ajuste_realista = %s, generated_at = {now} WHERE id = %s"),
                (raw, ajuste_realista, plan_id),
            )
            conn.execute(sql("DELETE FROM plan_blocks WHERE plan_id = %s"), (plan_id,))
        else:
            plan_id = conn.execute(
                sql(
                    f"""INSERT INTO plans (date, raw_model_response, ajuste_realista, generated_at)
                        VALUES (%s, %s, %s, {now}) RETURNING id"""
                ),
                (day, raw, ajuste_realista),
            ).fetchone()["id"]

        position = 0
        for source, blocks in (("calendar", calendar_blocks), ("ai", ai_blocks)):
            for b in blocks:
                conn.execute(
                    sql(
                        """INSERT INTO plan_blocks
                           (plan_id, "start", "end", activity, priority, source, reason, done, position)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s)"""
                    ),
                    (plan_id, b["start"], b["end"], b["activity"],
                     b.get("priority", "media"), source, b.get("motivo", ""), position),
                )
                position += 1
    return get_plan(day) or {"date": day, "blocks": []}


def get_plan(day: str) -> dict | None:
    with get_conn() as conn:
        plan = conn.execute(sql("SELECT * FROM plans WHERE date = %s"), (day,)).fetchone()
        if not plan:
            return None
        blocks = conn.execute(
            sql(
                """SELECT * FROM plan_blocks WHERE plan_id = %s
                   ORDER BY "start" ASC, position ASC"""
            ),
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
            row = conn.execute(sql("SELECT * FROM plan_blocks WHERE id = %s"), (block_id,)).fetchone()
        return dict(row) if row else None
    sets = ", ".join(f"{k} = %s" for k in allowed)
    with get_conn() as conn:
        row = conn.execute(
            sql(f"UPDATE plan_blocks SET {sets} WHERE id = %s RETURNING *"),
            (*allowed.values(), block_id),
        ).fetchone()
    return dict(row) if row else None


# ------------------------------------------------- cache de integraciones (respaldo)


def set_cache(source: str, payload, ok: bool = True) -> None:
    now = now_expr()
    data = json.dumps(payload, ensure_ascii=False)
    with get_conn() as conn:
        conn.execute(
            sql(
                f"""INSERT INTO integration_cache (source, payload, fetched_at, ok)
                    VALUES (%s, %s, {now}, %s)
                    ON CONFLICT(source) DO UPDATE SET
                      payload = excluded.payload, fetched_at = excluded.fetched_at, ok = excluded.ok"""
            ),
            (source, data, int(ok)),
        )


def get_cache(source: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            sql("SELECT * FROM integration_cache WHERE source = %s"), (source,)
        ).fetchone()
    if not row or not row["payload"]:
        return None
    return {
        "payload": json.loads(row["payload"]),
        "fetched_at": row["fetched_at"],
        "ok": bool(row["ok"]),
    }


# ------------------------------------------------- token de Google OAuth


def get_google_token() -> dict | None:
    """Token de Google guardado (base de datos si está configurada)."""
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT token FROM google_token WHERE id = 1").fetchone()
    except Exception:  # noqa: BLE001 - tabla aún sin crear
        return None
    if not row or not row["token"]:
        return None
    token = row["token"]
    return json.loads(token) if isinstance(token, str) else token


def save_google_token(token: dict) -> None:
    now = now_expr()
    data = json.dumps(token, ensure_ascii=False)
    with get_conn() as conn:
        conn.execute(
            sql(
                f"""INSERT INTO google_token (id, token, updated_at) VALUES (1, %s, {now})
                    ON CONFLICT(id) DO UPDATE SET token = excluded.token, updated_at = excluded.updated_at"""
            ),
            (data,),
        )


# ------------------------------------------------- utilidades de fecha


def today_iso() -> str:
    return date.today().isoformat()


def tomorrow_iso() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
