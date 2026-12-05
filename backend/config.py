"""Configuración central: variables de entorno (.env) y rutas a data/."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001"

# Correo real opcional: sin estas variables el envío se simula.
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
# API de Gmail por HTTPS (para hostings que bloquean SMTP, como Render gratis): si están, se usa en lugar
# de SMTP con la misma cuenta SMTP_EMAIL. El refresh token se obtiene una vez con obtener_token_gmail.py.
GMAIL_CLIENT_ID = os.getenv("GMAIL_CLIENT_ID", "")
GMAIL_CLIENT_SECRET = os.getenv("GMAIL_CLIENT_SECRET", "")
GMAIL_REFRESH_TOKEN = os.getenv("GMAIL_REFRESH_TOKEN", "")

DATA_DIR = BASE_DIR / "data"
RAG_DIR = DATA_DIR / "rag"
DB_PATH = DATA_DIR / "catalogo_urp.db"
INDEX_PATH = DATA_DIR / "faiss_urp.index"
META_PATH = DATA_DIR / "faiss_meta.json"
# Bases que el backend escribe: en producción DB_DIR apunta al volumen persistente.
DB_DIR = Path(os.getenv("DB_DIR") or DATA_DIR)
DB_DIR.mkdir(parents=True, exist_ok=True)
CHATS_DB_PATH = DB_DIR / "conversaciones.db"  # memoria persistente (se crea sola)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")


@lru_cache(maxsize=1)
def get_client():
    """Cliente de Gemini compartido (se crea solo cuando se necesita)."""
    from google import genai
    from google.genai import types

    if not GOOGLE_API_KEY:
        raise RuntimeError("Falta GOOGLE_API_KEY en el archivo .env")
    # Reintenta solo fallas transitorias del servidor; el 429 (cuota) se informa al usuario sin esperar.
    reintentos = types.HttpRetryOptions(attempts=3, initial_delay=2, max_delay=10,
                                        http_status_codes=[500, 502, 503, 504])
    return genai.Client(api_key=GOOGLE_API_KEY, http_options=types.HttpOptions(retry_options=reintentos))
