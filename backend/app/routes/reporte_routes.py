"""Endpoints de reportes por lenguaje natural.

  POST /api/v1/reportes/interpretar  -> sólo el criterio interpretado (preview)
  POST /api/v1/reportes/consultar     -> criterio + resultados (datos reales)

Protegidos con JWT. La traducción NL→consulta es segura: whitelist de colección
(`tramites`) y de campos; sin eval/$where; validación de valores contra catálogos.
"""
from fastapi import APIRouter, Depends, HTTPException

from app.schemas.chatbot_schema import MensajeChatbotSchema
from app.services.reporte_service import ReporteService
from app.core.security import get_current_user
from app.database.connection import get_db

router = APIRouter(prefix="/reportes", tags=["reportes"])


async def get_reporte_service(db=Depends(get_db)) -> ReporteService:
    return ReporteService(db)


@router.post("/interpretar")
async def interpretar(
    payload: MensajeChatbotSchema,
    service: ReporteService = Depends(get_reporte_service),
    current_user: dict = Depends(get_current_user),
):
    """Devuelve el criterio interpretado (para mostrarlo antes de ejecutar)."""
    crit = await service.interpretar(payload.mensaje)
    return {
        "fuente": crit["fuente"],
        "filtros_aplicados": crit["filtros"],
        "criterio": {k: v for k, v in crit.items() if not k.startswith("_")},
        "ambiguo": not crit["_tiene_filtros"],
    }


@router.post("/consultar")
async def consultar(
    payload: MensajeChatbotSchema,
    service: ReporteService = Depends(get_reporte_service),
    current_user: dict = Depends(get_current_user),
):
    """Interpreta, ejecuta la consulta segura y devuelve los resultados."""
    try:
        return await service.consultar(payload.mensaje)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al generar el reporte: {str(e)}")
