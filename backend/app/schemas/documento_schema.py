"""Schemas Pydantic del módulo documental (respuestas de la API)."""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class DocumentoMetadataSchema(BaseModel):
    """Metadata de un documento devuelta por la API."""
    id: str
    tramite_id: str
    nombre_original: str
    mime_type: Optional[str] = None
    tamaño: int
    storage_key: str
    version: int
    subido_por: Optional[str] = None
    fecha_subida: Optional[datetime] = None
    estado: str


class DocumentoAuditoriaSchema(BaseModel):
    """Registro de auditoría de una acción sobre un documento."""
    id: str
    documento_id: str
    tramite_id: str
    accion: str
    usuario: Optional[str] = None
    nodo_id: Optional[str] = None
    observacion: Optional[str] = None
    fecha: Optional[datetime] = None


class ContextoDocumentalSchema(BaseModel):
    """Permiso documental vigente para un trámite, derivado del nodo actual."""
    tramite_id: str
    politica_id: Optional[str] = None
    nodo_id: Optional[str] = None
    nodo_nombre: Optional[str] = None
    permiso: str
    tiene_workflow: bool = False
