from auxiliares import datos_turno, fecha_futura


def crear(client, usuario, **kwargs):
    r = client.post("/turnos", json=datos_turno(usuario["cedula"], **kwargs),
                    headers=usuario["headers"])
    assert r.status_code == 201
    return r.json()["id"]


def test_rn01_no_permite_mismo_horario_en_el_mismo_servicio(
        client, estudiante, estudiante2):
    crear(client, estudiante)
    r = client.post("/turnos", headers=estudiante2["headers"],
                    json=datos_turno(estudiante2["cedula"],
                                     nombre="Beto Vega"))
    assert r.status_code == 409


def test_rn01_mismo_horario_en_otro_servicio_es_valido(client, estudiante):
    crear(client, estudiante, servicio="TESORERIA")
    r = client.post("/turnos", headers=estudiante["headers"],
                    json=datos_turno(estudiante["cedula"],
                                     servicio="SECRETARIA"))
    assert r.status_code == 201


def test_rn01_cancelar_libera_el_horario(client, estudiante, estudiante2):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}/estado",
                     json={"estado": "CANCELADO"},
                     headers=estudiante["headers"])
    assert r.status_code == 200
    r = client.post("/turnos", headers=estudiante2["headers"],
                    json=datos_turno(estudiante2["cedula"],
                                     nombre="Beto Vega"))
    assert r.status_code == 201


def test_rn02_no_permite_fecha_pasada(client, estudiante):
    datos = datos_turno(estudiante["cedula"])
    datos["fecha"] = fecha_futura(-1)  # ayer
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_rn04_atendido_no_puede_cancelarse(client, estudiante, funcionario):
    id_turno = crear(client, estudiante)
    ruta = f"/turnos/{id_turno}/estado"
    assert client.patch(ruta, json={"estado": "ATENDIDO"},
                        headers=funcionario["headers"]).status_code == 200
    assert client.patch(ruta, json={"estado": "CANCELADO"},
                        headers=funcionario["headers"]).status_code == 409


def test_rn04_cancelado_no_puede_atenderse(client, estudiante, funcionario):
    id_turno = crear(client, estudiante)
    ruta = f"/turnos/{id_turno}/estado"
    assert client.patch(ruta, json={"estado": "CANCELADO"},
                        headers=estudiante["headers"]).status_code == 200
    assert client.patch(ruta, json={"estado": "ATENDIDO"},
                        headers=funcionario["headers"]).status_code == 409


def test_rn05_no_modifica_turno_cancelado(client, estudiante):
    id_turno = crear(client, estudiante)
    client.patch(f"/turnos/{id_turno}/estado", json={"estado": "CANCELADO"},
                 headers=estudiante["headers"])
    r = client.patch(f"/turnos/{id_turno}", json={"hora": "10:00"},
                     headers=estudiante["headers"])
    assert r.status_code == 409


def test_rn05_solo_se_elimina_un_turno_cancelado(client, estudiante,
                                                 funcionario):
    id_turno = crear(client, estudiante)
    ruta = f"/turnos/{id_turno}"
    assert client.delete(ruta, headers=funcionario["headers"]).status_code == 409
    client.patch(ruta + "/estado", json={"estado": "CANCELADO"},
                 headers=estudiante["headers"])
    assert client.delete(ruta, headers=funcionario["headers"]).status_code == 204
    assert client.get(ruta, headers=funcionario["headers"]).status_code == 404


def test_modificar_a_un_horario_ocupado(client, estudiante):
    crear(client, estudiante, hora="09:00")
    id_2 = crear(client, estudiante, hora="10:00")
    r = client.patch(f"/turnos/{id_2}", json={"hora": "09:00"},
                     headers=estudiante["headers"])
    assert r.status_code == 409


def test_modificar_el_propio_turno_sin_cambiar_horario(client, estudiante):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}",
                     json={"nombre_estudiante": "Ana Maria Torres"},
                     headers=estudiante["headers"])
    assert r.status_code == 200
    assert r.json()["nombre_estudiante"] == "Ana Maria Torres"


def test_modificar_sin_campos_es_invalido(client, estudiante):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}", json={},
                     headers=estudiante["headers"])
    assert r.status_code == 422


def test_modificar_con_null_es_invalido(client, estudiante):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}", json={"hora": None},
                     headers=estudiante["headers"])
    assert r.status_code == 422


def test_no_se_puede_cambiar_la_cedula(client, estudiante):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}", json={"cedula": "1799999999"},
                     headers=estudiante["headers"])
    assert r.status_code == 422
