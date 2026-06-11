"""Endpoints del motor de workflow.

  POST /api/v1/workflow/iniciar                 -> crea una instancia de ejecución
  GET  /api/v1/workflow/{instancia_id}          -> estado de la instancia
  POST /api/v1/workflow/{instancia_id}/completar -> completa una actividad y avanza
  GET  /api/v1/workflow                          -> lista (por trámite/política)
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.workflow_schema import (
    IniciarWorkflowSchema,
    CompletarNodoSchema,
    WorkflowInstanciaSchema,
)
from app.services.workflow_service import WorkflowService
from app.database.connection import get_db

router = APIRouter(prefix="/workflow", tags=["workflow"])


async def get_workflow_service(db=Depends(get_db)) -> WorkflowService:
    return WorkflowService(db)


@router.post("/iniciar", response_model=WorkflowInstanciaSchema, status_code=status.HTTP_201_CREATED)
async def iniciar_workflow(
    payload: IniciarWorkflowSchema,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Inicia la ejecución de una política y devuelve las actividades activas."""
    inst = await service.iniciar(payload.politica_id, payload.tramite_id)
    if inst is None:
        raise HTTPException(status_code=404, detail="Política no encontrada")
    return inst


@router.get("", response_model=List[WorkflowInstanciaSchema])
async def listar_workflow(
    tramite_id: Optional[str] = None,
    politica_id: Optional[str] = None,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Lista instancias de workflow (filtrables por trámite o política)."""
    return await service.listar(tramite_id, politica_id)


@router.get("/{instancia_id}", response_model=WorkflowInstanciaSchema)
async def obtener_workflow(
    instancia_id: str,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Devuelve el estado actual de una instancia de workflow."""
    inst = await service.obtener(instancia_id)
    if inst is None:
        raise HTTPException(status_code=404, detail="Instancia no encontrada")
    return inst


@router.post("/{instancia_id}/completar", response_model=WorkflowInstanciaSchema)
async def completar_nodo(
    instancia_id: str,
    payload: CompletarNodoSchema,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Completa una actividad activa y avanza el flujo según el grafo."""
    try:
        inst = await service.completar(instancia_id, payload.nodo_id, payload.datos)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if inst is None:
        raise HTTPException(status_code=404, detail="Instancia no encontrada")
    return inst
