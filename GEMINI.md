# Guía del Agente Gemini — Feedback Continuo

## Contexto del Proyecto

Sistema Python de recolección de feedback de padres de familia de la Academia de las Américas mediante Telegram Userbot (Telethon) + Firebase Firestore. **No es un bot de Telegram tradicional** — usa una cuenta personal via Telethon.

- **Proyecto Firebase activo:** `agente-bot-academia`
- **Sesión Telethon:** `feedback_session.session` (ya generada, no regenerar)
- **Cuenta autenticada:** `alexander.red@gmail.com`

## Reglas Críticas del Agente

### 🔴 NO tocar sin consultar al usuario
- `serviceAccountKey.json` — credencial de producción
- `feedback_session.session` — sesión Telethon activa de cuenta personal
- Los estados de la FSM en `config.py`: `ESTADO_NINGUNO`, `ESTADO_ESPERANDO_CALIFICACION`, `ESTADO_ESPERANDO_COMENTARIO`
- Los `telegram_id` de las familias en Firestore

### 🟡 Tener cuidado con
- El `MENSAJE_INICIAL` en `sampler.py` — aprobado institucionalmente, no cambiar sin validación
- El diccionario `MSG_SEGUNDA_PREGUNTA` en `handlers.py` — 5 mensajes diferenciados por puntaje (1-5)
- La lógica de `obtener_familias_para_muestreo()` en `firebase_client.py` — tiene dos queries distintas (null + antigüedad)

## Arquitectura Resumida

```
main.py (arranque)
    ├── firebase_client.py → init_firebase()
    ├── handlers.py → registrar_handlers(client)
    └── sampler.py → ejecutar_muestreo_diario(client)  [via APScheduler]
```

**FSM de la encuesta:**
`ninguno` → `esperando_calificacion` → `esperando_comentario` → `ninguno`

## Datos de Prueba

- **Doc Firestore:** `projects/agente-bot-academia/databases/(default)/documents/familias/familia_test_carlos`
- **Chat ID de prueba:** `-1001933048555` (grupo Telegram)
- **NUIP de prueba:** `1001999888`

> ⚠️ El flujo completo (recibir respuestas del padre) solo funciona con `telegram_id` positivos (chats privados). Los grupos solo sirven para enviar, no para escuchar respuestas en `handlers.py`.

## Scripts de Test Disponibles

```bash
python test_rapido.py                  # Envía mensaje 1
python test_segunda_pregunta.py        # Envía mensaje 2 (escenario puntaje 4)
python test_escenarios_completos.py    # Prueba los 5 escenarios 1-5 + cierre Firestore
```

## Gotchas Conocidos

1. **Query de Firestore con `.where()` positional args** → genera `UserWarning` en Python 313, no es error. Migrar a keyword `filter=` en una futura refactorización.
2. **SSL Library no encontrada** → mensaje informativo de Telethon al iniciar, no afecta el funcionamiento (usa cifrado Python puro).
3. **Timeout en Firestore queries** → puede ocurrir si no hay índice. La query de `nuip` en `test_envio.py` causaba timeout; el resto de queries de producción usan `telegram_id` que sí tiene índice.
4. **Grupos vs. chats privados** → `handlers.py` usa `chat_id` para grupos y `sender_id` para privados al buscar en Firestore.

## Variables de Entorno Requeridas

Ver `.env.example`. Las críticas son:
- `FIREBASE_PROJECT_ID=agente-bot-academia`
- `FIREBASE_CREDENTIALS_PATH=./serviceAccountKey.json`
- `TELEGRAM_API_ID` y `TELEGRAM_API_HASH` de [my.telegram.org](https://my.telegram.org)

---
*Este archivo es instrucción maestra para el agente. Actualizar cuando cambien componentes críticos del sistema.*
