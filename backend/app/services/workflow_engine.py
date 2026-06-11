"""Motor de workflow: interpreta el grafo de una política de negocio.

A diferencia del enrutamiento lineal por `ruta_departamentos`, este motor
recorre el diagrama de actividades (nodos + conexiones) y soporta los cuatro
tipos de flujo exigidos:

  - Secuencial (lineal): se sigue la única transición saliente.
  - Alternativo (condicional): un nodo 'decision' evalúa las guardas de sus
    transiciones y toma la rama que se cumple (o la rama por defecto).
  - Paralelo: un nodo 'fork' activa TODAS sus ramas a la vez; un 'join' espera
    a que todas sus ramas predecesoras terminen antes de continuar.
  - Iterativo: una transición de retorno reactiva una actividad anterior
    (el bucle termina cuando una decisión deja de tomar la arista de retorno).

Los nodos de "control" (inicio/decision/fork/join/merge) se resuelven solos al
ser alcanzados; sólo las 'actividad' quedan activas esperando que un funcionario
las complete. La evaluación de guardas es segura (sin eval de código).
"""
import re
from typing import Any, Dict, List, Optional, Tuple

CONTROL = ("inicio", "decision", "fork", "join", "merge")


class WorkflowEngine:
    def __init__(self, nodos: List[Dict[str, Any]], conexiones: List[Dict[str, Any]]):
        self.nodos: Dict[str, Dict[str, Any]] = {n["id"]: n for n in (nodos or [])}
        self.salientes: Dict[str, List[Dict[str, Any]]] = {}
        self.predecesores: Dict[str, List[str]] = {}
        for c in (conexiones or []):
            self.salientes.setdefault(c["nodo_origen"], []).append(c)
            self.predecesores.setdefault(c["nodo_destino"], []).append(c["nodo_origen"])

    def tipo(self, nid: str) -> Optional[str]:
        return (self.nodos.get(nid) or {}).get("tipo_nodo")

    # ---------- API pública ----------

    def iniciar(self) -> Tuple[List[str], List[str], List[str]]:
        """Estado inicial: activa las actividades alcanzables desde el inicio."""
        activos: List[str] = []
        completados: List[str] = []
        finalizados: List[str] = []

        inicios = [nid for nid, n in self.nodos.items() if n.get("tipo_nodo") == "inicio"]
        if not inicios:
            # Sin nodo inicio explícito: nodos sin predecesores.
            inicios = [nid for nid in self.nodos if nid not in self.predecesores]

        for nid in inicios:
            self._entrar(nid, {}, activos, completados, finalizados, set())
        return activos, completados, finalizados

    def completar(
        self,
        nodo_id: str,
        contexto: Dict[str, Any],
        activos: List[str],
        completados: List[str],
        finalizados: List[str],
    ) -> Tuple[List[str], List[str], List[str]]:
        """Completa una actividad y avanza el flujo a sus sucesores."""
        if nodo_id in activos:
            activos.remove(nodo_id)
        if nodo_id not in completados:
            completados.append(nodo_id)

        for destino in self._destinos(nodo_id, contexto):
            self._entrar(destino, contexto, activos, completados, finalizados, set())
        return activos, completados, finalizados

    # ---------- recorrido del grafo ----------

    def _entrar(
        self,
        nid: str,
        contexto: Dict[str, Any],
        activos: List[str],
        completados: List[str],
        finalizados: List[str],
        visitados: set,
    ) -> None:
        if nid in visitados or nid not in self.nodos:
            return
        visitados.add(nid)
        t = self.tipo(nid)

        if t == "actividad":
            # Re-entrada (flujo iterativo): si ya estaba completada, se reactiva.
            if nid in completados:
                completados.remove(nid)
            if nid not in activos:
                activos.append(nid)
            return

        if t == "fin":
            if nid not in finalizados:
                finalizados.append(nid)
            return

        if t == "join":
            preds = self.predecesores.get(nid, [])
            # Sincronización: sólo avanza cuando todas las ramas llegaron.
            if preds and not all(p in completados for p in preds):
                return  # espera a las ramas que faltan
            if nid not in completados:
                completados.append(nid)
            for destino in self._destinos(nid, contexto):
                self._entrar(destino, contexto, activos, completados, finalizados, visitados)
            return

        # inicio / decision / fork / merge -> control: se resuelven y propagan
        if nid not in completados:
            completados.append(nid)
        for destino in self._destinos(nid, contexto):
            self._entrar(destino, contexto, activos, completados, finalizados, visitados)

    def _destinos(self, nodo_id: str, contexto: Dict[str, Any]) -> List[str]:
        edges = self.salientes.get(nodo_id, [])
        if not edges:
            return []
        t = self.tipo(nodo_id)

        if t == "fork":
            # Paralelo: todas las ramas.
            return [e["nodo_destino"] for e in edges]

        # Decisión, o cualquier nodo con varias salidas con guarda -> alternativo.
        con_guarda = [e for e in edges if (e.get("condicion") or "").strip()]
        if t == "decision" or (len(edges) > 1 and con_guarda):
            elegido = self._elegir(edges, contexto)
            return [elegido] if elegido else []

        # Lineal: una sola transición.
        return [edges[0]["nodo_destino"]]

    # ---------- evaluación de guardas (segura) ----------

    def _elegir(self, edges: List[Dict[str, Any]], contexto: Dict[str, Any]) -> Optional[str]:
        # 1) primera arista cuya condición se cumple
        for e in edges:
            cond = (e.get("condicion") or "").strip()
            if cond and self._cumple(cond, contexto):
                return e["nodo_destino"]
        # 2) arista por defecto (sin condición = "else")
        for e in edges:
            if not (e.get("condicion") or "").strip():
                return e["nodo_destino"]
        # 3) primera como último recurso
        return edges[0]["nodo_destino"]

    def _cumple(self, cond: str, contexto: Dict[str, Any]) -> bool:
        # Patrón "campo OP valor" (==, !=, >, <, >=, <=)
        m = re.match(r"^\s*([\w.]+)\s*(==|!=|>=|<=|>|<)\s*(.+?)\s*$", cond)
        if m:
            campo, op, valor = m.group(1), m.group(2), m.group(3).strip().strip("\"'")
            return self._comparar(contexto.get(campo), op, valor)
        # Etiqueta de rama: el contexto trae la opción elegida.
        for clave in ("opcion", "rama", "decision"):
            if str(contexto.get(clave, "")).strip().lower() == cond.lower():
                return True
        # La condición es el nombre de un campo booleano/verdadero del contexto.
        return bool(contexto.get(cond))

    def _comparar(self, izquierda: Any, op: str, valor: str) -> bool:
        num_der = self._a_numero(valor)
        if num_der is not None:
            # La guarda compara contra un número.
            num_izq = self._a_numero(izquierda)
            if num_izq is None:
                # Campo ausente o no numérico: sólo "!=" puede ser verdadero.
                return op == "!="
            izq, der = num_izq, num_der
        else:
            if izquierda is None:
                # Campo ausente frente a texto: sólo "!=" es verdadero.
                return op == "!="
            izq, der = str(izquierda).strip().lower(), valor.strip().lower()
        try:
            if op == "==":
                return izq == der
            if op == "!=":
                return izq != der
            if op == ">":
                return izq > der
            if op == "<":
                return izq < der
            if op == ">=":
                return izq >= der
            if op == "<=":
                return izq <= der
        except TypeError:
            return False
        return False

    @staticmethod
    def _a_numero(valor: Any) -> Optional[float]:
        try:
            return float(valor)
        except (TypeError, ValueError):
            return None
