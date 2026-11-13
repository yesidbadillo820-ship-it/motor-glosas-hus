### Arreglos de «Sugerencias» (13-11)

**Lo que pidió Yesid el 13-11-2026 (9:10 a. m.):** «arregla todo lo de sugerencias y
todo lo que salga en los botones que hacen falta, luego a darle full con el boton de
ANALIZAR GLOSA». Tenía a la vista la evaluación de «Sugerencias» (5 de 10, nueve
puntos: `2026-11-12_1727_prueba-y-error-de-sugerencias.md`). Aquí van los nueve
arreglos. Los botones que faltan («Diagnóstico» y los dos de «En prueba») van en sus
propias notas.

**Qué cambió, punto por punto.**

| # | Cómo estaba | Cómo quedó |
|---|---|---|
| 1 | «Cancelar» no cancelaba: el reporte quedaba resuelto o descartado igual. | «Cancelar» no cambia nada. |
| 2 | «Sugerencias» era otra pantalla sobre las mismas filas del Buzón: dejaba cerrar sin nota, mezclaba los avisos de los bots y sus tarjetas contaban mal. | El botón abre **el Buzón con lo que reportó el equipo**: las mismas reglas, sin los avisos de los bots, con cinco tarjetas (por atender, en revisión, resueltos, descartados y total). **Para resolver, descartar o verificar hay que escribir la nota.** |
| 3 | La hora salía 5 horas corrida. | Sale la de Bogotá. |
| 4 | Quien reportaba no volvía a saber nada. | **«Mis reportes»**, en la misma ventana del bombillo: cada reporte con su estado y lo que le contestaron (cuándo, quién y la nota). |
| 5 | El bombillo no estaba en las pantallas nuevas (Inicio, Bandeja, Buzón…). | Está en la barra de arriba. En las pantallas de siempre se usa el de adentro, para que no salgan dos. |
| 6 | En clave y con el correo: «Feedback in-app… SUPER_ADMIN», «Bugs pendientes», «Top reportador», «Estado: RESUELTA». | En claro: «Fallo», «Mejora», «Por atender», «Resueltos». Y el nombre de quien reportó, no el correo. |
| 7 | Un título de solo espacios pasaba. Una descripción de 300.000 letras también, y se salía del recuadro. | Los espacios de los bordes no cuentan. La descripción tiene tope de 5.000 letras, y un texto largo ya no se sale. |
| 8 | La lista traía 200 y no decía si había más. | Dice «Hay N con esos filtros. Aquí van las 200 primeras». También en el Buzón completo. |
| 9 | Un reporte cerrado no se podía volver a abrir. El enlace a la glosa nunca salía. A quien no podía verla le decía que pidiera un permiso. | «Volver a abrir» en los cerrados, sin borrar el seguimiento. El reporte guarda la glosa que estaba abierta, y la tarjeta trae «Abrir la glosa que tenía abierta». A quien no es de coordinación le dice dónde ve los suyos. |

**Cómo se usa ahora.**
- **Para reportar:** el bombillo de arriba. Se escoge qué es (fallo, mejora, idea u
  otro), se escribe el título y qué pasó, y «Enviar». Al enviar pasa a «Mis reportes».
- **Para saber qué pasó con un reporte:** el bombillo, pestaña «Mis reportes».
- **Para atenderlos:** «Sugerencias», en Administración. Coordinación ve lo mismo en el
  Buzón, con el filtro «Solo del equipo». Lo que se escriba al resolver o descartar es
  lo que lee quien reportó.

**Lo que se hizo sin que Yesid lo escogiera** (lo propuso Claude; queda en PN-37 del
registro, para que lo confirme):
- **«Sugerencias» se juntó con el Buzón** (estaba preguntado en P-177.2). No se quitó
  ningún botón (PN-04): el del menú sigue ahí, y sigue siendo de administración.
- **El bombillo se puso arriba** en las pantallas nuevas (estaba preguntado en P-177.3).
- **Los topes:** 5.000 letras la descripción. Es un número que se puede cambiar.

**Un defecto mío, encontrado al escribir las pruebas.** La primera versión de «Mis
reportes» traía también los avisos de los bots que el motor anota a nombre de quien
corrió el proceso. No eran reportes de esa persona. Se corrigió antes de entregar, y
quedó con su prueba.

**Cómo se comprobó, y su límite.**
- **76 pruebas nuevas:** 43 del motor y 33 de la pantalla (estas corren el código de la
  página de verdad). Contra el código de antes fallan 68: prueban los defectos. Las
  otras 8 vigilan lo que ya estaba bien.
- **En vivo**, en la copia con datos ficticios, a 1366 de ancho:
  - como gestor: el bombillo sale en Inicio; con el título de solo espacios dice «El
    título necesita al menos 4 letras»; al enviar pasa a «Mis reportes», y el reporte
    hecho a las 9:46 a. m. dice «09:46 a. m.»;
  - en una pantalla de siempre: el bombillo de arriba se esconde y el de adentro
    tiene «Mis reportes»;
  - como administración: «Sugerencias» muestra solo lo del equipo, sin ningún aviso
    de bot; «Resuelta…» y «Cancelar» lo deja «Abierta»; sin nota, el motor dice «Para
    resolver, descartar o verificar, escriba en la nota qué se hizo o por qué»; con la
    nota queda resuelto y sale «Volver a abrir»;
  - el gestor ve después la respuesta, con el nombre de quien contestó;
  - a la administración, «Mis reportes» le trae 1 (el suyo) y no los 5 avisos de bots;
  - no salió ninguna ventanita del navegador, nada se desliza de lado y la página no
    dio errores.
- **Lo que no se pudo probar aquí:** con los reportes de verdad. No se sabe cuántos hay
  en el PC ni si alguien usaba la pantalla: el comando de la nota del 12-11 (solo lee)
  no se ha corrido.
- **La batería completa del motor** se corre al cerrar la tanda, con los botones que
  faltan. El resultado va en la nota de cierre.

**Lo que se vio y no se tocó.**
- **«Se requiere rol SUPER_ADMIN»** es el mensaje del motor para todas las pantallas,
  no solo para esta, y 11 pruebas lo esperan así. Las pantallas nuevas no lo muestran.
- **La pantalla vieja de «Sugerencias» sigue en el archivo**, pero ya no se llega a
  ella: la página de siempre no se abre sola desde el 29-10, y desde adentro lleva a
  la nueva. Quitarla es una limpieza para otro día.
- En el Buzón, si la cuenta de quien reportó no tiene nombre, sale su correo. Ya era
  así, y solo lo ven coordinación y administración.

#### PENDIENTE

- **Que Yesid confirme** lo que se hizo sin que lo escogiera (PN-37): que
  «Sugerencias» sea el Buzón con lo del equipo, el bombillo arriba y el tope de 5.000
  letras.
- **Correr en el PC el comando de la nota del 12-11** (solo lee), para saber cuántos
  reportes de verdad hay y de cuándo.
- En la copia de prueba quedaron unos 12 reportes de prueba. No están en ningún otro
  lado.

#### LO QUE SIGUE

- La prueba y los arreglos de «Diagnóstico», y después los dos de «En prueba»:
  «Pre-auditoría antes de facturar» y «Salud Total».
- Después, «Analizar glosa» a fondo.

#### CHANGELOG

- `app/services/buzon.py`:
  - `DE_PERSONAS`, `ORIGEN_PERSONA`, `TOPE_DE_LA_LISTA` y `ESTADO_EN_CLARO`;
  - `_filtrada()` es la regla única de filtros: la usan `listar()` y `cuantas()`;
  - `resumen()` trae `de_personas` (total y uno por estado);
  - `como_dict()` trae `glosa_id`;
  - `seguimiento()` y `correos_del_seguimiento()`: el seguimiento renglón por renglón,
    con el nombre en lugar del correo;
  - `cambiar_estado()` quita la marca de resuelto al volver a abrir.
- `app/api/routers/sugerencias.py`:
  - `PUT /admin/sugerencias/{id}` pasa por `buzon.cambiar_estado` (la nota obligatoria);
  - `GET /sugerencias/yo` con su modelo (`MisReportes`), solo lo de personas, con
    `estado_en_claro` y `seguimiento`, sin correos;
  - `SugerenciaIn` quita los espacios antes de medir; descripción hasta 5.000 y
    pantalla hasta 120;
  - las fechas van con su zona.
- `app/api/routers/buzon.py`: `GET /buzon` trae `total` y `tope`.
- `static/v2/v2-entrada.js`:
  - la pantalla `admin-sugerencias` (el Buzón con `origen=HUMANO` y sus propios
    filtros);
  - la ventana del bombillo (`V2.reportar`), con «Reportar» y «Mis reportes»;
  - en la tarjeta: el tipo en claro, «Volver a abrir», «Lo reportó desde…» y el
    enlace a la glosa; la ventana de resolver le habla a quien atiende un reporte
    del equipo.
- `static/v2/v2-base.js`: `admin-sugerencias` es pantalla propia de la página nueva.
- `static/v2.html` y `static/v2/v2.css`: el botón `#v2-reportar` y sus estilos.
- `static/v2/v2-embebidas.js`: marca `v2-con-marco` cuando hay una pantalla de siempre
  a la vista.
- `static/index.html`:
  - `tab()` lleva «Sugerencias» a la pantalla nueva;
  - `triagearSugerencia()`: «Cancelar» cancela y el motivo del motor se muestra;
  - la ventana del bombillo manda la glosa abierta y tiene «Mis reportes»
    (`verMisReportes`, `misReportesHtml`).
- Pruebas: `tests/test_api/test_sugerencias_despues_de_la_prueba.py` (43) y
  `tests/test_frontend/test_sugerencias_los_arreglos_en_la_pantalla.py` (33).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: 1.2 (el bombillo), 4.2 (Buzón) y 4.23
  (Sugerencias, entera); fila nueva en «Qué cambió en la versión 1.2».
