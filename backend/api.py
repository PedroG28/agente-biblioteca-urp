"""API web del agente (FastAPI). La consume el frontend Next.js.

    uvicorn api:app --reload --port 8000
    Documentación interactiva: http://localhost:8000/docs
"""
import hashlib
import hmac
import os
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import actualizar_catalogo
import memoria
import reservas
from agente import reiniciar_sesion, responder
from config import GEMINI_MODEL, SMTP_EMAIL
from tools import enviar_correo, leer_catalogo


@asynccontextmanager
async def ciclo_de_vida(_app):
    actualizar_catalogo.iniciar()  # refresca el catálogo real cada CATALOGO_REFRESCO_HORAS
    yield
    actualizar_catalogo.detener()


app = FastAPI(title="Agente Biblioteca URP", lifespan=ciclo_de_vida)

# Orígenes permitidos separados por coma (agrega aquí la URL de Vercel al desplegar).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",  # desarrollo local en cualquier puerto
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type", "Authorization"],
)

ID = Field(min_length=1, max_length=100)


class Mensaje(BaseModel):
    session_id: str = ID
    mensaje: str = Field(min_length=1, max_length=2000)
    cliente: str | None = Field(default=None, max_length=100)


class Sesion(BaseModel):
    session_id: str = ID


@app.get("/health")
def health():
    return {"estado": "ok", "modelo": GEMINI_MODEL}


@app.post("/chat")
def chat(body: Mensaje):
    # def (no async): responder() es bloqueante y FastAPI lo corre en un hilo aparte.
    return responder(body.session_id, body.mensaje.strip(), canal="web", cliente=body.cliente)


@app.post("/reset")
def reset(body: Sesion):
    reiniciar_sesion(body.session_id)
    return {"estado": "ok"}


@app.get("/catalogo")
def catalogo():
    """Catálogo completo para el portal web."""
    return [{k: v for k, v in f.items() if k != "temas"} for f in leer_catalogo()]


@app.get("/metricas")
def metricas():
    return memoria.metricas()


# ---------- Panel administrativo (/admin en el frontend) ----------
# Credenciales en .env (ADMIN_USER, ADMIN_PASSWORD). Sin contraseña configurada el panel queda cerrado.
# El token es "<vence>.<firma HMAC>" firmado con la contraseña: cambiarla invalida las sesiones abiertas.
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
DURACION_TOKEN_S = 8 * 3600


def _firmar(vence: str) -> str:
    return hmac.new(ADMIN_PASSWORD.encode(), f"admin:{vence}".encode(), hashlib.sha256).hexdigest()


def crear_token(ahora: float | None = None) -> str:
    vence = str(int((ahora or time.time()) + DURACION_TOKEN_S))
    return f"{vence}.{_firmar(vence)}"


def token_valido(token: str, ahora: float | None = None) -> bool:
    vence, _, firma = token.partition(".")
    return (bool(ADMIN_PASSWORD) and vence.isdigit() and int(vence) > (ahora or time.time())
            and hmac.compare_digest(firma, _firmar(vence)))


def solo_admin(authorization: str = Header(default="")) -> None:
    if not token_valido(authorization.removeprefix("Bearer ")):
        raise HTTPException(401, "Sesión de administrador no válida o vencida")


class Login(BaseModel):
    usuario: str = Field(min_length=1, max_length=100)
    clave: str = Field(min_length=1, max_length=200)


@app.post("/admin/login")
def admin_login(body: Login):
    if not ADMIN_PASSWORD:
        raise HTTPException(503, "Panel deshabilitado: define ADMIN_PASSWORD en backend/.env")
    ok_usuario = hmac.compare_digest(body.usuario.encode(), ADMIN_USER.encode())
    ok_clave = hmac.compare_digest(body.clave.encode(), ADMIN_PASSWORD.encode())
    if not (ok_usuario and ok_clave):
        time.sleep(0.5)  # frena los intentos por fuerza bruta
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    return {"token": crear_token(), "vence_en_s": DURACION_TOKEN_S, "usuario": ADMIN_USER}


@app.get("/admin/resumen", dependencies=[Depends(solo_admin)])
def admin_resumen():
    return {"metricas": memoria.metricas(), "modelo": GEMINI_MODEL}




# ---------- Reservas (panel administrativo) ----------
class CambioEstado(BaseModel):
    estado: str = Field(pattern="^(pendiente|confirmada|atendida|cancelada)$")


@app.get("/admin/reservas", dependencies=[Depends(solo_admin)])
def admin_reservas(desde: date | None = None, dias: int = Query(default=7, ge=1, le=31)):
    """Reservas de una semana junto con el horario oficial y los espacios (para dibujar el calendario)."""
    desde = desde or reservas.ahora_lima().date()
    hasta = desde + timedelta(days=dias - 1)
    return {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "horario": {str(d): list(h) for d, h in reservas.HORARIO.items()},
        "fin_turno_manana": reservas.FIN_TURNO_MANANA,
        "espacios": [{"id": i, **e} for i, e in reservas.ESPACIOS.items()],
        "reservas": reservas.listar(desde.isoformat(), hasta.isoformat()),
    }


@app.patch("/admin/reservas/{reserva_id}", dependencies=[Depends(solo_admin)])
def admin_cambiar_reserva(reserva_id: int, body: CambioEstado):
    antes = reservas.obtener(reserva_id)
    if antes is None:
        raise HTTPException(404, "Reserva no encontrada")
    r = reservas.cambiar_estado(reserva_id, body.estado)
    # Se avisa al alumno solo al confirmar una reserva pendiente (deshacer "Ya vino" no reenvía el correo).
    if antes["estado"] == "pendiente" and r["estado"] == "confirmada":
        r["aviso"] = enviar_correo(r["correo"], *reservas.correo_reserva(r))
    return r


@app.post("/admin/correo-prueba", dependencies=[Depends(solo_admin)])
def admin_correo_prueba():
    """Envía a la cuenta del proyecto (SMTP_EMAIL) los dos correos de reserva, para comprobar el envío en producción."""
    if not SMTP_EMAIL:
        raise HTTPException(503, "Falta SMTP_EMAIL en las variables del backend")
    ejemplo = {"codigo": "R-PRUEBA", "tipo": "espacio", "recurso": "modulo-hemeroteca", "nombre": "Prueba",
               "recurso_nombre": reservas.ESPACIOS["modulo-hemeroteca"]["nombre"],
               "fecha": (reservas.ahora_lima().date() + timedelta(days=1)).isoformat(), "hora": 10}
    return {e: enviar_correo(SMTP_EMAIL, *reservas.correo_reserva({**ejemplo, "estado": e}))
            for e in ("pendiente", "confirmada")}


# ---------- Catálogo real (AbsysNet) ----------
@app.get("/admin/catalogo/estado", dependencies=[Depends(solo_admin)])
def admin_estado_catalogo():
    return actualizar_catalogo.resumen()


@app.post("/admin/catalogo/actualizar", dependencies=[Depends(solo_admin)])
def admin_actualizar_catalogo():
    """Vuelve a importar el catálogo real en segundo plano (tarda unos minutos)."""
    actualizar_catalogo.actualizar_en_segundo_plano()
    return actualizar_catalogo.resumen()
