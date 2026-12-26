"""Esquema y conexión a la base de datos.

Dos modos con la misma capa de código:
- Sin DATABASE_URL  → SQLite local (desarrollo)
- Con DATABASE_URL  → Postgres/Supabase (Vercel, producción)

Las filas se devuelven como dict en ambos casos, y las consultas se escriben
con marcadores `%s` (Postgres) que se traducen a `?` en SQLite.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from ..config import settings

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS days (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT UNIQUE NOT NULL,
    reflection_text TEXT DEFAULT '',
    logros TEXT DEFAULT '[]',
    notas_manana TEXT DEFAULT '',
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    origin TEXT DEFAULT 'manual',
    priority TEXT DEFAULT 'media',
    carried_from_date TEXT,
    planned_date TEXT,
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT UNIQUE NOT NULL,
    raw_model_response TEXT,
    ajuste_realista TEXT DEFAULT '',
    generated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS plan_blocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL,
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    activity TEXT NOT NULL,
    priority TEXT DEFAULT 'media',
    source TEXT DEFAULT 'ai',
    reason TEXT DEFAULT '',
    done INTEGER DEFAULT 0,
    position INTEGER DEFAULT 0,
    FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS integration_cache (
    source TEXT PRIMARY KEY,
    payload TEXT,
    fetched_at TEXT DEFAULT (datetime('now')),
    ok INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS google_token (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    token TEXT NOT NULL,
    updated_at TEXT DEFAULT (datetime('now'))
);
"""

POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS days (
  id bigint generated always as identity primary key,
  date text unique not null,
  reflection_text text default '',
  logros text default '[]',
  notas_manana text default '',
  created_at timestamptz default now()
);

CREATE TABLE IF NOT EXISTS tasks (
  id bigint generated always as identity primary key,
  title text not null,
  status text default 'pending',
  origin text default 'manual',
  priority text default 'media',
  carried_from_date text,
  planned_date text,
  updated_at timestamptz default now()
);

CREATE TABLE IF NOT EXISTS plans (
  id bigint generated always as identity primary key,
  date text unique not null,
  raw_model_response text,
  ajuste_realista text default '',
  generated_at timestamptz default now()
);

CREATE TABLE IF NOT EXISTS plan_blocks (
  id bigint generated always as identity primary key,
  plan_id bigint not null references plans(id) on delete cascade,
  "start" text not null,
  "end" text not null,
  activity text not null,
  priority text default 'media',
  source text default 'ai',
  reason text default '',
  done int default 0,
  position int default 0
);

CREATE TABLE IF NOT EXISTS integration_cache (
  source text primary key,
  payload text,
  fetched_at timestamptz default now(),
  ok int default 1
);

CREATE TABLE IF NOT EXISTS google_token (
  id int primary key default 1 check (id = 1),
  token text not null,
  updated_at timestamptz default now()
);

CREATE INDEX IF NOT EXISTS idx_plan_blocks_plan ON plan_blocks(plan_id);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_planned ON tasks(planned_date);
"""


def is_postgres() -> bool:
    return bool(settings.database_url)


def sql(query: str) -> str:
    """Adapta los marcadores al motor activo (%s → ? en SQLite)."""
    return query if is_postgres() else query.replace("%s", "?")


def now_expr() -> str:
    """Expresión de \"ahora\" según el motor."""
    return "now()" if is_postgres() else "datetime('now')"


@contextmanager
def get_conn():
    if is_postgres():
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(settings.database_url, row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    path = Path(settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        if is_postgres():
            # Una sentencia por vez: compatible con el pooler transaccional
            # de Supabase (puerto 6543) que no acepta varios statements juntos.
            for stmt in (s.strip() for s in POSTGRES_SCHEMA.split(";")):
                if stmt:
                    conn.execute(stmt)
        else:
            conn.executescript(SQLITE_SCHEMA)
