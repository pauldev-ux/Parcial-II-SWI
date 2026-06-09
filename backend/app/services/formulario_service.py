from typing import List, Optional, Dict, Any
from bson.objectid import ObjectId
from datetime import datetime

class FormularioService:
    """Servicio para gestionar formularios dinámicos"""

    def __init__(self, db):
        self.db = db
        self.collection = db["formularios"]

    async def crear_formulario(
        self,
        nombre: str,
        descripcion: str,
        componentes: List[Dict[str, Any]],
        creado_por: str
    ) -> Dict[str, Any]:
        """Crear un nuevo formulario dinámico"""
        formulario = {
            "nombre": nombre,
            "descripcion": descripcion or "",
            "componentes": componentes or [],
            "creado_por": creado_por,
            "fecha_creacion": datetime.utcnow(),
            "fecha_actualizacion": datetime.utcnow()
        }

        resultado = await self.collection.insert_one(formulario)
        formulario["_id"] = resultado.inserted_id
        return formulario

    async def obtener_formulario(self, formulario_id: str) -> Optional[Dict[str, Any]]:
        """Obtener un formulario por ID"""
        try:
            return await self.collection.find_one({"_id": ObjectId(formulario_id)})
        except:
            return None

    async def listar_formularios(self, creado_por: Optional[str] = None) -> List[Dict[str, Any]]:
        """Listar formularios dinámicos"""
        query = {}
        if creado_por:
            query["creado_por"] = creado_por

        cursor = self.collection.find(query).sort("nombre", 1)
        return await cursor.to_list(length=None)

    async def actualizar_formulario(
        self,
        formulario_id: str,
        datos_actualizar: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Actualizar un formulario dinámico"""
        try:
            datos_actualizar["fecha_actualizacion"] = datetime.utcnow()

            resultado = await self.collection.find_one_and_update(
                {"_id": ObjectId(formulario_id)},
                {"$set": datos_actualizar},
                return_document=True
            )
            return resultado
        except:
            return None

    async def eliminar_formulario(self, formulario_id: str) -> bool:
        """Eliminar un formulario de forma permanente"""
        try:
            resultado = await self.collection.delete_one({"_id": ObjectId(formulario_id)})
            return resultado.deleted_count > 0
        except:
            return False
