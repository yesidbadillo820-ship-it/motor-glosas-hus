### Recorrido: la mesa concilia la glosa, se une al calendario y pide la fecha (19-11)

**Lo que pidió Yesid el 19-11-2026:** «sigamos con lo que falta del recorrido». Es el
recorrido de los 11 pasos del 13-11 (notas `2026-11-13_1501_…` y `2026-11-17_1344_…`).
Faltaban cuatro preguntas que solo él podía contestar. Las contestó en la ventana de
preguntas, y con eso se hizo esto:

| Pregunta | Escogió | Qué cambió |
|---|---|---|
| P-207, punto 1: glosas contestadas sin fecha | «Pedir la fecha antes de guardar» | PN-51 |
| P-222: la mesa en pantalla y la del calendario | «Unirlas solas» | PN-48 |
| P-113: la glosa al cerrar la mesa | «CONCILIADA + valor del acta» | PN-49 |
| P-110: las descripciones largas en el PDF del acta | «Completo, como hoy» | PN-50 |

**1. «Analizar glosa» ya no guarda una glosa sin la fecha de recepción (PN-51).**
- La pantalla la pide antes de lanzar. La guía de preguntas ya no deja «Seguir sin
  este dato» en las fechas, aunque antes se hubiera saltado. El botón «Analizar» y
  «Responder todos los conceptos» lo dicen antes de empezar.
- El motor también frena, antes de llamar a la IA: no se gasta nada. Dice qué falta,
  dónde se escribe, y que no se llamó a la IA.
- La fecha de radicación de la factura sigue siendo opcional. «Re-analizar» una glosa
  ya guardada no se frena: las 3.082 que ya están sin fecha son el punto 2 de P-207.
- La «Importación masiva» (CSV y ZIP) no se tocó: la respuesta fue sobre «Analizar
  glosa». Sigue aceptando filas sin fecha.

**2. La mesa en pantalla se une sola con la mesa del calendario (PN-48).**
- Al armar la mesa con la hoja de trabajo (o al escribir después su fecha, su NIT o su
  razón social), el motor busca la mesa agendada de ese día y de esa entidad, que no
  tenga acta, ni esté cancelada ni quitada. Si hay una, las une.
- La entidad es la misma por el NIT, con o sin el dígito de verificación; sin NIT, por
  el nombre («MUTUAL SER» es «MUTUAL SER EPS S.A.S.»). Con dos NIT distintos, no.
- Si hay varias, el motor no adivina: lo dice arriba de la mesa, y se une a mano desde
  la ficha del calendario, como antes.
- Arriba de la mesa en pantalla se ve la agendada: fecha, hora, estado, responsable y
  el enlace de la reunión (solo si es una dirección de internet).
- El botón «Mesa de conciliación ↗» de la ficha de una glosa abre Conciliaciones con el
  calendario filtrado por la entidad de esa glosa.

**3. Al cerrar la mesa, las glosas quedan CONCILIADAS con el valor del acta (PN-49).**
- Lo aceptado de cada glosa es lo que aceptó el hospital en el acta, en todos sus
  renglones: lo que aceptó al responder más lo que aceptó en la mesa. Lo que levantó
  la entidad y lo ratificado no lo aceptó el hospital.
- La glosa con un renglón sin decidir no se toca: el acta puede quedar con pendientes
  para otra sesión.
- En el historial de la glosa quedan el estado y lo aceptado, con lo de antes, lo de
  ahora y el número del acta. Cerrar otra vez sin cambios no lo repite.
- Si la glosa tiene nota crédito y lo aceptado cambió, el aviso pide revisar la nota.
- La pregunta antes de cerrar lo dice, y el aviso del final dice cuántas quedaron
  conciliadas y con cuánto. Si algo falla, la mesa se cierra igual y se dice.
- Hasta hoy la glosa seguía RATIFICADA con el valor de antes, e «Inicio» seguía
  diciendo que esperaba la mesa (visto en el recorrido del 17-11).

**4. El PDF del acta: sin cambio (PN-50).** Sigue con el texto completo, por detrás y
con su contador, como desde el 23-10.

**Cómo se comprobó.**
- 73 pruebas nuevas (11 y 9 de la fecha, 19 y 12 de la unión con el calendario, 14 y 8
  del cierre), una más en las del «Analizar como Claude» y otra en la del lote
  («Analizar todos» sin la fecha no arranca y lo dice una vez).
- La primera batería salió en ROJO: 37 pruebas viejas dejaban vacía la fecha de
  recepción a propósito, o miraban el texto viejo con que se abre el calendario. Se les
  puso una fecha y el texto nuevo. Ninguna mostraba un defecto: es lo que pidió Yesid.
- La segunda batería, con eso, en VERDE.
- **Sin comprobar con lo real:** todo esto se probó con datos armados. Falta verlo en
  el PC con una mesa de verdad (guion en el chat y abajo).

#### PENDIENTE

- **En el PC (Yesid), después de fusionar:** los pasos 10 y 11 con una mesa de verdad:
  agendarla con el correo, armarla en pantalla y ver que se une; cerrarla y ver las
  glosas CONCILIADAS. Primero una mesa de pocas facturas.
- **Los pasos 7 y 9:** el bot de las carpetas GI y GR sigue sin su primer caso real.
  Primero con «Ensayo»; a Z: no se copia nada sin la orden de Yesid.
- **Que Yesid decida:** P-229 (la glosa ratificada del todo en la mesa, ¿CONCILIADA?;
  mientras tanto queda CONCILIADA), el punto 2 de P-207 (las 3.082 sin fecha) y el
  tercer punto de P-222 (la sugerencia de la mesa no sabe que el motor ya defendió la
  glosa). Siguen abiertas P-111, P-112, P-114, P-219, P-220, P-221 y lo de P-93.
- Volver a abrir una mesa cerrada no devuelve las glosas a como estaban; al cerrarla
  otra vez, se recalcula. Si eso no sirve, se dice.
- El Word de la guía no se regeneró.

#### LO QUE SIGUE

- Lo que mande Yesid del PC, paso por paso.
- La «Importación masiva» sin fecha, si Yesid quiere que también la pida.

#### CHANGELOG

- `app/api/routers/analizar.py`: `falta_la_fecha_de_recepcion` (422 antes de la IA en
  `/analizar` y `/analizar/async`); se apaga con `ANALIZAR_PIDE_FECHA_DE_RECEPCION=0`,
  que solo usan las pruebas viejas (`tests/conftest.py`).
- `app/services/agenda_conciliaciones.py`: `es_la_mesa_de_esa_entidad`,
  `agendadas_para_la_mesa`, `unir_con_su_mesa_agendada` y `de_la_mesa`.
- `app/services/mesa_conciliacion.py`: `abrir_con` y `guardar_encabezado` unen con la
  agenda; `cerrar` llama `conciliar_las_glosas` (acción `CONCILIADA_EN_MESA`).
- `app/services/registro_actividad.py`: el nombre en claro de `CONCILIADA_EN_MESA`.
- `app/api/routers/conciliacion.py`: la mesa lleva `agenda`.
- `static/index.html`: la fecha en la guía de «Analizar» (`paFaltaLaRecepcion`), la
  agenda arriba de la mesa (`mesaPintarAgenda`) y el aviso del cierre
  (`mesaTextoDeLasGlosas`).
- `static/v2/v2-bandeja.js`, `static/v2/v2-embebidas.js` y
  `static/conciliacion-calendario.js`: la entidad de la glosa llega al calendario.
- Guía (resumen de la versión 1.2, 3.2, 3.5 y 3.7) y registro (PN-48 a PN-51, P-229 y
  las notas en P-110, P-113, P-207 y P-222).
- Pruebas nuevas: `tests/test_api/test_analizar_pide_la_fecha_de_recepcion.py`,
  `tests/test_frontend/test_analizar_pide_la_fecha_de_recepcion_pantalla.py`,
  `tests/test_services/test_la_mesa_se_une_con_su_agenda.py`,
  `tests/test_frontend/test_conciliacion_llega_con_la_entidad.py`,
  `tests/test_services/test_la_mesa_cerrada_concilia_la_glosa.py` y
  `tests/test_frontend/test_la_mesa_cerrada_concilia_pantalla.py`.
- Pruebas puestas al día (la fecha de recepción y el calendario):
  `tests/test_frontend/test_el_lote_como_tablero.py`, `test_revision_b_pantalla.py`,
  `test_revision_c_pantalla.py`, `test_revision_pantalla_1910.py`,
  `test_conciliacion_un_solo_camino.py`, `test_el_calendario_vive_en_conciliacion.py` y
  `tests/test_frontend/navegador/pantalla.js`.
