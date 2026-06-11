"""Servicio de respuestas de formulario.

Persiste los datos que un funcionario captura al completar la actividad
de una política y orquesta los archivos adjuntos mediante StorageService
(misma abstracción que usa el módulo documental, reutilizada sin acoplar).
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

from bson.objectid import ObjectId

from app.models.respuesta import COLECCION_RESPUESTAS
from app.services.storage_service import StorageService


class RespuestaService:
    """Lógica de negocio de las respuestas de formulario por actividad."""

    def __init__(self, db, storage: StorageService):
        self.db = db
        self.storage = storage
        self.collection = db[COLECCION_RESPUESTAS]

    # ---------- serialización ----------

    def serializar(self, doc: dict) -> dict:
        return {
            "id": str(doc["_id"]),
            "politica_id": doc.get("politica_id"),
            "nodo_id": doc.get("nodo_id"),
            "formulario_id": doc.get("formulario_id"),
            "formulario_nombre": doc.get("formulario_nombre"),
            "datos": doc.get("datos", {}),
            "adjuntos": doc.get("adjuntos", []),
            "registrado_por": doc.get("registrado_por"),
            "fecha": doc.get("fecha"),
        }

    # ---------- operaciones públicas ----------

    async def crear(
        self,
        politica_id: str,
        nodo_id: str,
        datos: Dict[str, Any],
        formulario_id: Optional[str] = None,
        formulario_nombre: Optional[str] = None,
        registrado_por: Optional[str] = None,
    ) -> dict:
        """Crea una respuesta de formulario (sin adjuntos todavía)."""
        respuesta = {
            "politica_id": politica_id,
            "nodo_id": nodo_id,
            "formulario_id": formulario_id,
            "formulario_nombre": formulario_nombre,
            "datos": datos or {},
            "adjuntos": [],
            "registrado_por": registrado_por,
            "fecha": datetime.utcnow(),
        }
        resultado = await self.collection.insert_one(respuesta)
        respuesta["_id"] = resultado.inserted_id
        return self.serializar(respuesta)

    async def _obtener_raw(self, respuesta_id: str) -> Optional[dict]:
        try:
            oid = ObjectId(respuesta_id)
        except Exception:
            return None
        return await self.collection.find_one({"_id": oid})

    async def adjuntar_archivo(
        self,
        respuesta_id: str,
        nombre_original: str,
        mime_type: Optional[str],
        contenido: bytes,
    ) -> Optional[dict]:
        """Sube un archivo, lo asocia a la respuesta y devuelve su metadata."""
        doc = await self._obtener_raw(respuesta_id)
        if not doc:
            return None

        extension = ""
        if "." in nombre_original:
            extension = "." + nombre_original.rsplit(".", 1)[1]
        storage_key = f"respuestas/{respuesta_id}/{uuid.uuid4().hex}{extension}"

        await self.storage.guardar(storage_key, contenido)

        adjunto = {
            "id": uuid.uuid4().hex,
            "nombre_original": nombre_original,
            "mime_type": mime_type,
            "tamaño": len(contenido),
            "storage_key": storage_key,
        }
        await self.collection.update_one(
            {"_id": doc["_id"]},
            {"$push": {"adjuntos": adjunto}},
        )
        return adjunto

    async def listar(self, politica_id: str, nodo_id: Optional[str] = None) -> List[dict]:
        """Lista las respuestas de una política (opcionalmente de un nodo)."""
        query: Dict[str, Any] = {"politica_id": politica_id}
        if nodo_id:
            query["nodo_id"] = nodo_id
        cursor = self.collection.find(query).sort("fecha", -1)
        docs = await cursor.to_list(length=None)
        return [self.serializar(d) for d in docs]

    async def preparar_descarga_adjunto(
        self, respuesta_id: str, adjunto_id: str
    ) -> Optional[Tuple[dict, bytes]]:
        """Devuelve (metadata, bytes) de un adjunto para descargarlo/visualizarlo."""
        doc = await self._obtener_raw(respuesta_id)
        if not doc:
            return None
        adjunto = next(
            (a for a in doc.get("adjuntos", []) if a.get("id") == adjunto_id), None
        )
        if not adjunto:
            return None
        contenido = await self.storage.leer(adjunto["storage_key"])
        return adjunto, contenido
