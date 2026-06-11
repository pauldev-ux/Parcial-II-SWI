"""Servicio de instancias de workflow.

Persiste el estado de ejecución de una política (qué actividades están
activas, cuáles se completaron y cuáles finalizaron) y delega el recorrido
del grafo en WorkflowEngine.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from bson.objectid import ObjectId

from app.services.workflow_engine import WorkflowEngine

COLECCION_INSTANCIAS = "workflow_instancias"


class WorkflowService:
    def __init__(self, db):
        self.db = db
        self.instancias = db[COLECCION_INSTANCIAS]
        self.politicas = db["politicas_negocio"]

    # ---------- helpers ----------

    async def _obtener_politica(self, politica_id: str) -> Optional[Dict[str, Any]]:
        try:
            return await self.politicas.find_one({"_id": ObjectId(politica_id)})
        except Exception:
            return None

    def _detallar(self, politica: Dict[str, Any], ids: List[str]) -> List[Dict[str, Any]]:
        indexados = {n["id"]: n for n in (politica.get("nodos") or [])}
        detalle = []
        for nid in ids:
            n = indexados.get(nid, {})
            detalle.append({
                "id": nid,
                "nombre": n.get("nombre", nid),
                "departamento": n.get("departamento", ""),
                "tipo_nodo": n.get("tipo_nodo", ""),
                "formulario_id": n.get("formulario_id"),
            })
        return detalle

    def serializar(self, inst: Dict[str, Any], politica: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        base = {
            "id": str(inst["_id"]),
            "politica_id": inst.get("politica_id"),
            "tramite_id": inst.get("tramite_id"),
            "estado": inst.get("estado", "en_curso"),
            "activos": inst.get("activos", []),
            "completados": inst.get("completados", []),
            "finalizados": inst.get("finalizados", []),
            "contexto": inst.get("contexto", {}),
            "fecha_inicio": inst.get("fecha_inicio"),
            "fecha_actualizacion": inst.get("fecha_actualizacion"),
        }
        if politica:
            base["activos_detalle"] = self._detallar(politica, base["activos"])
            base["politica_nombre"] = politica.get("nombre")
        return base

    @staticmethod
    def _estado_global(activos: List[str], finalizados: List[str]) -> str:
        if not activos:
            return "finalizado" if finalizados else "completado"
        return "en_curso"

    # ---------- operaciones ----------

    async def iniciar(self, politica_id: str, tramite_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        politica = await self._obtener_politica(politica_id)
        if not politica:
            return None

        engine = WorkflowEngine(politica.get("nodos"), politica.get("conexiones"))
        activos, completados, finalizados = engine.iniciar()
        ahora = datetime.utcnow()

        inst = {
            "politica_id": politica_id,
            "tramite_id": tramite_id,
            "estado": self._estado_global(activos, finalizados),
            "activos": activos,
            "completados": completados,
            "finalizados": finalizados,
            "contexto": {},
            "fecha_inicio": ahora,
            "fecha_actualizacion": ahora,
        }
        res = await self.instancias.insert_one(inst)
        inst["_id"] = res.inserted_id
        return self.serializar(inst, politica)

    async def obtener(self, instancia_id: str, con_detalle: bool = True) -> Optional[Dict[str, Any]]:
        try:
            inst = await self.instancias.find_one({"_id": ObjectId(instancia_id)})
        except Exception:
            return None
        if not inst:
            return None
        politica = await self._obtener_politica(inst["politica_id"]) if con_detalle else None
        return self.serializar(inst, politica)

    async def completar(
        self, instancia_id: str, nodo_id: str, datos: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        try:
            inst = await self.instancias.find_one({"_id": ObjectId(instancia_id)})
        except Exception:
            return None
        if not inst:
            return None

        politica = await self._obtener_politica(inst["politica_id"])
        if not politica:
            return None

        if nodo_id not in inst.get("activos", []):
            raise ValueError("El nodo no está activo en esta instancia")

        contexto = {**(inst.get("contexto") or {}), **(datos or {})}
        engine = WorkflowEngine(politica.get("nodos"), politica.get("conexiones"))
        activos, completados, finalizados = engine.completar(
            nodo_id,
            contexto,
            list(inst.get("activos", [])),
            list(inst.get("completados", [])),
            list(inst.get("finalizados", [])),
        )
        ahora = datetime.utcnow()
        cambios = {
            "activos": activos,
            "completados": completados,
            "finalizados": finalizados,
            "contexto": contexto,
            "estado": self._estado_global(activos, finalizados),
            "fecha_actualizacion": ahora,
        }
        actualizado = await self.instancias.find_one_and_update(
            {"_id": inst["_id"]},
            {"$set": cambios},
            return_document=True,
        )
        return self.serializar(actualizado, politica)

    async def listar(
        self, tramite_id: Optional[str] = None, politica_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        query: Dict[str, Any] = {}
        if tramite_id:
            query["tramite_id"] = tramite_id
        if politica_id:
            query["politica_id"] = politica_id
        cursor = self.instancias.find(query).sort("fecha_inicio", -1)
        docs = await cursor.to_list(length=None)
        return [self.serializar(d) for d in docs]
