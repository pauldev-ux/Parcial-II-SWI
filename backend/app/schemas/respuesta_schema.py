"""Schemas Pydantic del módulo de respuestas de formulario."""
from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field


class RespuestaCreateSchema(BaseModel):
    """Datos que envía el frontend al completar el formulario de una actividad."""
    politica_id: str = Field(..., min_length=1)
    nodo_id: str = Field(..., min_length=1)
    formulario_id: Optional[str] = None
    formulario_nombre: Optional[str] = None
    datos: Dict[str, Any] = {}
    registrado_por: Optional[str] = None


class AdjuntoSchema(BaseModel):
    """Metadata de un archivo adjunto a una respuesta."""
    id: str
    nombre_original: str
    mime_type: Optional[str] = None
    tamaño: int
    storage_key: str


class RespuestaSchema(BaseModel):
    """Respuesta de formulario devuelta por la API."""
    id: str
    politica_id: str
    nodo_id: str
    formulario_id: Optional[str] = None
    formulario_nombre: Optional[str] = None
    datos: Dict[str, Any] = {}
    adjuntos: List[AdjuntoSchema] = []
    registrado_por: Optional[str] = None
    fecha: Optional[datetime] = None
