import os
import asyncio
import pandas as pd
import logging
from datetime import datetime
from dotenv import load_dotenv
from telethon import TelegramClient, errors

# Configuración de Logging
logging.basicConfig(
    filename='envios.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    encoding='utf-8'
)

# Cargar variables de entorno
load_dotenv()

API_ID = os.getenv('API_ID')
API_HASH = os.getenv('API_HASH')
PHONE = os.getenv('PHONE')

async def main():
    if not API_ID or not API_HASH:
        print("Error: API_ID o API_HASH no encontrados en el archivo .env")
        return

    # 1. Leer el mensaje de feedback
    try:
        with open('mensaje-feedback.txt', 'r', encoding='utf-8') as f:
            mensaje = f.read()
    except FileNotFoundError:
        print("Error: No se encontró el archivo 'mensaje-feedback.txt'")
        return

    # 2. Listar archivos en la carpeta grupos
    ruta_grupos = 'grupos'
    try:
        # Filtrar solo archivos CSV y excluir 'estudiantes_nuevos.csv'
        archivos = [f for f in os.listdir(ruta_grupos) if f.endswith('.csv') and f != 'estudiantes_nuevos.csv']
    except FileNotFoundError:
        print(f"Error: No se encontró la carpeta '{ruta_grupos}'")
        return

    if not archivos:
        print("No se encontraron archivos CSV válidos en la carpeta 'grupos'")
        return

    print("\n--- Selección de archivo de grupos ---")
    for i, archivo in enumerate(archivos):
        print(f"{i + 1}. {archivo}")

    try:
        seleccion = int(input("\nElige el número del archivo que deseas usar: ")) - 1
        if seleccion < 0 or seleccion >= len(archivos):
            print("Selección inválida.")
            return
        archivo_elegido = archivos[seleccion]
    except ValueError:
        print("Entrada inválida. Debe ser un número.")
        return

    # 3. Leer el archivo CSV elegido
    try:
        df = pd.read_csv(os.path.join(ruta_grupos, archivo_elegido))
        if 'CHAT_ID' not in df.columns:
            print(f"Error: El archivo '{archivo_elegido}' no contiene la columna 'CHAT_ID'")
            return
    except Exception as e:
        print(f"Error al leer el archivo CSV: {e}")
        return

    # 4. Inicializar Cliente de Telegram
    client = TelegramClient('feedback_session', int(API_ID), API_HASH)

    async with client:
        # Asegurar que el cliente esté conectado
        if not await client.is_user_authorized():
            await client.send_code_request(PHONE)
            try:
                code = input('Introduce el código enviado a tu Telegram: ')
                await client.sign_in(PHONE, code)
            except errors.SessionPasswordNeededError:
                password = input('Introduce tu contraseña de verificación en dos pasos: ')
                await client.sign_in(password=password)

        print(f"\nℹ️ Iniciando envío para {len(df)} contactos...")
        logging.info(f"ℹ️ Iniciando proceso de envío usando archivo: {archivo_elegido}")

        for index, row in df.iterrows():
            chat_id = row['CHAT_ID']
            nombre = row.get('Nombres', 'Desconocido')
            
            try:
                # El CHAT_ID en CSV suele ser negativo para grupos, asegurar que sea int
                await client.send_message(int(chat_id), mensaje)
                print(f"✅ Enviado a {nombre} ({chat_id})")
                logging.info(f"[{archivo_elegido}] Éxito: Enviado a {nombre} ({chat_id})")
            except errors.FloodWaitError as e:
                print(f"⚠️ FloodWait: Esperando {e.seconds} segundos...")
                await asyncio.sleep(e.seconds)
                # Reintentar después de la espera
                await client.send_message(int(chat_id), mensaje)
                logging.info(f"[{archivo_elegido}] Éxito (reintento): Enviado a {nombre} ({chat_id})")
            except Exception as e:
                print(f"❌ Error al enviar a {chat_id}: {e}")
                logging.error(f"[{archivo_elegido}] Fallo al enviar a {chat_id}: {e}")

            # Pequeña pausa para evitar bloqueos
            await asyncio.sleep(2)

    print("\nProceso finalizado. Revisa 'envios.log' para más detalles.")
    logging.info("✅ Proceso de envío finalizado.")

if __name__ == '__main__':
    asyncio.run(main())
