from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

class TipoComponente(str, Enum):
    """Tipos de componente permitidos en un formulario dinámico"""
    LABEL = "label"
    TEXTAREA = "textarea"
    BUTTON = "button"
    GRID = "grid"

class Componente:
    """Representa un componente de un formulario dinámico"""

    def __init__(
        self,
        id: str,
        tipo: TipoComponente,
        etiqueta: str = "",
        nombre_campo: str = "",
        placeholder: str = "",
        requerido: bool = False,
        orden: int = 0,
        propiedades: Optional[Dict[str, Any]] = None
    ):
        self.id = id
        self.tipo = tipo
        self.etiqueta = etiqueta
        self.nombre_campo = nombre_campo
        self.placeholder = placeholder
        self.requerido = requerido
        self.orden = orden
        # propiedades libres por tipo (p.ej. columnas/filas de un grid, accion de un button)
        self.propiedades = propiedades or {}

class Formulario:
    """Modelo de Formulario dinámico (configuración reutilizable)"""

    def __init__(
        self,
        nombre: str,
        descripcion: str = "",
        componentes: Optional[List[Dict[str, Any]]] = None,
        creado_por: str = "",
        _id: Optional[str] = None
    ):
        self._id = _id
        self.nombre = nombre
        self.descripcion = descripcion
        self.componentes = componentes or []
        self.creado_por = creado_por
        self.fecha_creacion = datetime.utcnow()
        self.fecha_actualizacion = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        """Convertir a diccionario"""
        return {
            "_id": self._id,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "componentes": self.componentes,
            "creado_por": self.creado_por,
            "fecha_creacion": self.fecha_creacion,
            "fecha_actualizacion": self.fecha_actualizacion
        }
