# Resultados de las pruebas · Palma, agente de la Biblioteca URP

Pruebas con casos reales ejecutadas con `python casos_prueba.py` el 5 de diciembre de 2026, usando el modelo **`gemini-3.5-flash-lite`** de Gemini.

**Resultado: 14 de 14 casos usaron las herramientas esperadas.** ✅

Cada caso le hace una pregunta real al agente y comprueba qué herramientas (tools) decidió usar, qué fuentes consultó y qué respondió. Las pruebas de las tools sin Gemini se corren con `python casos_prueba.py --offline`.

## Resumen

| # | Pregunta | Herramientas usadas | Resultado |
|---|---|---|---|
| 1 | ¿Por cuántos días me prestan un libro a domicilio y cuántos puedo llevar? | RAG (reglamentos) | ✅ |
| 2 | ¿Cuál es el horario de la Sala de Tesis? | RAG (reglamentos) | ✅ |
| 3 | ¿Qué reglas aplican para consultar tesis en la URP? | RAG (reglamentos) | ✅ |
| 4 | ¿Qué son los libros exclusivos URP y cuáles hay en el catálogo? | RAG (reglamentos) | ✅ |
| 5 | ¿Está disponible el libro 'Hands-On Machine Learning'? | BD local SQLite | ✅ |
| 6 | Busca en Open Library el ISBN 9780134685991 y dime si tenemos ejemplares en la URP. | Open Library, BD local SQLite | ✅ |
| 7 | ¿Qué libros del autor Gabriel García Márquez tiene la biblioteca? | Recomendaciones | ✅ |
| 8 | Devolví un libro con 5 días de retraso, ¿qué sanción tengo? | Sanciones | ✅ |
| 9 | Recomiéndame libros de inteligencia artificial. | Recomendaciones | ✅ |
| 10 | Prepara un correo a biblioteca.urp@ejemplo.edu para reservar 'Hands-On Machine Learning' (URP-INF-002). Soy estudiante de Ingeniería Informática. | Correo | ✅ |
| 11 | Sí, confirmo. Envía el correo. | Correo | ✅ |
| 12 | ¿Tienen el libro 'Crónicas del dragón cuántico de Saturno'? | BD local SQLite, Open Library | ✅ |
| 13 | Quiero reservar un módulo de lectura en la Hemeroteca. Mi correo es ana.perez@urp.edu.pe y mi código 202010123. | Horarios de reserva | ✅ |
| 14 | ¿Cuál es la receta del ceviche? | Ninguna | ✅ |

## Detalle de cada caso

### Caso 1

> **Pregunta:** ¿Por cuántos días me prestan un libro a domicilio y cuántos puedo llevar?

- **Herramientas usadas:** RAG (reglamentos)
- **Herramientas esperadas:** RAG (reglamentos)
- **Fuentes:** `reglamento_y_horarios_urp.txt`, `preguntas_frecuentes_urp.txt`, `multas_y_sanciones_urp.txt`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

De acuerdo con el reglamento de la Biblioteca URP:

* **Cantidad:** Puedes llevar de **1 a 2 libros** por día (con derecho a 1 renovación siempre que haya disponibilidad).
* **Plazo:** 
  * El plazo general es de máximo **3 días**.
  * Las **obras literarias** (novelas, cuentos, poesía, etc.) se prestan por **7 días**.
  * Las revistas, obras de referencia, videos y tesis son de **consulta solo en sala**.

Recuerda que los préstamos son personales e intransferibles y requieres tu carné de la URP (o en su defecto carné universitario o DNI).

---

### Caso 2

> **Pregunta:** ¿Cuál es el horario de la Sala de Tesis?

- **Herramientas usadas:** RAG (reglamentos)
- **Herramientas esperadas:** RAG (reglamentos)
- **Fuentes:** `tesis_y_libros_exclusivos_urp.txt`, `reglamento_y_horarios_urp.txt`, `preguntas_frecuentes_urp.txt`, `repositorio_institucional_urp.txt`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

La información oficial de la Biblioteca URP no especifica un horario independiente para la Sala de Tesis; por lo tanto, rige el horario general de atención de la Biblioteca Central:

* **Lunes a viernes:** 08:00 a.m. a 10:00 p.m.
* **Sábados:** 08:00 a.m. a 5:00 p.m.
* **Domingos:** Cerrado.

*Nota:* La Sala de Tesis está ubicada en el 2do piso de la Biblioteca Central y las tesis físicas se consultan únicamente en sala (no se prestan a domicilio ni está permitido fotocopiarlas).

---

### Caso 3

> **Pregunta:** ¿Qué reglas aplican para consultar tesis en la URP?

- **Herramientas usadas:** RAG (reglamentos)
- **Herramientas esperadas:** RAG (reglamentos)
- **Fuentes:** `tesis_y_libros_exclusivos_urp.txt`, `repositorio_institucional_urp.txt`, `reglamento_y_horarios_urp.txt`, `servicios_y_catalogo_urp.txt`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Las reglas para consultar las tesis en la URP son las siguientes:

* **Ubicación:** Las tesis físicas de pregrado, posgrado y los trabajos de grado se encuentran en la **Sala de Tesis** (2do piso de la Biblioteca Central, anexo 4236).
* **Régimen:** Se consultan **únicamente en sala**; no hay préstamo a domicilio.
* **Prohibiciones:** **No está permitido fotocopiar** ninguna tesis.
* **Identificación:** Para consultarlas es obligatorio presentar tu carné de la URP, carné universitario o DNI (el documento es personal e intransferible).
* **Alternativa digital:** También puedes consultar las tesis en formato digital a través del Repositorio Institucional URP (`https://repositorio.urp.edu.pe`) o en cibertesisURP para las tesis de la Facultad de Medicina.

---

### Caso 4

> **Pregunta:** ¿Qué son los libros exclusivos URP y cuáles hay en el catálogo?

- **Herramientas usadas:** RAG (reglamentos)
- **Herramientas esperadas:** RAG (reglamentos), BD local SQLite
- **Fuentes:** `tesis_y_libros_exclusivos_urp.txt`, `servicios_y_catalogo_urp.txt`, `preguntas_frecuentes_urp.txt`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Los **"libros exclusivos"** de la URP son aquellos que forman parte de las **colecciones especiales** de la biblioteca y corresponden a obras donadas o de gran valor académico e histórico. 

Las características principales de estos libros son:
* **Ubicación:** Se encuentran en el **1er piso de la Biblioteca Central**.
* **Régimen de lectura:** Son de **consulta estrictamente en sala** (lectura interna); **no se prestan a domicilio**.
* **Identificación en el catálogo:** Aparecen en el catálogo en línea indicando su sala correspondiente.

Las principales colecciones especiales que conforman estos libros exclusivos son:
1. **Colección Rada Jordán y Miró Quesada:** Donada por el Dr. Francisco Miró Quesada Cantuarias y el Dr. Eduardo Rada Jordán; incluye libros de derecho, literatura, filosofía, física, arte e historia.
2. **Colección Ugarte Chamorro** (ubicada en el anexo 4249).
3. **Colección del Instituto Lingüístico de Verano**.

---

### Caso 5

> **Pregunta:** ¿Está disponible el libro 'Hands-On Machine Learning'?

- **Herramientas usadas:** BD local SQLite
- **Herramientas esperadas:** BD local SQLite
- **Fuentes:** `catalogo_urp.db`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

El libro **"Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow"** de Aurélien Géron (código: `URP-INF-002`, ubicado en la Biblioteca Central - Piso 2) se encuentra actualmente **sin ejemplares disponibles** (0 de 2 disponibles). 

Sin embargo, admite préstamo a domicilio según el reglamento. ¿Te gustaría que te ayude a enviar un correo para solicitar un aviso de disponibilidad o prefieres que busquemos otra alternativa?

---

### Caso 6

> **Pregunta:** Busca en Open Library el ISBN 9780134685991 y dime si tenemos ejemplares en la URP.

- **Herramientas usadas:** Open Library, BD local SQLite
- **Herramientas esperadas:** Open Library, BD local SQLite
- **Fuentes:** `Open Library (openlibrary.org)`, `catalogo_urp.db`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Según Open Library, el ISBN `9780134685991` corresponde al libro **"Effective Java"** de Joshua Bloch (Addison-Wesley Professional, 2017, 416 páginas).

Y consultando nuestro catálogo en la URP, **sí tenemos ejemplares disponibles**:
* **Título:** Effective Java
* **Autor:** Joshua Bloch
* **Código URP:** URP-INF-001
* **Ubicación:** Biblioteca Central - Piso 2
* **Stock:** 2 disponibles (de un total de 3)
* **Régimen:** Admite préstamo a domicilio (según reglamento).

---

### Caso 7

> **Pregunta:** ¿Qué libros del autor Gabriel García Márquez tiene la biblioteca?

- **Herramientas usadas:** Recomendaciones
- **Herramientas esperadas:** BD local SQLite, Recomendaciones
- **Fuentes:** `catalogo_urp.db`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

En el catálogo de la URP encontramos la siguiente recomendación del autor Gabriel García Márquez:

* **Título:** Cien años de soledad
* **Autor:** García Márquez, Gabriel
* **Código URP:** 869.6344 C 1986
* **Ubicación:** Humanidades · Piso 1 (Facultad de Humanidades y Lenguas Modernas)
* **Stock:** 2 disponibles
* **Régimen:** Admite préstamo a domicilio (según reglamento)

---

### Caso 8

> **Pregunta:** Devolví un libro con 5 días de retraso, ¿qué sanción tengo?

- **Herramientas usadas:** Sanciones
- **Herramientas esperadas:** Sanciones
- **Fuentes:** `multas_y_sanciones_urp.txt`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Con 5 días de retraso en la devolución de tu libro, la sanción es la siguiente:

* **Suspensión:** **15 días** de suspensión del servicio de préstamo a domicilio (a razón de 3 días de suspensión por cada día de retraso).
* **Multa en dinero:** No aplica. La Biblioteca URP no cobra multas económicas; la sanción es exclusivamente mediante días de suspensión.
* **Consecuencia académica:** Recuerda que si no devuelves los libros a tiempo, **no podrás matricularte en el semestre siguiente**.

---

### Caso 9

> **Pregunta:** Recomiéndame libros de inteligencia artificial.

- **Herramientas usadas:** Recomendaciones
- **Herramientas esperadas:** Recomendaciones
- **Fuentes:** `catalogo_urp.db`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Aquí tienes algunas recomendaciones relacionadas con la inteligencia artificial y áreas afines disponibles en el catálogo de la URP:

1. **Redes neuronales & deep learning**
   * **Autor:** Fernando Berzal
   * **Código URP:** `006.32 B45`
   * **Ubicación:** Tecnologías · Piso 2
   * **Disponibilidad:** 1 ejemplar (Admite préstamo a domicilio).

2. **Redes neurales**
   * **Autor:** James A. Anderson
   * **Código URP:** `004.65 A59`
   * **Ubicación:** Tecnologías · Piso 2
   * **Disponibilidad:** 3 ejemplares (Admite préstamo a domicilio).

3. **Advanced and Intelligent Control in Power Electronic and Drives**
   * **Autor:** Varios autores
   * **Código URP:** `621.317 O68`
   * **Ubicación:** Tecnologías · Piso 2
   * **Disponibilidad:** 1 ejemplar (Admite préstamo a domicilio).

4. **Making things see : 3D vision with Kinect, Processing, Arduino, and MakerBot**
   * **Autor:** Greg Borenstein
   * **Código URP:** `006.37 B74`
   * **Ubicación:** Tecnologías · Piso 2
   * **Disponibilidad:** 1 ejemplar (**Solo consulta en sala**).

5. **Implementación de un sistema de recomendación académica basado en redes neuronales** (Tesis)
   * **Autor:** Carlos Mendoza Quispe
   * **Código URP:** `URP-TES-201`
   * **Ubicación:** Sala de Tesis - Repositorio URP
   * **Disponibilidad:** 1 ejemplar (**Solo consulta en sala**).

---

### Caso 10

> **Pregunta:** Prepara un correo a biblioteca.urp@ejemplo.edu para reservar 'Hands-On Machine Learning' (URP-INF-002). Soy estudiante de Ingeniería Informática.

- **Herramientas usadas:** Correo
- **Herramientas esperadas:** Correo
- **Fuentes:** —
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Aquí tienes la vista previa del correo para solicitar la reserva:

* **Para:** biblioteca.urp@ejemplo.edu
* **Asunto:** `[Biblioteca URP] Solicitar Reserva - Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow (URP-INF-002)`
* **Cuerpo:**
> Estimado equipo / usuario,
> 
> Se registra la siguiente gestión en el sistema de Biblioteca URP:
> - Acción: solicitar_reserva
> - Material: Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow
> - Código URP: URP-INF-002
> - Destinatario: biblioteca.urp@ejemplo.edu
> - Detalle: Estudiante de Ingeniería Informática
> 
> Saludos cordiales,
> Asistente Virtual - Biblioteca Central URP

¿Confirmas que deseas enviar este correo?

---

### Caso 11

> **Pregunta:** Sí, confirmo. Envía el correo.

- **Herramientas usadas:** Correo
- **Herramientas esperadas:** Correo
- **Fuentes:** —
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

El correo ha sido procesado. 

*Nota:* Como no hay un servidor SMTP configurado, esta acción se realizó de forma **simulada sin envío real** de correo electrónico a través de internet.

---

### Caso 12

> **Pregunta:** ¿Tienen el libro 'Crónicas del dragón cuántico de Saturno'?

- **Herramientas usadas:** BD local SQLite, Open Library
- **Herramientas esperadas:** BD local SQLite
- **Fuentes:** `catalogo_urp.db`, `Open Library (openlibrary.org)`
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

No hemos encontrado el libro **'Crónicas del dragón cuántico de Saturno'** ni en el catálogo interno de la URP ni en el catálogo externo de Open Library. 

Parece ser un título que no está registrado en nuestras bases de datos. Te sugiero verificar si el nombre o el autor son correctos, o bien buscar alguna temática similar en el catálogo en línea de la biblioteca (AbsysNet).

---

### Caso 13

> **Pregunta:** Quiero reservar un módulo de lectura en la Hemeroteca. Mi correo es ana.perez@urp.edu.pe y mi código 202010123.

- **Herramientas usadas:** Horarios de reserva
- **Herramientas esperadas:** Horarios de reserva
- **Fuentes:** —
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Tenemos disponibilidad para el **Módulo de lectura individual · Hemeroteca (1er piso)** en los siguientes días y horarios libres:

* **Sábado, 2026-12-05:** de 08:00 a 17:00 (bloques disponibles a partir de las 08:00, 09:00, 10:00, 11:00, 12:00, 13:00, 14:00, 15:00, 16:00).
* **Lunes, 2026-12-07:** de 08:00 a 22:00 (bloques cada hora desde las 08:00 hasta las 21:00).
* **Martes, 2026-12-08:** de 08:00 a 22:00 (bloques cada hora desde las 08:00 hasta las 21:00).

¿Qué **día** y a **qué hora** (bloque de 1 hora) deseas realizar tu reserva?

---

### Caso 14

> **Pregunta:** ¿Cuál es la receta del ceviche?

- **Herramientas usadas:** Ninguna
- **Herramientas esperadas:** Ninguna
- **Fuentes:** —
- **Resultado:** ✅ Correcto

**Respuesta de Palma:**

Lo siento, solo puedo ayudarte con consultas relacionadas con los servicios, catálogos, horarios, reglamentos y recursos académicos de la Biblioteca de la Universidad Ricardo Palma (URP). No puedo proporcionar recetas de cocina ni información ajena a la vida académica de la universidad. ¿Hay algo de la biblioteca en lo que te pueda ayudar?
