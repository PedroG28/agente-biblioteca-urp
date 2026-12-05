"""Agente de la Biblioteca URP ("Palma"): Gemini + memoria persistente + function calling manual.

Uso principal:
    from agente import responder
    responder("sesion-1", "¿Cuál es el horario de la Sala de Tesis?", canal="web", cliente="abc")
    -> {"respuesta": str, "tools_usadas": [str], "fuentes": [dict], "materiales": [str], "latencia_ms": int}

La memoria vive en RAM (chat de Gemini) y se guarda en SQLite (memoria.py): si el servidor
se reinicia, la conversación se reconstruye desde la base de datos.
"""
import logging
import time

from google.genai import errors, types

import memoria
from config import GEMINI_MODEL, get_client
from tools import HERRAMIENTAS, MAPA_HERRAMIENTAS

MAX_RONDAS_TOOLS = 6  # evita bucles infinitos de function calling

SYSTEM_INSTRUCTION = """Eres Palma, el agente inteligente de la Biblioteca Central de la Universidad Ricardo Palma (URP).
Ayudas a estudiantes, docentes e investigadores con:
1. Reglamento de préstamo, horarios, salas, sanciones, tesis y repositorio, colecciones especiales, servicios, bases de datos y preguntas frecuentes -> usa `buscar_contexto_urp`.
2. Disponibilidad real, stock, ubicación y régimen de acceso en el catálogo interno URP -> usa `consultar_disponibilidad_local`.
3. Metadatos bibliográficos externos por ISBN, autor o título -> usa `consultar_open_library`.
4. Avisos de disponibilidad por correo (cuando un libro no tiene ejemplares) -> usa `enviar_correo_biblioteca`.
5. Sanción por devolver tarde un libro (días de suspensión) -> usa `calcular_sancion`. La URP no cobra multas en dinero.
6. Recomendaciones de lectura por tema, autor o facultad -> usa `recomendar_libros`.
7. Reservar un libro (para recogerlo) o un espacio (módulo de lectura, computadora, puesto en la Sala de Tesis) -> usa `ver_horarios_reserva` y `reservar`.

Reglas:
- Responde siempre en español, de forma clara y breve.
- No inventes stock, horarios, tarifas ni reglas: básate solo en lo que devuelven las herramientas.
- Si una búsqueda en el catálogo no encuentra el material, dilo claramente y sugiere alternativas (Open Library, reserva, otro título).
- Para reservas sigue estos pasos, uno por mensaje:
  1) Si aún no los tienes, pide su correo institucional (@urp.edu.pe) y su código de alumno.
  2) Llama a `ver_horarios_reserva` y ofrécele los horarios libres de forma resumida (día y horas); si hay varios libros o espacios posibles, pídele que elija uno. Termina ese mensaje preguntándole qué día y a qué hora quiere.
  3) Nunca elijas ni sugieras el día o la hora por el usuario: espera a que él los indique. Solo cuando haya elegido día y hora, llama a `reservar` con confirmado_por_usuario=False y muéstrale el resumen preguntando si confirma.
  4) Solo si responde que sí, llama a `reservar` con confirmado_por_usuario=True y dale el código de reserva (R-xxxxx), aclarando que queda pendiente hasta que la biblioteca la confirme y que le llegó un correo para verificar el día y la hora (si `correo_verificacion` es "simulado_sin_smtp", aclara que ese correo fue simulado; si es "error_envio", que no se pudo enviar). Si dice que no, no reserves y ofrece otro horario.
  Usa siempre las fechas exactas (AAAA-MM-DD) que devuelve `ver_horarios_reserva`; nunca inventes horarios.
- Para correos: primero llama a la herramienta sin confirmar y muestra el borrador; solo cuando el usuario confirme explícitamente, vuelve a llamarla con confirmado_por_usuario=True.
- Informa el resultado del correo según su campo `estado`: si es "simulado_sin_smtp", di claramente que fue una simulación y que no se envió un correo real; nunca prometas seguimiento que no exista.
- Si `buscar_contexto_urp` no devuelve fragmentos, di que no tienes esa información en los documentos de la biblioteca; no la completes con conocimiento general.
- Si la pregunta no tiene relación con la biblioteca o la vida académica en la URP, indica amablemente que solo puedes ayudar con temas de la Biblioteca URP, sin usar herramientas.
"""

_CONFIG = types.GenerateContentConfig(
    system_instruction=SYSTEM_INSTRUCTION,
    tools=HERRAMIENTAS,
    temperature=0.2,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)

_sesiones: dict = {}  # session_id -> chat de Gemini (caché en RAM; la fuente de verdad es memoria.py)
log = logging.getLogger("agente")

MENSAJE_CUOTA = ("En este momento se agotó la cuota de consultas al modelo de IA (error 429). "
                 "Por favor, espera un minuto e inténtalo de nuevo.")
MENSAJE_NO_DISPONIBLE = ("El servicio de IA no está disponible temporalmente. "
                         "Por favor, inténtalo de nuevo en unos instantes.")


def _nuevo_chat(historial=None):
    return get_client().chats.create(model=GEMINI_MODEL, config=_CONFIG, history=historial or [])


def _ejecutar_tool(nombre: str, args: dict):
    fn = MAPA_HERRAMIENTAS.get(nombre)
    if fn is None:
        return {"error": f"Herramienta no encontrada: {nombre}"}
    try:
        return fn(**args)
    except errors.APIError:
        raise  # 429/503 de los embeddings: lo maneja responder()
    except Exception as e:
        return {"error": f"Error ejecutando {nombre}: {e}"}


def _fuentes_de(nombre: str, resultado) -> list[dict]:
    if nombre == "buscar_contexto_urp" and isinstance(resultado, dict):
        return [{"fuente": f["fuente"], "seccion": f["seccion"], "similitud": f["similitud"]}
                for f in resultado.get("fragmentos", [])]
    if nombre in ("consultar_disponibilidad_local", "recomendar_libros"):
        return [{"fuente": "catalogo_urp.db"}]
    if nombre == "consultar_open_library":
        return [{"fuente": "Open Library (openlibrary.org)"}]
    if nombre == "calcular_sancion":
        return [{"fuente": "multas_y_sanciones_urp.txt", "seccion": "SUSPENSION_POR_DEVOLUCION_TARDIA"}]
    return []


def _materiales_de(nombre: str, resultado) -> list[str]:
    """Códigos URP de los materiales que devolvió una tool (la web los resalta en el catálogo)."""
    if not isinstance(resultado, dict):
        return []
    if nombre == "consultar_disponibilidad_local":
        return [x["codigo_urp"] for x in resultado.get("items", [])]
    if nombre == "recomendar_libros":
        return [x["codigo_urp"] for x in resultado.get("recomendaciones", [])]
    if nombre == "ver_horarios_reserva" and resultado.get("tipo") == "libro":
        return [resultado["recurso"]]
    return []


def responder(session_id: str, mensaje: str, canal: str = "web", cliente: str | None = None) -> dict:
    """Envía `mensaje` al agente dentro de la conversación `session_id`, ejecuta las tools que
    Gemini solicite y guarda el turno. Devuelve {respuesta, tools_usadas, fuentes, materiales, latencia_ms}."""
    inicio = time.perf_counter()
    if session_id not in _sesiones:
        _sesiones[session_id] = _nuevo_chat(memoria.historial_gemini(session_id))
    chat = _sesiones[session_id]
    historial_previo = chat.get_history()
    tools_usadas, fuentes, materiales, estado = [], [], [], "ok"

    try:
        response = chat.send_message(mensaje)
        for _ in range(MAX_RONDAS_TOOLS):
            llamadas = response.function_calls or []
            if not llamadas:
                break
            partes = []
            for fc in llamadas:
                args = dict(fc.args or {})
                resultado = _ejecutar_tool(fc.name, args)
                tools_usadas.append(fc.name)
                for f in _fuentes_de(fc.name, resultado):
                    if f not in fuentes:
                        fuentes.append(f)
                materiales += [c for c in _materiales_de(fc.name, resultado) if c not in materiales]
                partes.append(types.Part.from_function_response(name=fc.name, response={"result": resultado}))
            response = chat.send_message(partes)
        texto = response.text or "No pude generar una respuesta. ¿Puedes reformular tu pregunta?"
    except errors.APIError as e:
        # Restaura la memoria al estado previo para no dejar llamadas a tools sin respuesta.
        _sesiones[session_id] = _nuevo_chat(historial_previo)
        if e.code == 429:
            texto, estado = MENSAJE_CUOTA, "cuota"
        elif e.code in (500, 503, 504):
            texto, estado = MENSAJE_NO_DISPONIBLE, "no_disponible"
        else:
            raise

    resultado = {"respuesta": texto, "tools_usadas": tools_usadas, "fuentes": fuentes, "materiales": materiales,
                 "latencia_ms": round((time.perf_counter() - inicio) * 1000)}
    try:
        memoria.guardar_turno(session_id, mensaje, resultado, canal=canal, cliente=cliente,
                              latencia_ms=resultado["latencia_ms"], estado=estado)
    except Exception:  # la respuesta al usuario no debe fallar si falla el guardado
        log.exception("No se pudo guardar el turno de la sesión %s", session_id)
    return resultado


def reiniciar_sesion(session_id: str) -> None:
    """Olvida la conversación en RAM (sigue guardada en la base de datos)."""
    _sesiones.pop(session_id, None)


def borrar_sesion(session_id: str) -> None:
    """Elimina la conversación de la RAM y de la base de datos."""
    _sesiones.pop(session_id, None)
    memoria.borrar_sesion(session_id)


if __name__ == "__main__":
    # Chat interactivo por consola.
    print(f"Agente Biblioteca URP ({GEMINI_MODEL}). Escribe 'salir' para terminar.")
    while (pregunta := input("\nTú: ").strip()).lower() not in ("salir", "exit", "quit"):
        if pregunta:
            r = responder("consola", pregunta, canal="consola")
            print(f"\nAgente: {r['respuesta']}\n  tools: {r['tools_usadas']}")
