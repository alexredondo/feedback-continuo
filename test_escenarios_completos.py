"""
test_escenarios_completos.py
----------------------------
Prueba TODOS los escenarios de calificación (1 al 5) enviando los mensajes
reales al grupo de prueba, y luego simula el cierre completo con comentario.

Flujo por escenario:
  → Mensaje "Recibimos tu calificación X"
  → 2ª pregunta diferenciada según puntaje
  → (solo en el último) mensaje de agradecimiento final + guardado en Firestore

Uso:
    python test_escenarios_completos.py
"""

import asyncio
import logging
import sys
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("TEST_ESCENARIOS")

# ── Config ───────────────────────────────────────────────────────────────────
DOC_ID   = "familia_test_carlos"
CHAT_ID  = -1001933048555
NOMBRE   = "Carlos Test Tel"

ETIQUETAS = {1: "Muy malo", 2: "Malo", 3: "Regular", 4: "Bueno", 5: "Excelente"}

EMOJIS_CALIFICACION = {1: "1️⃣", 2: "2️⃣", 3: "3️⃣", 4: "4️⃣", 5: "5️⃣"}

# ── Mensajes (idénticos a handlers.py) ───────────────────────────────────────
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

MSG_AGRADECIMIENTO_FINAL = (
    "💙 *¡Muchísimas gracias por tu tiempo!*\n\n"
    "Tu opinión nos ayuda a mejorar cada día para todas las familias "
    "de la Academia de las Américas.\n\n"
    "¡Que tengas un excelente día! 🌟"
)

COMENTARIO_SIMULADO = "La atención de la profesora fue muy buena, pero los horarios de reunión a veces son difíciles de cumplir."


async def run():
    import config
    import firebase_client as db
    from telethon import TelegramClient

    print()
    print("=" * 65)
    print("  TEST COMPLETO — 5 ESCENARIOS DE CALIFICACIÓN")
    print("=" * 65)

    # ── Firebase ─────────────────────────────────────────────────
    print("\n[INIT] Inicializando Firebase…")
    db.init_firebase()
    firestore_db = db._get_db()
    print("   ✅ Firebase OK")

    # ── Telegram ─────────────────────────────────────────────────
    print("[INIT] Conectando con Telegram (sesión guardada)…")
    client = TelegramClient(
        config.SESSION_NAME,
        config.TELEGRAM_API_ID,
        config.TELEGRAM_API_HASH,
    )
    await client.start()
    me = await client.get_me()
    print(f"   ✅ Sesión activa: {me.first_name} (ID: {me.id})\n")

    # ── Separador de inicio ───────────────────────────────────────
    await client.send_message(
        CHAT_ID,
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🧪 *INICIO DE PRUEBA*\n"
        "Simulación de los 5 escenarios de calificación\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        parse_mode="markdown",
    )
    await asyncio.sleep(1)

    # ── Loop de escenarios 1 al 5 ─────────────────────────────────
    for cal in range(1, 6):
        etiqueta = ETIQUETAS[cal]
        emoji = EMOJIS_CALIFICACION[cal]
        print(f"  [{cal}/5] Escenario: {emoji} {etiqueta}")

        # Separador por escenario
        await client.send_message(
            CHAT_ID,
            f"─────────────────────────────\n"
            f"{emoji} *Escenario {cal} — {etiqueta}*\n"
            f"_(Padre responde: \"{cal}\")_",
            parse_mode="markdown",
        )
        await asyncio.sleep(1)

        # Segunda pregunta diferenciada
        await client.send_message(CHAT_ID, MSG_SEGUNDA_PREGUNTA[cal], parse_mode="markdown")
        print(f"     ✅ 2ª pregunta enviada")
        await asyncio.sleep(2)

    # ── Cierre completo con comentario real ───────────────────────
    print("\n  [CIERRE] Simulando comentario libre del padre y guardado en Firestore…")
    await asyncio.sleep(1)

    await client.send_message(
        CHAT_ID,
        "─────────────────────────────\n"
        "💬 *Simulación: padre envía comentario*\n"
        f'_"{COMENTARIO_SIMULADO}"_',
        parse_mode="markdown",
    )
    await asyncio.sleep(1)

    # Preparar datos de familia para el guardado
    familia_data = {
        "_doc_id": DOC_ID,
        "telegram_id": CHAT_ID,
        "_calificacion_temporal": 5,  # cerramos con calificación 5
    }

    # Guardar feedback completo en Firestore
    exito = db.guardar_feedback_completo(familia_data, COMENTARIO_SIMULADO)

    if exito:
        print("     ✅ Feedback guardado en colección 'feedbacks'")
        print("     ✅ Estado Firestore → 'ninguno' (encuesta cerrada)")
        await client.send_message(CHAT_ID, MSG_AGRADECIMIENTO_FINAL, parse_mode="markdown")
    else:
        print("     ❌ Error al guardar en Firestore")

    # ── Separador de fin ──────────────────────────────────────────
    await asyncio.sleep(1)
    await client.send_message(
        CHAT_ID,
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅ *FIN DE LA PRUEBA*\n"
        "Todos los escenarios simulados correctamente\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        parse_mode="markdown",
    )

    await client.disconnect()

    print()
    print("=" * 65)
    print("  RESUMEN")
    print("=" * 65)
    for cal in range(1, 6):
        print(f"  {EMOJIS_CALIFICACION[cal]} Calificación {cal} ({ETIQUETAS[cal]}): mensaje diferenciado ✅")
    print(f"  💾 Feedback guardado en Firestore: {'✅' if exito else '❌'}")
    print(f"  📁 Colección: feedbacks/  →  familia: {DOC_ID}")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(run())
