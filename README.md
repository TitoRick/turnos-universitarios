# Sistema de Reserva de Turnos Universitarios

API para reservar, consultar, modificar y cancelar turnos en servicios
universitarios (Secretaría, Consejería Académica, Tesorería y Admisiones).

Proyecto integrador individual, Laboratorio extendido 08.
Autor: Erick Pérez. Curso: 2UDSQ1.

## Problema que resuelve
Los estudiantes tienen dificultad para conseguir turnos, lo que genera
filas y desorganización. La API gestiona las reservas de forma digital.

## Tecnologías
Python 3.10+, FastAPI, SQLModel, SQLite.

## Cómo ejecutarlo
```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
fastapi dev main.py
```
Abrir http://127.0.0.1:8000/docs. La base `turnos.db` se crea sola.

## Endpoints
| Método | Ruta | Descripción |
|---|---|---|
| POST | /turnos | Registrar turno |
| GET | /turnos | Listar (filtros opcionales `estado` y `servicio`) |
| GET | /turnos/{id} | Consultar por id |
| PATCH | /turnos/{id} | Modificar nombre, servicio, fecha u hora |
| PATCH | /turnos/{id}/estado | Cancelar o marcar como atendido |
| DELETE | /turnos/{id} | Eliminar (solo turnos cancelados) |

## Reglas de negocio
- RN-01: no puede haber dos turnos RESERVADOS en el mismo servicio, fecha y hora (409).
- RN-04 y RN-05: un turno RESERVADO puede pasar a CANCELADO o ATENDIDO; los estados finales no se modifican (409).
- Solo se elimina un turno CANCELADO (409).

## Estados
RESERVADO → CANCELADO | ATENDIDO

## Fuera del alcance
Notificaciones, requisitos por trámite, login, panel de administración e interfaz gráfica.

## Pendientes
RN-02 (no reservar en el pasado) y RN-03 (un turno activo por estudiante y servicio).
