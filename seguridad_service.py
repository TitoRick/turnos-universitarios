import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

# La clave NO va en el código: se lee de una variable de entorno.
SECRET_KEY = os.getenv("TURNOS_SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError(
        "Falta la variable de entorno TURNOS_SECRET_KEY "
        "(genere una con: python -c \"import secrets; print(secrets.token_hex(32))\")"
    )

ALGORITMO = "HS256"
MINUTOS_EXPIRACION = 30

_hasher = PasswordHash.recommended()  # Argon2


def generar_hash(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


def crear_token(username: str) -> str:
    expira = datetime.now(timezone.utc) + timedelta(minutes=MINUTOS_EXPIRACION)
    return jwt.encode({"sub": username, "exp": expira},
                      SECRET_KEY, algorithm=ALGORITMO)


def leer_token(token: str) -> str | None:
    """Devuelve el username del token, o None si es inválido o expiró."""
    try:
        datos = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITMO])
    except jwt.InvalidTokenError:
        return None
    return datos.get("sub")
