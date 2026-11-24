"""Crea (o recrea) data/catalogo_urp.db de forma reproducible.

Conserva los 12 registros originales del notebook y agrega libros con ISBN reales
(verificados en Open Library). Añade la columna `temas` (palabras clave) que usa
la tool recomendar_libros.

Uso:  python crear_bd.py
"""
import sqlite3

from config import DB_PATH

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
    # --- Nuevos registros (ISBN verificados en Open Library) ---
    ("URP-INF-004", "9780134610993", "Artificial Intelligence: A Modern Approach (4th ed.)",
     "Stuart Russell, Peter Norvig", INF, "libro", BC2, 4, 2, 0, TEMAS_IA + ", agentes inteligentes"),
    ("URP-INF-005", "9780262035613", "Deep Learning", "Ian Goodfellow, Yoshua Bengio, Aaron Courville", INF,
     "libro", BC2, 3, 1, 0, TEMAS_IA + ", deep learning, aprendizaje profundo"),
    ("URP-INF-006", "9780387310732", "Pattern Recognition and Machine Learning", "Christopher M. Bishop", INF,
     "libro", BC2, 2, 2, 0, TEMAS_IA + ", estadística, reconocimiento de patrones"),
    ("URP-INF-007", "9783319944623", "Neural Networks and Deep Learning", "Charu C. Aggarwal", INF,
     "libro", BC2, 2, 1, 0, TEMAS_IA + ", deep learning"),
    ("URP-INF-008", "9780262039246", "Reinforcement Learning: An Introduction (2nd ed.)",
     "Richard S. Sutton, Andrew G. Barto", INF, "libro", BC2, 2, 0, 0, TEMAS_IA + ", aprendizaje por refuerzo"),
    ("URP-INF-009", "9781593279288", "Python Crash Course (2nd ed.)", "Eric Matthes", INF, "libro", BC2, 5, 4, 0,
     "programación, python"),
    ("URP-INF-010", "9780132350884", "Clean Code", "Robert C. Martin", INF, "libro", BC2, 3, 1, 0,
     "programación, software, buenas prácticas"),
    ("URP-INF-011", "9780201633610", "Design Patterns: Elements of Reusable Object-Oriented Software",
     "Erich Gamma, Richard Helm, Ralph Johnson, John Vlissides", INF, "libro", BC2, 2, 2, 0,
     "programación, software, patrones de diseño"),
    ("URP-ING-030", "9781285740621", "Calculus (8th ed.)", "James Stewart", "Ingeniería", "libro", BC1, 6, 3, 0,
     "matemáticas, cálculo"),
    ("URP-CIV-031", "9780134610672", "Structural Analysis (10th ed.)", "R. C. Hibbeler", "Ingeniería Civil",
     "libro", BC1, 3, 1, 0, "ingeniería civil, estructuras, análisis estructural"),
    ("URP-ARQ-011", "9781118745083", "Architecture: Form, Space, and Order (4th ed.)", "Francis D. K. Ching",
     "Arquitectura", "libro", "Biblioteca Arquitectura", 3, 2, 0, "arquitectura, diseño arquitectónico"),
    ("URP-ECO-016", "9781305585126", "Principles of Economics (8th ed.)", "N. Gregory Mankiw", "Ciencias Económicas",
     "libro", BC1, 4, 2, 0, "economía, microeconomía, macroeconomía"),
    ("URP-HUM-040", "9780307474728", "Cien años de soledad", "Gabriel García Márquez", "Humanidades y Lenguas Modernas",
     "libro", BC1, 4, 1, 0, "literatura, novela, literatura latinoamericana, realismo mágico"),
    ("URP-HUM-041", "9780307387264", "El amor en los tiempos del cólera", "Gabriel García Márquez",
     "Humanidades y Lenguas Modernas", "libro", BC1, 2, 0, 0, "literatura, novela, literatura latinoamericana"),
    ("URP-HUM-042", "9781400034956", "Crónica de una muerte anunciada", "Gabriel García Márquez",
     "Humanidades y Lenguas Modernas", "libro", BC1, 3, 2, 0, "literatura, novela, literatura latinoamericana"),
    ("URP-HUM-043", "9780307350435", "El coronel no tiene quien le escriba", "Gabriel García Márquez",
     "Humanidades y Lenguas Modernas", "libro", BC1, 2, 2, 0, "literatura, novela, literatura latinoamericana"),
    ("URP-HUM-044", "9788420412146", "Don Quijote de la Mancha", "Miguel de Cervantes Saavedra",
     "Humanidades y Lenguas Modernas", "libro", BC1, 3, 3, 0, "literatura, novela, literatura española, clásicos"),
]


def crear_bd() -> int:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DROP TABLE IF EXISTS catalogo")
        conn.execute(ESQUEMA)
        conn.executemany(
            "INSERT INTO catalogo (codigo_urp, isbn, titulo, autor, facultad_area, categoria, ubicacion,"
            " stock_total, stock_disponible, solo_consulta_sala, temas) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            LIBROS,
        )
        return conn.execute("SELECT COUNT(*) FROM catalogo").fetchone()[0]


if __name__ == "__main__":
    assert all(0 <= l[8] <= l[7] for l in LIBROS), "stock_disponible fuera de rango"
    print(f"Base de datos creada en {DB_PATH} con {crear_bd()} registros.")
