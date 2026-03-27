"""
sampler.py
----------
Módulo de Muestreo Diario.

Responsabilidad única: seleccionar las familias elegibles y enviar
el primer mensaje de la encuesta a través de Telethon, respetando
delays anti-spam y actualizando el estado en Firestore.

Este módulo NO contiene el cliente de Telethon: lo recibe como parámetro
para facilitar el testing y evitar dependencias circulares.
"""

import asyncio
import logging
import random
from typing import TYPE_CHECKING

import firebase_client as db

if TYPE_CHECKING:
    from telethon import TelegramClient

logger = logging.getLogger(__name__)

MENSAJE_INICIAL = (
    "🤝 ¡Hola, {nombre}!\n\n"
    "Para alcanzar mejorar nuestro servicio educativo, es fundamental medir nuestro "
    "desempeño con total precisión. Su opinión como padre de familia es muy importante.\n\n"
    "*Califica nuestra atención del 1 al 5:*\n\n"
    "1️⃣ Muy malo\n"
    "2️⃣ Malo\n"
    "3️⃣ Regular\n"
    "4️⃣ Bueno\n"
    "5️⃣ Excelente\n\n"
    "_Instrucción: Responde solo con el número para procesar tu opinión de inmediato._"
)


async def ejecutar_muestreo_diario(client: "TelegramClient") -> None:
    """
    Punto de entrada del cron job.
    Consulta Firestore, selecciona familias elegibles y envía el Mensaje 1.
    """
    logger.info("═" * 60)
    logger.info("[Sampler] Iniciando ciclo de muestreo diario…")

    familias = db.obtener_familias_para_muestreo()

    if not familias:
        logger.info("[Sampler] No hay familias elegibles en este ciclo. Finalizando.")
        return

    enviados = 0
    fallidos = 0

    for familia in familias:
        telegram_id = familia.get("telegram_id")
        nombre = familia.get("nombre", "estimado/a padre/madre")
        doc_id = familia["_doc_id"]

        if not telegram_id:
            logger.warning(
                "[Sampler] Familia '%s' (doc=%s) no tiene telegram_id. Omitiendo.",
                nombre, doc_id,
            )
            fallidos += 1
            continue

        # ── Intentar envío ────────────────────────────────────────────────
        exito = await _enviar_mensaje_inicial(client, int(telegram_id), nombre)

        if exito:
            # Actualizar Firestore: estado → esperando_calificacion
            db.marcar_encuesta_enviada(doc_id)
            enviados += 1

            # ── Delay anti-spam ───────────────────────────────────────────
            if familia != familias[-1]:   # no esperar después del último
                delay = random.randint(15, 30)
                logger.info("[Sampler] Esperando %ds antes del siguiente envío…", delay)
                await asyncio.sleep(delay)
        else:
            fallidos += 1

    logger.info(
        "[Sampler] Ciclo finalizado. Enviados: %d | Fallidos/Omitidos: %d",
        enviados, fallidos,
    )
    logger.info("═" * 60)


async def _enviar_mensaje_inicial(
    client: "TelegramClient",
    telegram_id: int,
    nombre: str,
) -> bool:
    """
    Envía el Mensaje 1 a un usuario. Retorna True si fue exitoso.
    Maneja el caso en que el usuario haya bloqueado la cuenta, no exista, etc.
    """
    try:
        mensaje = MENSAJE_INICIAL.format(nombre=nombre.split()[0])
        await client.send_message(telegram_id, mensaje, parse_mode="markdown")
        logger.info("[Sampler] ✅ Mensaje enviado a telegram_id=%s (%s)", telegram_id, nombre)
        return True

    except Exception as exc:
        # Telethon puede lanzar UserIsBlockedError, PeerIdInvalidError, etc.
        nombre_exc = type(exc).__name__
        if "Blocked" in nombre_exc or "Privacy" in nombre_exc:
            logger.warning(
                "[Sampler] ⛔ El usuario %s (%s) nos ha bloqueado o tiene restricciones de privacidad. "
                "Excepción: %s",
                telegram_id, nombre, nombre_exc,
            )
        elif "PeerId" in nombre_exc or "Invalid" in nombre_exc:
            logger.warning(
                "[Sampler] ⚠️ telegram_id=%s (%s) no es válido o el usuario no existe. "
                "Excepción: %s",
                telegram_id, nombre, nombre_exc,
            )
        elif "FloodWait" in nombre_exc:
            wait_secs = getattr(exc, "seconds", 60)
            logger.warning(
                "[Sampler] 🌊 FloodWait: Telegram pide esperar %ds. Pausando…",
                wait_secs,
            )
            await asyncio.sleep(wait_secs + 5)
            # Reintento único tras el flood wait
            try:
                await client.send_message(telegram_id, MENSAJE_INICIAL.format(nombre=nombre.split()[0]), parse_mode="markdown")
                logger.info("[Sampler] ✅ Reintento exitoso para telegram_id=%s", telegram_id)
                return True
            except Exception as retry_exc:
                logger.error("[Sampler] ❌ Reintento fallido para %s: %s", telegram_id, retry_exc)
        else:
            logger.error(
                "[Sampler] ❌ Error inesperado al enviar a telegram_id=%s: %s",
                telegram_id, exc, exc_info=True,
            )
        return False
