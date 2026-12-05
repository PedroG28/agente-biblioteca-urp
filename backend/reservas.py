"""Reservas de libros y espacios de la Biblioteca Central URP (SQLite: data/reservas.db).

Los horarios salen de la página oficial (https://www.urp.edu.pe/oficinas/biblioteca-central/):
lunes a viernes 8:00-22:00, sábados 8:00-17:00, domingos cerrado; la Sala de Ciencias solo
atiende en el turno mañana. Las reservas se hacen en bloques de 1 hora.

- Libro: se aparta un ejemplar para recogerlo en el bloque elegido. Respeta el reglamento
  (de 1 a 2 libros por día por alumno) y no aparta más ejemplares de los disponibles.
- Espacio: un puesto en un módulo o sala, con cupos por bloque.

El agente crea reservas en estado 'pendiente'; el personal las confirma, marca como atendidas
o cancela desde el panel administrativo.
"""
import html
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

from config import DB_DIR

RESERVAS_DB_PATH = DB_DIR / "reservas.db"
LIMA = timezone(timedelta(hours=-5))  # Perú no usa horario de verano

# Horario oficial por día de la semana (0 = lunes): (hora de apertura, hora de cierre).
HORARIO = {0: (8, 22), 1: (8, 22), 2: (8, 22), 3: (8, 22), 4: (8, 22), 5: (8, 17)}
# shortcut: la URP no publica a qué hora termina el turno mañana de Ciencias; se asume 14:00. Ajustar con la biblioteca.
FIN_TURNO_MANANA = 14
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
LIBROS_POR_DIA = 2  # reglamento: "01 a 02 libros por día"
DIAS_ADELANTE = 7

# shortcut: la URP no publica aforos; los cupos por bloque son supuestos. Ajustar con la biblioteca.
ESPACIOS = {
    "modulo-hemeroteca": {"nombre": "Módulo de lectura individual · Hemeroteca (1er piso)", "cupos": 4, "solo_manana": False},
    "puesto-tesis": {"nombre": "Puesto de consulta · Sala de Tesis (2do piso)", "cupos": 4, "solo_manana": False},
    "modulo-ciencias": {"nombre": "Módulo de lectura individual · Sala de Ciencias (3er piso)", "cupos": 4, "solo_manana": True},
    "computadora-ciencias": {"nombre": "Módulo de búsqueda con computadora · Sala de Ciencias (3er piso)", "cupos": 2, "solo_manana": True},
}
ESTADOS = ("pendiente", "confirmada", "atendida", "cancelada")
ACTIVAS = ("pendiente", "confirmada")

CORREO_URP = re.compile(r"^[\w.+-]+@urp\.edu\.pe$", re.IGNORECASE)
CODIGO_ALUMNO = re.compile(r"^\d{6,12}$")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS reservas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,            -- 'libro' | 'espacio'
    recurso TEXT NOT NULL,         -- código del libro o id del espacio
    recurso_nombre TEXT NOT NULL,
    fecha TEXT NOT NULL,           -- YYYY-MM-DD
    hora INTEGER NOT NULL,         -- inicio del bloque de 1 hora (8 = 08:00)
    correo TEXT NOT NULL,
    codigo_alumno TEXT NOT NULL,
    nombre TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL DEFAULT 'pendiente',
    creada TEXT NOT NULL,
    actualizada TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reservas_fecha ON reservas(fecha, hora);
"""


def _conectar(ruta=None) -> sqlite3.Connection:
    conn = sqlite3.connect(ruta or RESERVAS_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(ESQUEMA)
    return conn


def ahora_lima() -> datetime:
    return datetime.now(LIMA)


def bloques_del_dia(dia: date, solo_manana: bool = False) -> list[int]:
    """Horas de inicio de los bloques en que la biblioteca atiende ese día (vacío si está cerrada)."""
    if dia.weekday() not in HORARIO:
        return []
    abre, cierra = HORARIO[dia.weekday()]
    return list(range(abre, min(cierra, FIN_TURNO_MANANA) if solo_manana else cierra))


def _ocupados(conn, fecha: str, recurso: str) -> dict[int, int]:
    filas = conn.execute(
        f"SELECT hora, COUNT(*) n FROM reservas WHERE fecha = ? AND recurso = ? AND estado IN {ACTIVAS} GROUP BY hora",
        (fecha, recurso)).fetchall()
    return {f["hora"]: f["n"] for f in filas}


def _cupos(conn, tipo: str, recurso: str, fecha: str, stock_disponible: int) -> int:
    """Cupos por bloque: el aforo del espacio, o los ejemplares disponibles menos los ya apartados ese día."""
    if tipo == "espacio":
        return ESPACIOS[recurso]["cupos"]
    apartados = conn.execute(
        f"SELECT COUNT(*) FROM reservas WHERE fecha = ? AND recurso = ? AND estado IN {ACTIVAS}",
        (fecha, recurso)).fetchone()[0]
    return max(stock_disponible - apartados, 0)


def horarios_libres(tipo: str, recurso: str, desde: date, dias: int, stock_disponible: int = 0,
                    ahora: datetime | None = None, ruta=None) -> list[dict]:
    """Bloques con cupo para un libro o espacio, día por día (omite días cerrados y horas pasadas)."""
    ahora = ahora or ahora_lima()
    solo_manana = tipo == "espacio" and ESPACIOS[recurso]["solo_manana"]
    salida = []
    with closing(_conectar(ruta)) as conn:
        for i in range(dias):
            dia = desde + timedelta(days=i)
            fecha = dia.isoformat()
            ocupados = _ocupados(conn, fecha, recurso)
            cupos = _cupos(conn, tipo, recurso, fecha, stock_disponible)
            if tipo == "libro":  # un libro apartado ocupa el ejemplar todo el día, no un bloque
                libres = [h for h in bloques_del_dia(dia) if cupos > 0]
            else:
                libres = [h for h in bloques_del_dia(dia, solo_manana) if ocupados.get(h, 0) < cupos]
            libres = [h for h in libres if dia > ahora.date() or h > ahora.hour]
            if libres:
                salida.append({"fecha": fecha, "dia": DIAS[dia.weekday()], "libre": rangos(libres),
                               "horas_de_inicio": [f"{h:02d}:00" for h in libres]})
    return salida


def rangos(horas: list[int]) -> list[str]:
    """Une bloques seguidos en rangos legibles: [8, 9, 10, 15] -> ['de 08:00 a 11:00', 'de 15:00 a 16:00'].
    Así el agente dice "de 08:00 a 22:00" y no confunde el último inicio (21:00) con la hora de cierre."""
    salida, inicio = [], None
    for i, h in enumerate(horas):
        inicio = h if inicio is None else inicio
        if i + 1 == len(horas) or horas[i + 1] != h + 1:
            salida.append(f"de {inicio:02d}:00 a {h + 1:02d}:00")
            inicio = None
    return salida


PIE_CORREO = ("Biblioteca Central · Universidad Ricardo Palma\n"
              "Pabellón A · Av. Benavides 5440, Santiago de Surco · (01) 708-0000 · biblioteca@urp.edu.pe\n"
              "Proyecto académico (curso Redes Neuronales Artificiales, URP): no es un canal oficial de la universidad.")
# Los correos necesitan la imagen en una URL pública: se sirve desde frontend/public en Vercel.
LOGO_CORREO = "https://agente-biblioteca-urp.vercel.app/urp-logo-blanco.png"


def correo_reserva(r: dict) -> tuple[str, str, str]:
    """Asunto, texto plano y HTML del correo al alumno: al registrar la reserva ('pendiente', para que
    verifique día y hora) o cuando la biblioteca la confirma ('confirmada')."""
    dia = date.fromisoformat(r["fecha"])
    fecha = f"{DIAS[dia.weekday()].capitalize()} {dia.day:02d}/{dia.month:02d}/{dia.year}"
    bloque = f"{r['hora']:02d}:00 a {r['hora'] + 1:02d}:00"
    es_libro = r["tipo"] == "libro"
    material = f"{r['recurso_nombre']} ({r['recurso']})" if es_libro else r["recurso_nombre"]
    if r.get("estado") == "pendiente":
        asunto = f"[Biblioteca URP] Reserva {r['codigo']} registrada: verifica tu horario"
        titulo = "Recibimos tu reserva"
        intro = ("Revisa que el día y la hora sean correctos. La reserva queda pendiente hasta que el personal "
                 "de la biblioteca la confirme; te enviaremos otro correo cuando eso pase.")
        nota = "Si algún dato no es correcto, responde a este correo para anularla."
    else:
        asunto = f"[Biblioteca URP] Reserva {r['codigo']} confirmada"
        titulo = "Tu reserva está confirmada"
        intro = ("Tu libro está apartado. Recógelo en el mostrador de la sala correspondiente." if es_libro
                 else "Tu lugar está reservado.")
        nota = "Presenta tu carné universitario o DNI al llegar. Si no puedes asistir, avísanos para liberar el cupo."
    filas = [("Código", r["codigo"]), ("Libro" if es_libro else "Espacio", material),
             ("Fecha", fecha), ("Hora de entrada", bloque)]

    texto = (f"Hola{' ' + r['nombre'] if r.get('nombre') else ''},\n\n{titulo}. {intro}\n\n"
             + "".join(f"{k}: {v}\n" for k, v in filas) + f"\n{nota}\n\n{PIE_CORREO}")
    e = html.escape  # nombre y recurso vienen del usuario/catálogo
    celdas = "".join(f'<tr><td style="padding:8px 12px;color:#5b6b63;width:130px">{e(k)}</td>'
                     f'<td style="padding:8px 12px;font-weight:600;color:#1f2a24">{e(v)}</td></tr>' for k, v in filas)
    pie = "<br>".join(e(l) for l in PIE_CORREO.splitlines())
    cuerpo_html = f"""<!doctype html><html><body style="margin:0;background:#f2f5f3;font-family:Arial,Helvetica,sans-serif">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f2f5f3;padding:24px 0"><tr><td align="center">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%;background:#ffffff;border-radius:10px;overflow:hidden">
<tr><td style="background:#0b6b3a;padding:20px 28px;color:#ffffff">
<img src="{LOGO_CORREO}" width="150" height="49" alt="Universidad Ricardo Palma" style="display:block;border:0;margin:0 0 10px">
<span style="font-size:16px;font-weight:700">Palma · Biblioteca Central</span></td></tr>
<tr><td style="padding:28px">
<p style="margin:0 0 6px;font-size:22px;font-weight:700;color:#1f2a24">{e(titulo)}</p>
<p style="margin:0 0 20px;font-size:15px;line-height:1.5;color:#3d4a43">Hola{e(' ' + r['nombre']) if r.get('nombre') else ''}, {e(intro)}</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f2f5f3;border-radius:8px;font-size:15px">{celdas}</table>
<p style="margin:20px 0 0;font-size:14px;line-height:1.5;color:#3d4a43">{e(nota)}</p>
</td></tr>
<tr><td style="padding:16px 28px;background:#fafbfa;border-top:1px solid #e3e8e5;font-size:12px;line-height:1.5;color:#7a877f">{pie}</td></tr>
</table></td></tr></table></body></html>"""
    return asunto, texto, cuerpo_html


def _error(conn, tipo: str, recurso: str, fecha: str, hora: int, correo: str, codigo_alumno: str,
           stock_disponible: int, ahora: datetime) -> str | None:
    """Motivo por el que la reserva no se puede hacer, o None si es válida."""
    if not CORREO_URP.match(correo):
        return "El correo debe ser institucional de la URP (termina en @urp.edu.pe)."
    if not CODIGO_ALUMNO.match(codigo_alumno):
        return "El código de alumno debe tener solo números (entre 6 y 12 dígitos)."
    try:
        dia = date.fromisoformat(fecha)
    except ValueError:
        return "Fecha inválida: usa el formato AAAA-MM-DD."
    if not ahora.date() <= dia <= ahora.date() + timedelta(days=DIAS_ADELANTE):
        return f"Solo se puede reservar desde hoy hasta {DIAS_ADELANTE} días adelante."
    solo_manana = tipo == "espacio" and ESPACIOS[recurso]["solo_manana"]
    if hora not in bloques_del_dia(dia, solo_manana) or (dia == ahora.date() and hora <= ahora.hour):
        return f"La biblioteca no atiende ese bloque ({DIAS[dia.weekday()]} {hora:02d}:00) o ya pasó."
    mismas = conn.execute(
        f"SELECT tipo, hora FROM reservas WHERE fecha = ? AND codigo_alumno = ? AND estado IN {ACTIVAS}",
        (fecha, codigo_alumno)).fetchall()
    if tipo == "libro" and sum(1 for m in mismas if m["tipo"] == "libro") >= LIBROS_POR_DIA:
        return f"El reglamento permite de 1 a {LIBROS_POR_DIA} libros por día; ya tienes {LIBROS_POR_DIA} reservados ese día."
    if tipo == "espacio" and any(m["tipo"] == "espacio" and m["hora"] == hora for m in mismas):
        return "Ya tienes un espacio reservado en ese mismo bloque."
    cupos = _cupos(conn, tipo, recurso, fecha, stock_disponible)
    usados = 0 if tipo == "libro" else _ocupados(conn, fecha, recurso).get(hora, 0)
    if usados >= cupos:
        return "Ese bloque ya no tiene cupo." if tipo == "espacio" else "No quedan ejemplares disponibles para apartar ese día."
    return None


def validar(tipo: str, recurso: str, fecha: str, hora: int, correo: str, codigo_alumno: str,
            stock_disponible: int = 0, ahora: datetime | None = None, ruta=None, **_) -> str | None:
    """Comprueba la reserva sin guardarla (para mostrar el resumen antes de que el usuario confirme)."""
    with closing(_conectar(ruta)) as conn:
        return _error(conn, tipo, recurso, fecha.strip(), hora, correo.strip().lower(), codigo_alumno.strip(),
                      stock_disponible, ahora or ahora_lima())


def crear(tipo: str, recurso: str, recurso_nombre: str, fecha: str, hora: int, correo: str, codigo_alumno: str,
          nombre: str = "", stock_disponible: int = 0, ahora: datetime | None = None, ruta=None) -> dict:
    """Valida y guarda una reserva en estado 'pendiente'. Devuelve la reserva o {'error': ...}."""
    ahora = ahora or ahora_lima()
    fecha, correo, codigo_alumno = fecha.strip(), correo.strip().lower(), codigo_alumno.strip()
    momento = ahora.isoformat(timespec="seconds")
    with closing(_conectar(ruta)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")  # evita que dos reservas simultáneas tomen el último cupo
        error = _error(conn, tipo, recurso, fecha, hora, correo, codigo_alumno, stock_disponible, ahora)
        if error:
            return {"error": error}
        cur = conn.execute(
            "INSERT INTO reservas (tipo, recurso, recurso_nombre, fecha, hora, correo, codigo_alumno, nombre, estado, creada, actualizada)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (tipo, recurso, recurso_nombre, fecha, hora, correo, codigo_alumno, nombre.strip()[:100], "pendiente", momento, momento))
        return obtener(cur.lastrowid, conn=conn)


def obtener(id_: int, conn=None, ruta=None) -> dict | None:
    if conn is None:
        with closing(_conectar(ruta)) as c:
            return obtener(id_, conn=c)
    fila = conn.execute("SELECT * FROM reservas WHERE id = ?", (id_,)).fetchone()
    return {**dict(fila), "codigo": f"R-{fila['id']:05d}"} if fila else None


def listar(desde: str, hasta: str, ruta=None) -> list[dict]:
    with closing(_conectar(ruta)) as conn:
        filas = conn.execute("SELECT * FROM reservas WHERE fecha BETWEEN ? AND ? ORDER BY fecha, hora, id",
                             (desde, hasta)).fetchall()
    return [{**dict(f), "codigo": f"R-{f['id']:05d}"} for f in filas]


def cambiar_estado(id_: int, estado: str, ruta=None) -> dict | None:
    if estado not in ESTADOS:
        raise ValueError(f"Estado inválido: {estado}")
    with closing(_conectar(ruta)) as conn, conn:
        conn.execute("UPDATE reservas SET estado = ?, actualizada = ? WHERE id = ?",
                     (estado, ahora_lima().isoformat(timespec="seconds"), id_))
        return obtener(id_, conn=conn)
