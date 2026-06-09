import json
from openai import AsyncOpenAI
from app.core.config import settings
from typing import Dict, Any

class AIService:
    """Servicio para interacción con modelos de Lenguaje Natural (LLMs)"""
    
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        if self.api_key:
            self.client = AsyncOpenAI(api_key=self.api_key)
        else:
            self.client = None

    async def interpretar_instruccion_tramite(self, texto: str) -> Dict[str, Any]:
        """Interpreta una instrucción en lenguaje natural para crear un trámite."""
        
        # Si no hay API key, retornar un formato vacío simulado o lanzar error
        if not self.client:
            raise ValueError("No se ha configurado la API Key de OpenAI.")

        prompt_system = """Eres un asistente virtual especializado en la creación de trámites de una empresa.
Tu objetivo es extraer la información de la solicitud del usuario y devolver UNICAMENTE un objeto JSON válido.
No devuelvas ningún texto adicional ni uses bloques de código (```json ... ```) si no es estrictamente necesario, devuelve directamente la estructura.

El JSON debe tener la siguiente estructura exacta:
{
  "accion": "crear_tramite",
  "solicitante_id": "nombre o id del solicitante (o null si no se menciona)",
  "ruta_departamentos": ["Departamento 1", "Departamento 2"] (lista en orden de paso, vacía si no se menciona),
  "prioridad": "normal" (o "baja", "alta", "urgente" según se infiera. Por defecto "normal"),
  "asunto": "breve resumen de la intención (o null si no se menciona explícitamente)",
  "faltantes": [],
  "requiere_confirmacion": true
}

Si notas que falta la ruta de departamentos o el solicitante, agrégalo a la lista "faltantes" (ejemplo: ["solicitante", "ruta_departamentos"]).
Asegúrate de deducir bien la lista de departamentos en el orden exacto en el que el trámite debe pasar.
"""
        
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_system},
                    {"role": "user", "content": texto}
                ],
                temperature=0.0,
                response_format={ "type": "json_object" }
            )
            
            contenido = response.choices[0].message.content
            datos_extraidos = json.loads(contenido)
            
            # Garantizar que los campos existan aunque el LLM falle en darlos todos
            if "faltantes" not in datos_extraidos:
                datos_extraidos["faltantes"] = []
                
            if not datos_extraidos.get("solicitante_id"):
                if "solicitante" not in datos_extraidos["faltantes"]:
                    datos_extraidos["faltantes"].append("solicitante")
            
            if not datos_extraidos.get("ruta_departamentos") or len(datos_extraidos.get("ruta_departamentos")) == 0:
                if "ruta" not in datos_extraidos["faltantes"]:
                    datos_extraidos["faltantes"].append("ruta_departamentos")
                    
            return datos_extraidos
            
        except json.JSONDecodeError:
            raise ValueError("El modelo no devolvió un JSON válido.")
        except Exception as e:
            raise RuntimeError(f"Error al procesar con IA: {str(e)}")

    async def asistir_actividad(self, contexto: Dict[str, Any]) -> Dict[str, Any]:
        """Asistencia de IA DURANTE el llenado del formulario de una actividad.

        Usa el paso actual del diagrama (actividad), las reglas del flujo
        (condiciones de las transiciones) y el formulario dinámico con sus
        valores parciales para sugerir, validar y recomendar datos.

        Devuelve: { sugerencias, validaciones, recomendaciones, fuente }.
        """
        actividad = contexto.get("actividad") or {}
        formulario = contexto.get("formulario") or {}
        valores = contexto.get("valores") or {}
        reglas = contexto.get("reglas") or []
        componentes = formulario.get("componentes") or []

        # Sin API key: asistencia local basada en reglas del formulario/flujo
        if not self.client:
            return self._asistencia_local(actividad, componentes, valores, reglas)

        prompt_system = """Eres un asistente que ayuda a un funcionario a completar el formulario de una ACTIVIDAD dentro de una política de negocio (diagrama de actividades).
Recibirás: la actividad actual, las reglas del flujo (condiciones de las transiciones salientes), la definición del formulario dinámico y los valores ya capturados.
Tu tarea es: sugerir valores faltantes, validar los datos capturados y dar recomendaciones acordes a la actividad actual, respetando SIEMPRE las reglas del flujo.
Devuelve ÚNICAMENTE un objeto JSON válido con esta estructura exacta:
{
  "sugerencias": [{"campo": "nombre_campo", "valor_sugerido": "texto", "motivo": "por qué"}],
  "validaciones": [{"campo": "nombre_campo", "nivel": "error|advertencia|ok", "mensaje": "texto"}],
  "recomendaciones": ["texto"]
}
No inventes campos que no existan en el formulario. No propongas nada que viole las reglas del flujo."""

        contexto_usuario = json.dumps({
            "actividad": actividad,
            "reglas_flujo": reglas,
            "formulario": {
                "nombre": formulario.get("nombre"),
                "componentes": [
                    {
                        "tipo": c.get("tipo"),
                        "etiqueta": c.get("etiqueta"),
                        "nombre_campo": c.get("nombre_campo") or c.get("id"),
                        "requerido": c.get("requerido", False)
                    }
                    for c in componentes
                ]
            },
            "valores_actuales": valores
        }, ensure_ascii=False)

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_system},
                    {"role": "user", "content": contexto_usuario}
                ],
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            data = json.loads(response.choices[0].message.content)
            data.setdefault("sugerencias", [])
            data.setdefault("validaciones", [])
            data.setdefault("recomendaciones", [])
            data["fuente"] = "ia"
            return data
        except Exception:
            # Si la IA falla, degradar a la asistencia local en lugar de romper el llenado
            return self._asistencia_local(actividad, componentes, valores, reglas)

    def _asistencia_local(
        self,
        actividad: Dict[str, Any],
        componentes: list,
        valores: Dict[str, Any],
        reglas: list
    ) -> Dict[str, Any]:
        """Asistencia heurística sin LLM: valida obligatorios y recomienda según la actividad."""
        validaciones = []
        for c in componentes:
            if not c.get("requerido"):
                continue
            campo = c.get("nombre_campo") or c.get("id")
            val = valores.get(campo)
            vacio = (
                val is None
                or (isinstance(val, str) and not val.strip())
                or (isinstance(val, list) and len(val) == 0)
            )
            if vacio:
                validaciones.append({
                    "campo": campo,
                    "nivel": "error",
                    "mensaje": f"El campo '{c.get('etiqueta') or campo}' es obligatorio."
                })

        if not validaciones:
            validaciones.append({
                "campo": None,
                "nivel": "ok",
                "mensaje": "Todos los campos obligatorios están completos."
            })

        recomendaciones = []
        if actividad.get("nombre"):
            recomendaciones.append(f"Estás en la actividad: {actividad.get('nombre')}.")
        if actividad.get("descripcion"):
            recomendaciones.append(actividad.get("descripcion"))
        for r in reglas:
            if r:
                recomendaciones.append(f"Regla del flujo a considerar: {r}")
        if not recomendaciones:
            recomendaciones.append("Completa los campos obligatorios para avanzar la actividad.")

        return {
            "sugerencias": [],
            "validaciones": validaciones,
            "recomendaciones": recomendaciones,
            "fuente": "local"
        }
