"""
config.py
---------
Carga y valida todas las variables de entorno necesarias.
Si alguna variable crítica falta, el sistema falla al arrancar
con un mensaje claro, evitando errores crípticos en runtime.
"""

import os
from dotenv import load_dotenv

load_dotenv()


def _require(var: str) -> str:
    """Obtiene una variable de entorno o lanza un error descriptivo."""
    value = os.getenv(var)
    if not value:
        raise EnvironmentError(
            f"[CONFIG] Variable de entorno requerida no encontrada: '{var}'. "
            f"Revisa tu archivo .env"
        )
    return value


# ── Telethon ────────────────────────────────────────────────────────────────
TELEGRAM_API_ID: int = int(_require("TELEGRAM_API_ID"))
TELEGRAM_API_HASH: str = _require("TELEGRAM_API_HASH")
SESSION_NAME: str = os.getenv("SESSION_NAME", "feedback_session")

# ── Scheduler ───────────────────────────────────────────────────────────────
SCHEDULE_TIME: str = os.getenv("SCHEDULE_TIME", "10:00")   # "HH:MM"
TIMEZONE: str = os.getenv("TIMEZONE", "America/Bogota")

# ── Firebase ─────────────────────────────────────────────────────────────────
FIREBASE_CREDENTIALS_PATH: str = _require("FIREBASE_CREDENTIALS_PATH")
FIREBASE_PROJECT_ID: str = _require("FIREBASE_PROJECT_ID")

# ── Constantes del dominio ───────────────────────────────────────────────────
MAX_FAMILIAS_POR_CICLO: int = 7          # máximo de familias a contactar por día
DIAS_ENTRE_FEEDBACKS: int = 30           # días mínimos de "descanso" entre encuestas
DELAY_ENTRE_ENVIOS_MIN: int = 15         # segundos mínimos entre envíos
DELAY_ENTRE_ENVIOS_MAX: int = 30         # segundos máximos entre envíos

# ── Estados de la encuesta ──────────────────────────────────────────────────
ESTADO_NINGUNO = "ninguno"
ESTADO_ESPERANDO_CALIFICACION = "esperando_calificacion"
ESTADO_ESPERANDO_COMENTARIO = "esperando_comentario"
