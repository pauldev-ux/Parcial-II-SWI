"""Servicio de monitoreo inteligente (ML) del dashboard.

Provee análisis predictivo sobre los trámites en curso:
  1. Riesgo de demora (bajo / medio / alto) por trámite activo.
  2. Recomendaciones de prioridad (qué atender primero).
  3. Detección de anomalías (tiempos fuera de lo normal y acumulaciones).

DISEÑO ML
---------
El "modelo" está desacoplado en la clase ModeloRiesgo: hoy usa una heurística
transparente (ModeloRiesgoHeuristico) que NO requiere TensorFlow ni dependencias
pesadas, pero la extracción de features (`_features`) ya entrega un vector
estable, listo para entrenar un modelo real más adelante.

DÓNDE ENTRA TENSORFLOW
----------------------
Ver ModeloRiesgoTensorFlow (comentada al final): basta implementar `predecir`
cargando un modelo Keras entrenado con el MISMO vector de features (ORDEN_FEATURES)
y cambiar la instancia en MLService.__init__. Nada más cambia.

MICROSERVICIO
-------------
Este servicio sólo depende de la colección `tramites`. Para convertirlo en un
microservicio FastAPI aparte, basta moverlo con su propio acceso a Mongo; el
frontend sólo cambiaría la URL base.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional


# Orden canónico de features (para un futuro modelo entrenado / TensorFlow).
ORDEN_FEATURES = [
    "espera_nodo_min",
    "tiempo_total_min",
    "ratio_vs_esperado",
    "prioridad_peso",
    "carga_departamento",
    "pasos_completados",
]


class ModeloRiesgo:
    """Contrato del modelo de riesgo. Devuelve un score 0..1."""
    NOMBRE = "base"

    def predecir(self, features: Dict[str, float]) -> float:
        raise NotImplementedError


class ModeloRiesgoHeuristico(ModeloRiesgo):
    """Modelo inicial basado en reglas, sin dependencias externas.

    Combina la espera relativa al tiempo esperado, la prioridad y la carga
    del departamento. Es justificable y reemplazable por un modelo entrenado.
    """
    NOMBRE = "heuristico-v1"

    def predecir(self, f: Dict[str, float]) -> float:
        ratio = f.get("ratio_vs_esperado", 0.0)
        prioridad = f.get("prioridad_peso", 0.4)
        carga = f.get("carga_departamento", 0.0)
        tiempo_total = f.get("tiempo_total_min", 0.0)
        umbral_total = f.get("umbral_total_min", 1440.0) or 1440.0

        score = (
            0.50 * min(ratio / 1.5, 1.0)              # espera relativa a lo esperado
            + 0.20 * prioridad                         # prioridad del trámite
            + 0.20 * min(carga / 8.0, 1.0)             # carga del departamento
            + 0.10 * min(tiempo_total / (umbral_total * 2), 1.0)  # antigüedad total
        )
        return max(0.0, min(1.0, score))


class MLService:
    UMBRALES_MIN: Dict[str, int] = {
        "urgente": 60, "alta": 240, "normal": 1440, "baja": 2880,
    }
    PESO_PRIORIDAD: Dict[str, float] = {
        "urgente": 1.0, "alta": 0.7, "normal": 0.4, "baja": 0.2,
    }
    ESTADOS_FINALES = ("completado", "rechazado")
    UMBRAL_CARGA = 5  # trámites activos en un depto que se consideran acumulación

    def __init__(self, db):
        self.tramites = db["tramites"]
        # Punto de cambio a TensorFlow: sustituir por ModeloRiesgoTensorFlow(ruta).
        self.modelo: ModeloRiesgo = ModeloRiesgoHeuristico()

    # ---------- utilidades ----------

    async def _todos(self) -> List[Dict[str, Any]]:
        return await self.tramites.find({}).to_list(length=None)

    @staticmethod
    def _minutos(inicio: Optional[datetime], fin: datetime) -> float:
        if not inicio:
            return 0.0
        return round((fin - inicio).total_seconds() / 60, 2)

    def _activos(self, tramites: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [t for t in tramites if t.get("estado") not in self.ESTADOS_FINALES]

    def _duraciones_por_dep(self, tramites: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
        """Promedio y desviación de duración de pasos cerrados por departamento."""
        datos: Dict[str, List[float]] = {}
        for t in tramites:
            for h in (t.get("historial") or []):
                dur = h.get("duracion_minutos")
                if dur is None:
                    continue
                datos.setdefault(h.get("departamento") or "Sin departamento", []).append(dur)
        resultado: Dict[str, Dict[str, float]] = {}
        for dep, valores in datos.items():
            n = len(valores)
            prom = sum(valores) / n if n else 0.0
            var = sum((v - prom) ** 2 for v in valores) / n if n else 0.0
            resultado[dep] = {"promedio": round(prom, 2), "std": round(var ** 0.5, 2), "n": n}
        return resultado

    def _carga_por_dep(self, activos: List[Dict[str, Any]]) -> Dict[str, int]:
        carga: Dict[str, int] = {}
        for t in activos:
            dep = t.get("departamento") or "Sin departamento"
            carga[dep] = carga.get(dep, 0) + 1
        return carga

    def _paso_abierto(self, tramite: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        historial = tramite.get("historial") or []
        return next((h for h in reversed(historial) if h.get("fecha_salida") is None), None)

    def _features(self, tramite: Dict[str, Any], ahora: datetime,
                  dur_hist: Dict[str, Dict[str, float]], carga: Dict[str, int]) -> Dict[str, float]:
        dep = tramite.get("departamento") or "Sin departamento"
        prioridad = tramite.get("prioridad", "normal")
        umbral = self.UMBRALES_MIN.get(prioridad, 1440)

        abierto = self._paso_abierto(tramite)
        base = (abierto.get("fecha_entrada") if abierto else None) \
            or tramite.get("fecha_actualizacion") or tramite.get("fecha_creacion")
        espera_nodo = self._minutos(base, ahora)
        tiempo_total = self._minutos(tramite.get("fecha_creacion"), ahora)

        hist = dur_hist.get(dep, {})
        esperado = hist.get("promedio") if hist.get("n", 0) >= 3 else umbral
        esperado = esperado or umbral
        ratio = espera_nodo / esperado if esperado else 0.0
        pasos_completados = len([h for h in (tramite.get("historial") or []) if h.get("fecha_salida")])

        return {
            "espera_nodo_min": espera_nodo,
            "tiempo_total_min": tiempo_total,
            "ratio_vs_esperado": round(ratio, 3),
            "prioridad_peso": self.PESO_PRIORIDAD.get(prioridad, 0.4),
            "carga_departamento": float(carga.get(dep, 0)),
            "pasos_completados": float(pasos_completados),
            # auxiliares (no entran al vector entrenable, ayudan al modelo/heurística)
            "umbral_total_min": float(umbral),
            "esperado_dep_min": float(esperado),
        }

    @staticmethod
    def _nivel(score: float) -> str:
        if score < 0.40:
            return "bajo"
        if score < 0.70:
            return "medio"
        return "alto"

    # ---------- 1) riesgo de demora ----------

    async def riesgo_demora(self) -> List[Dict[str, Any]]:
        tramites = await self._todos()
        activos = self._activos(tramites)
        ahora = datetime.utcnow()
        dur_hist = self._duraciones_por_dep(tramites)
        carga = self._carga_por_dep(activos)

        resultado = []
        for t in activos:
            f = self._features(t, ahora, dur_hist, carga)
            score = self.modelo.predecir(f)
            nivel = self._nivel(score)

            factores = []
            if f["ratio_vs_esperado"] >= 1.2:
                factores.append(
                    f"Lleva {round(f['espera_nodo_min'] / 60, 1)} h en {t.get('departamento')} "
                    f"(≈{round(f['ratio_vs_esperado'], 1)}× lo esperado)"
                )
            if t.get("prioridad") in ("alta", "urgente"):
                factores.append(f"Prioridad {t.get('prioridad')}")
            if f["carga_departamento"] >= self.UMBRAL_CARGA:
                factores.append(f"Departamento con {int(f['carga_departamento'])} trámites activos")
            if not factores:
                factores.append("Dentro de parámetros normales")

            resultado.append({
                "tramite_id": str(t["_id"]),
                "referencia": t.get("referencia"),
                "cliente": t.get("cliente"),
                "departamento": t.get("departamento"),
                "responsable": (self._paso_abierto(t) or {}).get("responsable") or t.get("usuario_asignado"),
                "prioridad": t.get("prioridad"),
                "estado": t.get("estado"),
                "nivel": nivel,
                "score": round(score, 3),
                "espera_nodo_min": f["espera_nodo_min"],
                "factores": factores,
            })

        orden = {"alto": 0, "medio": 1, "bajo": 2}
        resultado.sort(key=lambda r: (orden.get(r["nivel"], 3), -r["score"]))
        return resultado

    # ---------- 2) recomendaciones de prioridad ----------

    async def recomendaciones(self, limite: int = 8) -> List[Dict[str, Any]]:
        riesgos = await self.riesgo_demora()
        tramites = {str(t["_id"]): t for t in await self._todos()}
        ahora = datetime.utcnow()

        recomendaciones = []
        for r in riesgos:
            t = tramites.get(r["tramite_id"], {})
            antiguedad_h = self._minutos(t.get("fecha_creacion"), ahora) / 60
            # Urgencia = riesgo + antigüedad normalizada + prioridad
            urgencia = (
                0.55 * r["score"]
                + 0.25 * min(antiguedad_h / 48, 1.0)
                + 0.20 * self.PESO_PRIORIDAD.get(r["prioridad"], 0.4)
            )
            motivo = []
            if r["nivel"] == "alto":
                motivo.append("riesgo de demora alto")
            if r["prioridad"] in ("alta", "urgente"):
                motivo.append(f"prioridad {r['prioridad']}")
            if antiguedad_h > 24:
                motivo.append(f"{round(antiguedad_h, 1)} h de antigüedad")
            recomendaciones.append({
                **r,
                "urgencia": round(urgencia, 3),
                "motivo": ", ".join(motivo) or "seguimiento normal",
            })

        recomendaciones.sort(key=lambda x: x["urgencia"], reverse=True)
        for i, rec in enumerate(recomendaciones[:limite], start=1):
            rec["posicion"] = i
        return recomendaciones[:limite]

    # ---------- 3) detección de anomalías ----------

    async def anomalias(self) -> List[Dict[str, Any]]:
        tramites = await self._todos()
        activos = self._activos(tramites)
        ahora = datetime.utcnow()
        dur_hist = self._duraciones_por_dep(tramites)
        carga = self._carga_por_dep(activos)
        anomalias: List[Dict[str, Any]] = []

        # 3a) Tiempos fuera de lo normal por trámite
        for t in activos:
            f = self._features(t, ahora, dur_hist, carga)
            dep = t.get("departamento") or "Sin departamento"
            hist = dur_hist.get(dep, {})
            espera = f["espera_nodo_min"]
            if hist.get("n", 0) >= 3:
                limite = max(hist["promedio"] * 2, hist["promedio"] + 2 * hist["std"])
                if espera > limite and limite > 0:
                    anomalias.append({
                        "tipo": "tiempo",
                        "severidad": "alta" if espera > limite * 1.5 else "media",
                        "referencia": t.get("referencia"),
                        "departamento": dep,
                        "mensaje": (
                            f"El trámite {t.get('referencia')} lleva {round(espera / 60, 1)} h en {dep}, "
                            f"muy por encima del promedio histórico ({round(hist['promedio'] / 60, 1)} h)."
                        ),
                    })
            else:
                umbral = f["umbral_total_min"]
                if espera > umbral * 2:
                    anomalias.append({
                        "tipo": "tiempo",
                        "severidad": "media",
                        "referencia": t.get("referencia"),
                        "departamento": dep,
                        "mensaje": (
                            f"El trámite {t.get('referencia')} lleva {round(espera / 60, 1)} h en {dep} "
                            f"(sin histórico suficiente; supera 2× el umbral de su prioridad)."
                        ),
                    })

        # 3b) Acumulación inusual por departamento
        if carga:
            valores = list(carga.values())
            media = sum(valores) / len(valores)
            var = sum((v - media) ** 2 for v in valores) / len(valores)
            std = var ** 0.5
            for dep, n in carga.items():
                if n >= self.UMBRAL_CARGA and (n > media + std or n >= self.UMBRAL_CARGA + 2):
                    anomalias.append({
                        "tipo": "acumulacion",
                        "severidad": "alta" if n >= self.UMBRAL_CARGA + 2 else "media",
                        "departamento": dep,
                        "mensaje": (
                            f"Acumulación inusual en {dep}: {n} trámites activos "
                            f"(promedio por depto ≈ {round(media, 1)})."
                        ),
                    })

        # 3c) Acumulación por responsable
        carga_resp: Dict[str, int] = {}
        for t in activos:
            resp = (self._paso_abierto(t) or {}).get("responsable") or t.get("usuario_asignado")
            if resp:
                carga_resp[resp] = carga_resp.get(resp, 0) + 1
        for resp, n in carga_resp.items():
            if n >= self.UMBRAL_CARGA:
                anomalias.append({
                    "tipo": "responsable",
                    "severidad": "media",
                    "responsable": resp,
                    "mensaje": f"El responsable {resp} tiene {n} trámites activos asignados.",
                })

        orden = {"alta": 0, "media": 1, "baja": 2}
        anomalias.sort(key=lambda a: orden.get(a.get("severidad"), 3))
        return anomalias

    # ---------- resumen para el dashboard ----------

    async def resumen(self) -> Dict[str, Any]:
        riesgos = await self.riesgo_demora()
        recomendaciones = await self.recomendaciones()
        anomalias = await self.anomalias()
        conteo = {"alto": 0, "medio": 0, "bajo": 0}
        for r in riesgos:
            conteo[r["nivel"]] = conteo.get(r["nivel"], 0) + 1
        return {
            "modelo": self.modelo.NOMBRE,
            "generado": datetime.utcnow(),
            "total_activos": len(riesgos),
            "conteo_riesgo": conteo,
            "riesgos": riesgos,
            "recomendaciones": recomendaciones,
            "anomalias": anomalias,
            "total_anomalias": len(anomalias),
        }


# ============================================================================
# MIGRACIÓN A TENSORFLOW (plantilla — descomentar e instalar tensorflow):
#
# class ModeloRiesgoTensorFlow(ModeloRiesgo):
#     NOMBRE = "tensorflow-v1"
#
#     def __init__(self, ruta_modelo: str):
#         import tensorflow as tf
#         self.model = tf.keras.models.load_model(ruta_modelo)
#
#     def predecir(self, f: dict) -> float:
#         import numpy as np
#         vector = np.array([[f[k] for k in ORDEN_FEATURES]], dtype="float32")
#         return float(self.model.predict(vector, verbose=0)[0][0])
#
# Para usarlo: en MLService.__init__ ->
#     self.modelo = ModeloRiesgoTensorFlow("modelos/riesgo_demora.keras")
#
# Entrenamiento (offline, script aparte): construir el dataset con _features()
# sobre trámites históricos, etiquetar con "se demoró/no se demoró" (p.ej. si el
# tiempo real superó el umbral), y entrenar un clasificador binario Keras cuya
# salida sigmoide es el score de riesgo. El vector de entrada es ORDEN_FEATURES.
# ============================================================================
