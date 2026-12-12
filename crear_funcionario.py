"""Crea un usuario FUNCIONARIO (el registro público solo crea ESTUDIANTES).

Uso (con TURNOS_SECRET_KEY y, si aplica, TURNOS_DATABASE_URL definidas):
    python crear_funcionario.py
"""
import re
from getpass import getpass

from sqlmodel import Session, select

from main import engine
from seguridad_service import generar_hash
from usuario_models import (PATRON_CEDULA, PATRON_USERNAME, RolUsuario,
                            Usuario)


def main() -> None:
    username = input("Usuario: ").strip()
    nombre = input("Nombre completo: ").strip()
    cedula = input("Cédula (10 dígitos): ").strip()
    password = getpass("Contraseña (mínimo 8 caracteres): ")

    if not re.match(PATRON_USERNAME, username):
        raise SystemExit("Usuario inválido (3 a 30 letras, números o _)")
    if len(nombre) < 3:
        raise SystemExit("Nombre inválido")
    if not re.match(PATRON_CEDULA, cedula):
        raise SystemExit("La cédula debe tener 10 dígitos")
    if len(password) < 8:
        raise SystemExit("La contraseña debe tener al menos 8 caracteres")

    with Session(engine) as session:
        existe = session.exec(select(Usuario).where(
            (Usuario.username == username) | (Usuario.cedula == cedula))).first()
        if existe:
            raise SystemExit("Ya existe un usuario con ese nombre o cédula")
        session.add(Usuario(username=username, nombre_completo=nombre,
                            cedula=cedula, password_hash=generar_hash(password),
                            rol=RolUsuario.FUNCIONARIO.value))
        session.commit()
    print(f"Funcionario '{username}' creado.")


if __name__ == "__main__":
    main()
