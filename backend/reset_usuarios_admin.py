"""
Script para eliminar TODOS los usuarios y crear un usuario admin.
Ejecutar con: python reset_usuarios_admin.py
"""
import asyncio
import sys
sys.path.insert(0, '.')

from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext
from datetime import datetime

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def reset_usuarios():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["politicas_negocio_db"]
    usuarios_collection = db["usuarios"]

    try:
        # Eliminar todos los usuarios
        resultado_delete = await usuarios_collection.delete_many({})
        print(f"🗑️  Usuarios eliminados: {resultado_delete.deleted_count}")

        # Crear usuario admin
        admin = {
            "username": "admin",
            "nombre": "Administrador",
            "contraseña_hash": pwd_context.hash("123456"),
            "rol": "admin",
            "departamento": None,
            "activo": True,
            "fecha_creacion": datetime.utcnow(),
            "ultimo_login": None
        }
        resultado = await usuarios_collection.insert_one(admin)
        print(f"✅ Usuario admin creado. ID: {resultado.inserted_id}")
        print("\n📋 Credenciales:")
        print("   Usuario: admin")
        print("   Contraseña: 123456")
        print("   Rol: admin")
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(reset_usuarios())
