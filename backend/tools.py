"""Herramientas (tools) que el agente puede invocar mediante function calling.

Gemini lee el nombre, los type hints y el docstring de cada función para decidir
cuándo usarla, por eso los docstrings describen claramente su propósito y argumentos.
"""
import re
import smtplib
import sqlite3
import unicodedata
from email.message import EmailMessage

import requests

import rag
from config import DB_PATH, SMTP_EMAIL, SMTP_PASSWORD, SMTP_PORT, SMTP_SERVER

# Debe coincidir con data/rag/multas_y_sanciones_urp.txt (casos_prueba.py --offline lo verifica).
TARIFA_MULTA_DIARIA = 1.50
DIAS_SUSPENSION_POR_DIA = 1

_STOPWORDS = {"de", "del", "la", "las", "el", "los", "y", "e", "en", "a", "con", "para", "por",
              "un", "una", "sobre", "libro", "libros", "the", "of", "and"}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Open Library a veces tarda en aceptar la conexión: se reintenta 2 veces.
_http = requests.Session()
_http.mount("https://", requests.adapters.HTTPAdapter(max_retries=2))
_http.headers["User-Agent"] = "AgenteBibliotecaURP/1.0 (proyecto academico)"


# ---------------------------------------------------------------- utilidades internas
def _normalizar(texto: str) -> str:
    """Minúsculas y sin tildes (SQLite LOWER no maneja tildes ni la ñ)."""
    sin_tildes = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower()


def _tokens(texto: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", _normalizar(texto)) if t not in _STOPWORDS]


def _coincide(token: str, palabras: set[str]) -> bool:
    # Prefijo solo con 3+ letras para que "ia" no coincida con "historia".
    return token in palabras or (len(token) >= 3 and any(p.startswith(token) for p in palabras))


def leer_catalogo() -> list[dict]:
    # shortcut: lee la tabla completa y filtra en Python (decenas de filas); usar FTS5 si crece a miles.
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        filas = [dict(r) for r in conn.execute("SELECT * FROM catalogo")]
    for f in filas:
        f.pop("id", None)
        f["disponible"] = f["stock_disponible"] > 0
        f["regimen_acceso"] = ("Solo consulta en sala" if f["solo_consulta_sala"] == 1
                               else "Admite préstamo a domicilio (según reglamento)")
    return filas


def _palabras(fila: dict, *campos: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _normalizar(" ".join(str(fila.get(c) or "") for c in campos))))


# ---------------------------------------------------------------- tools
def buscar_contexto_urp(consulta: str, k: int = 4) -> dict:
    """Busca en los documentos oficiales de la Biblioteca URP (RAG): reglamento de préstamo,
    horarios, multas y sanciones, tesis y repositorio, libros exclusivos, servicios y preguntas
    frecuentes. Úsala para cualquier pregunta sobre normas, plazos, horarios o procedimientos.

    Args:
        consulta: Pregunta o tema en lenguaje natural (ej. "horario de la Sala de Tesis").
        k: Cantidad máxima de fragmentos a recuperar (por defecto 4).
    """
    fragmentos = rag.buscar(consulta, int(k))
    if not fragmentos:
        return {"consulta": consulta, "fragmentos": [],
                "mensaje": "No hay información relevante en los documentos de la biblioteca para esta consulta."}
    return {"consulta": consulta, "fragmentos": fragmentos}


def consultar_disponibilidad_local(termino: str) -> dict:
    """Consulta el catálogo interno (BD local) de la Biblioteca URP: disponibilidad real, stock,
    ubicación, categoría (libro, libro_exclusivo, tesis) y si es solo consulta en sala.

    Args:
        termino: Título, autor, ISBN, código URP (ej. URP-INF-002), categoría o facultad a buscar.
    """
    termino = (termino or "").strip()
    digitos = re.sub(r"[\s-]", "", termino)
    filas = leer_catalogo()
    if re.fullmatch(r"\d{9}[\dXx]|\d{13}", digitos):
        items = [f for f in filas if (f["isbn"] or "") == digitos]
    else:
        tokens = _tokens(termino)
        campos = ("codigo_urp", "isbn", "titulo", "autor", "facultad_area", "categoria")
        items = [f for f in filas if tokens and all(_coincide(t, _palabras(f, *campos)) for t in tokens)]
    for f in items:
        f.pop("temas", None)
    return {"termino_buscado": termino, "total_encontrados": len(items), "items": items}


def consultar_open_library(isbn: str = "", autor: str = "", titulo: str = "") -> dict:
    """Consulta la API pública de Open Library (catálogo externo, no de la URP) por ISBN, autor
    o título para obtener metadatos bibliográficos: título, autores, año, editorial, páginas.

    Args:
        isbn: Código ISBN de 10 o 13 dígitos (con o sin guiones).
        autor: Nombre o apellido del autor.
        titulo: Título o palabras clave del libro.
    """
    isbn_limpio = "".join(c for c in (isbn or "") if c.isalnum())
    try:
        if isbn_limpio:
            r = _http.get(
                "https://openlibrary.org/api/books",
                params={"bibkeys": f"ISBN:{isbn_limpio}", "format": "json", "jscmd": "data"},
                timeout=15,
            )
            r.raise_for_status()
            info = r.json().get(f"ISBN:{isbn_limpio}")
            if not info:
                return {"encontrado": False, "isbn": isbn_limpio,
                        "mensaje": "No se encontraron datos para ese ISBN en Open Library."}
            return {
                "encontrado": True,
                "isbn": isbn_limpio,
                "titulo": info.get("title"),
                "autores": [a.get("name") for a in info.get("authors", [])],
                "fecha_publicacion": info.get("publish_date"),
                "editoriales": [p.get("name") for p in info.get("publishers", [])],
                "numero_paginas": info.get("number_of_pages"),
                "url": info.get("url"),
            }

        if autor or titulo:
            params = {"limit": 5, "fields": "title,author_name,first_publish_year,isbn"}
            if autor:
                params["author"] = autor.strip()
            if titulo:
                params["title"] = titulo.strip()
            r = _http.get("https://openlibrary.org/search.json", params=params, timeout=15)
            r.raise_for_status()
            libros = [
                {"titulo": d.get("title"), "autores": d.get("author_name", []),
                 "anio": d.get("first_publish_year"), "isbn": (d.get("isbn") or [None])[0]}
                for d in r.json().get("docs", [])[:5]
            ]
            return {"encontrado": bool(libros), "criterios": {"autor": autor, "titulo": titulo}, "resultados": libros}

        return {"encontrado": False, "mensaje": "Debes indicar al menos un ISBN, autor o título."}
    except requests.RequestException as e:
        return {"encontrado": False, "error": f"Error al consultar Open Library: {e}"}


def enviar_correo_biblioteca(
    accion: str,
    destinatario: str,
    titulo_item: str,
    codigo_urp: str = "N/A",
    detalle_adicional: str = "",
    confirmado_por_usuario: bool = False,
) -> dict:
    """Prepara o envía un correo para solicitar la reserva de un material o pedir aviso de
    disponibilidad. Si confirmado_por_usuario es False devuelve solo una vista previa (borrador);
    llámala con True únicamente después de que el usuario confirme explícitamente el envío.

    Args:
        accion: Tipo de gestión: 'solicitar_reserva' o 'avisar_disponibilidad'.
        destinatario: Correo electrónico de destino.
        titulo_item: Título del libro, libro exclusivo o tesis.
        codigo_urp: Código interno URP del material (ej. URP-INF-002).
        detalle_adicional: Datos del solicitante (nombre, carrera, código) u otras notas.
        confirmado_por_usuario: True solo si el usuario ya confirmó explícitamente el envío.
    """
    destinatario = (destinatario or "").strip()
    if not _EMAIL_RE.match(destinatario):
        return {"estado": "error_validacion", "mensaje": f"Correo de destino inválido: '{destinatario}'."}
    # Si el código existe en el catálogo, se usa su título real (el modelo a veces solo conoce el código).
    codigo_urp = (codigo_urp or "N/A").strip().upper()
    titulo_item = next((f["titulo"] for f in leer_catalogo() if f["codigo_urp"] == codigo_urp), titulo_item)

    asunto = f"[Biblioteca URP] {accion.replace('_', ' ').title()} - {titulo_item} ({codigo_urp})"
    cuerpo = (
        "Estimado equipo / usuario,\n\n"
        "Se registra la siguiente gestión en el sistema de Biblioteca URP:\n"
        f"- Acción: {accion}\n"
        f"- Material: {titulo_item}\n"
        f"- Código URP: {codigo_urp}\n"
        f"- Destinatario: {destinatario}\n"
        f"- Detalle: {detalle_adicional or 'Sin observaciones adicionales'}\n\n"
        "Saludos cordiales,\nAsistente Virtual - Biblioteca Central URP"
    )
    correo = {"para": destinatario, "asunto": asunto, "cuerpo": cuerpo}

    if not confirmado_por_usuario:
        return {"estado": "pendiente_confirmacion",
                "mensaje": "Vista previa lista. Pide al usuario que confirme los datos antes de enviar.",
                "borrador": correo}

    if not SMTP_EMAIL or not SMTP_PASSWORD:
        return {"estado": "simulado_sin_smtp",
                "mensaje": "Correo simulado correctamente (no se configuraron SMTP_EMAIL y SMTP_PASSWORD).",
                "enviado": correo}

    try:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = asunto, SMTP_EMAIL, destinatario
        msg.set_content(cuerpo)
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.send_message(msg)
        return {"estado": "enviado", "para": destinatario, "asunto": asunto}
    except Exception as e:
        return {"estado": "error_envio", "detalle": str(e)}


def calcular_multa(dias_retraso: int, cantidad_libros: int = 1) -> dict:
    """Calcula la multa por devolución tardía según el reglamento de la Biblioteca URP:
    días de retraso × tarifa diaria × cantidad de libros, más los días de suspensión del
    préstamo a domicilio.

    Args:
        dias_retraso: Días calendario de retraso en la devolución (entero >= 0).
        cantidad_libros: Número de libros devueltos con ese retraso (por defecto 1).
    """
    dias, libros = int(dias_retraso), int(cantidad_libros)
    if dias < 0 or libros < 1:
        return {"error": "dias_retraso debe ser >= 0 y cantidad_libros >= 1."}
    return {
        "dias_retraso": dias,
        "cantidad_libros": libros,
        "tarifa_diaria_por_libro": TARIFA_MULTA_DIARIA,
        "moneda": "PEN (soles)",
        "monto_total": round(dias * TARIFA_MULTA_DIARIA * libros, 2),
        "dias_suspension_prestamo": dias * DIAS_SUSPENSION_POR_DIA,
        "base_normativa": "multas_y_sanciones_urp.txt (MULTAS_POR_DEVOLUCION_TARDIA)",
    }


def recomendar_libros(tema: str = "", autor: str = "", facultad: str = "", limite: int = 5) -> dict:
    """Recomienda materiales del catálogo interno URP por tema, autor y/o facultad, priorizando
    los que tienen ejemplares disponibles. Indica al menos uno de los tres criterios.

    Args:
        tema: Tema o palabras clave (ej. "inteligencia artificial", "programación", "novela").
        autor: Nombre o apellido del autor.
        facultad: Facultad o área (ej. "Ingeniería Informática", "Arquitectura").
        limite: Máximo de recomendaciones (por defecto 5).
    """
    t_tema, t_autor, t_fac = _tokens(tema), _tokens(autor), _tokens(facultad)
    if not (t_tema or t_autor or t_fac):
        return {"total": 0, "mensaje": "Indica un tema, autor o facultad.", "recomendaciones": []}

    recomendaciones = []
    for f in leer_catalogo():
        if t_autor and not all(_coincide(t, _palabras(f, "autor")) for t in t_autor):
            continue
        if t_fac and not all(_coincide(t, _palabras(f, "facultad_area")) for t in t_fac):
            continue
        puntaje = sum(_coincide(t, _palabras(f, "titulo", "temas", "facultad_area")) for t in t_tema)
        if t_tema and puntaje == 0:
            continue
        recomendaciones.append((puntaje, f["disponible"], f))

    recomendaciones.sort(key=lambda x: (x[0], x[1]), reverse=True)
    items = [
        {k: f[k] for k in ("codigo_urp", "titulo", "autor", "facultad_area", "categoria", "ubicacion",
                           "stock_disponible", "disponible", "regimen_acceso")}
        for _, _, f in recomendaciones[: max(1, int(limite))]
    ]
    return {"criterios": {"tema": tema, "autor": autor, "facultad": facultad},
            "total": len(items), "recomendaciones": items}


HERRAMIENTAS = [
    buscar_contexto_urp,
    consultar_disponibilidad_local,
    consultar_open_library,
    enviar_correo_biblioteca,
    calcular_multa,
    recomendar_libros,
]
MAPA_HERRAMIENTAS = {f.__name__: f for f in HERRAMIENTAS}
