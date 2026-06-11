"""Dependencias de seguridad / autenticación JWT.

El proyecto ya emite tokens JWT en POST /api/v1/usuarios/login
(ver UsuarioService.crear_token_acceso). Aquí se centraliza la
validación para poder proteger endpoints con Depends(get_current_user).
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.services.usuario_service import UsuarioService
from app.database.connection import get_db

# auto_error=True -> responde 403 si no llega el header Authorization.
security_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db=Depends(get_db),
) -> dict:
    """Valida el token Bearer y devuelve los datos básicos del usuario.

    Reutiliza UsuarioService.verificar_token (PyJWT / HS256). No hace
    ninguna consulta a la base de datos: el payload del token ya trae
    el id (sub) y el username.
    """
    token = credentials.credentials
    service = UsuarioService(db)
    payload = service.verificar_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "id": payload.get("sub"),
        "username": payload.get("username"),
    }
