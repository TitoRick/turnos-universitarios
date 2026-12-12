import os
import secrets

import pytest

# Las variables se definen ANTES de importar main (base y clave de pruebas)
os.environ["TURNOS_DATABASE_URL"] = "sqlite:///turnos_test.db"
os.environ["TURNOS_SECRET_KEY"] = secrets.token_hex(32)

from fastapi.testclient import TestClient
from sqlmodel import SQLModel

import integracion_service
from main import app, engine
from auxiliares import (DIAS_FERIADO_PRUEBA, crear_usuario_prueba,
                        fecha_futura, obtener_headers_prueba)


@pytest.fixture
def client():
    if str(engine.url) != "sqlite:///turnos_test.db":
        raise RuntimeError("Base de pruebas incorrecta")
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        SQLModel.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def feriados_simulados(monkeypatch):
    """Las pruebas no llaman a Internet: el servicio de feriados se simula."""
    integracion_service._cache_feriados.clear()
    feriado = fecha_futura(DIAS_FERIADO_PRUEBA)

    class RespuestaFalsa:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"date": feriado, "localName": "Feriado de prueba"}]

    monkeypatch.setattr(integracion_service.httpx, "get",
                        lambda url, timeout: RespuestaFalsa())


@pytest.fixture
def estudiante(client):
    crear_usuario_prueba("est_ana", "ESTUDIANTE", "1711111111", "Ana Torres")
    return {"cedula": "1711111111",
            "headers": obtener_headers_prueba(client, "est_ana")}


@pytest.fixture
def estudiante2(client):
    crear_usuario_prueba("est_beto", "ESTUDIANTE", "1722222222", "Beto Vega")
    return {"cedula": "1722222222",
            "headers": obtener_headers_prueba(client, "est_beto")}


@pytest.fixture
def funcionario(client):
    crear_usuario_prueba("func_test", "FUNCIONARIO", "1700000001", "Fun Cionario")
    return {"cedula": "1700000001",
            "headers": obtener_headers_prueba(client, "func_test")}
