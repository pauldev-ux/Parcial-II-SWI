"""Endpoints del módulo documental por trámite.

Rutas (prefix /tramites, protegidas con JWT vía Depends(get_current_user)):
  GET    /api/v1/tramites/{tramite_id}/documentos/contexto             -> permiso vigente
  POST   /api/v1/tramites/{tramite_id}/documentos                       -> subir (ACCESO_COMPLETO)
  GET    /api/v1/tramites/{tramite_id}/documentos                       -> listar (>= SOLO_VER)
  GET    /api/v1/tramites/{tramite_id}/documentos/auditoria             -> auditoría del trámite
  GET    /api/v1/tramites/{tramite_id}/documentos/{documento_id}        -> ver metadata (>= SOLO_VER)
  PUT    /api/v1/tramites/{tramite_id}/documentos/{documento_id}        -> modificar (>= VER_MODIFICAR)
  GET    /api/v1/tramites/{tramite_id}/documentos/{documento_id}/descargar -> descargar (>= SOLO_VER)
  DELETE /api/v1/tramites/{tramite_id}/documentos/{documento_id}        -> eliminar (ACCESO_COMPLETO)

El permiso documental depende del nodo del flujo: se pasa politica_id + nodo_id
(que el frontend obtiene del contexto del workflow). Sin ellos se asume
ACCESO_COMPLETO (trámites sin workflow asociado siguen funcionando).
"""
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import Response

from app.schemas.documento_schema import (
    DocumentoMetadataSchema,
    DocumentoAuditoriaSchema,
    ContextoDocumentalSchema,
)
from app.models.documento import permite
from app.services.documento_service import DocumentService
from app.services.storage_service import GridFSStorageService
from app.core.security import get_current_user
from app.database.connection import get_db

router = APIRouter(prefix="/tramites", tags=["documentos"])


def get_document_service(db=Depends(get_db)) -> DocumentService:
    # Almacenamiento en GridFS (MongoDB). Para AWS, sustituir GridFSStorageService
    # por S3StorageService(...) — el resto del código no cambia.
    return DocumentService(db, GridFSStorageService(db))


async def _exigir(service: DocumentService, politica_id: Optional[str],
                  nodo_id: Optional[str], accion: str) -> None:
    """Lanza 403 si el permiso del nodo actual no autoriza la acción."""
    permiso = await service.resolver_permiso(politica_id, nodo_id)
    if not permite(permiso, accion):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"El permiso documental del nodo ({permiso}) no autoriza la acción '{accion}'",
        )


@router.get("/{tramite_id}/documentos/contexto", response_model=ContextoDocumentalSchema)
async def contexto_documental(
    tramite_id: str,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Permiso documental vigente para el trámite (según el nodo actual del workflow)."""
    return await service.obtener_contexto(tramite_id)


@router.post(
    "/{tramite_id}/documentos",
    response_model=DocumentoMetadataSchema,
    status_code=status.HTTP_201_CREATED,
)
async def subir_documento(
    tramite_id: str,
    archivo: UploadFile = File(...),
    politica_id: Optional[str] = None,
    nodo_id: Optional[str] = None,
    observacion: Optional[str] = None,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Sube un documento al repositorio del trámite (requiere ACCESO_COMPLETO)."""
    await _exigir(service, politica_id, nodo_id, "subir")
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(status_code=400, detail="El archivo está vacío")
    try:
        return await service.subir_documento(
            tramite_id=tramite_id,
            nombre_original=archivo.filename,
            mime_type=archivo.content_type,
            contenido=contenido,
            subido_por=current_user.get("username"),
            nodo_id=nodo_id,
            observacion=observacion,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{tramite_id}/documentos", response_model=List[DocumentoMetadataSchema])
async def listar_documentos(
    tramite_id: str,
    politica_id: Optional[str] = None,
    nodo_id: Optional[str] = None,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Lista los documentos activos del trámite (requiere al menos SOLO_VER)."""
    await _exigir(service, politica_id, nodo_id, "ver")
    return await service.listar_documentos(tramite_id)


@router.get("/{tramite_id}/documentos/auditoria", response_model=List[DocumentoAuditoriaSchema])
async def auditoria_documentos(
    tramite_id: str,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Devuelve la auditoría documental del trámite."""
    return await service.listar_auditoria(tramite_id)


@router.get("/{tramite_id}/documentos/{documento_id}", response_model=DocumentoMetadataSchema)
async def obtener_documento(
    tramite_id: str,
    documento_id: str,
    politica_id: Optional[str] = None,
    nodo_id: Optional[str] = None,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Devuelve la metadata de un documento (registra VISUALIZAR)."""
    await _exigir(service, politica_id, nodo_id, "ver")
    doc = await service.obtener_documento(
        tramite_id, documento_id, current_user.get("username"), nodo_id
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return doc


@router.put("/{tramite_id}/documentos/{documento_id}", response_model=DocumentoMetadataSchema)
async def modificar_documento(
    tramite_id: str,
    documento_id: str,
    archivo: UploadFile = File(...),
    politica_id: Optional[str] = None,
    nodo_id: Optional[str] = None,
    observacion: Optional[str] = None,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Modifica (reemplaza el contenido de) un documento (requiere VER_MODIFICAR)."""
    await _exigir(service, politica_id, nodo_id, "modificar")
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(status_code=400, detail="El archivo está vacío")
    doc = await service.modificar_documento(
        tramite_id=tramite_id,
        documento_id=documento_id,
        nombre_original=archivo.filename,
        mime_type=archivo.content_type,
        contenido=contenido,
        usuario=current_user.get("username"),
        nodo_id=nodo_id,
        observacion=observacion,
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return doc


@router.get("/{tramite_id}/documentos/{documento_id}/descargar")
async def descargar_documento(
    tramite_id: str,
    documento_id: str,
    politica_id: Optional[str] = None,
    nodo_id: Optional[str] = None,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Descarga el archivo binario del documento (registra DESCARGAR)."""
    await _exigir(service, politica_id, nodo_id, "ver")
    resultado = await service.preparar_descarga(
        tramite_id, documento_id, current_user.get("username"), nodo_id
    )
    if not resultado:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    metadata, contenido = resultado
    filename = metadata["nombre_original"]
    return Response(
        content=contenido,
        media_type=metadata.get("mime_type") or "application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"
        },
    )


@router.delete(
    "/{tramite_id}/documentos/{documento_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def eliminar_documento(
    tramite_id: str,
    documento_id: str,
    politica_id: Optional[str] = None,
    nodo_id: Optional[str] = None,
    observacion: Optional[str] = None,
    service: DocumentService = Depends(get_document_service),
    current_user: dict = Depends(get_current_user),
):
    """Elimina (soft-delete) un documento (requiere ACCESO_COMPLETO)."""
    await _exigir(service, politica_id, nodo_id, "eliminar")
    eliminado = await service.eliminar_documento(
        tramite_id, documento_id, current_user.get("username"), nodo_id, observacion
    )
    if not eliminado:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return None
