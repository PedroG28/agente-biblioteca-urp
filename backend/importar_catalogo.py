"""Importa libros REALES del catálogo en línea de la URP (AbsysNet OPAC) a data/catalogo_real_urp.json.

Se corre una sola vez (o cuando se quiera refrescar): crear_bd.py lee ese JSON y lo agrega a la
BD local junto a los 12 registros originales del notebook. Así el agente consulta una BD local
(como pide el enunciado) con datos reales, sin depender del servidor de la universidad en la demo.

    python importar_catalogo.py          # luego: python crear_bd.py

Hace una búsqueda por tema, con pausa entre peticiones para no cargar el servidor de la URP.
"""
import html
import json
import re
import sys
import time
import unicodedata

from urllib.parse import urlencode

import requests

from config import DATA_DIR

OPAC = "https://biblioteca.urp.edu.pe"
SALIDA = DATA_DIR / "catalogo_real_urp.json"
PAUSA_S = 1.5
MAX_PAGINAS = 3  # AbsysNet muestra 10 registros por página

# Cuántos registros se guardan por búsqueda, según qué se busca.
LIMITE = {"libro": 12, "tesis": 12, "coleccion": 25}
BUSQUEDAS = [(t, "libro") for t in [
    "inteligencia artificial", "machine learning", "redes neuronales", "python programación", "algoritmos",
    "base de datos", "ingeniería de software", "redes de computadoras", "electrónica", "mecatrónica",
    "estadística", "física", "química", "biología", "cálculo", "concreto armado", "estructuras",
    "arquitectura diseño", "urbanismo", "arquitectura peruana",
    "derecho constitucional", "derecho civil", "derecho penal",
    "economía", "contabilidad", "administración de proyectos", "marketing", "turismo",
    "psicología", "educación", "filosofía", "traducción", "historia del perú", "literatura peruana",
    "cien años de soledad", "la ciudad y los perros", "tradiciones peruanas",
]] + [(f"tesis {t}", "tesis") for t in [
    # Tesis sustentadas en la URP (tipo de material TESIS)
    "ingeniería informática", "ingeniería civil", "ingeniería electrónica", "ingeniería industrial",
    "ingeniería mecatrónica", "arquitectura", "derecho", "psicología", "contabilidad", "administración",
    "economía", "turismo", "traducción", "biología", "medicina",
]] + [(t, "coleccion") for t in [
    # Colecciones especiales de lectura interna (los "libros exclusivos" de la URP)
    "Rada Jordán", "Miró Quesada", "Ugarte Chamorro", "Instituto Lingüístico de Verano",
]]
# Salas de las colecciones especiales: según la página oficial son de lectura interna (solo en sala).
COLECCIONES_ESPECIALES = ("RADA", "QUESADA", "UGARTE")

# El orden de relevancia de AbsysNet no es confiable, así que el área se deduce de la sala real
# donde está el ejemplar (no del término buscado).
AREA_POR_SALA = [
    ("RADA", "Colecciones especiales"), ("QUESADA", "Colecciones especiales"), ("UGARTE", "Colecciones especiales"),
    # Antes que "CIENCIAS": "Facultad de Ciencias Económicas" no es la Sala de Ciencias.
    ("ECONOMIC", "Ciencias Económicas"), ("CONTAB", "Ciencias Económicas"), ("BIOLOG", "Ciencias Biológicas"), ("MEDICINA", "Medicina"),
    ("TECNOLOG", "Ingeniería"), ("INGENIER", "Ingeniería"), ("CIENCIAS", "Ciencias"), ("ARQUITECTURA", "Arquitectura"),
    ("LENGUAS MODERNAS", "Humanidades y Lenguas Modernas"), ("HUMANIDADES", "Humanidades y Lenguas Modernas"),
    ("HEMEROTECA", "Humanidades y Lenguas Modernas"), ("REFERENCIA", "Humanidades y Lenguas Modernas"),
    ("DERECHO", "Derecho"), ("PSICOLOG", "Psicología"), ("TESIS", "Tesis"),
]


# Las tesis llevan la carrera en el prefijo del código (ej. "INF T A16 2020"): es más fiable que la nota de grado.
AREA_POR_PREFIJO_TESIS = {
    "INF": "Ingeniería", "IC": "Ingeniería", "IE": "Ingeniería", "II": "Ingeniería", "IM": "Ingeniería",
    "TAU": "Arquitectura", "DER": "Derecho", "PSI": "Psicología", "BIO": "Ciencias Biológicas", "VET": "Ciencias Biológicas",
    "CON": "Ciencias Económicas", "CONT": "Ciencias Económicas", "ADG": "Ciencias Económicas", "ADM": "Ciencias Económicas",
    "ECO": "Ciencias Económicas", "EDU": "Humanidades y Lenguas Modernas",
}


def area_de(sala: str) -> str:
    sala = sala.upper()
    return next((area for clave, area in AREA_POR_SALA if clave in sala), "General")


def clave_libro(titulo: str, autor: str) -> tuple[str, str]:
    """Identifica un libro sin importar edición, tildes ni mayúsculas: título completo + primer apellido del autor."""
    def palabras(t: str) -> list[str]:
        t = unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()
        return re.sub(r"[^a-z0-9 ]", " ", t).split()
    return " ".join(palabras(titulo)), (palabras(autor) or [""])[0]


def quitar_repetidos(libros: list[dict], ya_existen: set = frozenset()) -> list[dict]:
    """Deja un registro por libro: el de más ejemplares disponibles (AbsysNet separa ediciones y copias).
    Descarta también los que ya están en `ya_existen` (claves de los registros del notebook)."""
    mejor: dict[tuple, dict] = {}
    for l in libros:
        k = clave_libro(l["titulo"], l["autor"])
        if k in ya_existen:
            continue
        if k not in mejor or (l["stock_disponible"], l["stock_total"]) > (mejor[k]["stock_disponible"], mejor[k]["stock_total"]):
            mejor[k] = l
    return [l for l in libros if mejor.get(clave_libro(l["titulo"], l["autor"])) is l]


def isbn_de(texto: str) -> str | None:
    """Primer ISBN válido del campo (a veces viene pegado a otros números, ej. '13' + ISBN-13)."""
    limpio = re.sub(r"[^\dXx]", "", texto).upper()
    m = re.search(r"97[89]\d{10}", limpio) or re.fullmatch(r"\d{9}[\dX]", limpio)
    return m.group(0) if m else None


def _texto(fragmento: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragmento))).strip()


def _span(bloque: str, clase: str) -> list[str]:
    return [_texto(x) for x in re.findall(rf'<span class="{clase}"\s*>(.*?)</span>', bloque, re.S)]


def parsear_resultados(pagina: str) -> list[dict]:
    """Convierte la página de resultados de AbsysNet en registros con el esquema de la BD local."""
    libros = []
    for bloque in pagina.split('<li class="c-docs_unit')[1:]:
        titulo = (_span(bloque, "js-T245") or [""])[0]
        # Los libros traen la clasificación en js-T082; las tesis solo en el recuadro "Código:".
        codigo = (_span(bloque, "js-T082") or [""])[0] or _texto(
            (re.search(r"<dt>\s*Código:\s*</dt>\s*<dd>(.*?)</dd>", bloque, re.S) or [None, ""])[1])
        if not titulo or not codigo:
            continue
        titulo = re.sub(r"\s*/\s.*$", "", titulo).rstrip(" /:.")  # quita la mención de responsabilidad
        if len(titulo) > 80:  # subtítulos muy largos: deja el título principal
            titulo = titulo.split(" : ")[0]
        autor = (_span(bloque, "js-T1XX") or [""])[0].rstrip(".")
        autor = re.sub(r",\s*(autor|editor|compilador)a?$", "", autor)
        autor = re.sub(r",?\s*\(?\d{4}-(\d{4})?\)?,?$", "", autor).strip(" ,") or "Varios autores"  # quita "(1927-2014)"
        isbn = isbn_de((_span(bloque, "js-T020a") or [""])[0])
        materias = [m.rstrip(".") for m in _span(bloque, "js-MATE")]
        tipo = _texto((re.search(r'class="TipoMaterial">(.*?)</span>', bloque, re.S) or [None, ""])[1]).upper()
        copias = re.findall(r'<tr data-disp="([^"]*)">(.*?)</tr>', bloque, re.S)
        filas = [(estado, [_texto(td) for td in re.findall(r"<td[^>]*>(.*?)</td>", tds, re.S)]) for estado, tds in copias]
        filas = [(e, c) for e, c in filas if len(c) >= 3]
        if not filas:
            continue
        sala = filas[0][1][2]
        ubicacion = sala.title().replace(" - ", " · ")
        prestable = any("préstamo" in c[1].lower() or "prestamo" in c[1].lower() for _, c in filas)
        es_tesis = "TESIS" in tipo
        especial = any(c in sala.upper() for c in COLECCIONES_ESPECIALES)
        nota_grado = (_span(bloque, "js-T502") or [""])[0]  # "Tesis (Ingeniero Informático)-- ... Facultad de Ingeniería ..., 2020."
        prefijo = codigo.split()[0].split("-")[0].upper() if codigo else ""
        area = (AREA_POR_PREFIJO_TESIS.get(prefijo) or area_de(nota_grado)) if es_tesis else area_de(sala)
        libros.append({
            "codigo_urp": codigo,
            "isbn": isbn,
            "titulo": titulo,
            "autor": autor,
            "facultad_area": area,
            "categoria": "tesis" if es_tesis else "libro_exclusivo" if especial else "libro",
            "ubicacion": ubicacion,
            "stock_total": len(filas),
            "stock_disponible": sum(1 for e, _ in filas if e.lower() == "disponible"),
            "solo_consulta_sala": int(es_tesis or especial or not prestable),
            "temas": ", ".join(m.lower().strip() for m in materias),
        })
    return libros


def _sesion(http: requests.Session) -> str:
    """AbsysNet guarda la sesión en la URL del formulario: hay que pedir una nueva cada vez."""
    r = http.get(f"{OPAC}/abnopac/abnetcl.exe?ACC=101", timeout=20)
    r.raise_for_status()
    # La primera respuesta es un <meta http-equiv="Refresh"> hacia la URL con el id de sesión.
    refresco = re.search(r'URL=(/abnopac/abnetcl\.exe/[^"\s]+)"', r.text)
    if refresco:
        r = http.get(OPAC + html.unescape(refresco.group(1)), timeout=20)
        r.raise_for_status()
    accion = re.search(r'<form action="(/abnopac/abnetcl\.exe/[^"]+/NT1)"', r.text)
    if not accion:
        raise RuntimeError("No se encontró el formulario de búsqueda de AbsysNet (¿cambió la página?)")
    return OPAC + accion.group(1)


def _leer(r: requests.Response) -> str:
    r.raise_for_status()
    r.encoding = "iso-8859-1"
    return r.text


def buscar(http: requests.Session, accion: str, termino: str) -> str:
    datos = urlencode({"ACC": "131", "START": "1", "FORM": "1", "xsqf99": termino, "xmismo": "on"}, encoding="iso-8859-1")
    return _leer(http.post(accion, timeout=20, data=datos, headers={"Content-Type": "application/x-www-form-urlencoded"}))


def siguiente_pagina(http: requests.Session, pagina: str) -> str | None:
    """Sigue el enlace "Siguiente" de la lista de resultados (None si es la última página)."""
    enlace = re.search(r'href="([^"]+)"[^>]*aria-label="Siguiente"', pagina)
    if not enlace:
        return None
    time.sleep(PAUSA_S)
    return _leer(http.get(OPAC + html.unescape(enlace.group(1)), timeout=20))


def _sirve(l: dict, tipo: str) -> bool:
    if tipo == "tesis":
        return l["categoria"] == "tesis"  # se ignoran los manuales sobre cómo hacer una tesis
    if tipo == "coleccion":
        return l["categoria"] == "libro_exclusivo"  # solo lo que está en la sala de la colección
    return True


def caida_sospechosa(nuevos: int, anteriores: int) -> bool:
    """True si una importación trae tan pocos registros que conviene no usarla: ninguno, o menos de la mitad
    de los que ya había (señal de que la URP cambió su página y el lector solo entiende una parte)."""
    return nuevos == 0 or nuevos < anteriores / 2


def importar(log=print) -> int:
    """Consulta AbsysNet y reescribe data/catalogo_real_urp.json. Devuelve cuántos registros guardó.
    Si algo falla a mitad de camino, el JSON anterior queda intacto (solo se escribe al final)."""
    http = requests.Session()
    http.headers["User-Agent"] = "Mozilla/5.0 (proyecto académico Palma - Biblioteca URP)"
    accion = _sesion(http)
    vistos, libros = set(), []
    for termino, tipo in BUSQUEDAS:
        time.sleep(PAUSA_S)
        guardados, pagina, paginas = 0, buscar(http, accion, termino), 1
        while pagina:
            # El código de clasificación es la clave de la BD: dos ediciones pueden compartirlo, se queda la primera.
            for l in parsear_resultados(pagina):
                if guardados < LIMITE[tipo] and _sirve(l, tipo) and l["codigo_urp"] not in vistos:
                    vistos.add(l["codigo_urp"])
                    libros.append(l)
                    guardados += 1
            if guardados >= LIMITE[tipo] or paginas >= MAX_PAGINAS:
                break
            pagina, paginas = siguiente_pagina(http, pagina), paginas + 1
        log(f"{termino!r}: {guardados} guardados ({paginas} {'página' if paginas == 1 else 'páginas'})")
    antes = len(libros)
    libros = quitar_repetidos(libros)
    log(f"Se quitaron {antes - len(libros)} registros repetidos (otras ediciones o copias del mismo libro).")
    anteriores = len(json.loads(SALIDA.read_text(encoding="utf-8"))) if SALIDA.exists() else 0
    if caida_sospechosa(len(libros), anteriores):
        raise RuntimeError(f"Solo se leyeron {len(libros)} registros (antes había {anteriores}); probablemente cambió "
                           "la página de AbsysNet. Se conserva el catálogo anterior.")
    temporal = SALIDA.with_suffix(".tmp")
    temporal.write_text(json.dumps(libros, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(SALIDA)  # reemplazo atómico: nadie lee un JSON a medio escribir
    log(f"{len(libros)} libros reales guardados en {SALIDA}")
    return len(libros)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    importar()


if __name__ == "__main__":
    main()
