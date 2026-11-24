"""RAG local: fragmenta los .txt de data/rag/, los indexa en FAISS con embeddings de
Gemini y recupera fragmentos con búsqueda HÍBRIDA:

  1. Semántica: similitud coseno con FAISS (embeddings de Gemini).
  2. Léxica: BM25 sobre las palabras de cada fragmento (útil para términos exactos
     como "Sala de Tesis", códigos o cifras).
  3. Fusión: Reciprocal Rank Fusion (RRF) combina ambos rankings.
  4. Umbral: se descartan fragmentos con similitud coseno < UMBRAL_SIMILITUD, para no
     darle al LLM contexto irrelevante (p. ej. en preguntas fuera de tema).

El índice se reconstruye solo cuando cambia la "firma" (contenido de los .txt,
modelo de embeddings o versión del fragmentador).
"""
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter

import faiss
import numpy as np

from config import GEMINI_EMBEDDING_MODEL, INDEX_PATH, META_PATH, RAG_DIR, get_client

VERSION_FRAGMENTADOR = "secciones-v1"
MAX_CARACTERES = 900  # tamaño máximo aproximado de un fragmento
LOTE_EMBEDDINGS = 100  # máximo de textos por llamada a embed_content
# Calibrado con gemini-embedding-001: preguntas de la biblioteca dan >= 0.66 y
# preguntas fuera de tema <= 0.61 (ver casos medidos en el README).
UMBRAL_SIMILITUD = 0.63
RRF_K = 60  # constante estándar de Reciprocal Rank Fusion
_PATRON_SECCION = re.compile(r"^\[SECCION:\s*(.+?)\]\s*$", re.MULTILINE)
_STOPWORDS = set("de del la las el los y e o u en a al con para por un una unos unas que se su sus es son "
                 "como cual cuál qué cuanto cuánto cuántos mi me lo le les no si sí hay".split())
_STOPWORDS_NORM = {unicodedata.normalize("NFKD", w).encode("ascii", "ignore").decode() for w in _STOPWORDS}

_indice = None
_metadata = None
_tokens_fragmentos: list[list[str]] = []  # para BM25


def _dividir_linea_larga(linea: str, maximo: int) -> list[str]:
    """Corta una línea muy larga por palabras completas."""
    partes, actual = [], ""
    for palabra in linea.split():
        if actual and len(actual) + 1 + len(palabra) > maximo:
            partes.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    return partes + ([actual] if actual else [])


def dividir_en_fragmentos(texto: str, maximo: int = MAX_CARACTERES) -> list[dict]:
    """Divide el texto por secciones [SECCION: ...]; si una sección excede `maximo`,
    la parte por párrafos/líneas (nunca a mitad de palabra). Cada fragmento lleva
    el encabezado de su sección para no perder contexto.
    Devuelve [{"seccion": str, "texto": str}, ...].
    """
    marcas = list(_PATRON_SECCION.finditer(texto))
    if not marcas:
        bloques = [("GENERAL", "", texto)]
    else:
        bloques = []
        if texto[: marcas[0].start()].strip():
            bloques.append(("GENERAL", "", texto[: marcas[0].start()]))
        for i, m in enumerate(marcas):
            fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
            bloques.append((m.group(1).strip(), m.group(0).strip(), texto[m.end():fin]))

    fragmentos = []
    for seccion, encabezado, cuerpo in bloques:
        cuerpo = cuerpo.strip()
        if not cuerpo:
            continue
        prefijo = f"{encabezado}\n" if encabezado else ""
        limite = max(200, maximo - len(prefijo))
        lineas = []
        for linea in cuerpo.splitlines():
            lineas.extend(_dividir_linea_larga(linea, limite) if len(linea) > limite else [linea])

        actual: list[str] = []
        for linea in lineas:
            if actual and len("\n".join(actual + [linea])) > limite:
                fragmentos.append({"seccion": seccion, "texto": prefijo + "\n".join(actual).strip()})
                actual = []
            if actual or linea.strip():
                actual.append(linea)
        if "\n".join(actual).strip():
            fragmentos.append({"seccion": seccion, "texto": prefijo + "\n".join(actual).strip()})
    return fragmentos


def _leer_documentos() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(RAG_DIR.glob("*.txt"))}


def _firma(documentos: dict[str, str]) -> str:
    h = hashlib.sha256(f"{VERSION_FRAGMENTADOR}|{GEMINI_EMBEDDING_MODEL}|{MAX_CARACTERES}".encode())
    for nombre, contenido in documentos.items():
        h.update(f"\0{nombre}\0{contenido}".encode("utf-8"))
    return h.hexdigest()


def obtener_embeddings(textos: list[str], tipo: str) -> np.ndarray:
    """Embeddings normalizados (L2) de Gemini. tipo: RETRIEVAL_DOCUMENT o RETRIEVAL_QUERY."""
    from google.genai import types

    vectores = []
    for i in range(0, len(textos), LOTE_EMBEDDINGS):
        resp = get_client().models.embed_content(
            model=GEMINI_EMBEDDING_MODEL,
            contents=textos[i : i + LOTE_EMBEDDINGS],
            config=types.EmbedContentConfig(task_type=tipo),
        )
        vectores.extend(e.values for e in resp.embeddings)
    matriz = np.array(vectores, dtype="float32")
    faiss.normalize_L2(matriz)
    return matriz


def _activar(indice, fragmentos: list[dict]) -> None:
    global _indice, _metadata, _tokens_fragmentos
    _indice, _metadata = indice, fragmentos
    _tokens_fragmentos = [tokens(f["texto"]) for f in fragmentos]


def construir_o_cargar(forzar: bool = False):
    """Carga el índice desde disco o lo reconstruye si los .txt cambiaron."""
    documentos = _leer_documentos()
    if not documentos:
        raise RuntimeError(f"No hay documentos .txt en {RAG_DIR}")
    firma = _firma(documentos)

    if not forzar and INDEX_PATH.exists() and META_PATH.exists():
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        # El formato antiguo del notebook era una lista sin firma: se reconstruye.
        if isinstance(meta, dict) and meta.get("firma") == firma:
            _activar(faiss.read_index(str(INDEX_PATH)), meta["fragmentos"])
            return _indice, _metadata

    fragmentos = []
    for nombre, contenido in documentos.items():
        for i, frag in enumerate(dividir_en_fragmentos(contenido)):
            fragmentos.append({"fuente": nombre, "chunk_id": i, **frag})

    vectores = obtener_embeddings([f["texto"] for f in fragmentos], "RETRIEVAL_DOCUMENT")
    indice = faiss.IndexFlatIP(vectores.shape[1])
    indice.add(vectores)

    faiss.write_index(indice, str(INDEX_PATH))
    META_PATH.write_text(
        json.dumps({"firma": firma, "modelo": GEMINI_EMBEDDING_MODEL, "fragmentos": fragmentos},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _activar(indice, fragmentos)
    return _indice, _metadata


def tokens(texto: str) -> list[str]:
    """Palabras normalizadas (minúsculas, sin tildes, sin stopwords) para BM25."""
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return [w for w in re.findall(r"[a-z0-9]+", t) if w not in _STOPWORDS_NORM and len(w) > 1]


def bm25(consulta: list[str], documentos: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Puntaje Okapi BM25 de cada documento (lista de tokens) para la consulta."""
    n = len(documentos)
    promedio = sum(map(len, documentos)) / max(1, n)
    df = Counter(w for doc in documentos for w in set(doc))
    puntajes = []
    for doc in documentos:
        tf = Counter(doc)
        s = 0.0
        for w in set(consulta):
            if tf[w]:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(doc) / promedio))
        puntajes.append(s)
    return puntajes


def fusionar_rrf(rankings: list[list[int]], k: int = RRF_K) -> dict[int, float]:
    """Reciprocal Rank Fusion: suma 1/(k + posición) de cada ranking."""
    total: dict[int, float] = {}
    for ranking in rankings:
        for pos, idx in enumerate(ranking):
            total[idx] = total.get(idx, 0.0) + 1.0 / (k + pos + 1)
    return total


def buscar(consulta: str, k: int = 4) -> list[dict]:
    """Búsqueda híbrida (FAISS + BM25 con RRF) filtrada por umbral de similitud.
    Devuelve hasta k fragmentos: [{fuente, seccion, similitud, bm25, texto}]; lista vacía
    si nada supera el umbral."""
    # shortcut: la firma se valida solo en la primera búsqueda del proceso; reinicia si editas los .txt en caliente.
    if _indice is None:
        construir_o_cargar()
    vec = obtener_embeddings([consulta], "RETRIEVAL_QUERY")
    # FAISS ordena todos los fragmentos por similitud coseno (son pocas decenas).
    sims, orden = _indice.search(vec, _indice.ntotal)
    similitud = {int(i): float(s) for s, i in zip(sims[0], orden[0]) if i >= 0}

    lexico = bm25(tokens(consulta), _tokens_fragmentos)
    orden_bm25 = [i for i in sorted(range(len(lexico)), key=lambda i: -lexico[i]) if lexico[i] > 0]

    fusion = fusionar_rrf([[int(i) for i in orden[0] if i >= 0], orden_bm25])
    elegidos = [i for i in sorted(fusion, key=lambda i: -fusion[i]) if similitud.get(i, 0) >= UMBRAL_SIMILITUD]
    return [
        {
            "fuente": _metadata[i]["fuente"],
            "seccion": _metadata[i]["seccion"],
            "similitud": round(similitud[i], 4),
            "bm25": round(lexico[i], 3),
            "texto": _metadata[i]["texto"],
        }
        for i in elegidos[: max(1, int(k))]
    ]
