"""Modelo del módulo documental.

Define los enums y los nombres de colección usados para la metadata de
documentos y su auditoría. La forma del documento se construye en
DocumentService (estilo del resto del proyecto, que trabaja con dicts).
"""
from enum import Enum

# Nombres de colección en MongoDB
COLECCION_DOCUMENTOS = "documentos_metadata"
COLECCION_AUDITORIA = "documentos_auditoria"


class EstadoDocumento(str, Enum):
    """Estado del ciclo de vida de un documento."""
    ACTIVO = "activo"
    ELIMINADO = "eliminado"


class AccionAuditoria(str, Enum):
    """Acciones registradas en la auditoría documental."""
    SUBIR = "SUBIR"
    VISUALIZAR = "VISUALIZAR"
    DESCARGAR = "DESCARGAR"
    MODIFICAR = "MODIFICAR"
    ELIMINAR = "ELIMINAR"


class PermisoDocumental(str, Enum):
    """Permiso documental que un nodo/actividad del flujo otorga.

    Determina qué puede hacer el funcionario con los documentos del trámite
    mientras trabaja en ese nodo.
    """
    SIN_ACCESO = "SIN_ACCESO"            # no ve documentos
    SOLO_VER = "SOLO_VER"                # listar / ver / descargar
    VER_MODIFICAR = "VER_MODIFICAR"      # lo anterior + modificar existentes
    ACCESO_COMPLETO = "ACCESO_COMPLETO"  # lo anterior + subir y eliminar


# Acciones permitidas por cada permiso.
_MATRIZ_PERMISOS = {
    PermisoDocumental.SIN_ACCESO: set(),
    PermisoDocumental.SOLO_VER: {"ver"},
    PermisoDocumental.VER_MODIFICAR: {"ver", "modificar"},
    PermisoDocumental.ACCESO_COMPLETO: {"ver", "modificar", "subir", "eliminar"},
}


def permite(permiso: str, accion: str) -> bool:
    """Indica si un permiso documental autoriza una acción.

    accion ∈ {"ver", "subir", "modificar", "eliminar"}.
    Un permiso desconocido se trata como ACCESO_COMPLETO (compatibilidad con
    trámites/nodos antiguos que no definían permiso).
    """
    try:
        p = PermisoDocumental(permiso)
    except ValueError:
        p = PermisoDocumental.ACCESO_COMPLETO
    return accion in _MATRIZ_PERMISOS[p]
