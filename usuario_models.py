from enum import Enum

from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import SQLModel, Field as SQLField

PATRON_CEDULA = r"^\d{10}$"
PATRON_USERNAME = r"^[A-Za-z0-9_]{3,30}$"


class RolUsuario(str, Enum):
    ESTUDIANTE = "ESTUDIANTE"
    FUNCIONARIO = "FUNCIONARIO"


class Usuario(SQLModel, table=True):
    id: int | None = SQLField(default=None, primary_key=True)
    username: str = SQLField(unique=True, index=True)
    nombre_completo: str
    cedula: str = SQLField(unique=True)
    password_hash: str
    rol: str = "ESTUDIANTE"
    activo: bool = True


class RegistroEntrada(BaseModel):
    # extra="forbid": si el cliente envía "rol" u otro campo, responde 422
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=PATRON_USERNAME)
    password: str = Field(min_length=8, max_length=100)
    nombre_completo: str = Field(min_length=3, max_length=100)
    cedula: str = Field(pattern=PATRON_CEDULA)


class LoginEntrada(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class UsuarioSalida(BaseModel):
    """Lo que se devuelve de un usuario: nunca incluye password_hash."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    nombre_completo: str
    cedula: str
    rol: str
    activo: bool
