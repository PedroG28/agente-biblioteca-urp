"""Memoria persistente del agente (SQLite: data/conversaciones.db).

Guarda cada conversación (sesión) y sus mensajes, incluidas las tools usadas, las
fuentes, el tiempo de respuesta y el estado de cada turno. Sirve para:
  - recuperar la memoria del agente aunque se reinicie el servidor,
  - mostrar el historial de chats (web y Telegram),
  - calcular métricas de uso del agente.
"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from config import CHATS_DB_PATH

ESQUEMA = """
CREATE TABLE IF NOT EXISTS sesiones (
    id TEXT PRIMARY KEY,
    cliente TEXT,              -- id anónimo del navegador o del usuario de Telegram
    canal TEXT NOT NULL,       -- 'web', 'telegram', 'consola', 'pruebas'
    titulo TEXT NOT NULL,
    creada TEXT NOT NULL,
    actualizada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mensajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sesiones(id) ON DELETE CASCADE,
    rol TEXT NOT NULL,         -- 'usuario' | 'agente'
    texto TEXT NOT NULL,
    tools TEXT NOT NULL DEFAULT '[]',
    fuentes TEXT NOT NULL DEFAULT '[]',
    latencia_ms INTEGER,
    estado TEXT NOT NULL DEFAULT 'ok',  -- 'ok' | 'cuota' | 'no_disponible'
    creado TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mensajes_sesion ON mensajes(session_id, id);
CREATE INDEX IF NOT EXISTS idx_sesiones_cliente ON sesiones(cliente, actualizada);
"""


def _conectar(ruta=None) -> sqlite3.Connection:
    conn = sqlite3.connect(ruta or CHATS_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(ESQUEMA)
    return conn


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def guardar_turno(session_id: str, pregunta: str, respuesta: dict, *, canal: str, cliente: str | None,
                  latencia_ms: int, estado: str = "ok", ruta=None) -> None:
    """Guarda la pregunta del usuario y la respuesta del agente (crea la sesión si no existe)."""
    ahora = _ahora()
    titulo = pregunta if len(pregunta) <= 60 else pregunta[:57].rstrip() + "…"
    with closing(_conectar(ruta)) as conn, conn:
        conn.execute(
            "INSERT INTO sesiones (id, cliente, canal, titulo, creada, actualizada) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET actualizada = excluded.actualizada",
            (session_id, cliente, canal, titulo, ahora, ahora),
        )
        conn.execute("INSERT INTO mensajes (session_id, rol, texto, creado) VALUES (?,?,?,?)",
                     (session_id, "usuario", pregunta, ahora))
        conn.execute(
            "INSERT INTO mensajes (session_id, rol, texto, tools, fuentes, latencia_ms, estado, creado) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (session_id, "agente", respuesta["respuesta"], json.dumps(respuesta["tools_usadas"]),
             json.dumps(respuesta["fuentes"], ensure_ascii=False), latencia_ms, estado, ahora),
        )


def mensajes(session_id: str, ruta=None) -> list[dict]:
    """Mensajes de una sesión en orden cronológico."""
    with closing(_conectar(ruta)) as conn:
        filas = conn.execute(
            "SELECT rol, texto, tools, fuentes, latencia_ms, estado, creado FROM mensajes "
            "WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
    return [{**dict(f), "tools": json.loads(f["tools"]), "fuentes": json.loads(f["fuentes"])} for f in filas]


def historial_gemini(session_id: str, ruta=None) -> list[dict]:
    """Pares pregunta/respuesta exitosos en formato de historial de Gemini (para restaurar la memoria).
    Solo texto: los detalles de las llamadas a tools ya están resumidos en las respuestas."""
    historial, pregunta = [], None
    for m in mensajes(session_id, ruta):
        if m["rol"] == "usuario":
            pregunta = m["texto"]
        elif pregunta is not None and m["estado"] == "ok":
            historial += [{"role": "user", "parts": [{"text": pregunta}]},
                          {"role": "model", "parts": [{"text": m["texto"]}]}]
            pregunta = None
    return historial


def sesiones(cliente: str, limite: int = 30, ruta=None) -> list[dict]:
    """Conversaciones de un cliente, de la más reciente a la más antigua."""
    with closing(_conectar(ruta)) as conn:
        filas = conn.execute(
            "SELECT s.id, s.canal, s.titulo, s.creada, s.actualizada, COUNT(m.id) / 2 AS turnos "
            "FROM sesiones s LEFT JOIN mensajes m ON m.session_id = s.id "
            "WHERE s.cliente = ? GROUP BY s.id ORDER BY s.actualizada DESC LIMIT ?",
            (cliente, limite)).fetchall()
    return [dict(f) for f in filas]


def borrar_sesion(session_id: str, ruta=None) -> None:
    with closing(_conectar(ruta)) as conn, conn:
        conn.execute("DELETE FROM sesiones WHERE id = ?", (session_id,))


def metricas(ruta=None) -> dict:
    """Estadísticas globales del agente calculadas sobre los turnos guardados."""
    with closing(_conectar(ruta)) as conn:
        agente = conn.execute(
            "SELECT m.tools, m.latencia_ms, m.estado, s.canal FROM mensajes m "
            "JOIN sesiones s ON s.id = m.session_id WHERE m.rol = 'agente'").fetchall()
        total_sesiones = conn.execute("SELECT COUNT(*) FROM sesiones").fetchone()[0]

    ok = [f for f in agente if f["estado"] == "ok"]
    uso_tools: dict[str, int] = {}
    for f in ok:
        for t in set(json.loads(f["tools"])):
            uso_tools[t] = uso_tools.get(t, 0) + 1
    latencias = sorted(f["latencia_ms"] for f in ok if f["latencia_ms"] is not None)
    por_canal: dict[str, int] = {}
    for f in agente:
        por_canal[f["canal"]] = por_canal.get(f["canal"], 0) + 1
    return {
        "consultas": len(agente),
        "conversaciones": total_sesiones,
        "exitosas": len(ok),
        "con_herramientas": sum(1 for f in ok if json.loads(f["tools"])),
        "latencia_promedio_ms": round(sum(latencias) / len(latencias)) if latencias else None,
        "latencia_mediana_ms": latencias[len(latencias) // 2] if latencias else None,
        "uso_herramientas": dict(sorted(uso_tools.items(), key=lambda x: -x[1])),
        "por_canal": por_canal,
        "errores_cuota": sum(1 for f in agente if f["estado"] == "cuota"),
    }
