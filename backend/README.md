# Palma — agente de la Biblioteca URP (motor en Python)

Agente inteligente de la Biblioteca Central de la Universidad Ricardo Palma.
Responde sobre reglamentos de préstamo, horarios, sanciones, tesis, colecciones especiales y el
catálogo interno. Usa **Gemini** (LLM + embeddings), **RAG híbrido** (FAISS + BM25) sobre
documentos locales, **6 tools** con function calling manual y **memoria persistente** en SQLite.
Se usa desde la web (API FastAPI + `../frontend`), Telegram o la consola.

## Arquitectura

```
 Web (Next.js) ──HTTP──┐
 Telegram ─────────────┼──► agente.responder(session_id, mensaje)
 Consola ──────────────┘          │
                                  ├─ Gemini (chat + function calling manual)
                                  │     └─ tools.py ─┬─ buscar_contexto_urp ─► rag.py (FAISS + BM25 + umbral)
                                  │                  ├─ consultar_disponibilidad_local ─► catalogo_urp.db
                                  │                  ├─ recomendar_libros ─► catalogo_urp.db
                                  │                  ├─ consultar_open_library ─► API Open Library
                                  │                  ├─ calcular_sancion
                                  │                  ├─ enviar_correo_biblioteca ─► SMTP (o simulado)
                                  │                  └─ ver_horarios_reserva / reservar ─► reservas.py ─► reservas.db
                                  └─ memoria.py ─► conversaciones.db (contexto del agente, métricas)
```

## Instalación

Requiere Python 3.10+.

```bash
cd backend
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env      # en Linux/macOS: cp .env.example .env
```

Edita `.env` y coloca tu `GOOGLE_API_KEY`.

## Ejecución

```bash
python importar_catalogo.py          # (opcional) trae libros reales del catálogo AbsysNet de la URP al JSON
python crear_bd.py                   # (re)crea data/catalogo_urp.db: 12 registros del notebook + los reales
python casos_prueba.py --offline     # pruebas sin llamar a Gemini (tools, RAG, memoria, Telegram)
python casos_prueba.py               # 13 casos completos con Gemini
python agente.py                     # chat interactivo por consola
uvicorn api:app --reload --port 8000 # API web para el frontend (../frontend)
python telegram_bot.py               # bot de Telegram (requiere TELEGRAM_BOT_TOKEN)
```

### Bot de Telegram

1. En Telegram, habla con **@BotFather** → `/newbot` → copia el token.
2. Agrega `TELEGRAM_BOT_TOKEN=<token>` en `.env`.
3. `python telegram_bot.py` y escríbele a tu bot. Comandos: `/nuevo`, `/ayuda`.

Usa el mismo agente y la misma memoria que la web; sus consultas aparecen en las métricas.

### API web (`api.py`)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado y modelo en uso |
| POST | `/chat` | `{session_id, mensaje, cliente?}` → `{respuesta, tools_usadas, fuentes, materiales, latencia_ms}` |
| GET | `/sesiones?cliente=…` | Historial de conversaciones de un navegador |
| GET | `/sesiones/{id}` | Mensajes de una conversación |
| DELETE | `/sesiones/{id}` | Elimina una conversación |
| POST | `/reset` | Olvida la conversación en RAM (sigue guardada) |
| GET | `/catalogo` | Catálogo completo (para el portal) |
| GET | `/metricas` | Consultas, latencia, uso de herramientas, canales |

`CORS_ORIGINS` (en `.env`) define qué dominios pueden llamar a la API; agrega la URL de Vercel al desplegar.
Documentación interactiva: http://localhost:8000/docs

## Detalles del agente

**RAG híbrido (`rag.py`).** Los `.txt` se dividen por secciones `[SECCION: …]` (sin cortar
palabras) y se indexan con embeddings `gemini-embedding-001` (`RETRIEVAL_DOCUMENT` /
`RETRIEVAL_QUERY`) en FAISS. Cada consulta se busca de dos formas, semántica (coseno en FAISS)
y léxica (BM25), y ambos rankings se combinan con *Reciprocal Rank Fusion*. Se descartan los
fragmentos con similitud < **0.63**, umbral calibrado con consultas reales: las preguntas de la
biblioteca obtienen ≥ 0.66 y las de fuera de tema ("receta del ceviche", "precio del dólar") ≤ 0.61.
Así el LLM no recibe contexto irrelevante. El índice se reconstruye solo si cambian los `.txt`.

**Memoria persistente (`memoria.py`).** Cada turno se guarda en `data/conversaciones.db`
(pregunta, respuesta, tools, fuentes, latencia y estado). Si el servidor se reinicia, la
conversación se reconstruye desde la base de datos. Las mismas tablas alimentan las
métricas.

**Errores.** Si Gemini responde 429 (cuota agotada), el agente devuelve un mensaje amable y
restaura la memoria. Los errores 5xx transitorios se reintentan automáticamente.

> **Free tier de Gemini:** tiene límites bajos de solicitudes por minuto y por día. Cada pregunta
> usa entre 1 y 3 solicitudes. Si se supera el límite, el agente responde con un mensaje amable
> y `casos_prueba.py` espera y reintenta.

## Estructura

| Archivo | Función |
|---|---|
| `config.py` | Lee `.env`, define modelos, rutas de `data/` y el cliente de Gemini |
| `rag.py` | Fragmentación, embeddings, FAISS, BM25, fusión RRF y umbral |
| `tools.py` | Las 6 herramientas que el agente puede invocar |
| `agente.py` | Chat con memoria y bucle de function calling manual (`responder`) |
| `memoria.py` | Contexto de cada conversación y métricas en SQLite |
| `reservas.py` | Reservas de libros y espacios por bloques de 1 hora según el horario oficial URP |
| `importar_catalogo.py` | Importa libros reales del catálogo AbsysNet de la URP |
| `actualizar_catalogo.py` | Vuelve a importar el catálogo cada `CATALOGO_REFRESCO_HORAS` (24 h por defecto) mientras corre la API |
| `api.py` | API FastAPI que consume el frontend |
| `telegram_bot.py` | Bot de Telegram |
| `crear_bd.py` | Crea el catálogo SQLite de forma reproducible |
| `casos_prueba.py` | Casos de prueba offline y completos |
| `data/rag/*.txt` | Documentos normativos de la biblioteca (base del RAG) |
| `notebook/` | Notebook original de Colab (referencia) |
