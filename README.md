# 🎬 FRIENDLY

Aplicación web minimalista y oscura para **planificar el día siguiente con IA**, cruzando cuatro fuentes antes de proponer nada:

1. Tus **últimos 7 días** guardados (cierre de noche en texto libre)
2. Tus **eventos fijos de mañana** en Google Calendar (huecos libres reales)
3. Tus **hábitos activos y rachas** en Notion
4. Un **texto corto de cierre** que escribes en la noche

> Frontend React + Vite · Backend Python + FastAPI · IA vía OpenRouter (compatible con OpenAI) · Persistencia en SQLite local.

---

## Estructura

```
friendly/
├── backend/          # FastAPI, integraciones, planificador, SQLite
│   ├── app/
│   │   ├── main.py           # app, CORS, routers
│   │   ├── config.py         # variables del .env (nunca en el frontend)
│   │   ├── prompts.py        # contrato JSON estricto del modelo
│   │   ├── auth_google.py    # flujo OAuth 2.0 una sola vez
│   │   ├── routers/          # /api/journal, /api/plan, /api/status, /api/tasks
│   │   ├── services/         # calendar, notion, planner, storage
│   │   └── models/           # esquemas Pydantic + esquema SQLite
│   ├── data/                 # friendly.db + token.json (fuera de Git)
│   └── tests/
└── frontend/         # React + Vite, modo oscuro cinematográfico
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── components/       # NightEntry, PlanBoard, HabitsPanel, HistoryList…
        └── styles/global.css # tema cine: grano, viñeta, foco, animaciones
```

---

## Puesta en marcha (5 pasos)

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows  (en macOS/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt   # en Vercel solo se instala requirements.txt
copy .env.example .env        # y rellena las claves
uvicorn app.main:app --reload
```

API en `http://127.0.0.1:8000` · docs en `/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173` (Vite hace proxy de `/api` a `:8000`).

### 3. Google Calendar (OAuth 2.0 local, solo lectura)

1. [Consola de Google Cloud](https://console.cloud.google.com/) → crear proyecto.
2. Habilitar **Google Calendar API**.
3. *Credenciales* → *Crear credenciales* → *ID de cliente OAuth* → tipo **Aplicación de escritorio**.
4. Descargar el JSON y guardarlo como `backend/credentials/gcal_client_secret.json`.
5. Autenticarte una vez:

```bash
cd backend
python -m app.auth_google
```

Se abre el navegador → apruebas **solo lectura** → el token queda en `backend/data/token.json` (ignorado por Git y con auto-renovación).

### 4. Notion (integración interna, solo lectura)

1. <https://www.notion.so/my-integrations> → *New integration* → copiar el **Internal Integration Secret** → `NOTION_API_KEY`.
2. Abre tu base de hábitos → `•••` → *Connections* → añadir la integración.
3. Copia el ID de la base desde la URL (`notion.so/mi-workspace/<database_id>?v=...`) → `NOTION_HABITS_DATABASE_ID`.
4. Propiedades recomendadas (toleramos las que falten): `Nombre` (title), `Estado` (status), `Racha` (number), `Activo` (checkbox), `Hoy` (checkbox).

### 5. OpenRouter (modelos gratuitos)

Crea la key en <https://openrouter.ai/keys> y ponla en `OPENROUTER_API_KEY`. Modelos gratuitos (disponibilidad en <https://openrouter.ai/models?max_price=0>):

```bash
OPENROUTER_MODEL=meta-llama/llama-3.3-70b-instruct:free
# alternativas: google/gemini-2.0-flash-001:free, deepseek/deepseek-chat-v3-0324:free
```

Si la key falta o falla, el backend genera un **plan de respaldo local** (huecos libres + hábitos + tareas por prioridad) y la app sigue funcionando.

---

## API

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/health` | salud del backend |
| GET | `/api/status` | estado de OpenRouter, Google Calendar y Notion |
| POST | `/api/journal` | guardar cierre de noche |
| GET | `/api/history?limit=7` | historial de días |
| POST | `/api/plan/generate` | recolecta contexto → OpenRouter → guarda el plan |
| GET | `/api/plan/{date}` | plan de una fecha (bloques con `source`) |
| PATCH | `/api/plan/blocks/{id}` | editar / marcar completado |
| GET | `/api/habits` | hábitos de Notion (con respaldo local) |
| GET/POST/PATCH | `/api/tasks` | tareas pendientes arrastradas |

---

## Tests

```bash
cd backend
.venv\Scripts\python.exe -m pytest tests -q
```

---

## Despliegue (GitHub + Vercel + Supabase)

La app tiene dos piezas y se despliegan como **dos proyectos en Vercel** apuntando al mismo repo:

```
                     ┌─────────────────────────┐
  navegador ───────► │  friendly (frontend)    │  Vite → dist/
                     └───────────┬─────────────┘
                                 │ VITE_API_BASE_URL
                     ┌───────────▼─────────────┐
                     │  friendly-api (backend) │  FastAPI → función Python
                     └───────────┬─────────────┘
                                 │ DATABASE_URL (psycopg)
                     ┌───────────▼─────────────┐
                     │  Supabase (Postgres)    │  días, tareas, planes, token Google
                     └─────────────────────────┘
```

### 1. Supabase (base de datos en la nube)

1. Crea el proyecto en <https://supabase.com> y ejecuta [`supabase/schema.sql`](supabase/schema.sql) en el **SQL Editor**.
2. Copia la **Project Settings → Database → Connection string → URI** (transaction pooler, puerto `6543`). Esa cadena es la variable `DATABASE_URL`.
3. Opcional: sube el token de Google para no repetir el OAuth en producción:

```bash
cd backend
# DATABASE_URL en .env (o como variable de entorno)
python -m app.push_token
```

Sin `DATABASE_URL` el backend sigue usando **SQLite local** (solo en desarrollo: en Vercel no persiste).

### 2. Backend en Vercel

```bash
cd backend
vercel link                      # crea el proyecto (p. ej. "friendly-api")
vercel env add DATABASE_URL      # valor = la URI de Supabase
vercel env add OPENROUTER_API_KEY
vercel env add OPENROUTER_MODEL
vercel env add NOTION_API_KEY
vercel env add NOTION_HABITS_DATABASE_ID
vercel deploy --prod
```

Vercel detecta FastAPI solo (`requirements.txt` con `fastapi` + `app/main.py` exportando `app`).

### 3. Frontend en Vercel

```bash
cd frontend
vercel link                      # crea el proyecto (p. ej. "friendly")
vercel env add VITE_API_BASE_URL # valor = https://<proyecto-api>.vercel.app
vercel deploy --prod
```

En local `VITE_API_BASE_URL` se deja vacío y Vite hace de proxy hacia `127.0.0.1:8000`.

### Variables de entorno

| Variable | Dónde | Qué es |
|---|---|---|
| `DATABASE_URL` | friendly-api | URI de Supabase (vacío = SQLite local) |
| `OPENROUTER_API_KEY` | friendly-api | clave de OpenRouter (nunca en el frontend) |
| `OPENROUTER_MODEL` / `OPENROUTER_FALLBACK_MODELS` | friendly-api | modelo principal y cascada de respaldo |
| `NOTION_API_KEY` / `NOTION_HABITS_DATABASE_ID` | friendly-api | integración interna de Notion |
| `VITE_API_BASE_URL` | friendly | URL del backend; vacío en desarrollo |

---

## Seguridad

- La API key de OpenRouter, las credenciales de Google y el token de Notion viven **solo en variables de entorno del backend**, nunca llegan a React (el bundle del frontend no las incluye).
- Integraciones **solo lectura**: Calendar con scope `calendar.readonly`; Notion solo consulta la base de hábitos.
- `backend/.env`, `backend/credentials/`, `backend/data/` están en `.gitignore`.
- En Supabase las tablas tienen **RLS activado**; solo el backend (service role) las toca.
- Si Google o Notion fallan, los planes y el historial siguen disponibles desde la base de datos (respaldo).
