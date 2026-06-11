from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any
from enum import Enum

class TipoFlujoEnum(str, Enum):
    LINEAL = "lineal"
    ALTERNATIVO = "alternativo"
    ITERATIVO = "iterativo"
    PARALELO = "paralelo"

class TipoNodoEnum(str, Enum):
    """Tipo de nodo en la notación de diagrama de actividades"""
    INICIO = "inicio"
    FIN = "fin"
    ACTIVIDAD = "actividad"
    DECISION = "decision"
    FORK = "fork"      # bifurcación paralela (abre ramas simultáneas)
    JOIN = "join"      # sincronización (espera a todas las ramas)
    MERGE = "merge"    # unión simple de ramas alternativas

class EstadoPoliticaEnum(str, Enum):
    BORRADOR = "borrador"
    ACTIVA = "activa"
    INACTIVA = "inactiva"
    ELIMINADA = "eliminada"

# ===== Schemas de Política de Negocio =====

class NodoSchema(BaseModel):
    id: str
    nombre: str
    departamento: Optional[str] = ""
    descripcion: Optional[str] = ""
    tipo_nodo: TipoNodoEnum = TipoNodoEnum.ACTIVIDAD
    tipo_flujo: TipoFlujoEnum = TipoFlujoEnum.LINEAL
    requiere_formulario: bool = True
    # Identificador del formulario dinámico asociado a la actividad (opcional)
    formulario_id: Optional[str] = None
    # Permiso documental que otorga el nodo (SIN_ACCESO, SOLO_VER, VER_MODIFICAR, ACCESO_COMPLETO)
    permiso_documental: Optional[str] = "ACCESO_COMPLETO"
    # Posición del nodo en el lienzo del diseñador visual
    x: float = 0
    y: float = 0
    orden: int = 0

class ConexionSchema(BaseModel):
    id: str
    nodo_origen: str
    nodo_destino: str
    tipo: str = "lineal"
    condicion: Optional[str] = None

class PoliticaNegocioCreateSchema(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=255)
    descripcion: str
    nodos: List[Dict[str, Any]]
    conexiones: List[Dict[str, Any]]
    departamentos: List[str]

class PoliticaNegocioUpdateSchema(BaseModel):
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    nodos: Optional[List[Dict[str, Any]]] = None
    conexiones: Optional[List[Dict[str, Any]]] = None
    departamentos: Optional[List[str]] = None
    estado: Optional[EstadoPoliticaEnum] = None

class PoliticaNegocioSchema(BaseModel):
    id: Optional[str] = None
    nombre: str
    descripcion: str
    nodos: List[Dict[str, Any]]
    conexiones: List[Dict[str, Any]]
    departamentos: List[str]
    estado: EstadoPoliticaEnum
    creado_por: str
    colaboradores: List[str] = []
    fecha_creacion: Optional[Any] = None
    fecha_actualizacion: Optional[Any] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "nombre": "Instalación de Medidor",
                "descripcion": "Política para instalar nuevos medidores",
                "departamentos": ["Atención al Cliente", "Instalación", "Verificación"],
                "estado": "activa"
            }
        }
