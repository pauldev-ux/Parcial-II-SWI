from typing import Dict, Any, List, Optional
from datetime import datetime


class MetricasService:
    """Servicio de métricas para identificar cuellos de botella y generar alertas.

    Se apoya en el historial de pasos registrado por TramiteService
    (entrada/salida por departamento y duraciones).
    """

    # Umbrales de retraso (en minutos) según prioridad del trámite
    UMBRALES_RETRASO_MIN: Dict[str, int] = {
        "urgente": 60,       # 1 h
        "alta": 240,         # 4 h
        "normal": 1440,      # 24 h
        "baja": 2880         # 48 h
    }

    # Cantidad de trámites activos en un departamento que se considera sobrecarga
    UMBRAL_SOBRECARGA = 5

    ESTADOS_FINALES = ("completado", "rechazado")

    def __init__(self, db):
        self.db = db
        self.tramites = db["tramites"]

    async def _todos_los_tramites(self) -> List[Dict[str, Any]]:
        return await self.tramites.find({}).to_list(length=None)

    def _minutos_entre(self, inicio: Optional[datetime], fin: datetime) -> Optional[float]:
        if not inicio:
            return None
        return round((fin - inicio).total_seconds() / 60, 2)

    async def tiempos_por_actividad(self) -> List[Dict[str, Any]]:
        """Tiempo promedio/máximo de permanencia por departamento (pasos cerrados)."""
        tramites = await self._todos_los_tramites()
        acumulado: Dict[str, Dict[str, float]] = {}

        for t in tramites:
            for h in (t.get("historial") or []):
                dur = h.get("duracion_minutos")
                if dur is None:
                    continue
                dep = h.get("departamento") or "Sin departamento"
                a = acumulado.setdefault(dep, {"total": 0.0, "count": 0, "max": 0.0})
                a["total"] += dur
                a["count"] += 1
                a["max"] = max(a["max"], dur)

        resultado = []
        for dep, a in acumulado.items():
            promedio = a["total"] / a["count"] if a["count"] else 0
            resultado.append({
                "departamento": dep,
                "tiempo_promedio_minutos": round(promedio, 2),
                "tiempo_maximo_minutos": round(a["max"], 2),
                "pasos_completados": int(a["count"])
            })

        resultado.sort(key=lambda r: r["tiempo_promedio_minutos"], reverse=True)
        return resultado

    async def cuellos_botella(self) -> List[Dict[str, Any]]:
        """Detecta dónde se acumulan procesos combinando carga y tiempo de espera."""
        tramites = await self._todos_los_tramites()
        ahora = datetime.utcnow()
        carga: Dict[str, Dict[str, float]] = {}

        for t in tramites:
            if t.get("estado") in self.ESTADOS_FINALES:
                continue
            dep = t.get("departamento") or "Sin departamento"

            historial = t.get("historial") or []
            abierta = next((h for h in reversed(historial) if h.get("fecha_salida") is None), None)
            if abierta and abierta.get("fecha_entrada"):
                espera = self._minutos_entre(abierta["fecha_entrada"], ahora) or 0
            else:
                base = t.get("fecha_actualizacion") or t.get("fecha_creacion")
                espera = self._minutos_entre(base, ahora) or 0

            c = carga.setdefault(dep, {"activos": 0, "espera_total": 0.0, "espera_max": 0.0})
            c["activos"] += 1
            c["espera_total"] += espera
            c["espera_max"] = max(c["espera_max"], espera)

        tiempos = {x["departamento"]: x for x in await self.tiempos_por_actividad()}

        resultado = []
        for dep, c in carga.items():
            activos = int(c["activos"])
            espera_prom = c["espera_total"] / activos if activos else 0
            resultado.append({
                "departamento": dep,
                "tramites_activos": activos,
                "espera_promedio_minutos": round(espera_prom, 2),
                "espera_maxima_minutos": round(c["espera_max"], 2),
                "tiempo_proceso_promedio_minutos": tiempos.get(dep, {}).get("tiempo_promedio_minutos", 0),
                # Índice de cuello de botella: a más carga y más espera, mayor el índice
                "indice_cuello": round(activos * espera_prom, 2)
            })

        resultado.sort(key=lambda r: r["indice_cuello"], reverse=True)
        return resultado

    async def alertas(self) -> List[Dict[str, Any]]:
        """Genera alertas por retraso (SLA por prioridad) y por sobrecarga de departamento."""
        tramites = await self._todos_los_tramites()
        ahora = datetime.utcnow()
        alertas: List[Dict[str, Any]] = []
        carga: Dict[str, int] = {}

        for t in tramites:
            if t.get("estado") in self.ESTADOS_FINALES:
                continue
            dep = t.get("departamento") or "Sin departamento"
            carga[dep] = carga.get(dep, 0) + 1

            historial = t.get("historial") or []
            abierta = next((h for h in reversed(historial) if h.get("fecha_salida") is None), None)
            base = (abierta.get("fecha_entrada") if abierta else None) \
                or t.get("fecha_actualizacion") or t.get("fecha_creacion")

            minutos = self._minutos_entre(base, ahora)
            if minutos is None:
                continue

            prioridad = t.get("prioridad", "normal")
            umbral = self.UMBRALES_RETRASO_MIN.get(prioridad, 1440)
            if minutos > umbral:
                alertas.append({
                    "tipo": "retraso",
                    "nivel": "alta" if minutos > umbral * 2 else "media",
                    "referencia": t.get("referencia"),
                    "departamento": dep,
                    "prioridad": prioridad,
                    "minutos": round(minutos, 2),
                    "umbral_minutos": umbral,
                    "mensaje": (
                        f"El trámite {t.get('referencia')} lleva {round(minutos / 60, 1)} h "
                        f"en {dep} (umbral {round(umbral / 60, 1)} h para prioridad {prioridad})."
                    )
                })

        for dep, n in carga.items():
            if n > self.UMBRAL_SOBRECARGA:
                alertas.append({
                    "tipo": "sobrecarga",
                    "nivel": "alta",
                    "departamento": dep,
                    "tramites_activos": n,
                    "umbral": self.UMBRAL_SOBRECARGA,
                    "mensaje": f"El departamento {dep} tiene {n} trámites activos (posible sobrecarga)."
                })

        orden = {"alta": 0, "media": 1, "baja": 2}
        alertas.sort(key=lambda a: orden.get(a.get("nivel"), 3))
        return alertas

    async def resumen(self) -> Dict[str, Any]:
        """Resumen agregado para el panel de métricas."""
        tiempos = await self.tiempos_por_actividad()
        cuellos = await self.cuellos_botella()
        alertas = await self.alertas()
        return {
            "tiempos_actividad": tiempos,
            "cuellos_botella": cuellos,
            "alertas": alertas,
            "total_alertas": len(alertas),
            "principal_cuello": cuellos[0] if cuellos else None
        }
