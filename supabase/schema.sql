-- ============================================================
-- FRIENDLY · esquema para Supabase (Postgres)
-- Pega todo este archivo en: Supabase Dashboard → SQL Editor → Run
-- ============================================================

-- Días (cierre de noche)
create table if not exists days (
  id bigint generated always as identity primary key,
  date text unique not null,
  reflection_text text default '',
  logros text default '[]',
  notas_manana text default '',
  created_at timestamptz default now()
);

-- Tareas pendientes / arrastradas
create table if not exists tasks (
  id bigint generated always as identity primary key,
  title text not null,
  status text default 'pending',          -- pending | completed | reprogrammed
  origin text default 'manual',           -- manual | ai
  priority text default 'media',          -- alta | media | baja
  carried_from_date text,
  planned_date text,
  updated_at timestamptz default now()
);

-- Planes generados
create table if not exists plans (
  id bigint generated always as identity primary key,
  date text unique not null,
  raw_model_response text,
  ajuste_realista text default '',
  generated_at timestamptz default now()
);

-- Bloques del plan (calendar = fijo, ai = propuesto, manual)
create table if not exists plan_blocks (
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

-- Respaldo de Google Calendar y Notion cuando la API falla
create table if not exists integration_cache (
  source text primary key,
  payload text,
  fetched_at timestamptz default now(),
  ok int default 1
);

-- Token de Google OAuth (una sola fila)
create table if not exists google_token (
  id int primary key default 1 check (id = 1),
  token text not null,
  updated_at timestamptz default now()
);

create index if not exists idx_plan_blocks_plan on plan_blocks(plan_id);
create index if not exists idx_tasks_status on tasks(status);
create index if not exists idx_tasks_planned on tasks(planned_date);

-- Permisos: RLS queda activado abajo y el backend entra como service_role.
-- (Si los omites, la API REST devuelve 42501 permission denied.)
grant usage on schema public to authenticated, service_role;
grant all on all tables in schema public to authenticated, service_role;
grant all on all sequences in schema public to authenticated, service_role;
alter default privileges in schema public grant all on tables to authenticated, service_role;
alter default privileges in schema public grant all on sequences to authenticated, service_role;

-- RLS: el backend usa la service_role key (bypassa RLS).
-- Si algún día expones estas tablas al navegador, activa RLS:
alter table days enable row level security;
alter table tasks enable row level security;
alter table plans enable row level security;
alter table plan_blocks enable row level security;
alter table integration_cache enable row level security;
alter table google_token enable row level security;
