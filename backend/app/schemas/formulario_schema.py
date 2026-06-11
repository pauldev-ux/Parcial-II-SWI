from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum

class TipoComponenteEnum(str, Enum):
    LABEL = "label"
    TEXTAREA = "textarea"
    BUTTON = "button"
    GRID = "grid"
    ARCHIVO = "archivo"

# ===== Schemas de Formulario dinámico =====

class ComponenteSchema(BaseModel):
    id: str
    tipo: TipoComponenteEnum
    etiqueta: Optional[str] = ""
    nombre_campo: Optional[str] = ""
    placeholder: Optional[str] = ""
    requerido: bool = False
    orden: int = 0
    propiedades: Optional[Dict[str, Any]] = {}

class FormularioCreateSchema(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=255)
    descripcion: Optional[str] = ""
    componentes: List[Dict[str, Any]] = []

class FormularioUpdateSchema(BaseModel):
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    componentes: Optional[List[Dict[str, Any]]] = None

class FormularioSchema(BaseModel):
    id: Optional[str] = None
    nombre: str
    descripcion: Optional[str] = ""
    componentes: List[Dict[str, Any]] = []
    creado_por: str
    fecha_creacion: Optional[Any] = None
    fecha_actualizacion: Optional[Any] = None

    class Config:
        json_schema_extra = {
            "example": {
                "nombre": "Formulario de verificación",
                "descripcion": "Datos capturados al verificar el medidor",
                "componentes": [
                    {"id": "c1", "tipo": "label", "etiqueta": "Verificación de medidor", "orden": 0},
                    {"id": "c2", "tipo": "textarea", "etiqueta": "Observaciones",
                     "nombre_campo": "observaciones", "requerido": True, "orden": 1}
                ]
            }
        }
