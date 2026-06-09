from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class AsistenciaActividadSchema(BaseModel):
    """Contexto enviado por el frontend durante el llenado de un formulario."""
    actividad: Dict[str, Any] = {}
    formulario: Dict[str, Any] = {}
    valores: Dict[str, Any] = {}
    reglas: List[str] = []
    politica_id: Optional[str] = None
    nodo_id: Optional[str] = None


class SugerenciaSchema(BaseModel):
    campo: Optional[str] = None
    valor_sugerido: Optional[str] = None
    motivo: Optional[str] = None


class ValidacionSchema(BaseModel):
    campo: Optional[str] = None
    nivel: str = "ok"
    mensaje: str = ""


class AsistenciaRespuestaSchema(BaseModel):
    sugerencias: List[SugerenciaSchema] = []
    validaciones: List[ValidacionSchema] = []
    recomendaciones: List[str] = []
    fuente: str = "local"
