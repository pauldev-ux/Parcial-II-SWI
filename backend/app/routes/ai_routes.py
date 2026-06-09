from fastapi import APIRouter, HTTPException
from app.schemas.ai_schema import AsistenciaActividadSchema, AsistenciaRespuestaSchema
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
