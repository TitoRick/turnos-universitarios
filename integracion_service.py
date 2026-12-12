import os

import httpx
from fastapi import HTTPException

# Integración externa: feriados de Ecuador (Nager.Date, sin API key)
FERIADOS_URL = os.getenv("FERIADOS_URL", "https://date.nager.at/api/v3/PublicHolidays")
FERIADOS_PAIS = "EC"
FERIADOS_TIMEOUT = 5.0  # segundos

_cache_feriados: dict[int, dict[str, str]] = {}


def obtener_feriados(year: int) -> dict[str, str]:
    """Devuelve {fecha ISO: nombre} de los feriados de Ecuador en ese año.
    Si el servicio externo falla, responde 503 de forma controlada."""
    if year in _cache_feriados:
        return _cache_feriados[year]
    url = f"{FERIADOS_URL}/{year}/{FERIADOS_PAIS}"
    try:
        respuesta = httpx.get(url, timeout=FERIADOS_TIMEOUT)
        respuesta.raise_for_status()
        feriados = {f["date"]: f["localName"] for f in respuesta.json()}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=503,
            detail="No se pudo consultar el servicio de feriados. "
                   "Intente nuevamente más tarde."
        )
    _cache_feriados[year] = feriados
    return feriados
