"""Servicio de gestión documental.

Orquesta tres responsabilidades:
  1. Metadata de documentos        -> colección documentos_metadata
  2. Auditoría de acciones          -> colección documentos_auditoria
  3. Bytes del archivo              -> StorageService (abstracción)

No conoce S3 ni el disco directamente: depende solo de StorageService,
por lo que migrar a S3 luego es transparente para este servicio.
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

from bson.objectid import ObjectId

from app.models.documento import (
    COLECCION_DOCUMENTOS,
    COLECCION_AUDITORIA,
    EstadoDocumento,
    AccionAuditoria,
    PermisoDocumental,
)
from app.services.storage_service import StorageService


class DocumentService:
    """Lógica de negocio del repositorio documental por trámite."""

    def __init__(self, db, storage: StorageService):
        self.db = db
        self.storage = storage
        self.documentos = db[COLECCION_DOCUMENTOS]
        self.auditoria = db[COLECCION_AUDITORIA]
        self.tramites = db["tramites"]
        self.politicas = db["politicas_negocio"]
        self.workflow = db["workflow_instancias"]

    # ---------- helpers internos ----------

    async def _validar_tramite(self, tramite_id: str) -> None:
        """Verifica que el trámite exista. Lanza ValueError si no."""
        try:
            oid = ObjectId(tramite_id)
        except Exception:
            raise ValueError("tramite_id inválido")
        tramite = await self.tramites.find_one({"_id": oid})
        if not tramite:
            raise ValueError("Trámite no encontrado")

    async def _siguiente_version(self, tramite_id: str, nombre_original: str) -> int:
        """Versionado simple: nº de documentos previos con el mismo nombre + 1."""
        previos = await self.documentos.count_documents({
            "tramite_id": tramite_id,
            "nombre_original": nombre_original,
        })
        return previos + 1

    async def registrar_auditoria(
        self,
        documento_id: str,
        tramite_id: str,
        accion: AccionAuditoria,
        usuario: Optional[str],
        nodo_id: Optional[str] = None,
        observacion: Optional[str] = None,
    ) -> None:
        """Inserta un registro de auditoría para una acción."""
        await self.auditoria.insert_one({
            "documento_id": documento_id,
            "tramite_id": tramite_id,
            "accion": accion.value,
            "usuario": usuario,
            "nodo_id": nodo_id,
            "observacion": observacion,
            "fecha": datetime.utcnow(),
        })

    # ---------- permisos por nodo del flujo ----------

    async def resolver_permiso(self, politica_id: Optional[str], nodo_id: Optional[str]) -> str:
        """Devuelve el permiso documental del nodo indicado de una política.

        Si falta la información, se asume ACCESO_COMPLETO (trámites/nodos sin
        configuración de permisos no quedan bloqueados).
        """
        if not politica_id or not nodo_id:
            return PermisoDocumental.ACCESO_COMPLETO.value
        try:
            politica = await self.politicas.find_one({"_id": ObjectId(politica_id)})
        except Exception:
            return PermisoDocumental.ACCESO_COMPLETO.value
        if not politica:
            return PermisoDocumental.ACCESO_COMPLETO.value
        nodo = next((n for n in (politica.get("nodos") or []) if n.get("id") == nodo_id), None)
        if not nodo:
            return PermisoDocumental.ACCESO_COMPLETO.value
        return nodo.get("permiso_documental") or PermisoDocumental.ACCESO_COMPLETO.value

    async def obtener_contexto(self, tramite_id: str) -> Dict[str, Any]:
        """Resuelve el permiso documental vigente para un trámite.

        Toma la instancia de workflow más reciente del trámite (si existe) y
        usa su primera actividad activa como "nodo actual"; de ahí deriva el
        permiso. Sin workflow asociado, devuelve ACCESO_COMPLETO.
        """
        inst = await self.workflow.find_one(
            {"tramite_id": tramite_id}, sort=[("fecha_inicio", -1)]
        )
        if not inst:
            return {
                "tramite_id": tramite_id,
                "politica_id": None,
                "nodo_id": None,
                "nodo_nombre": None,
                "permiso": PermisoDocumental.ACCESO_COMPLETO.value,
                "tiene_workflow": False,
            }
        activos = inst.get("activos") or []
        nodo_id = activos[0] if activos else None
        politica_id = inst.get("politica_id")
        permiso = await self.resolver_permiso(politica_id, nodo_id)
        nodo_nombre = None
        if politica_id and nodo_id:
            try:
                politica = await self.politicas.find_one({"_id": ObjectId(politica_id)})
                if politica:
                    n = next((x for x in (politica.get("nodos") or []) if x.get("id") == nodo_id), None)
                    nodo_nombre = n.get("nombre") if n else None
            except Exception:
                pass
        return {
            "tramite_id": tramite_id,
            "politica_id": politica_id,
            "nodo_id": nodo_id,
            "nodo_nombre": nodo_nombre,
            "permiso": permiso,
            "tiene_workflow": True,
        }

    def serializar(self, doc: dict) -> dict:
        """Convierte un documento de Mongo al formato de la API."""
        return {
            "id": str(doc["_id"]),
            "tramite_id": doc["tramite_id"],
            "nombre_original": doc["nombre_original"],
            "mime_type": doc.get("mime_type"),
            "tamaño": doc.get("tamaño", 0),
            "storage_key": doc["storage_key"],
            "version": doc.get("version", 1),
            "subido_por": doc.get("subido_por"),
            "fecha_subida": doc.get("fecha_subida"),
            "estado": doc.get("estado", EstadoDocumento.ACTIVO.value),
        }

    def serializar_auditoria(self, registro: dict) -> dict:
        return {
            "id": str(registro["_id"]),
            "documento_id": registro["documento_id"],
            "tramite_id": registro["tramite_id"],
            "accion": registro["accion"],
            "usuario": registro.get("usuario"),
            "nodo_id": registro.get("nodo_id"),
            "observacion": registro.get("observacion"),
            "fecha": registro.get("fecha"),
        }

    # ---------- operaciones públicas ----------

    async def subir_documento(
        self,
        tramite_id: str,
        nombre_original: str,
        mime_type: Optional[str],
        contenido: bytes,
        subido_por: Optional[str],
        nodo_id: Optional[str] = None,
        observacion: Optional[str] = None,
    ) -> dict:
        """Sube un documento al repositorio del trámite (acción SUBIR)."""
        await self._validar_tramite(tramite_id)

        version = await self._siguiente_version(tramite_id, nombre_original)

        # storage_key: clave única e independiente del backend de almacenamiento.
        extension = ""
        if "." in nombre_original:
            extension = "." + nombre_original.rsplit(".", 1)[1]
        storage_key = f"tramites/{tramite_id}/{uuid.uuid4().hex}{extension}"

        # 1) Persistir bytes en el storage abstracto
        await self.storage.guardar(storage_key, contenido)

        # 2) Persistir metadata
        documento = {
            "tramite_id": tramite_id,
            "nombre_original": nombre_original,
            "mime_type": mime_type,
            "tamaño": len(contenido),
            "storage_key": storage_key,
            "version": version,
            "subido_por": subido_por,
            "fecha_subida": datetime.utcnow(),
            "estado": EstadoDocumento.ACTIVO.value,
        }
        resultado = await self.documentos.insert_one(documento)
        documento["_id"] = resultado.inserted_id

        # 3) Auditoría
        await self.registrar_auditoria(
            str(resultado.inserted_id), tramite_id, AccionAuditoria.SUBIR,
            subido_por, nodo_id, observacion
        )

        return self.serializar(documento)

    async def modificar_documento(
        self,
        tramite_id: str,
        documento_id: str,
        nombre_original: Optional[str],
        mime_type: Optional[str],
        contenido: bytes,
        usuario: Optional[str],
        nodo_id: Optional[str] = None,
        observacion: Optional[str] = None,
    ) -> Optional[dict]:
        """Reemplaza el contenido de un documento existente (acción MODIFICAR).

        Genera una nueva versión: guarda los bytes nuevos, borra los anteriores
        del storage y actualiza la metadata.
        """
        doc = await self._obtener_doc_raw(tramite_id, documento_id)
        if not doc or doc.get("estado") == EstadoDocumento.ELIMINADO.value:
            return None

        nombre = nombre_original or doc["nombre_original"]
        extension = ""
        if "." in nombre:
            extension = "." + nombre.rsplit(".", 1)[1]
        nuevo_key = f"tramites/{tramite_id}/{uuid.uuid4().hex}{extension}"

        await self.storage.guardar(nuevo_key, contenido)
        # Borra los bytes de la versión anterior (idempotente).
        await self.storage.eliminar(doc["storage_key"])

        await self.documentos.update_one(
            {"_id": doc["_id"]},
            {"$set": {
                "nombre_original": nombre,
                "mime_type": mime_type or doc.get("mime_type"),
                "tamaño": len(contenido),
                "storage_key": nuevo_key,
                "version": doc.get("version", 1) + 1,
                "fecha_modificacion": datetime.utcnow(),
                "modificado_por": usuario,
            }},
        )
        await self.registrar_auditoria(
            documento_id, tramite_id, AccionAuditoria.MODIFICAR,
            usuario, nodo_id, observacion
        )
        actualizado = await self._obtener_doc_raw(tramite_id, documento_id)
        return self.serializar(actualizado)

    async def listar_documentos(self, tramite_id: str) -> List[dict]:
        """Lista los documentos ACTIVOS de un trámite (sin auditar)."""
        cursor = self.documentos.find({
            "tramite_id": tramite_id,
            "estado": EstadoDocumento.ACTIVO.value,
        }).sort("fecha_subida", -1)
        docs = await cursor.to_list(length=None)
        return [self.serializar(d) for d in docs]

    async def _obtener_doc_raw(self, tramite_id: str, documento_id: str) -> Optional[dict]:
        try:
            oid = ObjectId(documento_id)
        except Exception:
            return None
        return await self.documentos.find_one({
            "_id": oid,
            "tramite_id": tramite_id,
        })

    async def obtener_documento(
        self, tramite_id: str, documento_id: str, usuario: Optional[str],
        nodo_id: Optional[str] = None, observacion: Optional[str] = None,
    ) -> Optional[dict]:
        """Devuelve la metadata de un documento (acción VISUALIZAR)."""
        doc = await self._obtener_doc_raw(tramite_id, documento_id)
        if not doc or doc.get("estado") == EstadoDocumento.ELIMINADO.value:
            return None
        await self.registrar_auditoria(
            documento_id, tramite_id, AccionAuditoria.VISUALIZAR, usuario, nodo_id, observacion
        )
        return self.serializar(doc)

    async def preparar_descarga(
        self, tramite_id: str, documento_id: str, usuario: Optional[str],
        nodo_id: Optional[str] = None, observacion: Optional[str] = None,
    ) -> Optional[Tuple[dict, bytes]]:
        """Devuelve (metadata, bytes) de un documento (acción DESCARGAR)."""
        doc = await self._obtener_doc_raw(tramite_id, documento_id)
        if not doc or doc.get("estado") == EstadoDocumento.ELIMINADO.value:
            return None
        contenido = await self.storage.leer(doc["storage_key"])
        await self.registrar_auditoria(
            documento_id, tramite_id, AccionAuditoria.DESCARGAR, usuario, nodo_id, observacion
        )
        return self.serializar(doc), contenido

    async def eliminar_documento(
        self, tramite_id: str, documento_id: str, usuario: Optional[str],
        nodo_id: Optional[str] = None, observacion: Optional[str] = None,
    ) -> bool:
        """Elimina un documento: borra el archivo físico y marca la metadata
        como ELIMINADO (soft-delete para conservar la traza). Acción ELIMINAR.
        """
        doc = await self._obtener_doc_raw(tramite_id, documento_id)
        if not doc or doc.get("estado") == EstadoDocumento.ELIMINADO.value:
            return False

        # Borrar bytes del storage (idempotente)
        await self.storage.eliminar(doc["storage_key"])

        # Soft-delete de la metadata
        await self.documentos.update_one(
            {"_id": doc["_id"]},
            {"$set": {
                "estado": EstadoDocumento.ELIMINADO.value,
                "fecha_eliminacion": datetime.utcnow(),
                "eliminado_por": usuario,
            }},
        )

        await self.registrar_auditoria(
            documento_id, tramite_id, AccionAuditoria.ELIMINAR, usuario, nodo_id, observacion
        )
        return True

    async def listar_auditoria(self, tramite_id: str) -> List[dict]:
        """Devuelve la auditoría de los documentos de un trámite (opcional)."""
        cursor = self.auditoria.find({"tramite_id": tramite_id}).sort("fecha", -1)
        registros = await cursor.to_list(length=None)
        return [self.serializar_auditoria(r) for r in registros]
