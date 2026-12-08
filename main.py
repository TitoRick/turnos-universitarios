from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from sqlmodel import (SQLModel, Field as SQLField,
                      Session, create_engine, select)
from enum import Enum
PATRON_FECHA = r"^\d{4}-\d{2}-\d{2}$"
PATRON_HORA = r"^(0[89]|1[0-7]):(00|30)$"
app = FastAPI(
    title="Sistema de Reserva de Turnos Universitarios",
    description="API para reservar y consultar turnos en servicios universitarios.",
)


class EstadoTurno(str, Enum):
    RESERVADO = "RESERVADO"
    CANCELADO = "CANCELADO"
    ATENDIDO = "ATENDIDO"


class TurnoEntrada(BaseModel):
    nombre_estudiante: str = Field(min_length=3, max_length=100)
    cedula: str = Field(min_length=10, max_length=10)
    servicio: Literal["SECRETARIA", "CONSEJERIA", "TESORERIA", "ADMISIONES"]
    fecha: str = Field(pattern=PATRON_FECHA)   
    hora: str = Field(pattern=PATRON_HORA)     


class TurnoActualizacion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre_estudiante: str | None = Field(default=None, min_length=3, max_length=100)
    servicio: Literal["SECRETARIA", "CONSEJERIA", "TESORERIA", "ADMISIONES"] | None = None
    fecha: str | None = Field(default=None, pattern=PATRON_FECHA)
    hora: str | None = Field(default=None, pattern=PATRON_HORA)

class TurnoCambioEstado(BaseModel):
    model_config = ConfigDict(extra="forbid")
    estado: EstadoTurno


class Turno(SQLModel, table=True):
    id: int | None = SQLField(default=None, primary_key=True)
    nombre_estudiante: str
    cedula: str
    servicio: str
    fecha: str
    hora: str
    estado: str = "RESERVADO"


# Conexión
sqlite_file_name = "turnos.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

engine = create_engine(
    sqlite_url,
    echo=True,
    connect_args={"check_same_thread": False}
)

SQLModel.metadata.create_all(engine)


# Reglas de estados y operaciones
TRANSICIONES_PERMITIDAS = {
    EstadoTurno.RESERVADO: {EstadoTurno.CANCELADO, EstadoTurno.ATENDIDO},
    EstadoTurno.CANCELADO: set(),
    EstadoTurno.ATENDIDO: set()
}

OPERACIONES_PERMITIDAS = {
    "modificar": {EstadoTurno.RESERVADO},
    "eliminar": {EstadoTurno.CANCELADO}
}


def validar_transicion(estado_actual: str,
                       nuevo_estado: EstadoTurno) -> None:
    permitidos = TRANSICIONES_PERMITIDAS.get(estado_actual, set())
    if nuevo_estado not in permitidos:
        raise HTTPException(
            status_code=409,
            detail=f"No se permite cambiar de {estado_actual} "
                   f"a {nuevo_estado.value}"
        )
def validar_horario_disponible(session: Session, servicio: str,
                               fecha: str, hora: str,
                               excluir_id: int | None = None) -> None:
    consulta = select(Turno).where(
        Turno.servicio == servicio,
        Turno.fecha == fecha,
        Turno.hora == hora,
        Turno.estado == "RESERVADO"
    )
    if excluir_id is not None:
        consulta = consulta.where(Turno.id != excluir_id)
    ocupados = session.exec(consulta).all()
    if ocupados:
        raise HTTPException(
            status_code=409,
            detail=f"El horario {fecha} {hora} ya está reservado "
                   f"en {servicio}"
        )

def validar_operacion(estado_actual: str, operacion: str) -> None:
    permitidos = OPERACIONES_PERMITIDAS.get(operacion, set())
    if estado_actual not in permitidos:
        raise HTTPException(
            status_code=409,
            detail=f"No se permite {operacion} un "
                   f"turno en estado {estado_actual}"
        )


# Servicios
@app.get("/")
def inicio():
    return {"mensaje": "API de reserva de turnos universitarios funcionando"}


@app.post("/turnos", status_code=201)
def crear_turno(turno: TurnoEntrada):
    nuevo_turno = Turno(
        nombre_estudiante=turno.nombre_estudiante,
        cedula=turno.cedula,
        servicio=turno.servicio,
        fecha=turno.fecha,
        hora=turno.hora,
        estado="RESERVADO"
    )
    with Session(engine) as session:
        validar_horario_disponible(session, nuevo_turno.servicio,
                                   nuevo_turno.fecha, nuevo_turno.hora)
        session.add(nuevo_turno)
        session.commit()
        session.refresh(nuevo_turno)
        return nuevo_turno


@app.get("/turnos")
def listar_turnos(
    estado: Literal["RESERVADO", "CANCELADO", "ATENDIDO"] | None = None,
    servicio: Literal["SECRETARIA", "CONSEJERIA", "TESORERIA", "ADMISIONES"] | None = None,
):
    with Session(engine) as session:
        consulta = select(Turno)
        if estado is not None:
            consulta = consulta.where(Turno.estado == estado)
        if servicio is not None:
            consulta = consulta.where(Turno.servicio == servicio)
        return session.exec(consulta).all()


@app.get("/turnos/{turno_id}")
def obtener_turno(turno_id: int):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        return turno


@app.patch("/turnos/{turno_id}")
def actualizar_turno(turno_id: int, cambios: TurnoActualizacion):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_operacion(turno.estado, "modificar")
        datos = cambios.model_dump(exclude_unset=True)
        if not datos:
            raise HTTPException(status_code=422,
                                detail="Debe enviar al menos un campo")
        
        for campo, valor in datos.items():
            if valor is None:
                raise HTTPException(status_code=422,
                                    detail=f"El campo {campo} no admite null")
        if any(c in datos for c in ("servicio", "fecha", "hora")):
                    validar_horario_disponible(
                        session,
                        datos.get("servicio", turno.servicio),
                        datos.get("fecha", turno.fecha),
                        datos.get("hora", turno.hora),
                        excluir_id=turno.id
                    )   
        for campo, valor in datos.items():
            setattr(turno, campo, valor)
         
        session.add(turno)
        session.commit()
        session.refresh(turno)
        return turno


@app.patch("/turnos/{turno_id}/estado")
def cambiar_estado(turno_id: int, datos: TurnoCambioEstado):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_transicion(turno.estado, datos.estado)
        turno.estado = datos.estado.value
        session.add(turno)
        session.commit()
        session.refresh(turno)
        return turno


@app.delete("/turnos/{turno_id}", status_code=204)
def eliminar_turno(turno_id: int):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_operacion(turno.estado, "eliminar")
        session.delete(turno)
        session.commit()