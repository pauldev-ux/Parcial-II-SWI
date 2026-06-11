"""Capa de almacenamiento abstracta (DocumentoStorageService).

Define un contrato (StorageService) y varias implementaciones:
  - GridFSStorageService: guarda los bytes en MongoDB vía GridFS
    (el almacenamiento "que ya tiene el proyecto"). Es la opción por defecto.
  - LocalStorageService: guarda en disco local (alternativa de respaldo).

El objetivo es poder cambiar a AWS S3 en el futuro creando una nueva clase
S3StorageService que implemente esta MISMA interfaz, SIN tocar DocumentService
ni los endpoints. Ver la nota "MIGRACIÓN A S3" al final del archivo.
"""
import os
from abc import ABC, abstractmethod

from motor.motor_asyncio import AsyncIOMotorGridFSBucket


class StorageService(ABC):
    """Contrato de almacenamiento de archivos.

    Cualquier backend de almacenamiento (local, S3, GridFS, etc.) debe
    implementar estos métodos. DocumentService depende solo de esta
    abstracción, nunca de una implementación concreta.
    """

    @abstractmethod
    async def guardar(self, storage_key: str, contenido: bytes) -> None:
        """Persiste el contenido bajo la clave dada."""
        raise NotImplementedError

    @abstractmethod
    async def leer(self, storage_key: str) -> bytes:
        """Devuelve el contenido almacenado bajo la clave dada."""
        raise NotImplementedError

    @abstractmethod
    async def eliminar(self, storage_key: str) -> None:
        """Elimina el archivo asociado a la clave (idempotente)."""
        raise NotImplementedError

    @abstractmethod
    async def existe(self, storage_key: str) -> bool:
        """Indica si existe contenido para la clave."""
        raise NotImplementedError


class LocalStorageService(StorageService):
    """Implementación TEMPORAL que guarda archivos en disco local.

    Los archivos se escriben bajo <backend>/storage/<storage_key>.
    Esta carpeta está en .gitignore. Reemplazable por S3 más adelante.
    """

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            # <backend>/storage  (este archivo está en backend/app/services/)
            backend_dir = os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "..")
            )
            base_dir = os.path.join(backend_dir, "storage")
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def _ruta_absoluta(self, storage_key: str) -> str:
        # Normaliza separadores y evita path traversal fuera de base_dir.
        key = storage_key.replace("\\", "/").lstrip("/")
        ruta = os.path.abspath(os.path.join(self.base_dir, key))
        base = os.path.abspath(self.base_dir)
        if not ruta.startswith(base):
            raise ValueError("storage_key inválido")
        return ruta

    async def guardar(self, storage_key: str, contenido: bytes) -> None:
        ruta = self._ruta_absoluta(storage_key)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "wb") as f:
            f.write(contenido)

    async def leer(self, storage_key: str) -> bytes:
        ruta = self._ruta_absoluta(storage_key)
        if not os.path.exists(ruta):
            raise FileNotFoundError(f"No existe el archivo: {storage_key}")
        with open(ruta, "rb") as f:
            return f.read()

    async def eliminar(self, storage_key: str) -> None:
        ruta = self._ruta_absoluta(storage_key)
        if os.path.exists(ruta):
            os.remove(ruta)

    async def existe(self, storage_key: str) -> bool:
        ruta = self._ruta_absoluta(storage_key)
        return os.path.exists(ruta)


class GridFSStorageService(StorageService):
    """Implementación basada en GridFS (MongoDB).

    Guarda los bytes de cada archivo en GridFS usando `storage_key` como
    nombre lógico del archivo. Aprovecha la misma base de datos del proyecto,
    así que no requiere disco ni infraestructura adicional.

    MIGRACIÓN A S3: crear S3StorageService(StorageService) que implemente
    estos cuatro métodos contra un bucket de S3 (boto3 / aioboto3) y cambiar
    la instancia en documento_routes.get_document_service. Nada más cambia.
    """

    def __init__(self, db):
        # AsyncIOMotorGridFSBucket usa las colecciones fs.files y fs.chunks.
        self.bucket = AsyncIOMotorGridFSBucket(db)

    async def guardar(self, storage_key: str, contenido: bytes) -> None:
        # Si ya existía un archivo con esa clave, lo eliminamos antes (idempotencia).
        await self.eliminar(storage_key)
        await self.bucket.upload_from_stream(storage_key, contenido)

    async def leer(self, storage_key: str) -> bytes:
        try:
            stream = await self.bucket.open_download_stream_by_name(storage_key)
        except Exception:
            raise FileNotFoundError(f"No existe el archivo: {storage_key}")
        return await stream.read()

    async def eliminar(self, storage_key: str) -> None:
        # Borra todas las versiones físicas asociadas a la clave (idempotente).
        cursor = self.bucket.find({"filename": storage_key})
        async for archivo in cursor:
            await self.bucket.delete(archivo._id)

    async def existe(self, storage_key: str) -> bool:
        archivos = await self.bucket.find({"filename": storage_key}).to_list(length=1)
        return len(archivos) > 0
