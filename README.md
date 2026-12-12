# turnos-universitarios

## Descripción
API para la **reserva y gestión de turnos universitarios** en cuatro servicios: Secretaría, Consejería Académica, Tesorería y Admisiones. Permite reservar, consultar, reprogramar, cancelar y atender turnos, con usuarios, roles y una integración con un servicio externo de feriados.

Indicador del proyecto: tiempo promedio de reserva de un turno antes y después de la aplicación.

## Tecnologías
Python, FastAPI, SQLModel, SQLite, Pydantic, HTTPX, PyJWT, Argon2 (pwdlib) y Pytest.

## Funcionalidades
- CRUD de turnos con validación de datos (cédula de 10 dígitos, horario de 08:00 a 17:30 en bloques de 30 minutos).
- Estados del turno: `RESERVADO`, `CANCELADO` y `ATENDIDO`, con transiciones controladas.
- Registro de estudiantes, inicio de sesión con JWT y contraseñas con hash Argon2.
- Roles `ESTUDIANTE` y `FUNCIONARIO` con permisos distintos.
- Integración con Nager.Date para consultar los feriados de Ecuador.

## Reglas de negocio
| Regla | Descripción | Respuesta |
|---|---|---|
| RN-01 | No se reserva un horario ya ocupado en el mismo servicio | 409 |
| RN-02 | No se reserva en una fecha u hora pasada (hora de Ecuador) | 422 |
| RN-04 | Transiciones válidas: RESERVADO → CANCELADO o ATENDIDO; los demás estados son finales | 409 |
| RN-05 | Solo se modifica un turno RESERVADO y solo se elimina uno CANCELADO | 409 |
| RN-06 | No se reserva en feriados nacionales | 409 |

Pendiente: RN-03 (un turno activo por estudiante y servicio).

## Roles y permisos
| Operación | ESTUDIANTE | FUNCIONARIO |
|---|---|---|
| Registro, login y feriados | público | público |
| Crear turno | solo con su cédula | para cualquier estudiante |
| Listar y consultar turnos | solo los suyos | todos |
| Modificar turno | solo los suyos | todos |
| Cambiar estado | solo cancelar los suyos | cancelar o atender |
| Eliminar turno | no (403) | sí, si está CANCELADO |

El registro público siempre crea un `ESTUDIANTE`. Los funcionarios se crean con `crear_funcionario.py`.

## Instalación
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
En CMD, activa el entorno con `.venv\Scripts\activate.bat`.

## Configuración
La aplicación usa variables de entorno (el archivo `.env.example` las documenta). No se guardan claves en el código ni en el repositorio.

| Variable | Obligatoria | Descripción |
|---|---|---|
| `TURNOS_SECRET_KEY` | Sí | Clave para firmar los JWT |
| `TURNOS_DATABASE_URL` | No | URL de la base. Por defecto `sqlite:///turnos.db` |
| `FERIADOS_URL` | No | URL base del servicio de feriados |

PowerShell:
```powershell
$env:TURNOS_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
$env:TURNOS_DATABASE_URL = "sqlite:///turnos.db"
```
CMD:
```
python -c "import secrets; print(secrets.token_hex(32))"
set "TURNOS_SECRET_KEY=PEGA_AQUI_LA_CLAVE_GENERADA"
set "TURNOS_DATABASE_URL=sqlite:///turnos.db"
```
Las variables solo valen para la terminal donde se definen.

## Ejecución
```
python crear_funcionario.py
fastapi dev main.py
```
`crear_funcionario.py` pide usuario, nombre, cédula y contraseña (primera vez). Swagger: http://127.0.0.1:8000/docs

## Pruebas
```
python -m pytest -v
```
Las pruebas usan su propia base (`turnos_test.db`) y una clave temporal, y simulan el servicio de feriados, por lo que no necesitan Internet ni tocan los datos de desarrollo.

## Ambientes
| Ambiente | Base de datos | Cómo se activa |
|---|---|---|
| Desarrollo | `turnos.db` | valor por defecto |
| Pruebas | `turnos_test.db` | lo define `tests/conftest.py` |
| Demostración | `turnos_demo.db` | `TURNOS_DATABASE_URL=sqlite:///turnos_demo.db` y `fastapi run main.py --host 127.0.0.1` |

Es una simulación local, no un despliegue productivo.

## Estructura
```
turnos-universitarios/
├── main.py                  API, reglas de negocio y permisos
├── integracion_service.py   consulta de feriados (HTTPX)
├── seguridad_service.py     hash Argon2 y JWT
├── usuario_models.py        modelo y esquemas de usuario
├── crear_funcionario.py     alta de funcionarios
├── tests/                   conftest, auxiliares y pruebas
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Mantenimiento
- **Pruebas:** ejecutar `python -m pytest -v` después de cada cambio (regresión).
- **Dependencias:** revisar actualizaciones y vulnerabilidades; regenerar `requirements.txt` con `python -m pip freeze > requirements.txt`.
- **Respaldos:** las bases `.db` no se versionan; copiar `turnos.db` periódicamente.
- **Secretos:** rotar `TURNOS_SECRET_KEY` si se expone; los tokens anteriores dejan de valer.
- **Control de versiones:** commits pequeños y descriptivos; no subir bases, `.venv` ni claves.

## Limitaciones conocidas
RN-03 pendiente; sin notificaciones ni panel de administración; los tokens no se pueden revocar antes de expirar (30 minutos); no incluye despliegue productivo ni HTTPS.

## Contexto académico
Proyecto integrador individual de Desarrollo de Aplicaciones Empresariales. Instituto Tecnológico Universitario Pichincha, Desarrollo de Software.
