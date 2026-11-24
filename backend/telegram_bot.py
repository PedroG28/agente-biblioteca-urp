"""Bot de Telegram del agente Palma (mismo agente, tools y memoria que la web).

1. Crea un bot con @BotFather en Telegram y copia el token.
2. Agrega TELEGRAM_BOT_TOKEN=<token> en backend/.env
3. python telegram_bot.py

Comandos: /start, /nuevo (nueva conversación), /historial, /ayuda
"""
import asyncio
import html
import logging
import re
import sys
import time

import memoria
from agente import responder
from config import TELEGRAM_BOT_TOKEN

NOMBRES_TOOLS = {
    "buscar_contexto_urp": "Reglamentos",
    "consultar_disponibilidad_local": "Catálogo URP",
    "consultar_open_library": "Open Library",
    "enviar_correo_biblioteca": "Correo",
    "calcular_multa": "Multas",
    "recomendar_libros": "Recomendaciones",
}
LIMITE_TELEGRAM = 4096

BIENVENIDA = (
    "👋 <b>¡Hola! Soy Palma</b>, el agente inteligente de la Biblioteca Central de la URP.\n\n"
    "Puedo ayudarte con:\n"
    "📖 Reglamentos, horarios, tesis y libros exclusivos\n"
    "🔎 Disponibilidad de libros en el catálogo\n"
    "🌐 Búsquedas en Open Library por ISBN o autor\n"
    "🧾 Cálculo de multas\n"
    "✨ Recomendaciones de lectura\n"
    "✉️ Correos de reserva\n\n"
    "Escríbeme tu pregunta. Comandos: /nuevo · /historial · /ayuda"
)


def a_html_telegram(texto: str) -> str:
    """Convierte el markdown básico de Gemini al HTML que acepta Telegram."""
    t = html.escape(texto, quote=False)
    t = re.sub(r"^\s*#{1,6}\s*(.+)$", r"<b>\1</b>", t, flags=re.MULTILINE)  # títulos
    t = re.sub(r"^(\s*)[*-]\s+", r"\1• ", t, flags=re.MULTILINE)  # viñetas
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t, flags=re.DOTALL)  # negrita
    t = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?!\w)", r"<i>\1</i>", t)  # cursiva
    t = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", t)  # código
    return t


def partir(texto: str, limite: int = LIMITE_TELEGRAM) -> list[str]:
    """Divide un mensaje largo por párrafos para respetar el límite de Telegram."""
    partes, actual = [], ""
    for parrafo in texto.split("\n\n"):
        candidato = f"{actual}\n\n{parrafo}" if actual else parrafo
        if len(candidato) <= limite:
            actual = candidato
            continue
        if actual:
            partes.append(actual)
        # shortcut: un párrafo más largo que el límite se corta en seco (Gemini no los genera de ese tamaño).
        while len(parrafo) > limite:
            partes.append(parrafo[:limite])
            parrafo = parrafo[limite:]
        actual = parrafo
    return partes + ([actual] if actual else [])


def formatear_respuesta(r: dict) -> str:
    cuerpo = a_html_telegram(r["respuesta"])
    tools = list(dict.fromkeys(r["tools_usadas"]))  # sin repetidos, en orden
    if tools:
        cuerpo += "\n\n<i>🛠 " + " → ".join(NOMBRES_TOOLS.get(t, t) for t in tools) + "</i>"
    return cuerpo


def _cliente(chat_id: int) -> str:
    return f"tg-{chat_id}"


def _sesion_actual(chat_id: int, chat_data: dict) -> str:
    """Conversación activa del chat; tras reiniciar el bot retoma la última guardada."""
    if "sesion" not in chat_data:
        previas = memoria.sesiones(_cliente(chat_id), limite=1)
        chat_data["sesion"] = previas[0]["id"] if previas else f"tg-{chat_id}-{int(time.time())}"
    return chat_data["sesion"]


def main() -> None:
    from telegram import Update
    from telegram.constants import ChatAction, ParseMode
    from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

    if not TELEGRAM_BOT_TOKEN:
        sys.exit("Falta TELEGRAM_BOT_TOKEN en backend/.env (créalo con @BotFather en Telegram).")

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(BIENVENIDA, parse_mode=ParseMode.HTML)

    async def nuevo(update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.chat_data["sesion"] = f"tg-{update.effective_chat.id}-{int(time.time())}"
        await update.message.reply_text("🆕 Empecemos una conversación nueva. ¿En qué te ayudo?")

    async def historial(update: Update, context: ContextTypes.DEFAULT_TYPE):
        previas = memoria.sesiones(_cliente(update.effective_chat.id), limite=5)
        if not previas:
            await update.message.reply_text("Aún no tienes conversaciones guardadas.")
            return
        lineas = [f"• {html.escape(s['titulo'])} <i>({s['turnos']} mensajes)</i>" for s in previas]
        await update.message.reply_text("🗂 <b>Tus últimas conversaciones</b>\n\n" + "\n".join(lineas),
                                        parse_mode=ParseMode.HTML)

    async def mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat_id = update.effective_chat.id
        texto = (update.message.text or "").strip()[:2000]
        if not texto:
            return
        await context.bot.send_chat_action(chat_id, ChatAction.TYPING)
        # responder() es bloqueante: se ejecuta en un hilo para no congelar el bot.
        r = await asyncio.to_thread(responder, _sesion_actual(chat_id, context.chat_data), texto,
                                    canal="telegram", cliente=_cliente(chat_id))
        for parte in partir(formatear_respuesta(r)):
            try:
                await update.message.reply_text(parte, parse_mode=ParseMode.HTML)
            except Exception:  # HTML mal formado: se envía como texto plano
                await update.message.reply_text(re.sub(r"<[^>]+>", "", parte))

    async def error(update: object, context: ContextTypes.DEFAULT_TYPE):
        logging.exception("Error en el bot", exc_info=context.error)
        if isinstance(update, Update) and update.effective_message:
            await update.effective_message.reply_text("😕 Ocurrió un error procesando tu mensaje. Inténtalo de nuevo.")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler(["start", "ayuda"], start))
    app.add_handler(CommandHandler("nuevo", nuevo))
    app.add_handler(CommandHandler("historial", historial))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mensaje))
    app.add_error_handler(error)
    print("Bot de Telegram en ejecución. Ctrl+C para detener.")
    app.run_polling()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    main()
