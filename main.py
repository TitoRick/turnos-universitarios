from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from sqlmodel import (SQLModel, Field as SQLField,
                      Session, create_engine, select)

app = FastAPI(
    title="Sistema de Reserva de Turnos Universitarios",
    description="API para reservar y consultar turnos en servicios universitarios.",
)


class TurnoEntrada(BaseModel):
    nombre_estudiante: str = Field(min_length=3, max_length=100)
    cedula: str = Field(min_length=10, max_length=10)
    servicio: Literal["SECRETARIA", "CONSEJERIA", "TESORERIA", "ADMISIONES"]
    fecha: str = Field(min_length=10, max_length=10)   # AAAA-MM-DD
    hora: str = Field(min_length=5, max_length=5)      # HH:MM


class Turno(SQLModel, table=True):
    id: int | None = SQLField(default=None, primary_key=True)
    nombre_estudiante: str
    cedula: str
    servicio: str
    fecha: str
    hora: str
    estado: str = "RESERVADO"


sqlite_file_name = "turnos.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"
engine = create_engine(
    sqlite_url,
    echo=True,
    connect_args={"check_same_thread": False}
)

SQLModel.metadata.create_all(engine)


@app.get("/")
def inicio():
    return {"mensaje": "API de reserva de turnos universitarios funcionando"}


@app.get("/turnos")
def listar_turnos():
    # Sigue provisional: en el paso 07 consultará la base de datos
    return []