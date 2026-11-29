# Palma — Agente inteligente de la Biblioteca URP

Proyecto final del curso **Redes Neuronales Artificiales** (Universidad Ricardo Palma).

Palma es un agente que responde sobre reglamentos de préstamo, horarios, sanciones, tesis, libros
exclusivos y el catálogo interno de la Biblioteca Central de la URP. Usa **Gemini** como LLM,
**RAG híbrido** (FAISS + BM25) sobre documentos locales, **6 tools** con function calling y
**memoria persistente**. Se usa desde un portal web, Telegram o la consola.

| Carpeta | Contenido |
|---|---|
| [`backend/`](backend/) | El agente en Python: RAG, tools, memoria, API FastAPI, bot de Telegram y casos de prueba |
| [`frontend/`](frontend/) | Portal web en Next.js con Palma en un panel lateral que actúa sobre la página |

## Inicio rápido

```bash
# Agente + API
cd backend
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # y coloca tu GOOGLE_API_KEY
uvicorn api:app --reload --port 8000

# Portal web (otra terminal)
cd frontend
npm install
copy .env.example .env.local
npm run dev                                         # http://localhost:3000
```

Los detalles están en [`backend/README.md`](backend/README.md) y [`frontend/README.md`](frontend/README.md).

> Proyecto académico: no es el sitio oficial de la URP. Las fotografías son ilustrativas (Unsplash).
