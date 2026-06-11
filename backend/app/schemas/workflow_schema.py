"""Schemas Pydantic del motor de workflow."""
from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class IniciarWorkflowSchema(BaseModel):
    politica_id: str = Field(..., min_length=1)
    tramite_id: Optional[str] = None


class CompletarNodoSchema(BaseModel):
    nodo_id: str = Field(..., min_length=1)
    # Datos del formulario / contexto que alimentan las guardas de decisión.
    datos: Dict[str, Any] = {}


class NodoActivoSchema(BaseModel):
    id: str
    nombre: str
    departamento: Optional[str] = ""
    tipo_nodo: Optional[str] = ""
    formulario_id: Optional[str] = None


class WorkflowInstanciaSchema(BaseModel):
    id: str
    politica_id: str
    tramite_id: Optional[str] = None
    estado: str
    activos: List[str] = []
    completados: List[str] = []
    finalizados: List[str] = []
    contexto: Dict[str, Any] = {}
    activos_detalle: List[NodoActivoSchema] = []
    politica_nombre: Optional[str] = None
    fecha_inicio: Optional[datetime] = None
    fecha_actualizacion: Optional[datetime] = None
