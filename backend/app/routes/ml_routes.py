"""Endpoints de monitoreo inteligente (ML) para el dashboard.

  GET /api/v1/ml/riesgo-demora    -> riesgo (bajo/medio/alto) por trámite activo
  GET /api/v1/ml/recomendaciones  -> ranking de trámites a atender primero
  GET /api/v1/ml/anomalias        -> tiempos fuera de lo normal y acumulaciones
  GET /api/v1/ml/resumen          -> todo lo anterior en una sola llamada (dashboard)

Módulo ML embebido en el backend (mismo proceso). Para convertirlo en un
microservicio aparte, este router + MLService se mueven a un servicio FastAPI
independiente con su propio acceso a Mongo; el frontend sólo cambia la URL base.
"""
from fastapi import APIRouter, Depends

from app.services.ml_service import MLService
from app.database.connection import get_db

router = APIRouter(prefix="/ml", tags=["ml"])


async def get_ml_service(db=Depends(get_db)) -> MLService:
    return MLService(db)


@router.get("/riesgo-demora")
async def riesgo_demora(service: MLService = Depends(get_ml_service)):
    """Nivel de riesgo de demora por cada trámite en curso."""
    return await service.riesgo_demora()


@router.get("/recomendaciones")
async def recomendaciones(limite: int = 8, service: MLService = Depends(get_ml_service)):
    """Ranking de trámites recomendados a atender primero."""
    return await service.recomendaciones(limite)


@router.get("/anomalias")
async def anomalias(service: MLService = Depends(get_ml_service)):
    """Anomalías detectadas: tiempos fuera de lo normal y acumulaciones."""
    return await service.anomalias()


@router.get("/resumen")
async def resumen(service: MLService = Depends(get_ml_service)):
    """Resumen agregado de monitoreo inteligente para el dashboard."""
    return await service.resumen()
