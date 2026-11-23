### Recorrido: la fecha real de recepción, la Importación masiva y la mesa (19-11)

**Lo que contestó Yesid el 19-11-2026** en la ventana de preguntas, después de la tanda
de la mañana (nota `2026-11-19_1108_…`, PR #1202, ya fusionado):

| Pregunta | Escogió | Qué cambió |
|---|---|---|
| P-229: la glosa sin acuerdo en la mesa | «CONCILIADA, como quedó» | PN-52 (sin código nuevo) |
| P-207, punto 2: las 3.082 sin fecha | «Buscarles la fecha real» | PN-53 |
| P-222, tercer punto: la sugerencia de la mesa | «Sí, que la mesa lo sepa» | PN-54 |
| La «Importación masiva» sin fecha | «Sí, que también la pida» | PN-55 |

**1. La fecha de recepción de verdad, para las glosas que no la tienen (PN-53).** Es
una herramienta que corre en el PC: `tools\fecha_de_recepcion_del_libro.py`.
- Busca la fecha en las glosas que entraron por el libro de recepción (las que traen
  el consecutivo del DGH, el técnico que recepcionó o la hoja), con la misma factura
  (HUS548170 es HUS0000548170) y la misma etapa (inicial o ratificada).
- Si dan una sola fecha, la toma. Si dan varias, se queda con la del mismo código o la
  del mismo valor, si queda una. Si no, no adivina: la glosa va a la lista.
- No toma una fecha posterior al día del escrito (sería de otra glosa) ni una futura.
- Sin opciones solo lee: dice cuántas encontró, cuántas quedarían vencidas con esa
  fecha y deja la lista en Excel en Documentos. `--piloto` pone una sola; `--arreglar`,
  todas. Cada fecha queda en «Auditoría», con la glosa de donde salió.
- Se encontró de paso y se cuidó: el motor guarda la fecha de recepción como un día
  de calendario (a medianoche). Si se leyera como hora y se pasara a Bogotá, quedaría
  un día antes. La herramienta la lee y la escribe como el importador.

**2. La «Importación masiva» tampoco guarda glosas sin fecha de recepción (PN-55).**
- La pregunta la describió mal («un CSV con un ZIP»). La de la página es el Excel
  pegado o subido, con UNA fecha de recepción para todo el lote. Sin ella, la vista
  previa lo dice, el botón no deja procesar y el motor frena antes de la IA.
- «Reintentar» una fila sin la fecha tampoco la guarda.
- La entrada de CSV con ZIP existe, sin botón: ahí la fila sin fecha no se analiza y
  el Excel del resultado dice por qué.
- **De paso, un error viejo arreglado:** «Reintentar» le pasaba el correo de quien
  subió el lote donde va la entidad, y la glosa quedaba con ese correo como EPS. Se
  comprobó con la prueba contra el código viejo (salía el correo). Ahora toma la
  entidad de la propia fila.

**3. La sugerencia de la mesa sabe lo que el motor contestó solo (PN-54).** Cuando el
motor contesta una glosa por su cuenta, solo defiende y no guarda el código. La mesa
sugería por el tipo de glosa («Revisar antes de decidir»). Ahora, si la glosa tiene su
escrito, no aceptó nada y está respondida o ratificada, sugiere «No aceptar» y dice de
qué día es el escrito. A la glosa no se le escribe ningún código.

**4. La glosa sin acuerdo en la mesa (PN-52).** Queda CONCILIADA, como ya lo hacía el
cierre de la mañana. No se tocó el código.

**Visto de paso, sin tocar** (es plata, lo decide Yesid): en la vista previa de la
Importación masiva, cuando el costo estimado de la IA pasa del tope ($20 de dólar), el
aviso dice «haga clic en Confirmar y procesar (botón rojo)», pero el botón sale apagado
con «No hay filas válidas». O se deja pasar con la confirmación, o se cambia el aviso.

**Cómo se comprobó.**
- 58 pruebas nuevas: 9 y 5 de la Importación masiva, 15 de la sugerencia de la mesa y
  29 de la fecha real (una pasa un libro por el importador de verdad y después busca
  la fecha).
- La herramienta corrió de punta a punta sobre una copia vieja de la base de este
  equipo. Esa copia no tiene glosas, así que solo probó que arranca, lee y deja la
  lista. **El caso real es el PC**: cuántas de las 3.082 tienen su libro en el motor
  no se puede saber desde aquí.
- La batería completa, en VERDE, antes del commit.

#### PENDIENTE

- **En el PC (Yesid):** correr la herramienta sin opciones y mandar lo que diga; con
  eso se decide el piloto. Antes, `autodeploy_motor_local.cmd YA`.
- Lo del tope de la IA en la Importación masiva (arriba): que Yesid diga (P-231).
- Lo que quedó de la tanda de la mañana: los pasos 7, 9, 10 y 11 con lo real.
- El Word de la guía no se regeneró.

#### LO QUE SIGUE

- Con lo que diga el PC: el piloto de la fecha y, si sale bien, `--arreglar`.
- Lo que mande Yesid del PC, paso por paso.

#### CHANGELOG

- `app/services/fecha_de_recepcion_del_libro.py` (nuevo): `glosas_sin_fecha`, `buscar`,
  `diagnostico` y `poner_fechas` (acción `FECHA_RECEPCION_DEL_LIBRO`).
- `tools/fecha_de_recepcion_del_libro.py` (nuevo): el comando del PC y la lista Excel.
- `app/api/routers/glosas.py`: `sin_fecha_de_recepcion_del_lote` y el freno en la
  vista previa, en `/importar-masiva` y en `retry-fila`; el reintento usa «AUTO».
- `app/api/routers/analizar.py`: `se_pide_la_fecha_de_recepcion`,
  `SIN_FECHA_EN_LA_FILA` y el freno en `_procesar_una_masiva`.
- `app/services/sugerencia_mesa.py`: la regla de lo contestado sin código y
  `_dia_del_escrito`.
- `app/services/registro_actividad.py`: el nombre en claro de la acción nueva.
- `static/index.html`: el campo obligatorio, el aviso `.im-falta-fecha` y el botón.
- Guía (resumen, 3.7, 4.8 y 4.21) y registro (PN-52 a PN-55 y sus notas).
- Pruebas nuevas: `tests/test_api/test_importacion_masiva_pide_la_fecha.py`,
  `tests/test_frontend/test_importacion_masiva_pide_la_fecha_pantalla.py`,
  `tests/test_services/test_la_mesa_sabe_lo_que_contesto_el_motor.py` y
  `tests/test_services/test_fecha_de_recepcion_del_libro.py`.
