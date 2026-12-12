import httpx

import integracion_service
from auxiliares import DIAS_FERIADO_PRUEBA, datos_turno, fecha_futura


def test_consultar_feriados_exitoso(client):
    anio = int(fecha_futura(DIAS_FERIADO_PRUEBA)[:4])
    r = client.get(f"/feriados/{anio}")
    assert r.status_code == 200
    assert r.json()[0]["nombre"] == "Feriado de prueba"


def test_no_permite_turno_en_feriado(client, estudiante):
    datos = datos_turno(estudiante["cedula"], dias=DIAS_FERIADO_PRUEBA)
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 409
    assert "feriado" in r.json()["detail"]


def test_servicio_de_feriados_caido_responde_503(client, monkeypatch):
    def falla(url, timeout):
        raise httpx.ConnectTimeout("sin respuesta")
    monkeypatch.setattr(integracion_service.httpx, "get", falla)
    r = client.get("/feriados/2027")
    assert r.status_code == 503


def test_reserva_con_servicio_caido_no_rompe_la_api(client, estudiante,
                                                    monkeypatch):
    def falla(url, timeout):
        raise httpx.ConnectTimeout("sin respuesta")
    monkeypatch.setattr(integracion_service.httpx, "get", falla)
    r = client.post("/turnos", headers=estudiante["headers"],
                    json=datos_turno(estudiante["cedula"]))
    assert r.status_code == 503
    # el resto de la API sigue operativa
    assert client.get("/turnos", headers=estudiante["headers"]).status_code == 200


def test_respuesta_mal_formada_responde_503(client, monkeypatch):
    class Mala:
        def raise_for_status(self):
            pass

        def json(self):
            return {"error": "formato inesperado"}
    monkeypatch.setattr(integracion_service.httpx, "get",
                        lambda url, timeout: Mala())
    assert client.get("/feriados/2027").status_code == 503
