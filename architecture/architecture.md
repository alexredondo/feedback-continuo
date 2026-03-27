---
titulo: "Arquitectura del Sistema Feedback Continuo"
descripcion: "Documentación técnica del sistema de recolección proactiva de feedback de padres de familia mediante Telegram Userbot (Telethon) y Firebase Firestore."
resumen: "Describe la arquitectura completa del módulo feedback-continuo: estructura de módulos Python, modelo de datos Firestore (colecciones familias y feedbacks), máquina de estados FSM de la encuesta (ninguno → esperando_calificacion → esperando_comentario → ninguno), plantillas de los 5 mensajes diferenciados por calificación (1-5), y guía de despliegue en VPS con Docker. Proyecto Firebase activo: agente-bot-academia."
categoria: "Gestión Institucional"
gestion: "Gestión de la Comunidad"
proceso: "Seguimiento y Retroalimentación Familiar"
componente: "Sistema Telegram Userbot — Feedback Continuo"
ultima_actualizacion: "2026-03-27"
---

# Arquitectura del Sistema — Feedback Continuo
## Academia de las Américas

**Última actualización:** 2026-03-27
**Proyecto Firebase:** `agente-bot-academia`
**Estado:** ✅ Operativo (sesión Telethon activa)

---

## 1. Visión General

Sistema de recolección proactiva de feedback de padres de familia mediante **Telegram Userbot** (cuenta personal + Telethon). Envía micro-encuestas automáticas con calificación del 1 al 5 y comentario libre, almacenando los resultados en **Firebase Firestore**.

```
┌─────────────────────────────────────────────────────┐
│                  FEEDBACK CONTINUO                  │
│                                                     │
│  APScheduler                                        │
│  (cron 10:00 AM) ──► sampler.py ──► Telegram       │
│                                         │           │
│                                    Padre responde   │
│                                         │           │
│  Firestore ◄── handlers.py ◄────────────┘           │
│  (feedbacks)   (event listener)                     │
└─────────────────────────────────────────────────────┘
```

---

## 2. Stack Tecnológico

| Componente | Tecnología | Versión |
|---|---|---|
| Lenguaje | Python | 3.10+ |
| Telegram Userbot | Telethon | ≥1.36 |
| Base de datos | Firebase Firestore | Admin SDK |
| Scheduler interno | APScheduler | ≥3.10 |
| Variables de entorno | python-dotenv | — |
| Contenerización | Docker + Compose | — |

---

## 3. Estructura de Módulos

```
feedback-continuo/
├── main.py                  # Punto de entrada: arranca Telethon + APScheduler
├── config.py                # Carga y valida variables de entorno (.env)
├── firebase_client.py       # Singleton Firebase Admin SDK + operaciones Firestore
├── sampler.py               # Módulo de muestreo diario (cron job)
├── handlers.py              # Módulo de escucha de mensajes entrantes (FSM)
├── requirements.txt         # Dependencias Python
├── Dockerfile               # Imagen de producción (Python 3.12-slim)
├── docker-compose.yml       # Orquestación con volumen para sesión Telethon
├── .env / .env.example      # Variables de entorno
├── serviceAccountKey.json   # Credenciales Firebase Admin (⚠️ NO subir a git)
├── feedback_session.session # Sesión Telethon guardada (⚠️ NO subir a git)
│
├── architecture/
│   └── architecture.md      # Este documento
│
└── tests/
    ├── test_rapido.py               # Test de envío del mensaje 1
    ├── test_segunda_pregunta.py     # Test de la 2ª pregunta por escenario
    └── test_escenarios_completos.py # Test completo de los 5 escenarios + cierre
```

---

## 4. Modelo de Datos (Firestore)

### Colección: `familias`

Documento por cada núcleo familiar registrado.

| Campo | Tipo | Descripción |
|---|---|---|
| `nombre` | `string` | Nombre del acudiente |
| `nuip` | `string` | NUIP del estudiante asociado |
| `telegram_id` | `integer` | ID de Telegram (chat privado positivo ó grupo negativo) |
| `estado_encuesta` | `string` | Estado FSM: `ninguno` / `esperando_calificacion` / `esperando_comentario` |
| `fecha_ultimo_feedback` | `timestamp` / `null` | Fecha del último ciclo completado |
| `_calificacion_temporal` | `integer` | Calificación en tránsito (se elimina al cerrar ciclo) |
| `es_prueba` | `boolean` | Marca de documento de prueba (opcional) |

**Documento de prueba:** `familias/familia_test_carlos`

### Colección: `feedbacks`

Un documento por ciclo completado.

| Campo | Tipo | Descripción |
|---|---|---|
| `id_familia` | `string` | ID del documento en `familias` |
| `telegram_id` | `integer` | ID de Telegram del remitente |
| `calificacion` | `integer` | Valor del 1 al 5 |
| `comentario_abierto` | `string` | Texto libre del padre |
| `fecha` | `timestamp` | Fecha de cierre del ciclo (SERVER_TIMESTAMP) |

---

## 5. Flujo de la Máquina de Estados

```
Estado: 'ninguno'
    │
    │  (APScheduler cron) sampler.py envía Mensaje 1
    ▼
Estado: 'esperando_calificacion'
    │
    │  Padre responde con número 1-5
    ▼
Estado: 'esperando_comentario'  ──► Respuesta diferenciada por puntaje (ver §6)
    │
    │  Padre responde con comentario libre
    ▼
Estado: 'ninguno'               ──► Feedback guardado en colección 'feedbacks'
                                    fecha_ultimo_feedback = ahora
```

**Reglas de negocio:**
- Máximo **7 familias** por ciclo diario (`MAX_FAMILIAS_POR_CICLO`)
- Mínimo **30 días** entre encuestas por familia (`DIAS_ENTRE_FEEDBACKS`)
- Delay anti-spam de **15-30 segundos** entre envíos del cron job

---

## 6. Mensajes del Sistema

### Mensaje 1 — Encuesta inicial (`sampler.py`)
```
🤝 ¡Hola, {nombre}!

Para alcanzar mejorar nuestro servicio educativo, es fundamental medir 
nuestro desempeño con total precisión. Su opinión como padre de familia 
es muy importante.

Califica nuestra atención del 1 al 5:

1️⃣ Muy malo
2️⃣ Malo
3️⃣ Regular
4️⃣ Bueno
5️⃣ Excelente

Instrucción: Responde solo con el número para procesar tu opinión de inmediato.
```

### Mensaje 2 — Segunda pregunta diferenciada (`handlers.py`)

| Calificación | Tono | Enfoque |
|---|---|---|
| 1 — Muy malo | 😔 Empático/urgente | Qué salió mal → escalado directivo |
| 2 — Malo | 😟 Honesto/directo | Situación específica → mejora inmediata |
| 3 — Regular | 🙏 Constructivo | Qué mejorar para llegar a excelente |
| 4 — Bueno | 😊 Positivo | Qué valoraron + qué mejorar aún |
| 5 — Excelente | 🌟 Celebratorio | Testimonio + qué les inspiró |

### Mensaje 3 — Agradecimiento final (`handlers.py`)
```
💙 ¡Muchísimas gracias por tu tiempo!

Tu opinión nos ayuda a mejorar cada día para todas las familias 
de la Academia de las Américas.

¡Que tengas un excelente día! 🌟
```

---

## 7. Configuración de Entorno (`.env`)

| Variable | Descripción |
|---|---|
| `TELEGRAM_API_ID` | ID de la app en my.telegram.org |
| `TELEGRAM_API_HASH` | Hash de la app en my.telegram.org |
| `SESSION_NAME` | Nombre del archivo de sesión Telethon (sin extensión) |
| `SCHEDULE_TIME` | Hora del cron job diario (formato `HH:MM`) |
| `TIMEZONE` | Zona horaria del servidor (ej. `America/Bogota`) |
| `FIREBASE_CREDENTIALS_PATH` | Ruta al `serviceAccountKey.json` |
| `FIREBASE_PROJECT_ID` | ID del proyecto Firebase (`agente-bot-academia`) |

---

## 8. Despliegue en VPS (Docker)

```bash
# 1. Clonar y configurar
git clone <repo>
cp .env.example .env   # completar con valores reales

# 2. Colocar credenciales
# → serviceAccountKey.json (descargar de Firebase Console)
# → feedback_session.session (generar ejecutando main.py una vez localmente)

# 3. Levantar
docker-compose up -d

# 4. Ver logs
docker-compose logs -f feedback
```

**Volúmenes persistentes definidos en `docker-compose.yml`:**
- `./serviceAccountKey.json` → credenciales Firebase
- `./feedback_session.session` → sesión Telethon (no regenerar en prod)

---

## 9. Notas de Seguridad

> ⚠️ Los archivos `serviceAccountKey.json` y `feedback_session.session` están en `.gitignore`. **Nunca subirlos al repositorio.**

> ⚠️ La sesión de Telethon corresponde a una cuenta personal de Telegram. Si se usa en grupos, la cuenta debe ser miembro del grupo y los handlers solo responden a mensajes privados para el flujo completo de la encuesta.