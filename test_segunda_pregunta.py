"""
test_segunda_pregunta.py
------------------------
Simula el flujo de la segunda pregunta:
1. Actualiza el estado del doc de prueba a 'esperando_calificacion' en Firestore
2. Envía la respuesta de agradecimiento + segunda pregunta (comentario libre)
   al grupo de prueba, como si el sistema hubiera recibido la calificación.

Uso:
    python test_segunda_pregunta.py
"""

import asyncio
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("TEST_2DA")

# ── Config directa (sin query Firestore) ─────────────────────────────────────
DOC_ID      = "familia_test_carlos"
CHAT_ID     = -1001933048555   # grupo de prueba
NOMBRE      = "Carlos Test Tel"
CALIFICACION_SIMULADA = 4      # simulamos que el padre respondió "4 - Bueno"

# ── Mensaje de la segunda pregunta (igual que handlers.py) ───────────────────
MSG_GRACIAS_CALIFICACION = (
    "✨ *¡Gracias por tu calificación!*\n\n"
    "Ahora, ¿qué podríamos hacer *mejor* o qué fue lo que *más te gustó*?\n\n"
    "_Tu comentario es muy importante para nosotros._ 📝"
)


async def run():
    import config
    import firebase_client as db
    from telethon import TelegramClient

    print()
    print("=" * 60)
    print("  TEST SEGUNDA PREGUNTA — FEEDBACK CONTINUO")
    print("=" * 60)

    # ── 1. Firebase ──────────────────────────────────────────────
    print("\n[1/4] Inicializando Firebase…")
    db.init_firebase()
    print("   ✅ Firebase OK — proyecto:", config.FIREBASE_PROJECT_ID)

    # ── 2. Actualizar estado en Firestore ────────────────────────
    print(f"\n[2/4] Actualizando estado del doc '{DOC_ID}' → esperando_calificacion…")
    firestore_db = db._get_db()
    firestore_db.collection("familias").document(DOC_ID).update({
        "estado_encuesta": "esperando_calificacion",
        "fecha_ultimo_feedback": None,
        "_calificacion_temporal": CALIFICACION_SIMULADA,
    })
    print(f"   ✅ Estado actualizado. Calificación simulada: {CALIFICACION_SIMULADA} (Bueno)")

    # ── 3. Conectar Telegram ─────────────────────────────────────
    print("\n[3/4] Conectando con Telegram (sesión guardada)…")
    client = TelegramClient(
        config.SESSION_NAME,
        config.TELEGRAM_API_ID,
        config.TELEGRAM_API_HASH,
    )
    await client.start()
    me = await client.get_me()
    print(f"   ✅ Sesión activa: {me.first_name} (ID: {me.id})")

    # ── 4. Enviar segunda pregunta ───────────────────────────────
    tipo = "Grupo ⚠️" if CHAT_ID < 0 else "Chat privado ✅"
    print(f"\n[4/4] Enviando 2ª pregunta al chat {CHAT_ID} ({tipo})…")

    try:
        # Primero: notificación de recepción de calificación
        await client.send_message(
            CHAT_ID,
            f"📥 _(Simulación: el padre respondió con calificación *{CALIFICACION_SIMULADA}*)_",
            parse_mode="markdown",
        )
        await asyncio.sleep(1)

        # Segundo: la pregunta real de comentario
        await client.send_message(CHAT_ID, MSG_GRACIAS_CALIFICACION, parse_mode="markdown")
        print("   ✅ Segunda pregunta enviada correctamente.")

        # Actualizar estado a esperando_comentario
        firestore_db.collection("familias").document(DOC_ID).update({
            "estado_encuesta": "esperando_comentario",
        })
        print("   ✅ Estado Firestore → 'esperando_comentario'")

    except Exception as exc:
        print(f"   ❌ Error: {type(exc).__name__}: {exc}")
    finally:
        await client.disconnect()

    print()
    print("=" * 60)
    print(f"  Doc Firestore : familias/{DOC_ID}")
    print(f"  Estado actual : esperando_comentario")
    print(f"  Chat destino  : {CHAT_ID}")
    print()
    print("  ➡️  El siguiente paso es que el padre envíe un comentario libre.")
    print("     Cuando llegue, handlers.py lo guarda en 'feedbacks' y cierra la encuesta.")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run())
