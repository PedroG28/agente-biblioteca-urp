"""Obtiene (una sola vez) el GMAIL_REFRESH_TOKEN para enviar correos con la API de Gmail.

1. Pon GMAIL_CLIENT_ID y GMAIL_CLIENT_SECRET en backend/.env (cliente OAuth "App de escritorio").
2. python obtener_token_gmail.py
3. Se abre el navegador: entra con la cuenta SMTP_EMAIL y acepta el permiso de enviar correos.
El token se guarda en backend/.env; cópialo también a la variable GMAIL_REFRESH_TOKEN de Render.
"""
import re
import secrets
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

from config import BASE_DIR, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET

PUERTO = 8765
REDIRECT = f"http://localhost:{PUERTO}/"
recibido: dict = {}


class _Respuesta(BaseHTTPRequestHandler):
    def do_GET(self):
        recibido.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<h2>Listo, ya puedes cerrar esta pestaña y volver a la terminal.</h2>".encode())

    def log_message(self, *_):
        pass


def main() -> None:
    if not (GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET):
        raise SystemExit("Falta GMAIL_CLIENT_ID o GMAIL_CLIENT_SECRET en backend/.env")
    estado = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": GMAIL_CLIENT_ID, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": "https://www.googleapis.com/auth/gmail.send", "access_type": "offline",
        "prompt": "consent", "state": estado})
    print("Abriendo el navegador. Si no se abre, copia este enlace:\n" + url)
    webbrowser.open(url)
    servidor = HTTPServer(("localhost", PUERTO), _Respuesta)
    while "code" not in recibido and "error" not in recibido:
        servidor.handle_request()
    if recibido.get("state", [""])[0] != estado or "code" not in recibido:
        raise SystemExit(f"Google no dio el permiso: {recibido.get('error', ['estado inválido'])[0]}")

    r = requests.post("https://oauth2.googleapis.com/token", timeout=15, data={
        "code": recibido["code"][0], "client_id": GMAIL_CLIENT_ID, "client_secret": GMAIL_CLIENT_SECRET,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code"})
    r.raise_for_status()
    token = r.json().get("refresh_token")
    if not token:
        raise SystemExit("Google no devolvió refresh_token. Quita el acceso de la app en tu cuenta y repite.")

    env = BASE_DIR / ".env"
    texto = env.read_text(encoding="utf-8") if env.exists() else ""
    linea = f"GMAIL_REFRESH_TOKEN={token}"
    texto = (re.sub(r"(?m)^GMAIL_REFRESH_TOKEN=.*$", linea, texto) if "GMAIL_REFRESH_TOKEN=" in texto
             else texto.rstrip("\n") + "\n" + linea + "\n")
    env.write_text(texto, encoding="utf-8")
    print(f"\nToken guardado en backend/.env. Cópialo también en Render como GMAIL_REFRESH_TOKEN:\n{token}")


if __name__ == "__main__":
    main()
