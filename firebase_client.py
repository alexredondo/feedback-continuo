"""
firebase_client.py
------------------
Encapsula todas las operaciones con Firebase Firestore.
Inicializa el SDK una sola vez y expone funciones puras
que el resto del sistema puede importar sin acoplamiento.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore
from google.api_core.exceptions import GoogleAPICallError

import config

logger = logging.getLogger(__name__)

# ── Inicialización del SDK (singleton) ──────────────────────────────────────

_db: Optional[firestore.Client] = None


def init_firebase() -> None:
    """Inicializa el SDK de Firebase Admin. Llamar una sola vez al arrancar."""
    global _db
    if firebase_admin._apps:
        logger.info("[Firebase] SDK ya inicializado, reutilizando instancia.")
        _db = firestore.client()
        return

    try:
        cred = credentials.Certificate(config.FIREBASE_CREDENTIALS_PATH)
        firebase_admin.initialize_app(cred, {"projectId": config.FIREBASE_PROJECT_ID})
        _db = firestore.client()
        logger.info("[Firebase] SDK inicializado correctamente. Proyecto: %s", config.FIREBASE_PROJECT_ID)
    except Exception as exc:
        logger.critical("[Firebase] Error al inicializar el SDK: %s", exc, exc_info=True)
        raise


def _get_db() -> firestore.Client:
    """Retorna el cliente de Firestore, garantizando que esté inicializado."""
    if _db is None:
        raise RuntimeError("Firebase no ha sido inicializado. Llama a init_firebase() primero.")
    return _db


# ── Operaciones de lectura ──────────────────────────────────────────────────

def obtener_familias_para_muestreo() -> list[dict]:
    """
    Retorna hasta MAX_FAMILIAS_POR_CICLO familias elegibles para recibir
    la encuesta: aquellas cuya fecha_ultimo_feedback es nula o tiene más
    de DIAS_ENTRE_FEEDBACKS días de antigüedad.
    """
    db = _get_db()
    limite_fecha = datetime.now(timezone.utc) - timedelta(days=config.DIAS_ENTRE_FEEDBACKS)
    familias_elegibles: list[dict] = []

    try:
        coleccion = db.collection("familias")

        # ── Caso 1: fecha_ultimo_feedback no está configurada ─────────────
        query_sin_fecha = coleccion.where("fecha_ultimo_feedback", "==", None)
        for doc in query_sin_fecha.stream():
            data = doc.to_dict()
            data["_doc_id"] = doc.id
            familias_elegibles.append(data)
            if len(familias_elegibles) >= config.MAX_FAMILIAS_POR_CICLO:
                break

        # ── Caso 2: fecha_ultimo_feedback es antigua ──────────────────────
        if len(familias_elegibles) < config.MAX_FAMILIAS_POR_CICLO:
            query_antigua = (
                coleccion
                .where("fecha_ultimo_feedback", "<", limite_fecha)
                .order_by("fecha_ultimo_feedback")
                .limit(config.MAX_FAMILIAS_POR_CICLO - len(familias_elegibles))
            )
            ids_ya_seleccionados = {f["_doc_id"] for f in familias_elegibles}
            for doc in query_antigua.stream():
                if doc.id not in ids_ya_seleccionados:
                    data = doc.to_dict()
                    data["_doc_id"] = doc.id
                    familias_elegibles.append(data)

        logger.info(
            "[Firestore] Familias elegibles para muestreo: %d/%d",
            len(familias_elegibles),
            config.MAX_FAMILIAS_POR_CICLO,
        )
        return familias_elegibles

    except GoogleAPICallError as exc:
        logger.error("[Firestore] Error al consultar familias: %s", exc, exc_info=True)
        return []


def obtener_estado_familia_por_telegram_id(telegram_id: int) -> Optional[dict]:
    """
    Dada la ID de Telegram de un usuario, retorna el documento de su familia
    en Firestore, o None si no se encuentra.
    """
    db = _get_db()
    try:
        query = (
            db.collection("familias")
            .where("telegram_id", "==", telegram_id)
            .limit(1)
        )
        resultados = list(query.stream())
        if not resultados:
            logger.debug("[Firestore] Familia no encontrada para telegram_id=%s", telegram_id)
            return None

        doc = resultados[0]
        data = doc.to_dict()
        data["_doc_id"] = doc.id
        return data

    except GoogleAPICallError as exc:
        logger.error(
            "[Firestore] Error al buscar familia (telegram_id=%s): %s",
            telegram_id, exc, exc_info=True,
        )
        return None


# ── Operaciones de escritura ────────────────────────────────────────────────

def actualizar_estado_encuesta(doc_id: str, nuevo_estado: str, calificacion: Optional[int] = None) -> bool:
    """
    Actualiza el estado_encuesta de una familia. Si se provee una calificación,
    la guarda como campo temporal `_calificacion_temporal` para usarla luego.
    Retorna True si la operación fue exitosa.
    """
    db = _get_db()
    try:
        payload: dict = {"estado_encuesta": nuevo_estado}
        if calificacion is not None:
            payload["_calificacion_temporal"] = calificacion

        db.collection("familias").document(doc_id).update(payload)
        logger.info(
            "[Firestore] Estado actualizado → doc=%s, estado=%s%s",
            doc_id, nuevo_estado,
            f", calificacion_temp={calificacion}" if calificacion else "",
        )
        return True

    except GoogleAPICallError as exc:
        logger.error("[Firestore] Error al actualizar estado (doc=%s): %s", doc_id, exc, exc_info=True)
        return False


def marcar_encuesta_enviada(doc_id: str) -> bool:
    """
    Marca que la encuesta fue enviada: cambia estado a 'esperando_calificacion'
    y registra la fecha actual como fecha_ultimo_feedback (el ciclo ha iniciado).
    """
    db = _get_db()
    try:
        db.collection("familias").document(doc_id).update({
            "estado_encuesta": config.ESTADO_ESPERANDO_CALIFICACION,
            "fecha_ultimo_feedback": firestore.SERVER_TIMESTAMP,
        })
        logger.info("[Firestore] Encuesta marcada como enviada → doc=%s", doc_id)
        return True
    except GoogleAPICallError as exc:
        logger.error("[Firestore] Error al marcar encuesta enviada (doc=%s): %s", doc_id, exc, exc_info=True)
        return False


def guardar_feedback_completo(familia_data: dict, comentario: str) -> bool:
    """
    Crea un documento en la colección 'feedbacks' con la calificación + comentario.
    A continuación actualiza el documento de la familia: estado → 'ninguno',
    fecha_ultimo_feedback → ahora, y elimina _calificacion_temporal.
    Todo se realiza en un batch atómico.
    Retorna True si la operación fue exitosa.
    """
    db = _get_db()
    doc_id: str = familia_data["_doc_id"]
    calificacion: int = familia_data.get("_calificacion_temporal", 0)
    telegram_id = familia_data.get("telegram_id")

    try:
        batch = db.batch()

        # ── Nuevo documento en 'feedbacks' ────────────────────────────────
        feedback_ref = db.collection("feedbacks").document()
        batch.set(feedback_ref, {
            "id_familia": doc_id,
            "telegram_id": telegram_id,
            "calificacion": calificacion,
            "comentario_abierto": comentario,
            "fecha": firestore.SERVER_TIMESTAMP,
        })

        # ── Actualizar familia ────────────────────────────────────────────
        familia_ref = db.collection("familias").document(doc_id)
        batch.update(familia_ref, {
            "estado_encuesta": config.ESTADO_NINGUNO,
            "fecha_ultimo_feedback": firestore.SERVER_TIMESTAMP,
            "_calificacion_temporal": firestore.DELETE_FIELD,
        })

        batch.commit()
        logger.info(
            "[Firestore] Feedback guardado → familia=%s, calificacion=%d, comentario='%s...'",
            doc_id, calificacion, comentario[:40],
        )
        return True

    except GoogleAPICallError as exc:
        logger.error("[Firestore] Error al guardar feedback (doc=%s): %s", doc_id, exc, exc_info=True)
        return False
