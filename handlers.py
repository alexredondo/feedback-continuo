"""
handlers.py
-----------
Módulo de Escucha de Eventos.

Escucha mensajes en chats PRIVADOS y en GRUPOS/SUPERGRUPOS.
Lógica de identificación:
  - Chat privado → se busca la familia por sender_id (ID personal del usuario)
  - Grupo → se busca la familia por chat_id (ID del grupo donde llegó el mensaje)

Máquina de estados de la encuesta:
  ninguno → <ignora>
  esperando_calificacion → valida número 1-5 → esperando_comentario
  esperando_comentario → guarda feedback → ninguno
"""

import logging

from telethon import events, TelegramClient

import config
import firebase_client as db

logger = logging.getLogger(__name__)

# ── Textos de respuesta ─────────────────────────────────────────────────────

# Segunda pregunta diferenciada según calificación
MSG_SEGUNDA_PREGUNTA = {
    1: (
        "😔 *Lamentamos que hayas tenido una mala experiencia.*\n\n"
        "Para nosotros es muy importante entender qué salió mal. "
        "¿Podrías contarnos qué ocurrió para que podamos atenderlo de inmediato?\n\n"
        "_Tu mensaje llegará directamente al equipo directivo._ 📋"
    ),
    2: (
        "😟 *Gracias por ser honesto/a con nosotros.*\n\n"
        "Sabemos que hay aspectos por mejorar. "
        "¿Qué situación específica influyó en tu calificación? "
        "Queremos actuar sobre ello cuanto antes.\n\n"
        "_Tu retroalimentación es clave para mejorar._ 📋"
    ),
    3: (
        "🙏 *Gracias por tu respuesta.*\n\n"
        "Una calificación regular nos dice que hay camino por recorrer. "
        "¿Qué aspecto de nuestra atención podríamos mejorar para que tu experiencia sea excelente?\n\n"
        "_Cada comentario nos ayuda a crecer._ 📝"
    ),
    4: (
        "😊 *¡Nos alegra que tu experiencia haya sido buena!*\n\n"
        "¿Qué fue lo que más valoraste? "
        "Y si hay algo puntual que podríamos hacer aún mejor, también nos gustaría saberlo.\n\n"
        "_Tu opinión nos impulsa a seguir mejorando._ 📝"
    ),
    5: (
        "🌟 *¡Muchísimas gracias! Una calificación perfecta nos llena de orgullo.*\n\n"
        "¿Qué fue lo que más valoraste de nuestra atención? "
        "Tu experiencia nos inspira y es el mejor ejemplo para seguir construyendo una "
        "Academia de las Américas de excelencia.\n\n"
        "_Tu testimonio es muy valioso para nosotros._ 💙"
    ),
}

MSG_CALIFICACION_INVALIDA = (
    "Mmm, no logré entender tu respuesta. 😅\n\n"
    "Por favor, responde solo con un número *del 1 al 5*:\n\n"
    "1️⃣ Muy malo   2️⃣ Malo   3️⃣ Regular   4️⃣ Bueno   5️⃣ Excelente"
)

MSG_AGRADECIMIENTO_FINAL = (
    "💙 *¡Muchísimas gracias por tu tiempo!*\n\n"
    "Tu opinión nos ayuda a mejorar cada día para todas las familias "
    "de la Academia de las Américas.\n\n"
    "¡Que tengas un excelente día! 🌟"
)


def _es_mensaje_relevante(event) -> bool:
    """Filtra solo mensajes de chats privados o grupos (excluye canales broadcast)."""
    return event.is_private or event.is_group


def registrar_handlers(client: TelegramClient) -> None:
    """
    Registra todos los event handlers de Telethon en el cliente dado.
    Llamar una sola vez durante el arranque del sistema.
    """

    @client.on(events.NewMessage(incoming=True, func=_es_mensaje_relevante))
    async def handler_mensaje_privado(event: events.NewMessage.Event) -> None:
        """
        Handler principal para mensajes privados entrantes.
        Ignora mensajes propios (outgoing), grupos y canales.
        """
        sender_id: int = event.sender_id
        chat_id: int = event.chat_id
        texto: str = (event.raw_text or "").strip()
        es_grupo: bool = event.is_group

        # En grupos buscamos por chat_id; en privados por sender_id
        lookup_id = chat_id if es_grupo else sender_id
        tipo_chat = f"GRUPO (chat={chat_id}" + f", sender={sender_id})" if es_grupo else f"PRIVADO (sender={sender_id})"

        logger.debug("[Handler] Mensaje recibido | %s | texto='%s'", tipo_chat, texto[:80])

        # ── Consultar estado en Firestore ─────────────────────────────────
        familia = db.obtener_estado_familia_por_telegram_id(lookup_id)

        if familia is None:
            logger.debug("[Handler] ID=%s no encontrado en Firestore (%s). Ignorando.", lookup_id, tipo_chat)
            return

        estado: str = familia.get("estado_encuesta", config.ESTADO_NINGUNO)
        doc_id: str = familia["_doc_id"]
        nombre: str = familia.get("nombre", "")

        logger.info(
            "[Handler] Familia '%s' (doc=%s) | estado=%s | tipo=%s | msg='%s'",
            nombre, doc_id, estado, "grupo" if es_grupo else "privado", texto[:60],
        )

        # ── Máquina de estados ────────────────────────────────────────────

        if estado == config.ESTADO_ESPERANDO_CALIFICACION:
            await _procesar_calificacion(event, familia, texto)

        elif estado == config.ESTADO_ESPERANDO_COMENTARIO:
            await _procesar_comentario(event, familia, texto)

        else:
            # Estado 'ninguno' u otro desconocido: ignorar
            logger.debug("[Handler] Estado '%s' → mensaje ignorado.", estado)


async def _procesar_calificacion(
    event: events.NewMessage.Event,
    familia: dict,
    texto: str,
) -> None:
    """Valida la calificación y avanza el estado a 'esperando_comentario'."""
    doc_id = familia["_doc_id"]

    try:
        calificacion = int(texto)
        if calificacion < 1 or calificacion > 5:
            raise ValueError("Fuera de rango")
    except ValueError:
        # Respuesta no válida
        logger.info(
            "[Handler] Calificación inválida de doc=%s: '%s'",
            doc_id, texto,
        )
        try:
            await event.respond(MSG_CALIFICACION_INVALIDA, parse_mode="markdown")
        except Exception as exc:
            logger.warning("[Handler] No se pudo responder a doc=%s: %s", doc_id, exc)
        return

    # Calificación válida: guardar temporalmente y cambiar estado
    exito = db.actualizar_estado_encuesta(
        doc_id,
        config.ESTADO_ESPERANDO_COMENTARIO,
        calificacion=calificacion,
    )

    if exito:
        try:
            msg = MSG_SEGUNDA_PREGUNTA[calificacion]
            await event.respond(msg, parse_mode="markdown")
            logger.info(
                "[Handler] ✅ Calificación %d guardada para doc=%s. Esperando comentario.",
                calificacion, doc_id,
            )
        except Exception as exc:
            logger.warning("[Handler] Calificación guardada pero no se pudo responder a doc=%s: %s", doc_id, exc)
    else:
        logger.error("[Handler] Fallo al guardar calificación en Firestore para doc=%s.", doc_id)


async def _procesar_comentario(
    event: events.NewMessage.Event,
    familia: dict,
    texto: str,
) -> None:
    """Recibe el comentario libre, guarda el feedback completo y cierra la encuesta."""
    doc_id = familia["_doc_id"]

    if not texto:
        # Sin texto (puede ser sticker, imagen, etc.)
        logger.info("[Handler] Mensaje sin texto de doc=%s. Ignorando como comentario.", doc_id)
        return

    exito = db.guardar_feedback_completo(familia, texto)

    if exito:
        try:
            await event.respond(MSG_AGRADECIMIENTO_FINAL, parse_mode="markdown")
            logger.info("[Handler] ✅ Feedback completo guardado para doc=%s. Encuesta cerrada.", doc_id)
        except Exception as exc:
            logger.warning("[Handler] Feedback guardado pero no se pudo responder a doc=%s: %s", doc_id, exc)
    else:
        logger.error("[Handler] Fallo al guardar feedback en Firestore para doc=%s.", doc_id)
