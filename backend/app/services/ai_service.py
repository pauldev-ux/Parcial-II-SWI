import json
import re
import unicodedata
from openai import AsyncOpenAI
from app.core.config import settings
from typing import Dict, Any, List, Tuple


_STOPWORDS = {
    "para", "con", "una", "uno", "del", "los", "las", "por", "que", "como",
    "este", "esta", "mi", "me", "un", "el", "la", "de", "en", "y", "a",
    "necesito", "quiero", "solicito", "favor", "porfavor", "tramite", "tramites",
}


def _normalizar(s: str) -> str:
    s = (s or "").lower()
    s = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def _tokens(s: str) -> set:
    return {w for w in re.split(r"[^a-z0-9]+", _normalizar(s)) if len(w) >= 4 and w not in _STOPWORDS}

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

    async def llenar_desde_texto(self, contexto: Dict[str, Any]) -> Dict[str, Any]:
        """Mapea un informe hablado (texto) a los campos del formulario.

        Recibe { texto, formulario: {nombre, componentes}, actividad }.
        Devuelve { valores: {nombre_campo: valor}, no_mapeado, fuente }.

        NO es transcripción simple: extrae el VALOR de cada campo a partir del
        texto. Con OPENAI_API_KEY usa el LLM; sin ella, usa un mapeo heurístico.
        """
        texto = (contexto.get("texto") or "").strip()
        formulario = contexto.get("formulario") or {}
        componentes = formulario.get("componentes") or []

        if not texto:
            return {"valores": {}, "no_mapeado": [], "fuente": "local"}

        # Sin API key -> mapeo heurístico local
        if not self.client:
            valores, no_mapeado = self._mapear_local(texto, componentes)
            return {"valores": valores, "no_mapeado": no_mapeado, "fuente": "local"}

        campos = [
            {
                "nombre_campo": c.get("nombre_campo") or c.get("id"),
                "etiqueta": c.get("etiqueta"),
                "tipo": c.get("tipo"),
                "requerido": c.get("requerido", False),
            }
            for c in componentes
            if c.get("tipo") in ("textarea",)
        ]

        prompt_system = """Eres un asistente que rellena un formulario a partir de un informe hablado por un funcionario.
Recibirás el texto dictado y la lista de campos del formulario (nombre_campo, etiqueta, tipo).
Extrae el VALOR que corresponde a cada campo según lo que dijo el funcionario.
Devuelve ÚNICAMENTE un objeto JSON con esta forma exacta:
{ "valores": { "nombre_campo": "valor extraído", ... } }
Usa SOLO los nombre_campo que existen. Si un campo no se menciona, NO lo incluyas. No inventes datos."""

        contenido_usuario = json.dumps({
            "texto_dictado": texto,
            "campos": campos
        }, ensure_ascii=False)

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_system},
                    {"role": "user", "content": contenido_usuario}
                ],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            data = json.loads(response.choices[0].message.content)
            valores = data.get("valores") or {}
            # Conservar sólo campos válidos
            validos = {c["nombre_campo"] for c in campos}
            valores = {k: v for k, v in valores.items() if k in validos}
            no_mapeado = [c["nombre_campo"] for c in campos if c["nombre_campo"] not in valores]
            return {"valores": valores, "no_mapeado": no_mapeado, "fuente": "ia"}
        except Exception:
            valores, no_mapeado = self._mapear_local(texto, componentes)
            return {"valores": valores, "no_mapeado": no_mapeado, "fuente": "local"}

    def _mapear_local(self, texto: str, componentes: list) -> Tuple[Dict[str, Any], List[str]]:
        """Mapeo heurístico texto→campos (sin LLM).

        Busca la etiqueta/nombre de cada campo dentro del texto y toma como
        valor lo que viene a continuación, hasta la mención del siguiente campo.
        Si sólo hay un campo de texto y no se reconoce ninguna etiqueta, vuelca
        todo el dictado en ese campo.
        """
        campos = []
        for c in componentes:
            if c.get("tipo") not in ("textarea",):
                continue
            campo = c.get("nombre_campo") or c.get("id")
            alias = set()
            for a in (campo, c.get("etiqueta")):
                if a:
                    alias.add(str(a).lower().strip())
            campos.append({"campo": campo, "alias": alias})

        t = texto.lower()
        ocurrencias = []
        for f in campos:
            for a in sorted(f["alias"], key=len, reverse=True):
                if not a:
                    continue
                pos = t.find(a)
                if pos != -1:
                    ocurrencias.append((pos, pos + len(a), f["campo"]))
                    break
        ocurrencias.sort()

        valores: Dict[str, Any] = {}
        for i, (_ini, fin, campo) in enumerate(ocurrencias):
            siguiente = ocurrencias[i + 1][0] if i + 1 < len(ocurrencias) else len(texto)
            valor = texto[fin:siguiente]
            # Quitar conectores iniciales ("es", ":", "=", "de", etc.)
            valor = re.sub(r"^[\s:=\-]*(es|son|igual a|de)?\s*", "", valor, flags=re.IGNORECASE)
            valor = valor.strip(" .,;:-")
            if valor:
                valores[campo] = valor

        if not valores and len(campos) == 1:
            valores[campos[0]["campo"]] = texto.strip()

        no_mapeado = [f["campo"] for f in campos if f["campo"] not in valores]
        return valores, no_mapeado

    async def rankear_politicas(self, texto: str, politicas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ordena las políticas por afinidad con la descripción (texto) del usuario.

        Cada política es un resumen: {id, nombre, descripcion, departamentos, actividades}.
        Devuelve una lista ordenada (mejor primero) de
        {politica_id, nombre, score(0..1), explicacion, fuente}.
        Con OPENAI_API_KEY usa el LLM; sin ella, coincidencia de términos local.
        """
        if not politicas:
            return []
        if not self.client:
            return self._rankear_local(texto, politicas)

        prompt_system = """Eres un asistente que asigna la política de negocio correcta a la solicitud de un cliente.
Recibirás la descripción del cliente y la lista de políticas existentes (id, nombre, descripcion, departamentos, actividades).
Decide cuáles encajan mejor. Devuelve ÚNICAMENTE un JSON:
{ "ranking": [ {"politica_id": "id", "score": 0.0, "explicacion": "por qué encaja"} ] }
Ordena de mayor a menor score (0..1). Usa SOLO ids existentes. Explica brevemente."""

        contenido = json.dumps({"solicitud": texto, "politicas": politicas}, ensure_ascii=False)
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_system},
                    {"role": "user", "content": contenido},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            data = json.loads(response.choices[0].message.content)
            por_id = {p["id"]: p for p in politicas}
            ranking = []
            for item in data.get("ranking", []):
                pid = item.get("politica_id")
                if pid in por_id:
                    ranking.append({
                        "politica_id": pid,
                        "nombre": por_id[pid].get("nombre"),
                        "score": round(float(item.get("score", 0)), 3),
                        "explicacion": item.get("explicacion") or "",
                        "fuente": "ia",
                    })
            if ranking:
                ranking.sort(key=lambda r: r["score"], reverse=True)
                return ranking
            return self._rankear_local(texto, politicas)
        except Exception:
            return self._rankear_local(texto, politicas)

    def _rankear_local(self, texto: str, politicas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ranking heurístico: coincidencia de términos (con prefijos) ponderada."""
        palabras = _tokens(texto)
        pref_usuario = {w[:5] for w in palabras if len(w) >= 5}

        def coincide(term: str) -> bool:
            if term in palabras:
                return True
            return len(term) >= 5 and term[:5] in pref_usuario

        resultados = []
        for p in politicas:
            campos = [
                (p.get("nombre", ""), 3),
                (" ".join(p.get("departamentos", []) or []), 2),
                (" ".join(p.get("actividades", []) or []), 2),
                (p.get("descripcion", ""), 1),
            ]
            puntaje = 0
            aciertos = set()
            for texto_campo, peso in campos:
                for term in _tokens(texto_campo):
                    if coincide(term):
                        puntaje += peso
                        aciertos.add(term)
            resultados.append({
                "politica_id": p["id"],
                "nombre": p.get("nombre"),
                "_raw": puntaje,
                "aciertos": sorted(aciertos),
            })

        maximo = max((r["_raw"] for r in resultados), default=0) or 1
        for r in resultados:
            r["score"] = round(r["_raw"] / maximo, 3)
            r["explicacion"] = (
                "Coincide con: " + ", ".join(r["aciertos"]) if r["aciertos"]
                else "Sin coincidencias claras con la descripción"
            )
            r["fuente"] = "local"
            r.pop("_raw", None)
            r.pop("aciertos", None)
        resultados.sort(key=lambda r: r["score"], reverse=True)
        return resultados

    async def interpretar_reporte(self, texto: str, catalogos: Dict[str, Any]):
        """Extrae filtros estructurados de una petición de reporte en lenguaje natural.

        Devuelve un dict con claves conocidas (estado, departamento, prioridad,
        funcionario, politica, riesgo, fecha_desde, fecha_hasta) o None si no hay
        API key o falla. El llamador (ReporteService) valida contra catálogos: la
        IA NUNCA produce la consulta Mongo, sólo VALORES sugeridos.
        """
        if not self.client:
            return None

        prompt_system = """Eres un asistente que traduce una petición de reporte a filtros estructurados.
Devuelve ÚNICAMENTE un JSON con estas claves (usa null si no aplica):
{
  "estado": "solicitado|en_proceso|aceptado|completado|rechazado|observado",
  "departamento": "nombre exacto de un departamento de la lista o null",
  "prioridad": "baja|normal|alta|urgente",
  "funcionario": "username o nombre de la lista o null",
  "politica": "nombre de una política de la lista o null",
  "riesgo": "alto|medio|bajo",
  "fecha_desde": "YYYY-MM-DD o null",
  "fecha_hasta": "YYYY-MM-DD o null"
}
No inventes valores fuera de las listas dadas. No incluyas texto adicional."""

        contenido = json.dumps({"peticion": texto, "catalogos": catalogos}, ensure_ascii=False)
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": prompt_system},
                    {"role": "user", "content": contenido},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            return json.loads(response.choices[0].message.content)
        except Exception:
            return None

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
