"""
main.py
-------
Punto de entrada del Sistema de Feedback Continuo.

Flujo de arranque:
1. Configurar logging estructurado.
2. Inicializar Firebase.
3. Crear el cliente de Telethon y autenticar la sesión.
4. Registrar los event handlers (módulo handlers).
5. Configurar APScheduler con el cron job de muestreo diario.
6. Lanzar el cliente de Telethon en modo run_until_disconnected.

El sistema corre indefinidamente hasta recibir Ctrl+C o SIGTERM.
"""

import asyncio
import logging
import signal
import sys
from datetime import datetime

import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

import config
import firebase_client as db
import handlers
import sampler

# ── Configuración de Logging ────────────────────────────────────────────────

def configurar_logging() -> None:
    """Configura el sistema de logging con formato legible y nivel INFO."""
    import os
    os.makedirs("logs", exist_ok=True)

    formato = (
        "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
    )
    logging.basicConfig(
        level=logging.INFO,
        format=formato,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("logs/feedback_sistema.log", encoding="utf-8"),
        ],
    )
    # Silenciar librerías externas muy verbosas
    logging.getLogger("telethon").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.INFO)
    logging.getLogger("google").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


logger = logging.getLogger(__name__)


# ── Función de muestreo envuelta para APScheduler ───────────────────────────

async def _tarea_muestreo(client: TelegramClient) -> None:
    """
    Wrapper asíncrono que APScheduler llama en el loop de asyncio.
    Captura excepciones para que un fallo puntual no detenga el scheduler.
    """
    try:
        await sampler.ejecutar_muestreo_diario(client)
    except Exception as exc:
        logger.critical("[Main] Error no capturado en la tarea de muestreo: %s", exc, exc_info=True)


# ── Arranque del sistema ────────────────────────────────────────────────────

async def main() -> None:
    configurar_logging()

    logger.info("╔══════════════════════════════════════════════════════════╗")
    logger.info("║   SISTEMA DE FEEDBACK CONTINUO · Academia de las Américas ║")
    logger.info("╚══════════════════════════════════════════════════════════╝")
    logger.info("[Main] Iniciando sistema…")

    # 1. Firebase
    db.init_firebase()

    # 2. Cliente de Telethon
    client = TelegramClient(
        config.SESSION_NAME,
        config.TELEGRAM_API_ID,
        config.TELEGRAM_API_HASH,
    )

    # 3. Autenticación (interactiva la primera vez; luego usa la sesión guardada)
    logger.info("[Main] Conectando con Telegram…")
    try:
        await client.start()
    except SessionPasswordNeededError:
        logger.info("[Main] Se requiere contraseña de 2FA. Ingresa tu contraseña de Telegram:")
        password = input("Contraseña 2FA: ")
        await client.start(password=password)

    me = await client.get_me()
    logger.info(
        "[Main] ✅ Sesión iniciada como: %s %s (ID: %s)",
        me.first_name, me.last_name or "", me.id,
    )

    # 4. Registrar handlers de eventos
    handlers.registrar_handlers(client)
    logger.info("[Main] Event handlers registrados.")

    # 5. APScheduler
    tz = pytz.timezone(config.TIMEZONE)
    hora_str, minuto_str = config.SCHEDULE_TIME.split(":")
    hora, minuto = int(hora_str), int(minuto_str)

    scheduler = AsyncIOScheduler(timezone=tz)
    scheduler.add_job(
        _tarea_muestreo,
        trigger="cron",
        hour=hora,
        minute=minuto,
        args=[client],
        id="muestreo_diario",
        name="Muestreo Diario de Familias",
        misfire_grace_time=300,   # tolera hasta 5 min de retraso antes de saltarse
        replace_existing=True,
    )
    scheduler.start()

    logger.info(
        "[Main] Scheduler activo. Próxima ejecución de muestreo: %s (%s)",
        scheduler.get_job("muestreo_diario").next_run_time,
        config.TIMEZONE,
    )

    # 6. Manejo de señales para apagado limpio
    loop = asyncio.get_running_loop()

    def _shutdown(sig_name: str) -> None:
        logger.info("[Main] Señal %s recibida. Apagando sistema…", sig_name)
        scheduler.shutdown(wait=False)
        loop.create_task(client.disconnect())

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _shutdown, sig.name)
        except NotImplementedError:
            # Windows no implementa add_signal_handler para todos los signals
            pass

    # 7. Mantener el cliente activo
    logger.info("[Main] Sistema en línea. Esperando mensajes… (Ctrl+C para detener)")
    await client.run_until_disconnected()

    logger.info("[Main] Cliente desconectado. Sistema detenido.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[Main] Interrupción manual. ¡Hasta luego!")
