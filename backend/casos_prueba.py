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
    ("¿Por cuántos días me prestan un libro a domicilio y cuántos puedo llevar?", ["buscar_contexto_urp"]),
    ("¿Cuál es el horario de la Sala de Tesis?", ["buscar_contexto_urp"]),
    ("¿Qué reglas aplican para consultar tesis en la URP?", ["buscar_contexto_urp"]),
    ("¿Qué son los libros exclusivos URP y cuáles hay en el catálogo?",
     ["buscar_contexto_urp", "consultar_disponibilidad_local"]),
    ("¿Está disponible el libro 'Hands-On Machine Learning'?", ["consultar_disponibilidad_local"]),
    ("Busca en Open Library el ISBN 9780134685991 y dime si tenemos ejemplares en la URP.",
     ["consultar_open_library", "consultar_disponibilidad_local"]),
    ("¿Qué libros del autor Gabriel García Márquez tiene la biblioteca?",
     ["consultar_disponibilidad_local", "recomendar_libros"]),
    ("Devolví un libro con 5 días de retraso, ¿qué sanción tengo?", ["calcular_sancion"]),
    ("Recomiéndame libros de inteligencia artificial.", ["recomendar_libros"]),
    ("Prepara un correo a biblioteca.urp@ejemplo.edu para reservar 'Hands-On Machine Learning' (URP-INF-002). "
     "Soy estudiante de Ingeniería Informática.", ["enviar_correo_biblioteca"]),
    ("Sí, confirmo. Envía el correo.", ["enviar_correo_biblioteca"]),
    ("¿Tienen el libro 'Crónicas del dragón cuántico de Saturno'?", ["consultar_disponibilidad_local"]),
    ("Quiero reservar un módulo de lectura en la Hemeroteca. Mi correo es ana.perez@urp.edu.pe y mi código 202010123.",
     ["ver_horarios_reserva"]),
    ("¿Cuál es la receta del ceviche?", []),
]


def probar_offline() -> None:
    import rag
    from config import RAG_DIR
    from tools import (DIAS_SUSPENSION_POR_DIA, calcular_sancion, consultar_disponibilidad_local, leer_catalogo,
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
    check("Autor sin tildes 'Gabriel Garcia Marquez' (Cien años de soledad, sin ediciones repetidas)",
          r["total_encontrados"] == 1, f"({r['total_encontrados']})")
    from importar_catalogo import clave_libro
    claves = [clave_libro(f["titulo"], f["autor"]) for f in leer_catalogo()]
    check("Catálogo sin libros repetidos", len(claves) == len(set(claves)), f"({len(claves) - len(set(claves))} repetidos)")
    # Catálogo real importado de AbsysNet (data/catalogo_real_urp.json)
    from crear_bd import libros_reales
    check("Catálogo real: al menos 50 libros importados de AbsysNet", len(libros_reales()) >= 50, f"({len(libros_reales())})")
    from importar_catalogo import parsear_resultados
    muestra = ('<li class="c-docs_unit"><span class="js-T245">Cien años de soledad / Gabriel García Márquez.</span>'
               '<span class="js-T1XX" >García Márquez, Gabriel, (1927-2014)</span><span class="js-T020a">13 978-84-376-0494-7</span>'
               '<span class="js-T082">869.6344 C</span><span class="js-MATE">Novela colombiana.</span>'
               '<tr data-disp="Disponible"><td><span>869.6344 C</span></td><td><span>Libro Consulta Sala / Préstamo</span></td>'
               '<td><span>HUMANIDADES - PISO 1</span></td></tr><tr data-disp="Prestado"><td>x</td><td>Libro Consulta Sala</td>'
               '<td>HUMANIDADES - PISO 1</td></tr></li>')
    p = parsear_resultados("inicio" + muestra)
    check("Importador AbsysNet: lee título, autor, ISBN, área y ejemplares",
          len(p) == 1 and p[0]["titulo"] == "Cien años de soledad" and p[0]["autor"] == "García Márquez, Gabriel"
          and p[0]["isbn"] == "9788437604947" and p[0]["facultad_area"] == "Humanidades y Lenguas Modernas"
          and (p[0]["stock_total"], p[0]["stock_disponible"], p[0]["solo_consulta_sala"]) == (2, 1, 0), str(p))
    from importar_catalogo import caida_sospechosa
    check("Importador: no reemplaza el catálogo si llegan muy pocos registros",
          caida_sospechosa(0, 0) and caida_sospechosa(40, 634) and not caida_sospechosa(600, 634) and not caida_sospechosa(120, 0))
    r = consultar_disponibilidad_local("La ciudad y los perros")
    check("Catálogo real: 'La ciudad y los perros' con ubicación real",
          r["total_encontrados"] >= 1 and all("Piso" in x["ubicacion"] or "Lenguas" in x["ubicacion"] for x in r["items"]),
          str([x["ubicacion"] for x in r["items"]]))
    r = consultar_disponibilidad_local("URP-INF-002")
    check("Búsqueda por código URP", r["total_encontrados"] == 1)
    r = consultar_disponibilidad_local("Crónicas del dragón cuántico de Saturno")
    check("Libro inexistente devuelve 0", r["total_encontrados"] == 0)
    r = consultar_disponibilidad_local("libro_exclusivo")
    check("Libros exclusivos en catálogo (3 del notebook + colecciones especiales reales), todos solo en sala",
          r["total_encontrados"] >= 10 and all(x["solo_consulta_sala"] for x in r["items"]), f"({r['total_encontrados']})")
    r = consultar_disponibilidad_local("tesis")
    check("Tesis reales importadas de AbsysNet", r["total_encontrados"] >= 20, f"({r['total_encontrados']})")

    # Sanción por retraso (página oficial: 3 días de suspensión por día, sin multa en dinero)
    m = calcular_sancion(5)
    check("Sanción 5 días = 15 días de suspensión", m["dias_suspension_prestamo"] == 15, str(m))
    check("Sanción sin retraso = 0", calcular_sancion(0)["dias_suspension_prestamo"] == 0)
    check("Sanción con días negativos da error", "error" in calcular_sancion(-1))
    doc_multas = (RAG_DIR / "multas_y_sanciones_urp.txt").read_text(encoding="utf-8")
    check("Regla de tools.py coincide con el documento",
          f"{DIAS_SUSPENSION_POR_DIA} días de suspensión por cada día de retraso" in doc_multas and "S/" not in doc_multas)

    # Recomendaciones
    r = recomendar_libros(tema="inteligencia artificial")
    check("Recomendación IA", r["total"] >= 3 and r["recomendaciones"][0]["disponible"],
          str([x["codigo_urp"] for x in r["recomendaciones"]]))
    r = recomendar_libros(tema="IA")
    check("Recomendación 'IA' no coincide con 'historia'",
          r["total"] > 0 and all(x["codigo_urp"] != "URP-EXC-101" for x in r["recomendaciones"]))
    r = recomendar_libros(autor="García Márquez", limite=10)
    check("Recomendación por autor", r["total"] == 1)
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
    turno = {"respuesta": "15 días de suspensión", "tools_usadas": ["calcular_sancion"], "fuentes": []}
    memoria.guardar_turno("s1", "¿multa 5 días?", turno, canal="web", cliente="c1", latencia_ms=1200, ruta=ruta)
    memoria.guardar_turno("s1", "¿y 3 días?", {**turno, "respuesta": "cuota"}, canal="web", cliente="c1",
                          latencia_ms=10, estado="cuota", ruta=ruta)
    memoria.guardar_turno("s2", "hola", {**turno, "tools_usadas": []}, canal="telegram", cliente="c2",
                          latencia_ms=800, ruta=ruta)
    check("Memoria: mensajes guardados en orden", [m["texto"] for m in memoria.mensajes("s1", ruta)]
          == ["¿multa 5 días?", "15 días de suspensión", "¿y 3 días?", "cuota"])
    check("Memoria: historial de Gemini omite turnos con error", len(memoria.historial_gemini("s1", ruta)) == 2)
    met = memoria.metricas(ruta)
    check("Métricas", met["consultas"] == 3 and met["errores_cuota"] == 1
          and met["uso_herramientas"] == {"calcular_sancion": 1} and met["latencia_promedio_ms"] == 1000, str(met))
    memoria.borrar_sesion("s1", ruta)
    check("Memoria: borrar sesión elimina sus mensajes", memoria.mensajes("s1", ruta) == [])

    # Token del panel administrativo
    import api
    api.ADMIN_PASSWORD = "clave-de-prueba"
    t = api.crear_token(ahora=1000)
    check("Admin: token recién firmado es válido", api.token_valido(t, ahora=1001))
    check("Admin: token vencido se rechaza", not api.token_valido(t, ahora=1000 + api.DURACION_TOKEN_S + 1))
    check("Admin: token alterado se rechaza", not api.token_valido(t[:-1] + ("0" if t[-1] != "0" else "1"), ahora=1001))
    check("Admin: basura se rechaza", not api.token_valido("", ahora=1001) and not api.token_valido("x.y", ahora=1001))
    api.ADMIN_PASSWORD = ""
    check("Admin: sin contraseña configurada nada es válido", not api.token_valido(t, ahora=1001))

    # Reservas (base temporal, "ahora" fijo: lunes 2026-11-30 a las 09:30 en Lima)
    import reservas
    from datetime import date, datetime
    rr = os.path.join(tempfile.mkdtemp(), "reservas.db")
    lunes = datetime(2026, 11, 30, 9, 30, tzinfo=reservas.LIMA)
    check("Reservas: horario oficial L-V 8-22, sábado 8-17, domingo cerrado",
          reservas.bloques_del_dia(date(2026, 11, 30)) == list(range(8, 22))
          and reservas.bloques_del_dia(date(2026, 12, 5)) == list(range(8, 17)) and reservas.bloques_del_dia(date(2026, 12, 6)) == [])
    libres = reservas.horarios_libres("espacio", "modulo-ciencias", date(2026, 11, 30), 1, ahora=lunes, ruta=rr)
    check("Reservas: Ciencias solo turno mañana y sin horas pasadas",
          libres[0]["horas_de_inicio"] == ["10:00", "11:00", "12:00", "13:00"] and libres[0]["libre"] == ["de 10:00 a 14:00"], str(libres))
    check("Reservas: rangos legibles terminan en la hora de cierre",
          reservas.rangos(list(range(8, 22))) == ["de 08:00 a 22:00"] and reservas.rangos([8, 9, 15]) == ["de 08:00 a 10:00", "de 15:00 a 16:00"])
    r7 = {"codigo": "R-00007", "tipo": "espacio", "recurso": "puesto-tesis", "nombre": "<b>Ana</b>",
          "recurso_nombre": "Puesto de consulta · Sala de Tesis (2do piso)", "fecha": "2026-11-30", "hora": 10}
    asunto, cuerpo, cuerpo_html = reservas.correo_reserva({**r7, "estado": "confirmada"})
    check("Reservas: correo de confirmación con código, día y bloque",
          "R-00007" in asunto and "confirmada" in asunto and "Lunes 30/11/2026" in cuerpo and "10:00 a 11:00" in cuerpo
          and "Sala de Tesis" in cuerpo_html and "<b>Ana</b>" not in cuerpo_html, cuerpo[:80])
    asunto, cuerpo, _ = reservas.correo_reserva({**r7, "estado": "pendiente"})
    check("Reservas: correo al registrar pide verificar el horario",
          "verifica tu horario" in asunto and "pendiente" in cuerpo, asunto)
    base = dict(tipo="espacio", recurso="computadora-ciencias", recurso_nombre="PC", fecha="2026-11-30", hora=10, ahora=lunes, ruta=rr)
    ok1 = reservas.crear(**base, correo="a@urp.edu.pe", codigo_alumno="2020101")
    ok2 = reservas.crear(**base, correo="b@urp.edu.pe", codigo_alumno="2020102")
    lleno = reservas.crear(**base, correo="c@urp.edu.pe", codigo_alumno="2020103")
    check("Reservas: respeta el cupo por bloque (2 computadoras)", "codigo" in ok1 and "codigo" in ok2 and "cupo" in lleno.get("error", ""), str(lleno))
    check("Reservas: rechaza correo que no es @urp.edu.pe",
          "urp.edu.pe" in reservas.crear(**{**base, "hora": 11}, correo="a@gmail.com", codigo_alumno="2020101")["error"])
    check("Reservas: rechaza domingo", "no atiende" in reservas.crear(**{**base, "fecha": "2026-12-06"}, correo="a@urp.edu.pe", codigo_alumno="2020101")["error"])
    libro = dict(tipo="libro", recurso="X1", recurso_nombre="Libro", fecha="2026-12-01", hora=9, stock_disponible=5, ahora=lunes, ruta=rr)
    for cod in ("X1", "X2"):
        reservas.crear(**{**libro, "recurso": cod}, correo="a@urp.edu.pe", codigo_alumno="2020101")
    tercero = reservas.crear(**{**libro, "recurso": "X3"}, correo="a@urp.edu.pe", codigo_alumno="2020101")
    check("Reservas: máximo 2 libros por día (reglamento)", "2 libros" in tercero.get("error", ""), str(tercero))
    unico = dict(libro, recurso="X9", stock_disponible=1)
    reservas.crear(**unico, correo="b@urp.edu.pe", codigo_alumno="2020102")
    check("Reservas: no aparta más ejemplares de los disponibles",
          "ejemplares" in reservas.crear(**unico, correo="c@urp.edu.pe", codigo_alumno="2020103").get("error", ""))
    reservas.cambiar_estado(ok1["id"], "cancelada", ruta=rr)
    check("Reservas: cancelar libera el cupo",
          "codigo" in reservas.crear(**base, correo="c@urp.edu.pe", codigo_alumno="2020103"))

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
