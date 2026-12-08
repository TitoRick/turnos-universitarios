from fastapi import FastAPI

app = FastAPI(
    title="Sistema de Reserva de Turnos Universitarios",
    description="API para reservar y consultar turnos en servicios universitarios.",
    version="0.1.0",
)


@app.get("/")
def inicio():
    return {"mensaje": "API de reserva de turnos universitarios funcionando"}


@app.get("/turnos")
def listar_turnos():
    # Ruta provisional: en el paso 07 consultará la base de datos
    return []