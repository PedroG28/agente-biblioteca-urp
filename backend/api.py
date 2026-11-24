"""API web del agente (FastAPI). La consume el frontend Next.js.

    uvicorn api:app --reload --port 8000
    Documentación interactiva: http://localhost:8000/docs
"""
import os

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import memoria
from agente import borrar_sesion, reiniciar_sesion, responder
from config import GEMINI_MODEL
from tools import leer_catalogo

app = FastAPI(title="Agente Biblioteca URP")

# Orígenes permitidos separados por coma (agrega aquí la URL de Vercel al desplegar).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",  # desarrollo local en cualquier puerto
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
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


@app.get("/sesiones")
def listar_sesiones(cliente: str = Query(min_length=1, max_length=100)):
    """Historial de conversaciones de un navegador (id anónimo guardado en el cliente)."""
    return memoria.sesiones(cliente)


@app.get("/sesiones/{session_id}")
def ver_sesion(session_id: str):
    return {"session_id": session_id, "mensajes": memoria.mensajes(session_id)}


@app.delete("/sesiones/{session_id}")
def eliminar_sesion(session_id: str):
    borrar_sesion(session_id)
    return {"estado": "ok"}


@app.get("/catalogo")
def catalogo():
    """Catálogo completo para el portal web."""
    return [{k: v for k, v in f.items() if k != "temas"} for f in leer_catalogo()]


@app.get("/metricas")
def metricas():
    return memoria.metricas()
