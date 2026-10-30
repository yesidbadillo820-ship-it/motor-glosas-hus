### La bandeja corregida y Halloween también adentro (30-10)

**Qué pidió Yesid.** Ya desplegada la página única (PR #1045), mandó cuatro
fotos de pantallas que van dentro de la principal: «en analizar glosa se quita
el tema de halloween». Después, con la foto de la bandeja: «Revisé la bandeja.
Corrige: (1) el documento del paciente va oculto, menos los últimos 4 dígitos,
en la lista y en la ficha; (2) los contadores Listas/No listas sirven poco
porque casi todo está "sin calificar": agrega una forma de calificar en lote
las que ya tienen escrito, sin llamar a la IA, y que "Sin calificar" muestre su
número; (3) "Vencen en ≤ 3 días" (1.972), las "críticas" del Inicio (3151) y
Vencimientos (3778) deben salir de una sola regla; (4) "El escrito" aparece
vacío: muestra el escrito guardado; (5) "Código de respuesta: Sin dato":
muéstralo o di dónde se escoge; (6) en la lista, el nombre corto de la
entidad». Quedaron como PN-21 y PN-22 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que se hizo.**
- **Halloween adentro.** Analizar, Conciliaciones, Objeciones y las demás
  pantallas de siempre llevan el mismo tema que la principal:
  - el fondo, los colores y el saludo con la calabaza;
  - no se repiten la luna, los murciélagos ni el letrero de arriba;
  - adentro no se guarda nada;
  - si afuera se quita el tema, adentro también.

  La recepción todavía no lleva tema.
- **(1) El documento del paciente.** Sale como «CC ••••3834», en la lista, en
  la ficha y en lo que se lee del RIPS o de la factura. Lo tapa el motor: el
  número completo no llega a la pantalla. La factura y el NIT no se tapan.
- **(2) Calificar en lote, sin IA.**
  - **Dónde.** En la pestaña «Sin calificar», que ahora trae su número, hay un
    aviso: «N tienen escrito y se pueden calificar ya, sin IA», con el botón
    «Calificar sin IA».
  - **Cómo va.** El motor califica de a 100 y la pantalla muestra el avance.
    Al final dice cuántas quedaron listas y cuántas no.
  - **Qué mira.** Las marcas que el motor dejó en el escrito y las citas de
    normas. No mira los folios contra los PDF: eso solo se ve al analizar.
  - **Lo que avisa.** La ficha dice «Calificado en lote, sin IA».
  - **Sin la revisión de citas,** la glosa no se califica.
  - **No cambia ningún escrito,** y queda en la auditoría.
- **(3) Una sola regla de vencimiento.** Bandeja, Inicio, Vencimientos, el
  aviso de Analizar y el saludo de la página de siempre cuentan igual. Antes
  había cuatro cuentas:
  - la bandeja y el Inicio, a 3 días, sin la respondida que falta radicar;
  - Vencimientos, a 2 días, con las duplicadas ocultas;
  - el saludo, con el plazo guardado (congelado) y solo lo de los últimos 30
    días.

  Ahora es la tabla del área que ya usaba Vencimientos: crítica a 2 días
  hábiles o menos, mientras la glosa no esté radicada en la EPS ni resuelta.
  La pestaña dice «Vencen en ≤ 2 días». Con datos de prueba, la bandeja, su
  lista y Vencimientos dicen 8 las tres.
- **(4) El escrito guardado.** Se lee en la ficha, en párrafos; el de formato
  sigue en «PDF». Si la glosa no lo tiene, sale el de sus conceptos o el de su
  última versión guardada, y lo dice.
- **(5) El código de respuesta.**
  - Sale con su significado y de dónde salió: «guardado con la glosa» o
    «leído del escrito». Del escrito solo se toma si es un código del manual.
  - Sin código, la ficha dice dónde se pone: Analizar glosa.
- **(6) El nombre corto de la entidad.** La lista dice «DISPENSARIO MEDICO
  BUCARAMANGA», no «DIRECCION DE SANIDAD EJERCITO - DISPENSARIO…». El nombre
  completo sale al pasar el ratón.
- **Lo que no cuadraba en la foto.** La lista mostraba la HUS0000561312 y la
  ficha era la HUS0000542049, que estaba abierta desde antes de buscar. Ahora,
  si la ficha no está entre lo buscado, se abre la primera de lo buscado.

**Cómo se probó.**
- Ocho pruebas nuevas en `tests/test_api/test_bandeja_de_glosas.py`, una o
  dos por punto. La del punto 3 siembra estas glosas:
  - una vencida y una a 2 días;
  - una a 3 días (no cuenta);
  - una respondida sin radicar (cuenta);
  - una radicada en la EPS, una levantada y una duplicada (no cuentan).

  La bandeja, su lista y Vencimientos dicen 3.
- En el navegador (`test_una_sola_pagina.py`), el tema llega adentro, sin la
  luna repetida y sin guardar nada, y se va cuando afuera se quita.
- Fotos con el motor de prueba y glosas inventadas, sin errores en la consola:
  - la lista y la ficha;
  - el escrito, el documento y el código;
  - «Sin calificar» con su número, el lote y la banda de la calificada;
  - Analizar con Halloween.

#### PENDIENTE
- **Que Yesid vea las fotos** (PN-03) y confirme lo que propuso Claude: la
  crítica a 2 días (no 3) y que cuente la respondida sin radicar.
- **El caso real en el PC:**
  1. la cifra de «Vencen» igual en la bandeja, Inicio y Vencimientos, con
     «Todas las entidades»;
  2. «Calificar sin IA» en «Sin calificar»: cuántas quedan listas y cuántas
     no, y cuánto tarda con las de verdad;
  3. una ficha con el escrito, el documento tapado y el código.
- **El PDF del escrito que salió de una versión o de los conceptos.** El PDF
  se arma con el escrito de la glosa, así que puede salir vacío.
- La recepción, sin el tema de temporada.

#### LO QUE SIGUE
- Lo que diga Yesid de las fotos, y las preguntas abiertas (P-153 a P-159).

#### CHANGELOG
- `app/services/bandeja_glosas.py`:
  - `ocultar_documento`, `entidad_corta`, `en_juego` (la regla de
    Vencimientos en la consulta) y `calificar_sin_ia` (de a 100);
  - `parrafos_del_escrito`, `_escrito_guardado` y `codigo_de_respuesta`;
  - el resumen trae `sin_calificar` y cuenta `por_vencer` con `en_juego`.
- `app/services/veredicto_guardado.py`:
  - `calificar_sin_ia` y `tiene_texto`;
  - `leer` devuelve `origen`.
- `app/models/db.py` y `app/main.py`: la columna `veredicto_origen`.
- `app/services/vencimiento_dinamico.py`: `umbral_critico()` es el de la tabla
  del área (VENCIMIENTOS_DIAS_CRITICA, 2).
- `app/api/routers/bandeja_glosas.py`: `POST /bandeja-glosas/calificar-sin-ia`
  y los campos nuevos.
- `app/api/routers/alertas.py`:
  - el tablero de Vencimientos y los avisos por correo, sin duplicadas
    ocultas;
  - solo lo que está en juego.
- `app/api/routers/vida.py`: el saludo, con el resumen de la bandeja.
- `static/v2/v2-bandeja.js`:
  - la pestaña de vencer, con la regla de Vencimientos;
  - el aviso y el lote de «Sin calificar»;
  - el nombre corto, el código, el escrito en párrafos y el origen;
  - la ficha de lo buscado.
- `static/v2/v2.css`: el escrito en párrafos y el aviso del lote.
- El tema adentro:
  - `static/temas-festivos.js`;
  - `static/index.html` (`_mostrarTemaFestivo` adentro, el CSS y
    `EMBEBIDA.alCambiarTemporada`);
  - `static/embebida.js`, `static/v2/v2-embebidas.js` (`avisarAspecto`) y
    `static/v2/v2-base.js`.
- Pruebas:
  - nuevas en `test_bandeja_de_glosas.py` y `test_una_sola_pagina.py`;
  - ajustadas al umbral de 2 días y al documento tapado.
