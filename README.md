# Feedback Continuo — Sistema de Retroalimentación Familiar
### Academia de las Américas

Sistema de recolección proactiva de feedback de padres de familia mediante **Telegram Userbot**. Envía micro-encuestas automáticas, recibe respuestas y las almacena en Firebase Firestore.

---

## ¿Cómo funciona?

```
Cada día a las 10:00 AM
      │
      ▼
Selecciona hasta 7 familias que no han respondido en 30+ días
      │
      ▼
Envía encuesta por Telegram (calificación 1-5)
      │
      ▼
Padre responde → sistema envía 2ª pregunta según puntaje
      │
      ▼
Padre comenta → feedback guardado en Firestore ✓
```

## Instalación

### 1. Prerrequisitos

- Python 3.10+
- Cuenta de Telegram con API habilitada en [my.telegram.org](https://my.telegram.org)
- Proyecto Firebase con Firestore habilitado
- (Opcional) Docker para despliegue en VPS

### 2. Configurar entorno

```bash
git clone <repo>
cd feedback-continuo
pip install -r requirements.txt
cp .env.example .env
```

Edita `.env` con tus valores reales:

```env
TELEGRAM_API_ID=tu_api_id
TELEGRAM_API_HASH=tu_api_hash
SESSION_NAME=feedback_session
SCHEDULE_TIME=10:00
TIMEZONE=America/Bogota
FIREBASE_CREDENTIALS_PATH=./serviceAccountKey.json
FIREBASE_PROJECT_ID=agente-bot-academia
```

### 3. Credenciales Firebase

Descarga la clave de cuenta de servicio desde:
> **Firebase Console → Configuración del proyecto → Cuentas de servicio → Generar nueva clave privada**

Renómbrala a `serviceAccountKey.json` y colócala en la raíz del proyecto.

### 4. Ejecutar localmente

```bash
python main.py
```

La primera ejecución pedirá autenticación con tu número de Telegram. La sesión queda guardada en `feedback_session.session` para ejecuciones futuras.

---

## Despliegue en VPS (Docker)

```bash
# Asegúrate de tener serviceAccountKey.json y feedback_session.session
docker-compose up -d

# Ver logs en tiempo real
docker-compose logs -f feedback
```

---

## Estructura del Proyecto

```
feedback-continuo/
├── main.py                  # Punto de entrada
├── config.py                # Variables de entorno
├── firebase_client.py       # Operaciones Firestore
├── sampler.py               # Cron job de muestreo diario
├── handlers.py              # Escucha y responde mensajes Telegram
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── architecture/
    └── architecture.md      # Documentación técnica detallada
```

## Scripts de Prueba

| Script | Descripción |
|---|---|
| `test_rapido.py` | Envía el mensaje 1 al grupo de prueba |
| `test_segunda_pregunta.py` | Simula la segunda pregunta |
| `test_escenarios_completos.py` | Prueba los 5 escenarios + cierre con Firestore |

```bash
python test_escenarios_completos.py
```

---

## Modelo de Datos

**Colección `familias`** — un documento por acudiente:

```json
{
  "nombre": "María González",
  "nuip": "1001234567",
  "telegram_id": 123456789,
  "estado_encuesta": "ninguno",
  "fecha_ultimo_feedback": null
}
```

**Colección `feedbacks`** — un documento por ciclo completado:

```json
{
  "id_familia": "doc_id_familia",
  "calificacion": 4,
  "comentario_abierto": "La atención es muy buena, los horarios podrían mejorar.",
  "fecha": "2026-03-27T19:00:00Z"
}
```

---

## Seguridad

- `serviceAccountKey.json` y `feedback_session.session` están en `.gitignore` — **nunca subirlos al repositorio**
- El sistema usa una **cuenta personal de Telegram** (Userbot), no un bot. Úsalo responsablemente según los [Términos de Servicio de Telegram](https://telegram.org/tos)

---

## Documentación técnica

Ver [`architecture/architecture.md`](architecture/architecture.md) para el diagrama completo de la máquina de estados, mensajes por escenario y guía de despliegue.
