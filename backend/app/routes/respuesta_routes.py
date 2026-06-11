"""Endpoints de respuestas de formulario por actividad.

Rutas (prefix /respuestas):
  POST   /api/v1/respuestas                         -> crear respuesta (datos)
  POST   /api/v1/respuestas/{id}/adjuntos           -> subir archivo adjunto
  GET    /api/v1/respuestas                          -> listar (por politica/nodo)
  GET    /api/v1/respuestas/{id}/adjuntos/{adj}/descargar -> descargar adjunto

Se mantienen abiertas (sin JWT) por coherencia con formulario_routes y
tramite_routes; el funcionario se identifica con 'registrado_por'.
"""
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import Response

from app.schemas.respuesta_schema import (
    RespuestaCreateSchema,
    RespuestaSchema,
    AdjuntoSchema,
)
from app.services.respuesta_service import RespuestaService
from app.services.storage_service import LocalStorageService
from app.database.connection import get_db

router = APIRouter(prefix="/respuestas", tags=["respuestas"])

# Almacenamiento local (mismo patrón que documento_routes). Cambiar por
# S3StorageService el día que se implemente AWS, sin tocar nada más.
_storage = LocalStorageService()


def get_respuesta_service(db=Depends(get_db)) -> RespuestaService:
    return RespuestaService(db, _storage)


@router.post("", response_model=RespuestaSchema, status_code=status.HTTP_201_CREATED)
async def crear_respuesta(
    payload: RespuestaCreateSchema,
    service: RespuestaService = Depends(get_respuesta_service),
):
    """Persiste los datos capturados al completar una actividad."""
    return await service.crear(
        politica_id=payload.politica_id,
        nodo_id=payload.nodo_id,
        datos=payload.datos,
        formulario_id=payload.formulario_id,
        formulario_nombre=payload.formulario_nombre,
        registrado_por=payload.registrado_por,
    )


@router.post(
    "/{respuesta_id}/adjuntos",
    response_model=AdjuntoSchema,
    status_code=status.HTTP_201_CREATED,
)
async def subir_adjunto(
    respuesta_id: str,
    archivo: UploadFile = File(...),
    service: RespuestaService = Depends(get_respuesta_service),
):
    """Sube un archivo/imagen y lo asocia a una respuesta existente."""
    contenido = await archivo.read()
    if not contenido:
        raise HTTPException(status_code=400, detail="El archivo está vacío")
    adjunto = await service.adjuntar_archivo(
        respuesta_id=respuesta_id,
        nombre_original=archivo.filename,
        mime_type=archivo.content_type,
        contenido=contenido,
    )
    if adjunto is None:
        raise HTTPException(status_code=404, detail="Respuesta no encontrada")
    return adjunto


@router.get("", response_model=List[RespuestaSchema])
async def listar_respuestas(
    politica_id: str,
    nodo_id: Optional[str] = None,
    service: RespuestaService = Depends(get_respuesta_service),
):
    """Lista las respuestas de una política (opcionalmente filtradas por nodo)."""
    return await service.listar(politica_id, nodo_id)


@router.get("/{respuesta_id}/adjuntos/{adjunto_id}/descargar")
async def descargar_adjunto(
    respuesta_id: str,
    adjunto_id: str,
    service: RespuestaService = Depends(get_respuesta_service),
):
    """Descarga/visualiza el binario de un adjunto."""
    resultado = await service.preparar_descarga_adjunto(respuesta_id, adjunto_id)
    if not resultado:
        raise HTTPException(status_code=404, detail="Adjunto no encontrado")

    metadata, contenido = resultado
    filename = metadata["nombre_original"]
    return Response(
        content=contenido,
        media_type=metadata.get("mime_type") or "application/octet-stream",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(filename)}"
        },
    )
