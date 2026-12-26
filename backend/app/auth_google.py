"""Flujo OAuth 2.0 de Google Calendar (una sola vez, en local).

Uso:
    cd backend
    python -m app.auth_google

Abre el navegador, apruebas SOLO lectura y el token se guarda en
GOOGLE_TOKEN_PATH (fuera de Git, en backend/data/token.json).
"""
from pathlib import Path

from .config import settings


def main() -> None:
    import sys

    # La consola de Windows (cp1252) no sabe imprimir emojis
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    from google_auth_oauthlib.flow import InstalledAppFlow

    creds_path = Path(settings.google_credentials_path)
    if not creds_path.exists():
        raise SystemExit(
            f"No encontré {creds_path.resolve()}\n"
            "Descarga el client_secret de Google Cloud Console (tipo Desktop app) "
            "y colócalo ahí."
        )

    token_path = Path(settings.google_token_path)
    token_path.parent.mkdir(parents=True, exist_ok=True)

    flow = InstalledAppFlow.from_client_secrets_file(
        str(creds_path), settings.google_scopes.split()
    )
    creds = flow.run_local_server(port=8080, prompt="consent")
    token_path.write_text(creds.to_json(), encoding="utf-8")
    print(f"✅ Token guardado en {token_path.resolve()}")
    print("Google Calendar listo (solo lectura).")


if __name__ == "__main__":
    main()
