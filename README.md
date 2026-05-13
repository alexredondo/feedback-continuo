# Sistema de Feedback Continuo - Academia de las Américas

Este módulo automatiza el envío de encuestas de satisfacción a través de Telegram utilizando la librería Telethon. Permite seleccionar grupos específicos de padres de familia desde archivos CSV para enviarles un mensaje predefinido.

## 🚀 Guía de Uso

### 1. Requisitos Previos
* **Python 3.13+** instalado.
* **Credenciales de Telegram**: `API_ID` y `API_HASH` (obtenibles en [my.telegram.org](https://my.telegram.org)).
* **Ambiente Virtual**: Ya configurado en la carpeta `venv/`.

### 2. Configuración
1. Renombra el archivo `.env.example` a `.env`.
2. Completa tus datos en el archivo `.env`:
   ```env
   API_ID=tu_id_aqui
   API_HASH=tu_hash_aqui
   PHONE=tu_numero_telefono
   ```

### 3. Ejecución
Para iniciar el proceso de envío, ejecuta el siguiente comando en la terminal:
```powershell
.\venv\Scripts\python.exe enviar_feedback.py
```

### 4. Flujo del Script
1. El script cargará el mensaje desde `mensaje-feedback.txt`.
2. Te mostrará una lista de los archivos CSV disponibles en la carpeta `grupos/`.
3. Selecciona el número del grupo al que deseas enviar el mensaje.
4. Si es la primera vez, se te pedirá el código de inicio de sesión de Telegram.
5. El sistema enviará los mensajes con una pausa de 2 segundos entre cada uno para evitar spam.

## 📂 Estructura del Proyecto
* `grupos/`: Contiene los listados de contactos en formato CSV (debe tener la columna `CHAT_ID`).
* `mensaje-feedback.txt`: Archivo de texto plano con el mensaje a enviar.
* `enviar_feedback.py`: Script principal de automatización.
* `envios.log`: Registro detallado de cada envío realizado (incluye nombre de archivo, éxito/error y timestamp).
* `requirements.txt`: Dependencias del proyecto.

## 📝 Notas de Seguridad
* **No compartas** tu archivo `.env` ni el archivo `feedback_session.session` que se genera al iniciar sesión.
* El archivo `estudiantes_nuevos.csv` está excluido de las opciones de envío por seguridad.

---
**Academia de las Américas** - *Excelencia, Orden y Belleza.*
