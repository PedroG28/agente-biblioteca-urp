"""Herramientas (tools) que el agente puede invocar mediante function calling.

Gemini lee el nombre, los type hints y el docstring de cada función para decidir
cuándo usarla, por eso los docstrings describen claramente su propósito y argumentos.
"""
import base64
import re
import smtplib
import sqlite3
import unicodedata
from datetime import date
from email.message import EmailMessage
from email.utils import formataddr

import requests

import rag
import reservas
from config import (DB_PATH, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN, SMTP_EMAIL,
                    SMTP_PASSWORD, SMTP_PORT, SMTP_SERVER)

# Página oficial de la Biblioteca Central: "3 días de suspensión por cada día de retraso", sin multa en dinero.
# Debe coincidir con data/rag/multas_y_sanciones_urp.txt (casos_prueba.py --offline lo verifica).
DIAS_SUSPENSION_POR_DIA = 3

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
    horarios, sanciones, tesis y repositorio, libros exclusivos, servicios y preguntas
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

    return enviar_correo(destinatario, asunto, cuerpo)


def enviar_correo(destinatario: str, asunto: str, cuerpo: str, cuerpo_html: str | None = None) -> dict:
    """Envía un correo (texto plano y, si se da, versión HTML) por la API de Gmail si GMAIL_REFRESH_TOKEN
    está configurado, o si no por SMTP; sin credenciales lo simula (no lo usa el agente directamente)."""
    usa_api = bool(SMTP_EMAIL and GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET and GMAIL_REFRESH_TOKEN)
    if not usa_api and not (SMTP_EMAIL and SMTP_PASSWORD):
        return {"estado": "simulado_sin_smtp",
                "mensaje": "Correo simulado correctamente (no se configuraron SMTP_EMAIL y SMTP_PASSWORD).",
                "enviado": {"para": destinatario, "asunto": asunto, "cuerpo": cuerpo}}
    try:
        msg = EmailMessage()
        msg["Subject"], msg["To"] = asunto, destinatario
        msg["From"] = formataddr(("Palma · Biblioteca URP", SMTP_EMAIL))
        msg.set_content(cuerpo)
        if cuerpo_html:
            msg.add_alternative(cuerpo_html, subtype="html")
        if usa_api:
            _enviar_por_api_gmail(msg)
            return {"estado": "enviado", "para": destinatario, "asunto": asunto}
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.send_message(msg)
        return {"estado": "enviado", "para": destinatario, "asunto": asunto}
    except Exception as e:
        return {"estado": "error_envio", "para": destinatario, "detalle": str(e)}


def _enviar_por_api_gmail(msg: EmailMessage) -> None:
    """Envía el mensaje con la API REST de Gmail (HTTPS): cambia el refresh token por un access token y lo manda."""
    token = _http.post("https://oauth2.googleapis.com/token", timeout=15, data={
        "client_id": GMAIL_CLIENT_ID, "client_secret": GMAIL_CLIENT_SECRET,
        "refresh_token": GMAIL_REFRESH_TOKEN, "grant_type": "refresh_token"})
    token.raise_for_status()
    r = _http.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", timeout=15,
                   headers={"Authorization": f"Bearer {token.json()['access_token']}"},
                   json={"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()})
    if not r.ok:
        raise RuntimeError(f"API de Gmail {r.status_code}: {r.text[:200]}")


def calcular_sancion(dias_retraso: int) -> dict:
    """Calcula la sanción por devolver tarde un libro prestado a domicilio en la Biblioteca URP:
    3 días de suspensión del préstamo a domicilio por cada día de retraso. La URP no cobra multa
    en dinero; además, quien no devuelve el libro a tiempo no puede matricularse el semestre siguiente.

    Args:
        dias_retraso: Días de retraso en la devolución (entero >= 0).
    """
    dias = int(dias_retraso)
    if dias < 0:
        return {"error": "dias_retraso debe ser >= 0."}
    return {
        "dias_retraso": dias,
        "dias_suspension_prestamo": dias * DIAS_SUSPENSION_POR_DIA,
        "regla": f"{DIAS_SUSPENSION_POR_DIA} días de suspensión por cada día de retraso",
        "multa_en_dinero": "No aplica: la Biblioteca Central sanciona con suspensión, no con multas económicas.",
        "consecuencia_adicional": "Si no devuelve el libro a tiempo, no podrá matricularse en el siguiente semestre.",
        "base_normativa": "multas_y_sanciones_urp.txt (SUSPENSION_POR_DEVOLUCION_TARDIA)",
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


def _resolver_recurso(tipo: str, recurso: str) -> dict:
    """Identifica el libro o espacio que pide el usuario: {'recurso','nombre','stock'} o {'error'/'opciones'}."""
    texto = (recurso or "").strip()
    if tipo == "espacio":
        if texto in reservas.ESPACIOS:
            return {"recurso": texto, "nombre": reservas.ESPACIOS[texto]["nombre"], "stock": 0}
        pedidas = set(_tokens(texto))
        candidatos = [(len(pedidas & set(_tokens(e["nombre"] + " " + id_))), id_) for id_, e in reservas.ESPACIOS.items()]
        mejor = max((p for p, _ in candidatos), default=0)
        ids = [id_ for p, id_ in candidatos if p == mejor and p > 0]
        if len(ids) == 1:
            return {"recurso": ids[0], "nombre": reservas.ESPACIOS[ids[0]]["nombre"], "stock": 0}
        return {"opciones": [{"id": i, "nombre": e["nombre"], "cupos_por_hora": e["cupos"],
                              "turno": "solo mañana (8:00-14:00)" if e["solo_manana"] else "todo el horario"}
                             for i, e in reservas.ESPACIOS.items()]}
    if tipo != "libro":
        return {"error": "tipo debe ser 'libro' o 'espacio'."}
    catalogo = leer_catalogo()
    exacto = [f for f in catalogo if f["codigo_urp"].lower() == texto.lower()]
    items = exacto or consultar_disponibilidad_local(texto)["items"] if texto else []
    if len(items) != 1:
        return {"opciones": [{"codigo_urp": f["codigo_urp"], "titulo": f["titulo"]} for f in items[:8]],
                "error": "No encontré ese libro en el catálogo." if not items else "Hay varios libros; pide al usuario que elija uno."}
    libro = next(f for f in catalogo if f["codigo_urp"] == items[0]["codigo_urp"])
    if libro["stock_disponible"] <= 0:
        return {"error": f"'{libro['titulo']}' no tiene ejemplares disponibles para apartar. Ofrece avisar por correo cuando haya."}
    return {"recurso": libro["codigo_urp"], "nombre": libro["titulo"], "stock": libro["stock_disponible"],
            "solo_consulta_sala": bool(libro["solo_consulta_sala"])}


def ver_horarios_reserva(tipo: str, recurso: str = "", fecha: str = "") -> dict:
    """Muestra los horarios libres para reservar en la Biblioteca Central URP un libro (para recogerlo)
    o un espacio (módulo de lectura, computadora o puesto en la Sala de Tesis). Los bloques son de
    1 hora dentro del horario oficial (L-V 8:00-22:00, sábados 8:00-17:00, domingos cerrado).
    Úsala después de pedir al usuario su correo @urp.edu.pe y su código de alumno.
    Si el espacio no es claro, llámala con recurso vacío para listar los espacios reservables.

    Args:
        tipo: 'libro' o 'espacio'.
        recurso: Código URP o título del libro, o el nombre/id del espacio.
        fecha: Día en formato AAAA-MM-DD; vacío = los próximos días.
    """
    r = _resolver_recurso(tipo, recurso)
    if "recurso" not in r:
        return {"fecha_actual_de_referencia": reservas.ahora_lima().date().isoformat(), **r}
    ahora = reservas.ahora_lima()
    try:
        desde, dias = (date.fromisoformat(fecha), 1) if fecha else (ahora.date(), 4)
    except ValueError:
        return {"error": "fecha debe tener el formato AAAA-MM-DD."}
    libres = reservas.horarios_libres(tipo, r["recurso"], desde, dias, r["stock"], ahora)
    return {
        # Solo como referencia para entender "mañana" o "el lunes"; no indica que hoy haya horarios.
        "fecha_actual_de_referencia": f"{ahora.date().isoformat()} ({reservas.DIAS[ahora.weekday()]}), hora actual {ahora:%H:%M}",
        "tipo": tipo, "recurso": r["recurso"], "nombre": r["nombre"],
        "nota": ("El ejemplar se aparta para recogerlo en la hora elegida; los libros solo de sala se leen en sala."
                 if tipo == "libro" else "Cada bloque dura 1 hora."),
        "como_leer": ("'libre' trae los rangos con cupo (ej. 'de 08:00 a 22:00' = se puede empezar a cualquier hora "
                      "desde las 08:00 hasta las 21:00). Al usuario dile los rangos; para reservar usa una de 'horas_de_inicio'. "
                      "Ofrece SOLO los días que aparecen en 'horarios_libres': si un día no está (por ejemplo hoy), no tiene horarios."),
        "horarios_libres": libres or "No hay horarios libres en esas fechas.",
    }


def reservar(tipo: str, recurso: str, fecha: str, hora: str, correo_urp: str, codigo_alumno: str,
             nombre: str = "", confirmado_por_usuario: bool = False) -> dict:
    """Reserva un libro (para recogerlo) o un espacio de la Biblioteca Central URP en un bloque de 1 hora.
    Si confirmado_por_usuario es False solo valida y devuelve un resumen para que el usuario lo confirme;
    llámala con True únicamente después de que el usuario confirme explícitamente. La reserva queda
    'pendiente' hasta que el personal de la biblioteca la confirme.

    Args:
        tipo: 'libro' o 'espacio'.
        recurso: Código URP o título del libro, o el id/nombre del espacio (de ver_horarios_reserva).
        fecha: Día en formato AAAA-MM-DD.
        hora: Hora de inicio del bloque, ej. '10:00'.
        correo_urp: Correo institucional del usuario (debe terminar en @urp.edu.pe).
        codigo_alumno: Código de alumno URP (solo números).
        nombre: Nombre del usuario (opcional).
        confirmado_por_usuario: True solo si el usuario ya confirmó explícitamente la reserva.
    """
    r = _resolver_recurso(tipo, recurso)
    if "recurso" not in r:
        return {"estado": "error_validacion", **r}
    m = re.fullmatch(r"\s*(\d{1,2})(?::00)?\s*(h|hrs?)?\s*", hora or "")
    if not m:
        return {"estado": "error_validacion", "mensaje": "hora debe ser el inicio de un bloque, ej. '10:00'."}
    datos = dict(tipo=tipo, recurso=r["recurso"], recurso_nombre=r["nombre"], fecha=fecha.strip(), hora=int(m.group(1)),
                 correo=correo_urp or "", codigo_alumno=codigo_alumno or "", nombre=nombre or "", stock_disponible=r["stock"])
    if not confirmado_por_usuario:
        error = reservas.validar(**datos)  # mismas reglas que al guardar, sin guardar nada
        if error:
            return {"estado": "error_validacion", "mensaje": error}
        return {"estado": "pendiente_confirmacion",
                "mensaje": "Muestra este resumen y pide al usuario que confirme (sí/no) antes de reservar.",
                "resumen": {"que": r["nombre"], "tipo": tipo, "fecha": datos["fecha"],
                            "dia": reservas.DIAS[date.fromisoformat(datos["fecha"]).weekday()],
                            "bloque": f"{datos['hora']:02d}:00 - {datos['hora'] + 1:02d}:00",
                            "correo": datos["correo"].strip().lower(), "codigo_alumno": datos["codigo_alumno"].strip()}}
    hecha = reservas.crear(**datos)
    if "error" in hecha:
        return {"estado": "error_validacion", "mensaje": hecha["error"]}
    aviso = enviar_correo(hecha["correo"], *reservas.correo_reserva(hecha))  # para que verifique día y hora
    return {"estado": "reservada_pendiente",
            "mensaje": "Reserva registrada. Queda pendiente de confirmación por el personal de la biblioteca.",
            "reserva": {k: hecha[k] for k in ("codigo", "recurso_nombre", "fecha", "hora", "correo", "estado")},
            "correo_verificacion": aviso["estado"]}


HERRAMIENTAS = [
    buscar_contexto_urp,
    consultar_disponibilidad_local,
    consultar_open_library,
    enviar_correo_biblioteca,
    calcular_sancion,
    recomendar_libros,
    ver_horarios_reserva,
    reservar,
]
MAPA_HERRAMIENTAS = {f.__name__: f for f in HERRAMIENTAS}
