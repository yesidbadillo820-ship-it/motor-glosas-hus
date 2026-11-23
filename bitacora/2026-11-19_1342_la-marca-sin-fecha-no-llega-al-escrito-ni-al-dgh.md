### La marca «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)» ya no llega al escrito ni al DGH (19-11)

**De dónde salió.** En el lote del Dispensario del 19-11, nueve respuestas
confirmadas en el DGH decían:

> «EL CONTRATO Y LA TARIFA SE DECLARAN NO AFIRMAR (FALTA LA FECHA DEL SERVICIO).»

Se corrigieron a mano antes de subirlas al SIMED (ver
`bitacora/2026-11-19_1323_dispensario-rta-19-11-para-el-simed.md`). Yesid pidió
hacer aquí la tarea de arreglarlo en el motor.

**Lo que se encontró.** La tarea se había propuesto pensando que nada frenaba
esa frase. Eso era cierto solo a medias, y se le dijo así a Yesid:
- **El motor ya la reconocía.** Desde el 09-10, si la IA la copia, el escrito
  queda NO LISTO con el recuadro rojo «⛔ EL ESCRITO TRAE INSTRUCCIONES DEL
  MOTOR» (`anotaciones_del_prompt`).
- **(a) La IA la copiaba porque se la dábamos como dato.** Sin la fecha del
  servicio, la frase aparecía en tres partes:
  - los renglones Contrato, Vigencia y Tarifa del BLOQUE 1 la traían;
  - la orden decía «en <contrato> y <tarifa> escribe «NO AFIRMAR…»»;
  - el perfil de estilo de las Fuerzas Militares y de la Policía decía «si dice
    NO AFIRMAR…».
- **(b) El Excel para DGH (botón «📥 Formato DGH») la dejaba pasar.**
  Exportaba el escrito NO LISTO, le quitaba el recuadro rojo y no avisaba.

Se le preguntó qué arreglar, y escogió **«Los dos (Recomendado)»**. Quedó en
MG-12.

**Lo que se hizo.**
- **(a)** Sin la fecha, los tres renglones llevan una raya («—») y la orden es
  dejar vacías las dos casillas, que el motor llena igual con «NO DETERMINADO
  (FALTA LA FECHA DEL SERVICIO)», la decisión del 14-10. El perfil dice ahora «si
  no trae número de contrato o dice SIN CONTRATO». La marca sigue existiendo
  solo para reconocerla.
- **(b)** El Formato DGH deja por fuera la glosa cuyo escrito trae instrucciones
  del motor, con todos sus renglones. Usa el mismo criterio del recuadro rojo.
  La descarga manda cuántas y de qué facturas, y la pantalla lo avisa: «… no van
  en este archivo: su escrito trae instrucciones del motor (está NO LISTO).
  Corríjalo y vuelva a descargar».
- La guía de uso dice lo nuevo del botón.

**Lo que está probado y lo que no.**
- Las pruebas nuevas usan el texto real del 19-11:
  - la IA ya no recibe la marca, ni en el Dispensario ni en NUEVA EPS;
  - el freno la sigue reconociendo;
  - el Excel la deja por fuera, también cuando la trae un solo concepto;
  - la descarga lo dice y la pantalla lo muestra.
- Se actualizaron 9 pruebas que fijaban que la IA recibía la marca.
- **Sin comprobar con la IA de verdad (mandamiento 12):** que con la raya la IA
  deje de escribir esa frase. Lo dirá el próximo lote sin fecha. Confirmarlo
  con una corrida pagada lo decide Yesid.

**Lo que no cuadra y se dejó anotado.** El Excel radicable para la entidad
(`excel_radicable.py`) tiene la misma puerta abierta: le quita el recuadro y
entrega el escrito. No entró en la decisión y quedó en P-232.

**Fusionado y verificado (19-11).** Yesid fusionó el PR #1208 a las 18:49. GitHub
no corrió nada: ningún job tuvo máquina. La verificación local, sobre el mismo
código, dio **VERDE**: 31.033 pruebas pasadas y 56 saltadas, más 297 del juego
dorado.

#### PENDIENTE

- P-232: el Excel radicable para la entidad, ¿también deja por fuera esos
  escritos?
- Ver en el próximo lote sin fecha que la IA ya no escriba la frase.

#### LO QUE SIGUE

- Si Yesid dice que sí en P-232, el mismo arreglo en el radicable.

#### CHANGELOG

- `app/services/glosa_ia_prompts.py`: `SIN_DATO_SIN_FECHA = "—"`. Sin fecha,
  y si la causal toca el contrato, los renglones Contrato, Vigencia y Tarifa la
  llevan, y la orden dice «Deja vacíos <contrato> y <tarifa>».
- `app/services/perfil_eps.py`: los perfiles de FF.MM. y Policía ya no nombran
  la marca.
- `app/services/exportar_dgh.py`:
  - `instrucciones_del_motor()`, con el criterio de `anotaciones_del_prompt`;
  - `generar_filas_dgh(..., fuera=)` y `generar_excel_dgh(..., fuera=)` dejan
    por fuera esas glosas y las anotan;
  - `ENCABEZADO_CON_INSTRUCCIONES` y `ENCABEZADO_FACTURAS_CON_INSTRUCCIONES`.
- `app/api/routers/exportar.py`: los dos encabezados en la descarga, y la
  auditoría dice cuántas quedaron por fuera.
- `static/index.html`: `exportarFormatoDGH()` avisa cuántas y cuáles.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el botón «📥 Formato DGH».
- `docs/DECISIONES_DEL_AUDITOR.md`: la decisión en MG-12, y la pregunta P-232.
- Pruebas: `tests/test_services/test_la_marca_sin_fecha_no_llega_al_dgh.py`
  (nueva, 9 pruebas) y 9 ajustadas en 6 archivos.
