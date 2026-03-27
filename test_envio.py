"""
test_envio.py
-------------
Script de prueba para verificar el sistema de extremo a extremo.

Uso:
    python test_envio.py

Acciones:
1. Crea (o sobreescribe) el documento de prueba en Firestore (colección 'familias').
2. Envía inmediatamente el Mensaje 1 de la encuesta al chat de prueba.
3. Imprime el resultado en consola.

NOTA sobre el Chat ID negativo (-100...):
  Los IDs negativos son grupos/supergrupos de Telegram.
  Telethon puede ENVIAR mensajes a grupos, pero el sistema de ESCUCHA
  (handlers.py) solo reacciona a mensajes privados.
  Para el flujo completo (respuesta + guardado), el destinatario
  debe ser el telegram_id personal (positivo) del padre/madre.
"""

import asyncio
import logging
import sys
from datetime import datetime, timezone

# Configurar logging básico para el test
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("TEST")

# ── Datos del test ───────────────────────────────────────────────────────────
FAMILIA_TEST = {
    "nombre": "Carlos Test Tel",
    "nuip": "1001999888",
    "telegram_id": -1001933048555,   # grupo de prueba
    "fecha_ultimo_feedback": None,
    "estado_encuesta": "ninguno",
}

MENSAJE_TEST = (
    "👋 ¡Hola, Carlos! Este es un *mensaje de prueba* del Sistema de Feedback Continuo "
    "de la Academia de las Américas.\n\n"
    "Para verificar que el sistema funciona, ¿qué *calificación del 1 al 5* le das a "
    "nuestro servicio?\n\n"
    "1️⃣ Muy malo   2️⃣ Malo   3️⃣ Regular   4️⃣ Bueno   5️⃣ Excelente\n\n"
    "_Por favor, responde solo con el número._\n\n"
    "🔧 _(Mensaje automático de prueba — {timestamp})_"
)


async def run_test():
    # Importar aquí para que los errores de config sean legibles
    import config
    import firebase_client as db
    from telethon import TelegramClient
    from telethon.errors import SessionPasswordNeededError

    print()
    print("=" * 60)
    print("  TEST DEL SISTEMA DE FEEDBACK CONTINUO")
    print("=" * 60)

    # ── 1. Inicializar Firebase ──────────────────────────────────
    print("\n[1/4] Inicializando Firebase…")
    db.init_firebase()

    # ── 2. Sembrar documento de prueba en Firestore ──────────────
    print("[2/4] Creando/actualizando documento de prueba en Firestore…")
    firestore_db = db._get_db()

    # Buscar si ya existe un doc con este nuip
    query = firestore_db.collection("familias").where("nuip", "==", FAMILIA_TEST["nuip"]).limit(1)
    docs = list(query.stream())

    if docs:
        doc_ref = docs[0].reference
        doc_ref.update({
            "nombre": FAMILIA_TEST["nombre"],
            "telegram_id": FAMILIA_TEST["telegram_id"],
            "fecha_ultimo_feedback": None,
            "estado_encuesta": "ninguno",
        })
        doc_id = docs[0].id
        print(f"   ✅ Documento actualizado → doc_id={doc_id}")
    else:
        doc_ref = firestore_db.collection("familias").document()
        doc_ref.set(FAMILIA_TEST)
        doc_id = doc_ref.id
        print(f"   ✅ Documento creado → doc_id={doc_id}")

    print(f"   📋 Datos: {FAMILIA_TEST}")

    # ── 3. Conectar Telethon ─────────────────────────────────────
    print("\n[3/4] Conectando con Telegram…")
    client = TelegramClient(
        config.SESSION_NAME,
        config.TELEGRAM_API_ID,
        config.TELEGRAM_API_HASH,
    )

    try:
        await client.start()
    except SessionPasswordNeededError:
        print("   Se requiere contraseña 2FA:")
        password = input("   Contraseña: ")
        await client.start(password=password)

    me = await client.get_me()
    print(f"   ✅ Sesión activa como: {me.first_name} (ID: {me.id})")

    # ── 4. Enviar mensaje de prueba ──────────────────────────────
    chat_id = FAMILIA_TEST["telegram_id"]
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mensaje = MENSAJE_TEST.format(timestamp=timestamp)

    print(f"\n[4/4] Enviando mensaje al chat ID: {chat_id}…")
    print(f"   Chat tipo: {'Grupo/Supergrupo ⚠️' if chat_id < 0 else 'Chat privado ✅'}")

    try:
        await client.send_message(chat_id, mensaje, parse_mode="markdown")
        print("   ✅ Mensaje enviado correctamente.")

        # Actualizar estado en Firestore
        doc_ref.update({"estado_encuesta": "esperando_calificacion"})
        print("   ✅ Estado en Firestore → 'esperando_calificacion'")

    except Exception as exc:
        nombre_exc = type(exc).__name__
        print(f"   ❌ Error al enviar: {nombre_exc}: {exc}")

        if chat_id < 0:
            print()
            print("   ⚠️  ATENCIÓN: El chat ID es de un GRUPO.")
            print("   Para enviar a un grupo, la cuenta de Telegram debe")
            print("   ser miembro de ese grupo.")

    finally:
        await client.disconnect()

    # ── Resumen ──────────────────────────────────────────────────
    print()
    print("=" * 60)
    print("  RESUMEN DEL TEST")
    print("=" * 60)
    print(f"  Familia:     {FAMILIA_TEST['nombre']}")
    print(f"  NUIP:        {FAMILIA_TEST['nuip']}")
    print(f"  Doc Firestore: {doc_id}")
    print(f"  Chat destino:  {chat_id}")
    print()
    print("  ⚠️  NOTA IMPORTANTE:")
    print("  El sistema de ESCUCHA (handlers.py) solo detecta")
    print("  respuestas en chats PRIVADOS (IDs positivos).")
    print("  Si quieres el flujo completo, usa el telegram_id")
    print("  personal del padre/madre (número positivo).")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_test())
