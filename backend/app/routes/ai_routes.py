from fastapi import APIRouter, HTTPException
from app.schemas.ai_schema import (
    AsistenciaActividadSchema,
    AsistenciaRespuestaSchema,
    LlenarVozSchema,
    LlenarVozRespuestaSchema,
)
from app.services.ai_service import AIService

router = APIRouter(prefix="/ai", tags=["ia"])


@router.post("/asistir-actividad", response_model=AsistenciaRespuestaSchema)
async def asistir_actividad(payload: AsistenciaActividadSchema):
    """Asistencia de IA durante el llenado del formulario de una actividad.

    Usa el diagrama (actividad actual + reglas del flujo) y el formulario
    dinámico con sus valores parciales para sugerir, validar y recomendar.
    """
    try:
        service = AIService()
        return await service.asistir_actividad(payload.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en la asistencia de IA: {str(e)}")


@router.post("/llenar-por-voz", response_model=LlenarVozRespuestaSchema)
async def llenar_por_voz(payload: LlenarVozSchema):
    """Mapea un informe hablado (texto transcrito en el navegador) a los campos
    del formulario. Con OPENAI_API_KEY usa el LLM; sin ella, mapeo heurístico local.
    """
    try:
        service = AIService()
        return await service.llenar_desde_texto(payload.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al llenar por voz: {str(e)}")
