from typing import List, Optional, Dict, Any
from bson.objectid import ObjectId
from datetime import datetime

class TramiteService:
    """Servicio para gestionar trámites"""
    
    def __init__(self, db):
        self.db = db
        self.collection = db["tramites"]
    
    async def crear_tramite(
        self,
        referencia: str,
        cliente: str,
        asunto: str,
        departamento: Optional[str] = None,
        ruta_departamentos: Optional[List[str]] = None,
        prioridad: str = "normal",
        usuario_asignado: Optional[str] = None,
        politica_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Crear un nuevo trámite"""
        # Verificar que la referencia no exista
        existe = await self.collection.find_one({"referencia": referencia})
        if existe:
            raise ValueError(f"El trámite con referencia '{referencia}' ya existe")
        
        flujo = ruta_departamentos or ([] if not departamento else [departamento])
        departamento_actual = flujo[0] if flujo else departamento

        ahora = datetime.utcnow()

        # Historial de pasos para medir tiempos por actividad/departamento.
        # Se abre el primer paso al crear el trámite.
        historial = []
        if departamento_actual:
            historial.append({
                "departamento": departamento_actual,
                "responsable": usuario_asignado,
                "estado_entrada": "solicitado",
                "estado_salida": None,
                "fecha_entrada": ahora,
                "fecha_salida": None,
                "duracion_minutos": None
            })

        tramite = {
            "referencia": referencia,
            "cliente": cliente,
            "asunto": asunto,
            "departamento": departamento_actual,
            "ruta_departamentos": flujo,
            "estado": "solicitado",
            "prioridad": prioridad,
            "usuario_asignado": usuario_asignado,
            "politica_id": politica_id,
            "fecha_creacion": ahora,
            "fecha_actualizacion": None,
            "fecha_completado": None,
            "tiempo_total_minutos": None,
            "historial": historial
        }

        resultado = await self.collection.insert_one(tramite)
        tramite["_id"] = resultado.inserted_id
        return tramite
    
    async def obtener_tramite_por_id(self, tramite_id: str) -> Optional[Dict[str, Any]]:
        """Obtener un trámite por ID"""
        try:
            return await self.collection.find_one({"_id": ObjectId(tramite_id)})
        except:
            return None
    
    async def obtener_tramite_por_referencia(self, referencia: str) -> Optional[Dict[str, Any]]:
        """Obtener un trámite por referencia"""
        return await self.collection.find_one({"referencia": referencia})
    
    async def listar_tramites(self, estado: Optional[str] = None, departamento: Optional[str] = None) -> List[Dict[str, Any]]:
        """Listar trámites con filtros opcionales"""
        query = {}
        if estado:
            query["estado"] = estado
        if departamento:
            query["departamento"] = departamento
        
        cursor = self.collection.find(query).sort("fecha_creacion", -1)
        return await cursor.to_list(length=None)
    
    async def actualizar_tramite(
        self,
        tramite_id: str,
        datos: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Actualizar un trámite"""
        try:
            # Verificar si se intenta cambiar la referencia a una que ya existe
            if "referencia" in datos and datos["referencia"]:
                existe = await self.collection.find_one({
                    "referencia": datos["referencia"],
                    "_id": {"$ne": ObjectId(tramite_id)}
                })
                if existe:
                    raise ValueError(f"La referencia '{datos['referencia']}' ya está en uso")
            
            # Agregar fecha de actualización
            datos["fecha_actualizacion"] = datetime.utcnow()
            
            resultado = await self.collection.find_one_and_update(
                {"_id": ObjectId(tramite_id)},
                {"$set": datos},
                return_document=True
            )
            return resultado
        except Exception as e:
            raise e
    
    async def cambiar_estado(
        self,
        tramite_id: str,
        nuevo_estado: str,
        responsable: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Cambiar el estado de un trámite y avanzar por el flujo de departamentos.

        Además registra el historial de pasos (entrada/salida por departamento) y
        las duraciones para poder medir tiempos por actividad y cuellos de botella.
        """
        try:
            tramite = await self.obtener_tramite_por_id(tramite_id)
            if not tramite:
                return None

            flujo = tramite.get("ruta_departamentos") or []
            departamento_actual = tramite.get("departamento")
            ahora = datetime.utcnow()
            cambios: Dict[str, Any] = {"estado": nuevo_estado, "fecha_actualizacion": ahora}

            if nuevo_estado == "aceptado" and flujo:
                if departamento_actual and departamento_actual in flujo:
                    indice = flujo.index(departamento_actual)
                    if indice < len(flujo) - 1:
                        cambios["departamento"] = flujo[indice + 1]
                        cambios["estado"] = "en_proceso"
                    else:
                        cambios["estado"] = "completado"
                elif flujo:
                    cambios["departamento"] = flujo[0]
                    cambios["estado"] = "en_proceso"

            # Si el trámite es observado o rechazado, permanece en el departamento actual
            if nuevo_estado in ["observado", "rechazado"]:
                cambios["departamento"] = departamento_actual

            # Si se marca en_proceso, conservar el departamento actual y avanzar no se aplica
            if nuevo_estado == "en_proceso":
                cambios["departamento"] = departamento_actual

            # ===== Registro de historial / tiempos =====
            estado_final = cambios["estado"]
            nuevo_departamento = cambios.get("departamento", departamento_actual)
            avanza = bool(cambios.get("departamento") and cambios["departamento"] != departamento_actual)
            termina = estado_final in ("completado", "rechazado")

            historial = list(tramite.get("historial") or [])
            # localizar el paso abierto (sin fecha_salida)
            abierta = None
            for h in reversed(historial):
                if h.get("fecha_salida") is None:
                    abierta = h
                    break

            if abierta is not None and (avanza or termina):
                abierta["fecha_salida"] = ahora
                fe = abierta.get("fecha_entrada")
                if fe:
                    abierta["duracion_minutos"] = round((ahora - fe).total_seconds() / 60, 2)
                abierta["estado_salida"] = estado_final
                if responsable:
                    abierta["responsable"] = responsable

            # abrir nuevo paso si el trámite avanzó a otro departamento
            if avanza and nuevo_departamento:
                historial.append({
                    "departamento": nuevo_departamento,
                    "responsable": None,
                    "estado_entrada": "en_proceso",
                    "estado_salida": None,
                    "fecha_entrada": ahora,
                    "fecha_salida": None,
                    "duracion_minutos": None
                })

            cambios["historial"] = historial

            if estado_final == "completado":
                cambios["fecha_completado"] = ahora
                fc = tramite.get("fecha_creacion")
                if fc:
                    cambios["tiempo_total_minutos"] = round((ahora - fc).total_seconds() / 60, 2)

            resultado = await self.collection.find_one_and_update(
                {"_id": ObjectId(tramite_id)},
                {"$set": cambios},
                return_document=True
            )
            return resultado
        except:
            return None
    
    async def eliminar_tramite(self, tramite_id: str) -> bool:
        """Eliminar un trámite"""
        try:
            resultado = await self.collection.delete_one({"_id": ObjectId(tramite_id)})
            return resultado.deleted_count > 0
        except:
            return False
    
    async def listar_por_cliente(self, cliente: str) -> List[Dict[str, Any]]:
        """Listar trámites de un cliente específico"""
        cursor = self.collection.find({"cliente": cliente}).sort("fecha_creacion", -1)
        return await cursor.to_list(length=None)
    
    async def obtener_por_referencia(self, referencia: str) -> Optional[Dict[str, Any]]:
        """Obtener trámite por referencia"""
        return await self.collection.find_one({"referencia": referencia})
    
    async def listar_por_departamento(self, departamento: str) -> List[Dict[str, Any]]:
        """Listar trámites de un departamento específico"""
        cursor = self.collection.find({"departamento": departamento}).sort("fecha_creacion", -1)
        return await cursor.to_list(length=None)
