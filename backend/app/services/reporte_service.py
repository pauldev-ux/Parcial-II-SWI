"""Servicio de reportes por lenguaje natural (seguro).

Convierte una petición en lenguaje natural en un CRITERIO ESTRUCTURADO y
validado (no en una consulta Mongo arbitraria), y luego construye una consulta
segura sobre la colección `tramites`.

SEGURIDAD
- Whitelist de colección (`tramites`) y de campos de filtro y de salida.
- NO se usa eval, $where ni se ejecuta nada producido por la IA tal cual:
  la IA (o el parser local) sólo sugiere VALORES, que se validan contra
  catálogos reales (estados, prioridades, departamentos, funcionarios,
  políticas, riesgos) antes de construir la consulta.
- Las búsquedas de texto usan re.escape (sin inyección de regex).

IA
- Reutiliza AIService.interpretar_reporte si hay OPENAI_API_KEY.
- Sin key (o ante cualquier fallo), usa el parser local por palabras clave.
"""
import re
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.services.ai_service import AIService
from app.services.ml_service import MLService

ESTADOS = {"solicitado", "en_proceso", "aceptado", "completado", "rechazado", "observado"}
PRIORIDADES = {"baja", "normal", "alta", "urgente"}
RIESGOS = {"alto", "medio", "bajo"}

# Sinónimos de estado en lenguaje natural -> estado canónico
SINONIMOS_ESTADO = {
    "atendido": "completado", "atendidos": "completado", "completado": "completado",
    "completados": "completado", "terminado": "completado", "terminados": "completado",
    "finalizado": "completado", "finalizados": "completado",
    "en proceso": "en_proceso", "en curso": "en_proceso", "proceso": "en_proceso",
    "aceptado": "aceptado", "aceptados": "aceptado",
    "pendiente": "solicitado", "pendientes": "solicitado", "solicitado": "solicitado",
    "solicitados": "solicitado", "nuevos": "solicitado",
    "rechazado": "rechazado", "rechazados": "rechazado",
    "observado": "observado", "observados": "observado",
}

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}

# Campos permitidos en la salida (whitelist de proyección)
PROYECCION = [
    "referencia", "cliente", "asunto", "departamento", "estado", "prioridad",
    "usuario_asignado", "politica_id", "fecha_creacion", "fecha_completado",
]


def _norm(s: str) -> str:
    s = (s or "").lower()
    s = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


class ReporteService:
    LIMITE = 200  # nunca devolvemos más de esto

    def __init__(self, db):
        self.db = db
        self.tramites = db["tramites"]
        self.ai = AIService()

    # ---------- catálogos reales ----------

    async def _catalogos(self) -> Dict[str, Any]:
        deps = await self.db["departamentos"].find({}, {"nombre": 1}).to_list(length=None)
        usrs = await self.db["usuarios"].find({}, {"username": 1, "nombre": 1, "rol": 1}).to_list(length=None)
        pols = await self.db["politicas_negocio"].find(
            {"estado": {"$ne": "eliminada"}}, {"nombre": 1}
        ).to_list(length=None)
        return {
            "departamentos": [d["nombre"] for d in deps if d.get("nombre")],
            "funcionarios": [
                {"username": u.get("username"), "nombre": u.get("nombre")}
                for u in usrs if u.get("rol") in (None, "funcionario", "admin") and u.get("username")
            ],
            "politicas": [{"id": str(p["_id"]), "nombre": p.get("nombre", "")} for p in pols],
        }

    # ---------- interpretación ----------

    async def interpretar(self, texto: str) -> Dict[str, Any]:
        catalogos = await self._catalogos()

        crit = None
        raw = await self.ai.interpretar_reporte(texto, catalogos)  # None si no hay key/error
        if raw:
            crit = self._normalizar(raw, catalogos, texto, fuente="ia")
        if not crit or not crit.get("_tiene_filtros"):
            crit = self._parse_local(texto, catalogos)
        return crit

    def _normalizar(self, raw: Dict[str, Any], catalogos: Dict[str, Any], texto: str, fuente: str) -> Dict[str, Any]:
        """Valida y mapea un criterio crudo (de la IA) contra los catálogos."""
        crit = self._criterio_vacio(fuente)

        estado = _norm(str(raw.get("estado") or ""))
        if estado in ESTADOS:
            crit["estado"] = estado
        elif estado in SINONIMOS_ESTADO:
            crit["estado"] = SINONIMOS_ESTADO[estado]

        prio = _norm(str(raw.get("prioridad") or ""))
        if prio in PRIORIDADES:
            crit["prioridad"] = prio

        riesgo = _norm(str(raw.get("riesgo") or ""))
        if riesgo in RIESGOS:
            crit["riesgo"] = riesgo

        dep = self._match_departamento(str(raw.get("departamento") or ""), catalogos)
        if dep:
            crit["departamento"] = dep

        func = self._match_funcionario(str(raw.get("funcionario") or ""), catalogos)
        if func:
            crit["funcionario"] = func

        pol = self._match_politica(str(raw.get("politica") or raw.get("politica_nombre") or ""), catalogos)
        if pol:
            crit["politica_id"] = pol["id"]
            crit["politica_nombre"] = pol["nombre"]

        # Fechas: aceptar ISO de la IA o reparsear del texto
        desde = self._a_fecha(raw.get("fecha_desde"))
        hasta = self._a_fecha(raw.get("fecha_hasta"))
        if not desde and not hasta:
            desde, hasta, _ = self._parse_fechas(texto)
        crit["fecha_desde"] = desde
        crit["fecha_hasta"] = hasta

        self._finalizar(crit)
        return crit

    def _parse_local(self, texto: str, catalogos: Dict[str, Any]) -> Dict[str, Any]:
        """Parser local por palabras clave (fallback sin LLM)."""
        crit = self._criterio_vacio("local")
        tn = _norm(texto)

        # estado (frases primero, luego palabras)
        for clave, est in SINONIMOS_ESTADO.items():
            if clave in tn:
                crit["estado"] = est
                break

        for p in PRIORIDADES:
            # prefijo para aceptar plurales ("urgentes", "altas")
            if re.search(rf"\b{p}", tn):
                crit["prioridad"] = p
                break

        for r in RIESGOS:
            if f"riesgo {r}" in tn or f"riesgo de demora {r}" in tn:
                crit["riesgo"] = r
                break
        if not crit["riesgo"] and ("en riesgo" in tn or "riesgosos" in tn):
            crit["riesgo"] = "alto"

        dep = self._match_departamento(texto, catalogos)
        if dep:
            crit["departamento"] = dep

        func = self._match_funcionario(texto, catalogos)
        if func:
            crit["funcionario"] = func

        pol = self._match_politica(texto, catalogos)
        if pol:
            crit["politica_id"] = pol["id"]
            crit["politica_nombre"] = pol["nombre"]

        desde, hasta, _ = self._parse_fechas(texto)
        crit["fecha_desde"] = desde
        crit["fecha_hasta"] = hasta

        self._finalizar(crit)
        return crit

    # ---------- helpers de matching ----------

    def _match_departamento(self, texto: str, catalogos: Dict[str, Any]) -> Optional[str]:
        tn = _norm(texto)
        for nombre in catalogos["departamentos"]:
            if _norm(nombre) in tn:
                return nombre
        # match por palabra clave del nombre (p.ej. "técnico" -> "Tecnico")
        for nombre in catalogos["departamentos"]:
            for palabra in _norm(nombre).split():
                if len(palabra) >= 5 and re.search(rf"\b{re.escape(palabra)}", tn):
                    return nombre
        return None

    def _match_funcionario(self, texto: str, catalogos: Dict[str, Any]) -> Optional[str]:
        tn = _norm(texto)
        for f in catalogos["funcionarios"]:
            if f.get("username") and _norm(f["username"]) in tn:
                return f["username"]
            if f.get("nombre") and len(_norm(f["nombre"])) >= 4 and _norm(f["nombre"]) in tn:
                return f["username"]
        return None

    def _match_politica(self, texto: str, catalogos: Dict[str, Any]) -> Optional[Dict[str, str]]:
        tn = _norm(texto)
        mejor = None
        for p in catalogos["politicas"]:
            if not p["nombre"]:
                continue
            if _norm(p["nombre"]) in tn:
                return p
            # coincidencia parcial por palabras significativas del nombre
            palabras = [w for w in _norm(p["nombre"]).split() if len(w) >= 5]
            if palabras and all(w in tn for w in palabras):
                mejor = p
        return mejor

    # ---------- fechas ----------

    def _a_fecha(self, v: Any) -> Optional[datetime]:
        if not v:
            return None
        if isinstance(v, datetime):
            return v
        try:
            return datetime.fromisoformat(str(v).replace("Z", "").split(".")[0])
        except Exception:
            return None

    def _parse_fechas(self, texto: str) -> Tuple[Optional[datetime], Optional[datetime], Optional[str]]:
        tn = _norm(texto)
        ahora = datetime.utcnow()
        anio = ahora.year
        m = re.search(r"\bde\s+(\d{4})\b", tn)
        if m:
            anio = int(m.group(1))

        def fecha(a, mm, d, fin=False):
            try:
                return datetime(a, mm, d, 23, 59, 59) if fin else datetime(a, mm, d)
            except ValueError:
                return None

        m = re.search(r"entre\s+(?:el\s+)?(\d{1,2})\s+y\s+(?:el\s+)?(\d{1,2})\s+de\s+(\w+)", tn)
        if m and m.group(3) in MESES:
            mm = MESES[m.group(3)]
            ini, fin = fecha(anio, mm, int(m.group(1))), fecha(anio, mm, int(m.group(2)), True)
            if ini and fin:
                return ini, fin, f"del {m.group(1)} al {m.group(2)} de {m.group(3)} {anio}"

        m = re.search(r"del\s+(\d{1,2})\s+de\s+(\w+)\s+al\s+(\d{1,2})\s+de\s+(\w+)", tn)
        if m and m.group(2) in MESES and m.group(4) in MESES:
            ini = fecha(anio, MESES[m.group(2)], int(m.group(1)))
            fin = fecha(anio, MESES[m.group(4)], int(m.group(3)), True)
            if ini and fin:
                return ini, fin, "rango"

        if "hoy" in tn:
            return datetime(ahora.year, ahora.month, ahora.day), ahora, "hoy"
        if "ayer" in tn:
            d = ahora - timedelta(days=1)
            return datetime(d.year, d.month, d.day), datetime(d.year, d.month, d.day, 23, 59, 59), "ayer"
        if "esta semana" in tn:
            ini = ahora - timedelta(days=ahora.weekday())
            return datetime(ini.year, ini.month, ini.day), ahora, "esta semana"
        if "este mes" in tn:
            return datetime(ahora.year, ahora.month, 1), ahora, "este mes"
        if "este ano" in tn:
            return datetime(ahora.year, 1, 1), ahora, "este año"
        m = re.search(r"ultim[oa]s?\s+(\d{1,3})\s+dias", tn)
        if m:
            n = int(m.group(1))
            return ahora - timedelta(days=n), ahora, f"últimos {n} días"

        m = re.search(r"\b(\d{1,2})\s+de\s+(\w+)", tn)
        if m and m.group(2) in MESES:
            ini = fecha(anio, MESES[m.group(2)], int(m.group(1)))
            fin = fecha(anio, MESES[m.group(2)], int(m.group(1)), True)
            if ini and fin:
                return ini, fin, f"{m.group(1)} de {m.group(2)}"

        return None, None, None

    # ---------- criterio ----------

    def _criterio_vacio(self, fuente: str) -> Dict[str, Any]:
        return {
            "estado": None, "departamento": None, "prioridad": None,
            "funcionario": None, "politica_id": None, "politica_nombre": None,
            "riesgo": None, "fecha_desde": None, "fecha_hasta": None,
            "fuente": fuente, "_tiene_filtros": False, "filtros": [],
        }

    def _finalizar(self, crit: Dict[str, Any]) -> None:
        filtros = []
        if crit["estado"]:
            filtros.append(f"estado = {crit['estado']}")
        if crit["departamento"]:
            filtros.append(f"departamento = {crit['departamento']}")
        if crit["prioridad"]:
            filtros.append(f"prioridad = {crit['prioridad']}")
        if crit["funcionario"]:
            filtros.append(f"funcionario = {crit['funcionario']}")
        if crit["politica_nombre"]:
            filtros.append(f"política = {crit['politica_nombre']}")
        if crit["riesgo"]:
            filtros.append(f"riesgo = {crit['riesgo']}")
        if crit["fecha_desde"] or crit["fecha_hasta"]:
            d = crit["fecha_desde"].date().isoformat() if crit["fecha_desde"] else "…"
            h = crit["fecha_hasta"].date().isoformat() if crit["fecha_hasta"] else "…"
            filtros.append(f"fechas {d} → {h}")
        crit["filtros"] = filtros
        crit["_tiene_filtros"] = len(filtros) > 0

    # ---------- ejecución ----------

    async def consultar(self, texto: str) -> Dict[str, Any]:
        texto = (texto or "").strip()
        if not texto:
            raise ValueError("La consulta no puede estar vacía.")

        crit = await self.interpretar(texto)

        # Construcción de la consulta SEGURA (sólo campos whitelisted)
        query: Dict[str, Any] = {}
        if crit["estado"]:
            query["estado"] = crit["estado"]
        if crit["departamento"]:
            query["departamento"] = crit["departamento"]
        if crit["prioridad"]:
            query["prioridad"] = crit["prioridad"]
        if crit["funcionario"]:
            query["usuario_asignado"] = crit["funcionario"]
        if crit["politica_id"]:
            query["politica_id"] = crit["politica_id"]
        if crit["fecha_desde"] or crit["fecha_hasta"]:
            rango: Dict[str, Any] = {}
            if crit["fecha_desde"]:
                rango["$gte"] = crit["fecha_desde"]
            if crit["fecha_hasta"]:
                rango["$lte"] = crit["fecha_hasta"]
            query["fecha_creacion"] = rango

        ambiguo = not crit["_tiene_filtros"]
        mensaje = None
        if ambiguo:
            mensaje = ("No identifiqué filtros específicos (estado, departamento, fechas, "
                       "prioridad, funcionario, política o riesgo). Mostrando los trámites más recientes.")

        cursor = self.tramites.find(query).sort("fecha_creacion", -1).limit(self.LIMITE)
        docs = await cursor.to_list(length=self.LIMITE)

        # Enriquecer con riesgo (ML) y, si se pidió, filtrar por nivel
        ml = MLService(self.db)
        riesgos = await ml.riesgo_demora()
        mapa_riesgo = {r["tramite_id"]: r["nivel"] for r in riesgos}

        pol_nombre = {p["id"]: p["nombre"] for p in (await self._catalogos())["politicas"]}

        filas = []
        for d in docs:
            rid = str(d["_id"])
            nivel = mapa_riesgo.get(rid)
            if crit["riesgo"] and nivel != crit["riesgo"]:
                continue
            filas.append({
                "id": rid,
                "referencia": d.get("referencia"),
                "cliente": d.get("cliente"),
                "asunto": d.get("asunto"),
                "departamento": d.get("departamento"),
                "estado": d.get("estado"),
                "prioridad": d.get("prioridad"),
                "funcionario": d.get("usuario_asignado"),
                "politica": pol_nombre.get(d.get("politica_id")) if d.get("politica_id") else None,
                "riesgo": nivel,
                "fecha_creacion": d.get("fecha_creacion"),
            })

        return {
            "texto": texto,
            "fuente": crit["fuente"],
            "ambiguo": ambiguo,
            "mensaje": mensaje,
            "criterio": {k: v for k, v in crit.items() if not k.startswith("_")},
            "filtros_aplicados": crit["filtros"],
            "total": len(filas),
            "resultados": filas,
            "generado": datetime.utcnow(),
        }
