import os
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal
from sqlmodel import (SQLModel, Field as SQLField,
                      Session, create_engine, select)
from enum import Enum

from integracion_service import obtener_feriados
from seguridad_service import (crear_token, generar_hash, leer_token,
                               verificar_password)
from usuario_models import (PATRON_CEDULA, LoginEntrada, RegistroEntrada,
                            RolUsuario, Usuario, UsuarioSalida)

PATRON_FECHA = r"^\d{4}-\d{2}-\d{2}$"
PATRON_HORA = r"^(0[89]|1[0-7]):(00|30)$"
ZONA_ECUADOR = timezone(timedelta(hours=-5))  # Ecuador continental, sin horario de verano
TAGS = [
    {"name": "Inicio", "description": "Comprobación de que la API está funcionando."},
    {"name": "Iniciar sesión", "description": "Registro de estudiantes e inicio de sesión (JWT)."},
    {"name": "Usuarios", "description": "Información del usuario autenticado."},
    {"name": "Turnos", "description": "Reservar, consultar, modificar, cancelar, atender y eliminar turnos."},
    {"name": "Feriados", "description": "Consulta de feriados de Ecuador (servicio externo Nager.Date)."},
]

app = FastAPI(
    title="Sistema de Reserva de Turnos Universitarios",
    description="API para reservar y consultar turnos en servicios universitarios.",
    openapi_tags=TAGS,
)


class EstadoTurno(str, Enum):
    RESERVADO = "RESERVADO"
    CANCELADO = "CANCELADO"
    ATENDIDO = "ATENDIDO"


class TurnoEntrada(BaseModel):
    nombre_estudiante: str = Field(min_length=3, max_length=100)
    cedula: str = Field(pattern=PATRON_CEDULA)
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


# Conexión (la URL se puede cambiar por ambiente con una variable de entorno)
sqlite_url = os.getenv("TURNOS_DATABASE_URL", "sqlite:///turnos.db")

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


def validar_fecha_hora(fecha: str, hora: str) -> None:
    """RN-02 (no reservar en el pasado) y RN-06 (no reservar en feriados)."""
    try:
        momento = datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(status_code=422,
                            detail=f"La fecha {fecha} no existe en el calendario")
    momento = momento.replace(tzinfo=ZONA_ECUADOR)
    if momento <= datetime.now(ZONA_ECUADOR):
        raise HTTPException(status_code=422,
                            detail="No se puede reservar en una fecha u hora pasada")
    feriado = obtener_feriados(momento.year).get(fecha)
    if feriado:
        raise HTTPException(status_code=409,
                            detail=f"No se atiende el {fecha}: feriado ({feriado})")


# Autenticación y autorización
esquema_bearer = HTTPBearer()


def usuario_actual(
    credenciales: HTTPAuthorizationCredentials = Depends(esquema_bearer),
) -> Usuario:
    """Identidad: valida el JWT y devuelve el usuario (401 si no es válido)."""
    username = leer_token(credenciales.credentials)
    if username is None:
        raise HTTPException(status_code=401,
                            detail="Token inválido o expirado",
                            headers={"WWW-Authenticate": "Bearer"})
    with Session(engine) as session:
        usuario = session.exec(
            select(Usuario).where(Usuario.username == username)).first()
    if usuario is None or not usuario.activo:
        raise HTTPException(status_code=401,
                            detail="Usuario no válido",
                            headers={"WWW-Authenticate": "Bearer"})
    return usuario


def requerir_roles(*roles: RolUsuario):
    """Permisos: deja pasar solo a los roles indicados (403 si no)."""
    permitidos = {r.value for r in roles}

    def dependencia(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if usuario.rol not in permitidos:
            raise HTTPException(status_code=403,
                                detail="No tiene permiso para esta operación")
        return usuario
    return dependencia


def validar_propietario(usuario: Usuario, turno: Turno) -> None:
    """Un ESTUDIANTE solo opera sobre sus propios turnos (misma cédula)."""
    if usuario.rol == RolUsuario.ESTUDIANTE.value and turno.cedula != usuario.cedula:
        raise HTTPException(status_code=403,
                            detail="Solo puede operar sobre sus propios turnos")


# Servicios
@app.get("/", tags=["Inicio"])
def inicio():
    return {"mensaje": "API de reserva de turnos universitarios funcionando"}


@app.post("/registro", status_code=201, response_model=UsuarioSalida,
          tags=["Iniciar sesión"])
def registrar_usuario(datos: RegistroEntrada):
    """Registro público: siempre crea un ESTUDIANTE (no se puede elegir el rol)."""
    with Session(engine) as session:
        if session.exec(select(Usuario).where(
                Usuario.username == datos.username)).first():
            raise HTTPException(status_code=409,
                                detail="El nombre de usuario ya existe")
        if session.exec(select(Usuario).where(
                Usuario.cedula == datos.cedula)).first():
            raise HTTPException(status_code=409,
                                detail="Ya existe un usuario con esa cédula")
        usuario = Usuario(
            username=datos.username,
            nombre_completo=datos.nombre_completo,
            cedula=datos.cedula,
            password_hash=generar_hash(datos.password),
            rol=RolUsuario.ESTUDIANTE.value,
        )
        session.add(usuario)
        session.commit()
        session.refresh(usuario)
        return usuario


@app.post("/login", tags=["Iniciar sesión"])
def iniciar_sesion(datos: LoginEntrada):
    with Session(engine) as session:
        usuario = session.exec(select(Usuario).where(
            Usuario.username == datos.username)).first()
        if (usuario is None or not usuario.activo
                or not verificar_password(datos.password, usuario.password_hash)):
            raise HTTPException(status_code=401,
                                detail="Credenciales inválidas")
        return {"access_token": crear_token(usuario.username),
                "token_type": "bearer"}


@app.get("/usuarios/me", response_model=UsuarioSalida, tags=["Usuarios"])
def perfil(usuario: Usuario = Depends(usuario_actual)):
    return usuario


@app.get("/feriados/{year}", tags=["Feriados"])
def listar_feriados(year: int):
    feriados = obtener_feriados(year)
    return [{"fecha": f, "nombre": n} for f, n in sorted(feriados.items())]


@app.post("/turnos", status_code=201, tags=["Turnos"])
def crear_turno(turno: TurnoEntrada,
                usuario: Usuario = Depends(usuario_actual)):
    if (usuario.rol == RolUsuario.ESTUDIANTE.value
            and turno.cedula != usuario.cedula):
        raise HTTPException(status_code=403,
                            detail="Solo puede reservar turnos a su nombre")
    nuevo_turno = Turno(
        nombre_estudiante=turno.nombre_estudiante,
        cedula=turno.cedula,
        servicio=turno.servicio,
        fecha=turno.fecha,
        hora=turno.hora,
        estado="RESERVADO"
    )
    validar_fecha_hora(nuevo_turno.fecha, nuevo_turno.hora)
    with Session(engine) as session:
        validar_horario_disponible(session, nuevo_turno.servicio,
                                   nuevo_turno.fecha, nuevo_turno.hora)
        session.add(nuevo_turno)
        session.commit()
        session.refresh(nuevo_turno)
        return nuevo_turno


@app.get("/turnos", tags=["Turnos"])
def listar_turnos(
    estado: Literal["RESERVADO", "CANCELADO", "ATENDIDO"] | None = None,
    servicio: Literal["SECRETARIA", "CONSEJERIA", "TESORERIA", "ADMISIONES"] | None = None,
    usuario: Usuario = Depends(usuario_actual),
):
    with Session(engine) as session:
        consulta = select(Turno)
        if usuario.rol == RolUsuario.ESTUDIANTE.value:
            consulta = consulta.where(Turno.cedula == usuario.cedula)
        if estado is not None:
            consulta = consulta.where(Turno.estado == estado)
        if servicio is not None:
            consulta = consulta.where(Turno.servicio == servicio)
        return session.exec(consulta).all()


@app.get("/turnos/{turno_id}", tags=["Turnos"])
def obtener_turno(turno_id: int,
                  usuario: Usuario = Depends(usuario_actual)):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_propietario(usuario, turno)
        return turno


@app.patch("/turnos/{turno_id}", tags=["Turnos"])
def actualizar_turno(turno_id: int, cambios: TurnoActualizacion,
                     usuario: Usuario = Depends(usuario_actual)):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_propietario(usuario, turno)
        validar_operacion(turno.estado, "modificar")
        datos = cambios.model_dump(exclude_unset=True)
        if not datos:
            raise HTTPException(status_code=422,
                                detail="Debe enviar al menos un campo")

        for campo, valor in datos.items():
            if valor is None:
                raise HTTPException(status_code=422,
                                    detail=f"El campo {campo} no admite null")
        if "fecha" in datos or "hora" in datos:
            validar_fecha_hora(datos.get("fecha", turno.fecha),
                               datos.get("hora", turno.hora))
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


@app.patch("/turnos/{turno_id}/estado", tags=["Turnos"])
def cambiar_estado(turno_id: int, datos: TurnoCambioEstado,
                   usuario: Usuario = Depends(usuario_actual)):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_propietario(usuario, turno)
        # Un ESTUDIANTE solo puede cancelar; atender es del FUNCIONARIO
        if (usuario.rol == RolUsuario.ESTUDIANTE.value
                and datos.estado != EstadoTurno.CANCELADO):
            raise HTTPException(status_code=403,
                                detail="Solo puede cancelar sus turnos")
        validar_transicion(turno.estado, datos.estado)
        turno.estado = datos.estado.value
        session.add(turno)
        session.commit()
        session.refresh(turno)
        return turno


@app.delete("/turnos/{turno_id}", status_code=204, tags=["Turnos"])
def eliminar_turno(turno_id: int,
                   usuario: Usuario = Depends(
                       requerir_roles(RolUsuario.FUNCIONARIO))):
    with Session(engine) as session:
        turno = session.get(Turno, turno_id)
        if turno is None:
            raise HTTPException(status_code=404,
                                detail="Turno no encontrado")
        validar_operacion(turno.estado, "eliminar")
        session.delete(turno)
        session.commit()