"""Funciones de apoyo para las pruebas (no son pruebas)."""
from datetime import datetime, timedelta

from sqlmodel import Session

from main import ZONA_ECUADOR, engine
from seguridad_service import generar_hash
from usuario_models import Usuario

PASSWORD_PRUEBA = "ClaveLab2026!"
DIAS_FERIADO_PRUEBA = 45  # el feriado simulado cae 45 días después de hoy


def fecha_futura(dias: int = 30) -> str:
    """Fecha futura calculada con la hora de Ecuador (así las pruebas no caducan)."""
    return (datetime.now(ZONA_ECUADOR) + timedelta(days=dias)).strftime("%Y-%m-%d")


def crear_usuario_prueba(username, rol, cedula, nombre="Usuario Prueba"):
    with Session(engine) as session:
        session.add(Usuario(username=username, nombre_completo=nombre,
                            cedula=cedula,
                            password_hash=generar_hash(PASSWORD_PRUEBA),
                            rol=rol))
        session.commit()


def obtener_headers_prueba(client, username):
    r = client.post("/login", json={"username": username,
                                    "password": PASSWORD_PRUEBA})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def datos_turno(cedula="1711111111", hora="09:00", dias=30,
                servicio="TESORERIA", nombre="Ana Torres"):
    return {"nombre_estudiante": nombre, "cedula": cedula,
            "servicio": servicio, "fecha": fecha_futura(dias), "hora": hora}
