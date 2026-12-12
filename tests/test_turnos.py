from auxiliares import datos_turno, fecha_futura


def test_listar_turnos_vacio(client, funcionario):
    r = client.get("/turnos", headers=funcionario["headers"])
    assert r.status_code == 200
    assert r.json() == []


def test_consultar_turno_inexistente(client, funcionario):
    r = client.get("/turnos/99999", headers=funcionario["headers"])
    assert r.status_code == 404


def test_crear_y_consultar_turno(client, estudiante):
    datos = datos_turno(estudiante["cedula"])
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 201
    assert r.json()["estado"] == "RESERVADO"
    consulta = client.get(f"/turnos/{r.json()['id']}",
                          headers=estudiante["headers"])
    assert consulta.status_code == 200
    assert consulta.json()["servicio"] == datos["servicio"]


def test_crear_turno_sin_token(client):
    r = client.post("/turnos", json=datos_turno())
    assert r.status_code == 401


def test_cedula_con_letras_es_invalida(client, estudiante):
    datos = datos_turno(cedula="abcdefghij")
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_cedula_corta_es_invalida(client, estudiante):
    datos = datos_turno(cedula="12345")
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_nombre_corto_es_invalido(client, estudiante):
    datos = datos_turno(estudiante["cedula"], nombre="Al")
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_servicio_inexistente(client, estudiante):
    datos = datos_turno(estudiante["cedula"], servicio="BIBLIOTECA")
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_fecha_con_formato_invalido(client, estudiante):
    datos = datos_turno(estudiante["cedula"])
    datos["fecha"] = "10/03/2027"
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_fecha_inexistente_en_calendario(client, estudiante):
    datos = datos_turno(estudiante["cedula"])
    datos["fecha"] = "2030-02-30"
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_hora_fuera_del_bloque_de_30_minutos(client, estudiante):
    datos = datos_turno(estudiante["cedula"], hora="09:15")
    r = client.post("/turnos", json=datos, headers=estudiante["headers"])
    assert r.status_code == 422


def test_horas_limite_del_horario_de_atencion(client, estudiante):
    for hora, esperado in [("08:00", 201), ("17:30", 201),
                           ("07:30", 422), ("18:00", 422)]:
        datos = datos_turno(estudiante["cedula"], hora=hora)
        r = client.post("/turnos", json=datos, headers=estudiante["headers"])
        assert r.status_code == esperado, hora


def test_filtrar_por_servicio_y_estado(client, funcionario, estudiante):
    h = estudiante["headers"]
    client.post("/turnos", headers=h,
                json=datos_turno(estudiante["cedula"], servicio="TESORERIA"))
    client.post("/turnos", headers=h,
                json=datos_turno(estudiante["cedula"], servicio="SECRETARIA"))
    r = client.get("/turnos?servicio=SECRETARIA&estado=RESERVADO",
                   headers=funcionario["headers"])
    assert r.status_code == 200
    assert [t["servicio"] for t in r.json()] == ["SECRETARIA"]
    r = client.get("/turnos?estado=ATENDIDO", headers=funcionario["headers"])
    assert r.json() == []
