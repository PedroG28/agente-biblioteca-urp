"""Crea (o recrea) data/catalogo_urp.db de forma reproducible.

Conserva los 12 registros originales del notebook y agrega los libros REALES del catálogo
en línea de la URP (AbsysNet) guardados en data/catalogo_real_urp.json por importar_catalogo.py.
Añade la columna `temas` (palabras clave) que usa la tool recomendar_libros.

Uso:  python crear_bd.py          (para refrescar los reales: python importar_catalogo.py antes)
"""
import json
import sqlite3

from config import DATA_DIR, DB_PATH

CATALOGO_REAL = DATA_DIR / "catalogo_real_urp.json"

ESQUEMA = """
CREATE TABLE catalogo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_urp TEXT UNIQUE NOT NULL,
    isbn TEXT,
    titulo TEXT NOT NULL,
    autor TEXT NOT NULL,
    facultad_area TEXT NOT NULL,
    categoria TEXT NOT NULL, -- 'libro', 'libro_exclusivo', 'tesis'
    ubicacion TEXT NOT NULL,
    stock_total INTEGER NOT NULL,
    stock_disponible INTEGER NOT NULL,
    solo_consulta_sala INTEGER NOT NULL, -- 1 = Sí (no sale a domicilio), 0 = No
    temas TEXT NOT NULL DEFAULT ''
)
"""

BC1, BC2 = "Biblioteca Central - Piso 1", "Biblioteca Central - Piso 2"
EXC, TES = "Sala de Colecciones Exclusivas URP", "Sala de Tesis - Repositorio URP"
INF = "Ingeniería Informática"
TEMAS_IA = "inteligencia artificial, ia, machine learning, aprendizaje automático, redes neuronales, ciencia de datos"

# (codigo, isbn, titulo, autor, facultad, categoria, ubicacion, total, disponible, solo_sala, temas)
LIBROS = [
    # --- 12 registros originales del notebook (no modificar) ---
    ("URP-INF-001", "9780134685991", "Effective Java", "Joshua Bloch", INF, "libro", BC2, 3, 2, 0,
     "programación, java, software, buenas prácticas"),
    ("URP-INF-002", "9781492032649", "Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow",
     "Aurélien Géron", INF, "libro", BC2, 2, 0, 0, TEMAS_IA + ", python, deep learning"),
    ("URP-INF-003", "9780262033848", "Introduction to Algorithms", "Thomas H. Cormen", INF, "libro", BC2, 4, 3, 0,
     "algoritmos, estructuras de datos, programación, computación"),
    ("URP-ARQ-010", "9788425228667", "Arte de proyectar en arquitectura", "Ernst Neufert", "Arquitectura",
     "libro", "Biblioteca Arquitectura", 5, 1, 0, "arquitectura, diseño arquitectónico, proyecto arquitectónico"),
    ("URP-ECO-015", "9786073241434", "Administración de proyectos", "Clifford F. Gray", "Ciencias Económicas",
     "libro", BC1, 3, 0, 0, "administración, gestión de proyectos, empresa"),
    ("URP-DER-020", "9786123115029", "Derecho Constitucional Peruano", "Domingo García Belaunde", "Derecho",
     "libro", BC1, 2, 2, 0, "derecho, derecho constitucional, constitución, perú"),
    ("URP-EXC-101", "9786124419256", "Tradiciones Peruanas (Edición Conmemorativa Comentada)", "Ricardo Palma",
     "Instituto Ricardo Palma", "libro_exclusivo", EXC, 2, 1, 1, "literatura peruana, tradiciones, ricardo palma, historia"),
    ("URP-EXC-102", "9786124234897", "Urbanismo y Patrimonio Arquitectónico en Lima", "Fondo Editorial URP",
     "Arquitectura y Urbanismo", "libro_exclusivo", EXC, 1, 1, 1, "urbanismo, patrimonio, arquitectura, lima"),
    ("URP-EXC-103", "9786124419515", "Inteligencia Artificial y Ciencia de Datos Aplicada",
     "Instituto de Datos e IA URP", INF, "libro_exclusivo", EXC, 2, 0, 1, TEMAS_IA),
    ("URP-TES-201", None, "Implementación de un sistema de recomendación académica basado en redes neuronales",
     "Mendoza Quispe, Carlos", INF, "tesis", TES, 1, 1, 1, TEMAS_IA + ", sistemas de recomendación"),
    ("URP-TES-202", None, "Diseño bioclimático aplicado a viviendas sostenibles en Santiago de Surco",
     "Paredes Rojas, Valeria", "Arquitectura", "tesis", TES, 1, 1, 1, "arquitectura, sostenibilidad, vivienda, bioclimática"),
    ("URP-TES-203", None, "Optimización de la cadena de suministro mediante modelos predictivos",
     "Salazar Torres, Luis", "Ingeniería Industrial", "tesis", TES, 1, 0, 1,
     "logística, cadena de suministro, modelos predictivos, machine learning"),
]


COLUMNAS = ("codigo_urp", "isbn", "titulo", "autor", "facultad_area", "categoria", "ubicacion",
            "stock_total", "stock_disponible", "solo_consulta_sala", "temas")


def libros_reales() -> list[tuple]:
    """Libros reales importados de AbsysNet (vacío si aún no se corrió importar_catalogo.py)."""
    if not CATALOGO_REAL.exists():
        return []
    from importar_catalogo import clave_libro, quitar_repetidos
    del_notebook = {clave_libro(l[2], l[3]) for l in LIBROS}  # si coincide con uno del notebook, se queda el del notebook
    reales = quitar_repetidos(json.loads(CATALOGO_REAL.read_text(encoding="utf-8")), del_notebook)
    return [tuple(l[c] for c in COLUMNAS) for l in reales]


def crear_bd() -> int:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        # Una sola transacción: mientras se reconstruye (p. ej. en el refresco automático) el agente sigue
        # leyendo el catálogo anterior, nunca una tabla vacía.
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DROP TABLE IF EXISTS catalogo")
        conn.execute(ESQUEMA)
        conn.executemany(
            "INSERT INTO catalogo (codigo_urp, isbn, titulo, autor, facultad_area, categoria, ubicacion,"
            " stock_total, stock_disponible, solo_consulta_sala, temas) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            LIBROS + libros_reales(),
        )
        return conn.execute("SELECT COUNT(*) FROM catalogo").fetchone()[0]


if __name__ == "__main__":
    assert all(0 <= l[8] <= l[7] for l in LIBROS + libros_reales()), "stock_disponible fuera de rango"
    print(f"Base de datos creada en {DB_PATH} con {crear_bd()} registros.")
