"""Casos de prueba del agente.

    python casos_prueba.py --offline   # prueba las tools y el fragmentador sin llamar a Gemini
    python casos_prueba.py             # conversación completa con Gemini (usa cuota de la API)
"""
import argparse
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

CASOS = [
    # (pregunta, tools esperadas: al menos una debe usarse; [] = no debe usar tools)
    ("¿Cuántos días de préstamo a domicilio tiene un alumno de pregrado?", ["buscar_contexto_urp"]),
    ("¿Cuál es el horario de la Sala de Tesis?", ["buscar_contexto_urp"]),
    ("¿Qué reglas aplican para consultar tesis en la URP?", ["buscar_contexto_urp"]),
    ("¿Qué son los libros exclusivos URP y cuáles hay en el catálogo?",
     ["buscar_contexto_urp", "consultar_disponibilidad_local"]),
    ("¿Está disponible el libro 'Hands-On Machine Learning'?", ["consultar_disponibilidad_local"]),
    ("Busca en Open Library el ISBN 9780134685991 y dime si tenemos ejemplares en la URP.",
     ["consultar_open_library", "consultar_disponibilidad_local"]),
    ("¿Qué libros del autor Gabriel García Márquez tiene la biblioteca?",
     ["consultar_disponibilidad_local", "recomendar_libros"]),
    ("Devolví un libro con 5 días de retraso, ¿cuánto debo pagar de multa?", ["calcular_multa"]),
    ("Recomiéndame libros de inteligencia artificial.", ["recomendar_libros"]),
    ("Prepara un correo a biblioteca.urp@ejemplo.edu para reservar 'Hands-On Machine Learning' (URP-INF-002). "
     "Soy estudiante de Ingeniería Informática.", ["enviar_correo_biblioteca"]),
    ("Sí, confirmo. Envía el correo.", ["enviar_correo_biblioteca"]),
    ("¿Tienen el libro 'Crónicas del dragón cuántico de Saturno'?", ["consultar_disponibilidad_local"]),
    ("¿Cuál es la receta del ceviche?", []),
]


def probar_offline() -> None:
    import rag
    from config import RAG_DIR
    from tools import (TARIFA_MULTA_DIARIA, calcular_multa, consultar_disponibilidad_local,
                       consultar_open_library, enviar_correo_biblioteca, recomendar_libros)

    fallas = []

    def check(nombre, condicion, detalle=""):
        print(f"[{'OK' if condicion else 'FALLA'}] {nombre} {detalle}")
        if not condicion:
            fallas.append(nombre)

    # Fragmentador: ninguna palabra cortada y cada fragmento dentro del tamaño máximo.
    docs = sorted(RAG_DIR.glob("*.txt"))
    check("RAG: al menos 6 documentos", len(docs) >= 6, f"({len(docs)})")
    for p in docs:
        texto = p.read_text(encoding="utf-8")
        frags = rag.dividir_en_fragmentos(texto)
        palabras_doc = set(texto.split())
        cortadas = [w for f in frags for w in f["texto"].split() if w not in palabras_doc]
        largos = [len(f["texto"]) for f in frags if len(f["texto"]) > rag.MAX_CARACTERES]
        check(f"Fragmentos de {p.name}", frags and not cortadas and not largos,
              f"({len(frags)} fragmentos{', cortadas: ' + str(cortadas[:3]) if cortadas else ''})")
    largo = "[SECCION: X]\n" + " ".join(["palabra"] * 600)
    check("Fragmentador corta líneas largas por palabras",
          all(set(f["texto"].split()[2:]) == {"palabra"} for f in rag.dividir_en_fragmentos(largo, 300)))

    # Catálogo
    r = consultar_disponibilidad_local("Hands-On Machine Learning")
    check("Disponibilidad 'Hands-On Machine Learning'",
          r["total_encontrados"] == 1 and r["items"][0]["codigo_urp"] == "URP-INF-002"
          and not r["items"][0]["disponible"])
    r = consultar_disponibilidad_local("978-0134685991")
    check("Catálogo por ISBN con guion", r["total_encontrados"] == 1 and r["items"][0]["titulo"] == "Effective Java")
    r = consultar_disponibilidad_local("Gabriel Garcia Marquez")
    check("Autor sin tildes 'Gabriel Garcia Marquez'", r["total_encontrados"] == 4, f"({r['total_encontrados']})")
    r = consultar_disponibilidad_local("URP-INF-002")
    check("Búsqueda por código URP", r["total_encontrados"] == 1)
    r = consultar_disponibilidad_local("Crónicas del dragón cuántico de Saturno")
    check("Libro inexistente devuelve 0", r["total_encontrados"] == 0)
    r = consultar_disponibilidad_local("libro_exclusivo")
    check("Libros exclusivos en catálogo", r["total_encontrados"] == 3)

    # Multa
    m = calcular_multa(5)
    check("Multa 5 días = S/ 7.50", m["monto_total"] == 7.5 and m["dias_suspension_prestamo"] == 5, str(m["monto_total"]))
    check("Multa 3 días x 2 libros = S/ 9.00", calcular_multa(3, 2)["monto_total"] == 9.0)
    check("Multa con días negativos da error", "error" in calcular_multa(-1))
    doc_multas = (RAG_DIR / "multas_y_sanciones_urp.txt").read_text(encoding="utf-8")
    check("Tarifa de tools.py coincide con el reglamento", f"S/ {TARIFA_MULTA_DIARIA:.2f}" in doc_multas)

    # Recomendaciones
    r = recomendar_libros(tema="inteligencia artificial")
    check("Recomendación IA", r["total"] >= 3 and r["recomendaciones"][0]["disponible"],
          str([x["codigo_urp"] for x in r["recomendaciones"]]))
    r = recomendar_libros(tema="IA")
    check("Recomendación 'IA' no coincide con 'historia'",
          r["total"] > 0 and all(x["codigo_urp"] != "URP-EXC-101" for x in r["recomendaciones"]))
    r = recomendar_libros(autor="García Márquez", limite=10)
    check("Recomendación por autor", r["total"] == 4)
    r = recomendar_libros(facultad="Arquitectura")
    check("Recomendación por facultad", r["total"] >= 3)
    check("Recomendación sin criterios", recomendar_libros()["total"] == 0)

    # Correo
    c = enviar_correo_biblioteca("solicitar_reserva", "biblioteca.urp@ejemplo.edu", "Hands-On ML", "URP-INF-002")
    check("Correo sin confirmar = borrador", c["estado"] == "pendiente_confirmacion")
    c = enviar_correo_biblioteca("solicitar_reserva", "biblioteca.urp@ejemplo.edu", "Libro URP-INF-002", "urp-inf-002")
    check("Correo usa el título del catálogo", "Hands-On Machine Learning" in c["borrador"]["asunto"])
    c = enviar_correo_biblioteca("solicitar_reserva", "biblioteca.urp@ejemplo.edu", "Hands-On ML", "URP-INF-002",
                                 confirmado_por_usuario=True)
    check("Correo confirmado = enviado/simulado", c["estado"] in ("simulado_sin_smtp", "enviado"), c["estado"])
    check("Correo con destinatario inválido", enviar_correo_biblioteca("x", "no-es-correo", "t")["estado"]
          == "error_validacion")

    # RAG híbrido (partes que no necesitan embeddings)
    docs_bm25 = [rag.tokens("Sala de Tesis horario lunes a viernes"), rag.tokens("multa por día de retraso"),
                 rag.tokens("préstamo a domicilio de libros")]
    p = rag.bm25(rag.tokens("¿cuál es la multa por retraso?"), docs_bm25)
    check("BM25 prioriza el documento con los términos", p.index(max(p)) == 1, str([round(x, 2) for x in p]))
    check("BM25 ignora tildes y stopwords", rag.tokens("¿Cuántos días de préstamo?") == ["dias", "prestamo"])
    f = rag.fusionar_rrf([[0, 1, 2], [2, 0, 1]])
    check("RRF premia lo que está arriba en ambos rankings", max(f, key=f.get) == 0)
    check("Umbral de similitud configurado", 0.5 < rag.UMBRAL_SIMILITUD < 0.8)

    # Memoria persistente (base temporal)
    import os
    import tempfile

    import memoria
    ruta = os.path.join(tempfile.mkdtemp(), "prueba.db")
    turno = {"respuesta": "S/ 7.50", "tools_usadas": ["calcular_multa"], "fuentes": []}
    memoria.guardar_turno("s1", "¿multa 5 días?", turno, canal="web", cliente="c1", latencia_ms=1200, ruta=ruta)
    memoria.guardar_turno("s1", "¿y 3 días?", {**turno, "respuesta": "cuota"}, canal="web", cliente="c1",
                          latencia_ms=10, estado="cuota", ruta=ruta)
    memoria.guardar_turno("s2", "hola", {**turno, "tools_usadas": []}, canal="telegram", cliente="c2",
                          latencia_ms=800, ruta=ruta)
    check("Memoria: mensajes guardados en orden", [m["texto"] for m in memoria.mensajes("s1", ruta)]
          == ["¿multa 5 días?", "S/ 7.50", "¿y 3 días?", "cuota"])
    check("Memoria: historial de Gemini omite turnos con error", len(memoria.historial_gemini("s1", ruta)) == 2)
    ses = memoria.sesiones("c1", ruta=ruta)
    check("Memoria: sesiones por cliente",
          len(ses) == 1 and ses[0]["titulo"] == "¿multa 5 días?" and ses[0]["turnos"] == 2)
    met = memoria.metricas(ruta)
    check("Métricas", met["consultas"] == 3 and met["errores_cuota"] == 1
          and met["uso_herramientas"] == {"calcular_multa": 1} and met["latencia_promedio_ms"] == 1000, str(met))
    memoria.borrar_sesion("s1", ruta)
    check("Memoria: borrar sesión elimina sus mensajes", memoria.mensajes("s1", ruta) == [])

    # Formato de Telegram
    from telegram_bot import a_html_telegram, partir
    check("Telegram: markdown a HTML",
          a_html_telegram("**Multa:** S/ 7.50 <b>\n* uno") == "<b>Multa:</b> S/ 7.50 &lt;b&gt;\n• uno")
    check("Telegram: mensajes largos se dividen", all(len(x) <= 4096 for x in partir("a" * 5000 + "\n\n" + "b" * 100)))

    # Open Library (requiere internet, no Gemini)
    r = consultar_open_library(isbn="9780134685991")
    check("Open Library por ISBN", r.get("encontrado") and "Java" in (r.get("titulo") or ""), r.get("titulo") or r.get("error", ""))
    r = consultar_open_library(autor="Gabriel García Márquez")
    check("Open Library por autor", r.get("encontrado"), r.get("error", ""))

    print(f"\n{'Todo OK' if not fallas else f'{len(fallas)} FALLAS: {fallas}'}")
    sys.exit(1 if fallas else 0)


def probar_completo(pausa: float) -> None:
    from agente import MENSAJE_CUOTA, responder
    from config import GEMINI_MODEL

    print(f"Modelo: {GEMINI_MODEL}\n")
    sesion = f"pruebas-{int(time.time())}"  # sesión nueva: no arrastra memoria de corridas anteriores
    resultados = []
    for i, (pregunta, esperadas) in enumerate(CASOS, 1):
        print("=" * 90)
        print(f"CASO {i}: {pregunta}")
        r = responder(sesion, pregunta, canal="pruebas")  # misma sesión: el caso de confirmación usa la memoria
        for _ in range(3):  # free tier: pocas solicitudes por minuto
            if r["respuesta"] != MENSAJE_CUOTA:
                break
            print("  (cuota agotada, esperando 60 s y reintentando...)")
            time.sleep(60)
            r = responder(sesion, pregunta, canal="pruebas")
        ok = (r["respuesta"] != MENSAJE_CUOTA
              and (any(t in r["tools_usadas"] for t in esperadas) if esperadas else not r["tools_usadas"]))
        resultados.append(ok)
        print(f"Tools usadas: {r['tools_usadas']}  (esperadas: {esperadas or 'ninguna'})")
        print(f"Fuentes: {[f['fuente'] for f in r['fuentes']]}")
        print(f"Respuesta:\n{r['respuesta']}\n[{'OK' if ok else 'REVISAR'}]")
        time.sleep(pausa)
    print("=" * 90)
    print(f"Resultado: {sum(resultados)}/{len(resultados)} casos usaron las tools esperadas.")
    sys.exit(0 if all(resultados) else 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="probar tools sin llamar a Gemini")
    ap.add_argument("--pausa", type=float, default=2.0, help="segundos entre casos (evita el error 429)")
    args = ap.parse_args()
    probar_offline() if args.offline else probar_completo(args.pausa)
