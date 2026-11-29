"""Refresco automático del catálogo real (AbsysNet) mientras corre el servidor.

Cada CATALOGO_REFRESCO_HORAS horas (en .env; 0 = desactivado, por defecto 24) vuelve a correr el
importador y reconstruye data/catalogo_urp.db, para que la disponibilidad no quede desactualizada.
El panel administrativo también puede pedir una actualización inmediata.

Se ejecuta en un hilo aparte: la importación tarda unos minutos (pausa de 1,5 s entre consultas para
no cargar el servidor de la URP) y el agente sigue respondiendo con el catálogo anterior mientras tanto.

    python actualizar_catalogo.py     # actualización manual por consola (importar + crear BD)
"""
import logging
import os
import sys
import threading
from datetime import datetime

from crear_bd import crear_bd
from importar_catalogo import SALIDA, importar

HORAS = float(os.getenv("CATALOGO_REFRESCO_HORAS", "24"))
log = logging.getLogger("catalogo")

_candado = threading.Lock()
_parar = threading.Event()
estado: dict = {"en_curso": False, "error": None, "registros": None}


def ultima_actualizacion() -> str | None:
    """Fecha de la última importación exitosa (la del JSON; sobrevive a reinicios del servidor)."""
    return datetime.fromtimestamp(SALIDA.stat().st_mtime).isoformat(timespec="minutes") if SALIDA.exists() else None


def resumen() -> dict:
    return {**estado, "ultima": ultima_actualizacion(), "cada_horas": HORAS}


def actualizar() -> bool:
    """Importa de AbsysNet y reconstruye la BD. Devuelve False si ya había una actualización en curso."""
    if not _candado.acquire(blocking=False):
        return False
    estado.update(en_curso=True, error=None)
    try:
        importar(log=log.info)
        estado["registros"] = crear_bd()
        log.info("Catálogo actualizado: %s registros", estado["registros"])
    except Exception as e:  # sin internet o AbsysNet caído: se conserva el catálogo anterior
        estado["error"] = str(e)
        log.exception("No se pudo actualizar el catálogo")
    finally:
        estado["en_curso"] = False
        _candado.release()
    return True


def actualizar_en_segundo_plano() -> bool:
    if estado["en_curso"]:
        return False
    threading.Thread(target=actualizar, name="actualizar-catalogo", daemon=True).start()
    return True


def _bucle() -> None:
    while not _parar.wait(HORAS * 3600):  # espera primero: reiniciar el servidor no dispara una importación
        actualizar()


def iniciar() -> None:
    """Arranca el refresco periódico (lo llama la API al iniciar)."""
    if HORAS > 0:
        _parar.clear()
        threading.Thread(target=_bucle, name="refresco-catalogo", daemon=True).start()
        log.info("Refresco automático del catálogo cada %s h", HORAS)


def detener() -> None:
    _parar.set()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    actualizar()
    print(resumen())
