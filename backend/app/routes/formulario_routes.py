from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from app.schemas.formulario_schema import (
    FormularioCreateSchema,
    FormularioUpdateSchema,
    FormularioSchema
)
from app.services.formulario_service import FormularioService
from app.database.connection import get_db

router = APIRouter(prefix="/formularios", tags=["formularios"])

async def get_formulario_service(db = Depends(get_db)) -> FormularioService:
    """Obtener instancia del servicio de formularios"""
    return FormularioService(db)

def _serializar(f) -> dict:
    """Serializar un documento de formulario a la forma de respuesta"""
    return {
        "id": str(f["_id"]),
        "nombre": f["nombre"],
        "descripcion": f.get("descripcion", ""),
        "componentes": f.get("componentes", []),
        "creado_por": f.get("creado_por", ""),
        "fecha_creacion": f.get("fecha_creacion"),
        "fecha_actualizacion": f.get("fecha_actualizacion")
    }

@router.post("", response_model=FormularioSchema, status_code=status.HTTP_201_CREATED)
async def crear_formulario(
    formulario: FormularioCreateSchema,
    creado_por: str,
    service: FormularioService = Depends(get_formulario_service)
):
    """Crear un nuevo formulario dinámico"""
    nuevo = await service.crear_formulario(
        nombre=formulario.nombre,
        descripcion=formulario.descripcion or "",
        componentes=formulario.componentes,
        creado_por=creado_por
    )
    return _serializar(nuevo)

@router.get("", response_model=List[FormularioSchema])
async def listar_formularios(
    creado_por: str = None,
    service: FormularioService = Depends(get_formulario_service)
):
    """Listar formularios dinámicos"""
    formularios = await service.listar_formularios(creado_por=creado_por)
    return [_serializar(f) for f in formularios]

@router.get("/{formulario_id}", response_model=FormularioSchema)
async def obtener_formulario(
    formulario_id: str,
    service: FormularioService = Depends(get_formulario_service)
):
    """Obtener un formulario por ID"""
    formulario = await service.obtener_formulario(formulario_id)
    if not formulario:
        raise HTTPException(status_code=404, detail="Formulario no encontrado")
    return _serializar(formulario)

@router.put("/{formulario_id}", response_model=FormularioSchema)
async def actualizar_formulario(
    formulario_id: str,
    datos: FormularioUpdateSchema,
    service: FormularioService = Depends(get_formulario_service)
):
    """Actualizar un formulario dinámico"""
    actualizar = datos.dict(exclude_unset=True)

    formulario = await service.actualizar_formulario(formulario_id, actualizar)
    if not formulario:
        raise HTTPException(status_code=404, detail="Formulario no encontrado")
    return _serializar(formulario)

@router.delete("/{formulario_id}")
async def eliminar_formulario(
    formulario_id: str,
    service: FormularioService = Depends(get_formulario_service)
):
    """Eliminar un formulario dinámico"""
    exito = await service.eliminar_formulario(formulario_id)
    if not exito:
        raise HTTPException(status_code=404, detail="Formulario no encontrado")
    return {"mensaje": "Formulario eliminado exitosamente"}
