"""
test_rapido.py
--------------
Versión simplificada del test de envío.
Usa el doc_id directo (ya creado) y salta la query de Firestore
que causaba timeout.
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
logger = logging.getLogger("TEST_RAPIDO")

# ── Datos directos (sin query) ───────────────────────────────────────────────
DOC_ID      = "familia_test_carlos"
CHAT_ID     = -1001933048555   # grupo de prueba
NOMBRE      = "Carlos Test Tel"


async def run():
    import config
    import firebase_client as db
    from telethon import TelegramClient
    from telethon.errors import SessionPasswordNeededError

    print()
    print("=" * 60)
    print("  TEST RÁPIDO — FEEDBACK CONTINUO")
    print("=" * 60)

    # ── 1. Firebase ──────────────────────────────────────────────
    print("\n[1/3] Inicializando Firebase…")
    db.init_firebase()
    print("   ✅ Firebase OK — proyecto:", config.FIREBASE_PROJECT_ID)

    # ── 2. Telegram ──────────────────────────────────────────────
    print("\n[2/3] Conectando con Telegram…")
    client = TelegramClient(
        config.SESSION_NAME,
        config.TELEGRAM_API_ID,
        config.TELEGRAM_API_HASH,
    )

    try:
        await client.start()
    except SessionPasswordNeededError:
        pwd = input("   Contraseña 2FA: ")
        await client.start(password=pwd)

    me = await client.get_me()
    print(f"   ✅ Sesión activa: {me.first_name} (ID: {me.id})")

    # ── 3. Enviar mensaje ────────────────────────────────────────
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mensaje = (
        f"🤝 ¡Hola, {NOMBRE}!\n\n"
        "Para alcanzar mejorar nuestro servicio educativo, es fundamental medir nuestro "
        "desempeño con total precisión. Su opinión como padre de familia es muy importante.\n\n"
        "*Califica nuestra atención del 1 al 5:*\n\n"
        "1️⃣ Muy malo\n"
        "2️⃣ Malo\n"
        "3️⃣ Regular\n"
        "4️⃣ Bueno\n"
        "5️⃣ Excelente\n\n"
        f"_Instrucción: Responde solo con el número para procesar tu opinión de inmediato._\n\n"
        f"🔧 _(Prueba — {timestamp})_"
    )

    tipo = "Grupo ⚠️" if CHAT_ID < 0 else "Chat privado ✅"
    print(f"\n[3/3] Enviando mensaje al chat {CHAT_ID} ({tipo})…")

    try:
        await client.send_message(CHAT_ID, mensaje, parse_mode="markdown")
        print("   ✅ Mensaje enviado correctamente.")
    except Exception as exc:
        print(f"   ❌ Error: {type(exc).__name__}: {exc}")
    finally:
        await client.disconnect()

    print()
    print("=" * 60)
    print(f"  Doc Firestore : familias/{DOC_ID}")
    print(f"  Chat destino  : {CHAT_ID}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run())
