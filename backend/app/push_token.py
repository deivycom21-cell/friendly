"""Sube el token local de Google a la base de datos (Supabase).

Úsalo después de `python -m app.auth_google` cuando quieras que el
backend desplegado en Vercel use tu autorización sin volver a pasar
por el navegador:

    cd backend
    set DATABASE_URL=postgresql://...   (o agrégalo a .env)
    python -m app.push_token
"""
import json
from pathlib import Path

from .config import settings
from .services import storage


def main() -> None:
    token_path = Path(settings.google_token_path)
    if not token_path.exists():
        raise SystemExit(
            f"No existe {token_path.resolve()}. Ejecuta primero: python -m app.auth_google"
        )
    if not settings.database_url:
        raise SystemExit("DATABASE_URL no está configurado en .env (lo da Supabase).")

    info = json.loads(token_path.read_text(encoding="utf-8"))
    storage.save_google_token(info)
    print(f"Token subido a la base de datos ({settings.database_url.split('@')[-1][:40]}...)")


if __name__ == "__main__":
    main()
