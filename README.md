# Palma — Agente de IA de la Biblioteca URP

Agente conversacional que responde preguntas sobre la Biblioteca Central de la Universidad Ricardo Palma
(reglamento de préstamo, horarios, sanciones, tesis, catálogo) y registra reservas. Usa **Gemini** con
**RAG híbrido (FAISS + BM25)**, **8 herramientas** con function calling y **memoria persistente en SQLite**.

**Demo:** https://agente-biblioteca-urp.vercel.app/
> El backend está en el plan gratuito de Render: la primera respuesta puede tardar ~50 s mientras el servidor se enciende.

Portal web con Palma <img width="1896" height="908" alt="Captura de pantalla 2026-12-14 210536" src="https://github.com/user-attachments/assets/95140bd6-bf24-478a-81ba-0bde9700fcda" />
)

## Resultados

| Métrica | Valor |
|---|---|
| Registros del catálogo (libros, tesis, colecciones especiales) importados del OPAC AbsysNet | 634 |
| Fragmentos indexados para el RAG (6 documentos) | 21 |
| Umbral de similitud calibrado con preguntas reales | 0.63 (biblioteca ≥ 0.66 · fuera de tema ≤ 0.61) |
| Casos de prueba end-to-end con Gemini | 14 |
| Herramientas que el agente puede invocar | 8 |

## Cómo funciona

```
Usuario (web / Telegram / consola)
   → API FastAPI → Agente (bucle de function calling, máx. 6 rondas)
        → Gemini decide qué herramienta usar
        → Herramientas: RAG · catálogo SQLite · Open Library · reservas · sanciones · recomendaciones · correo
   → Respuesta + herramientas usadas + fuentes → se guarda en la memoria (SQLite)
```

- **RAG híbrido:** los embeddings entienden sinónimos y BM25 encuentra términos exactos ("Sala de Tesis").
  Ambos rankings se combinan con Reciprocal Rank Fusion y un umbral descarta contexto irrelevante, para que el agente no invente.
- **Acciones con confirmación:** el agente muestra un borrador y solo envía correos o reserva cuando el usuario confirma.
- **Índice con caché:** el índice FAISS se reconstruye solo si cambian los documentos (firma SHA-256), sin gastar cuota de la API.
- **Métricas:** el panel administrativo muestra latencia, uso de cada herramienta y consultas por canal.

## Stack

Python · FastAPI · Gemini (google-genai) · FAISS · NumPy · SQLite · Next.js · React · Tailwind · Vercel · Render

## Estructura

| Carpeta | Contenido |
|---|---|
| [`backend/`](backend/) | Agente, RAG, herramientas, memoria, API FastAPI, bot de Telegram y casos de prueba |
| [`frontend/`](frontend/) | Portal web en Next.js con Palma en un panel lateral |

## Ejecutar en local

```bash
# Backend
cd backend
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # coloca tu GOOGLE_API_KEY
python crear_bd.py
uvicorn api:app --reload --port 8000

# Pruebas
python casos_prueba.py --offline                    # sin consumir cuota
python casos_prueba.py                              # 14 casos con Gemini

# Frontend (otra terminal)
cd frontend
npm install
copy .env.example .env.local
npm run dev                                         # http://localhost:3000
```

Más detalle en [`backend/README.md`](backend/README.md) y [`frontend/README.md`](frontend/README.md).

## Autores

- **Pedro Gaitan Olivares**: backend completo (agente, RAG, herramientas, memoria, API) y portal web.
- **Gabriel Castañeda Luyo**: notebook de la versión inicial.

Proyecto final del curso Redes Neuronales Artificiales, URP, 2026-II.

> Proyecto académico: no es el sitio oficial de la URP. Las fotografías son ilustrativas (Unsplash).
