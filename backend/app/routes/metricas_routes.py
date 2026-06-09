from fastapi import APIRouter, Depends
from app.services.metricas_service import MetricasService
from app.database.connection import get_db

router = APIRouter(prefix="/metricas", tags=["metricas"])


async def get_metricas_service(db = Depends(get_db)) -> MetricasService:
    """Obtener instancia del servicio de métricas"""
    return MetricasService(db)


@router.get("/tiempos-actividad")
async def tiempos_actividad(service: MetricasService = Depends(get_metricas_service)):
    """Tiempo promedio/máximo por departamento/actividad"""
    return await service.tiempos_por_actividad()


@router.get("/cuellos-botella")
async def cuellos_botella(service: MetricasService = Depends(get_metricas_service)):
    """Departamentos donde se acumulan procesos (cuellos de botella)"""
    return await service.cuellos_botella()


@router.get("/alertas")
async def alertas(service: MetricasService = Depends(get_metricas_service)):
    """Alertas activas por retraso o sobrecarga"""
    return await service.alertas()


@router.get("/resumen")
async def resumen(service: MetricasService = Depends(get_metricas_service)):
    """Resumen agregado de métricas, cuellos de botella y alertas"""
    return await service.resumen()
