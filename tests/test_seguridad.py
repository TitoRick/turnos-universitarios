import time

import jwt

import seguridad_service
from auxiliares import PASSWORD_PRUEBA, datos_turno


def registrar(client, username="est_nueva", cedula="1733333333"):
    return client.post("/registro", json={
        "username": username, "password": PASSWORD_PRUEBA,
        "nombre_completo": "Nueva Estudiante", "cedula": cedula})


def crear(client, usuario, hora="09:00"):
    r = client.post("/turnos", json=datos_turno(usuario["cedula"], hora=hora),
                    headers=usuario["headers"])
    assert r.status_code == 201
    return r.json()["id"]


# --- Registro y login ---
def test_registro_crea_estudiante_sin_exponer_hash(client):
    r = registrar(client)
    assert r.status_code == 201
    assert r.json()["rol"] == "ESTUDIANTE"
    assert r.json()["activo"] is True
    assert "password_hash" not in r.json()


def test_registro_no_permite_elegir_rol(client):
    r = client.post("/registro", json={
        "username": "intruso", "password": PASSWORD_PRUEBA,
        "nombre_completo": "Intruso Uno", "cedula": "1744444444",
        "rol": "FUNCIONARIO"})
    assert r.status_code == 422


def test_registro_usuario_repetido(client):
    registrar(client)
    r = registrar(client, cedula="1755555555")
    assert r.status_code == 409


def test_registro_cedula_repetida(client):
    registrar(client)
    r = registrar(client, username="otro_usuario")
    assert r.status_code == 409


def test_registro_password_corta(client):
    r = client.post("/registro", json={
        "username": "clave_corta", "password": "123",
        "nombre_completo": "Clave Corta", "cedula": "1766666666"})
    assert r.status_code == 422


def test_login_correcto_devuelve_token(client, estudiante):
    r = client.post("/login", json={"username": "est_ana",
                                    "password": PASSWORD_PRUEBA})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    assert r.json()["access_token"]


def test_login_con_password_incorrecta(client, estudiante):
    r = client.post("/login", json={"username": "est_ana",
                                    "password": "incorrecta"})
    assert r.status_code == 401


def test_login_con_usuario_inexistente(client):
    r = client.post("/login", json={"username": "nadie", "password": "x"})
    assert r.status_code == 401


# --- Token ---
def test_perfil_con_token_valido(client, estudiante):
    r = client.get("/usuarios/me", headers=estudiante["headers"])
    assert r.status_code == 200
    assert r.json()["username"] == "est_ana"
    assert "password_hash" not in r.json()


def test_perfil_sin_token(client):
    assert client.get("/usuarios/me").status_code == 401


def test_perfil_con_token_invalido(client):
    r = client.get("/usuarios/me",
                   headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


def test_perfil_con_token_expirado(client, estudiante):
    token = jwt.encode({"sub": "est_ana", "exp": int(time.time()) - 10},
                       seguridad_service.SECRET_KEY, algorithm="HS256")
    r = client.get("/usuarios/me",
                   headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401


def test_perfil_con_token_firmado_con_otra_clave(client, estudiante):
    token = jwt.encode({"sub": "est_ana", "exp": int(time.time()) + 600},
                       "otra-clave-que-no-es-la-del-servidor-123456", algorithm="HS256")
    r = client.get("/usuarios/me",
                   headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401


# --- Permisos por rol (autorización) ---
def test_estudiante_solo_lista_sus_turnos(client, estudiante, estudiante2):
    crear(client, estudiante)
    crear(client, estudiante2, hora="10:00")
    r = client.get("/turnos", headers=estudiante["headers"])
    assert [t["cedula"] for t in r.json()] == [estudiante["cedula"]]


def test_funcionario_lista_todos_los_turnos(client, estudiante, estudiante2,
                                            funcionario):
    crear(client, estudiante)
    crear(client, estudiante2, hora="10:00")
    r = client.get("/turnos", headers=funcionario["headers"])
    assert len(r.json()) == 2


def test_estudiante_no_consulta_turno_ajeno(client, estudiante, estudiante2):
    id_ajeno = crear(client, estudiante2, hora="10:00")
    r = client.get(f"/turnos/{id_ajeno}", headers=estudiante["headers"])
    assert r.status_code == 403


def test_estudiante_no_reserva_a_nombre_de_otro(client, estudiante,
                                                estudiante2):
    r = client.post("/turnos", headers=estudiante["headers"],
                    json=datos_turno(estudiante2["cedula"]))
    assert r.status_code == 403


def test_estudiante_no_cancela_turno_ajeno(client, estudiante, estudiante2):
    id_ajeno = crear(client, estudiante2, hora="10:00")
    r = client.patch(f"/turnos/{id_ajeno}/estado",
                     json={"estado": "CANCELADO"},
                     headers=estudiante["headers"])
    assert r.status_code == 403


def test_estudiante_no_marca_atendido(client, estudiante):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}/estado",
                     json={"estado": "ATENDIDO"},
                     headers=estudiante["headers"])
    assert r.status_code == 403


def test_estudiante_no_elimina_turnos(client, estudiante):
    id_turno = crear(client, estudiante)
    r = client.delete(f"/turnos/{id_turno}", headers=estudiante["headers"])
    assert r.status_code == 403


def test_funcionario_atiende_turno(client, estudiante, funcionario):
    id_turno = crear(client, estudiante)
    r = client.patch(f"/turnos/{id_turno}/estado",
                     json={"estado": "ATENDIDO"},
                     headers=funcionario["headers"])
    assert r.status_code == 200
    assert r.json()["estado"] == "ATENDIDO"


def test_funcionario_no_se_salta_las_reglas_de_negocio(client, estudiante,
                                                       funcionario):
    # Tiene permiso (rol), pero el turno RESERVADO no se puede eliminar (regla)
    id_turno = crear(client, estudiante)
    r = client.delete(f"/turnos/{id_turno}", headers=funcionario["headers"])
    assert r.status_code == 409
    assert client.get(f"/turnos/{id_turno}",
                      headers=funcionario["headers"]).status_code == 200
