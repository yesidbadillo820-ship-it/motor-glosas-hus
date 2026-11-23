### Dispensario: las 17 notas del acta 918 para el SIMED (23-11)

**Qué llegó.** Yesid mandó dos archivos, sin texto:
- `CRRPNota.pdf`, de 137 páginas;
- `notas_dispensario.xlsx`, el reporte CRRPNOTA del DGH.

Son las mismas 120 notas del Dispensario, del 13-10 al 23-11-2026. Se
clasificaron así:

| Grupo | Notas | Qué se hace |
|---|---|---|
| Anulación de factura | 61 | No van al SIMED |
| Acta 918 (18-11-2026) | 17 | Este paquete |
| Glosa aceptada en trámite | 16 | Van en «Respuesta Glosa» (`--pantalla rta-glosa`) |
| Devolución (refacturación) | 12 | No van al SIMED |
| Trámite en «Registrado», sin número electrónico | 8 | Esperan a Facturación |
| Acta 910 | 5 | Ya se trabajaron (30-10 y 09-11) |
| Débito que reversa la 248222 (HUS0000486731) | 1 | Es la del acta 910 |

Se le preguntó cuáles armar, y escogió «Las 17 del acta 918 (Recomendado)»,
que fue la opción que propuso Claude.

**Las 2 parciales del 23-11, en el mismo reporte:**
- HUS0000574667: la nota interna 277940, por $852.962, del trámite 197431,
  está «Registrado», todavía sin número electrónico. No se puede subir hasta
  que Facturación la confirme y tenga CUV.
- HUS0000574679: no tiene nota en el reporte.

**Lo que se armó.** Es el paquete `DISPENSARIO_ACTA_918.zip`, para
desempacar en `D:\USUARIO CARTERA\Documents\DISPENSARIO_ACTA_918\`. Trae:
- `PDF_NC\NC<nota interna>.pdf`: las 17 notas, una por archivo. Cada una es
  su hoja del CRRPNota.pdf, sin cambios.
- `NOTAS_ACTA_918_CONTROL.xlsx`: las 17 notas con factura, nota electrónica,
  valor y lo que dice cada una que acepta. En total son $26.125.821.
- `LEEME_DISPENSARIO_ACTA_918.txt`, con los pasos.

**Lo que se comprobó:**
- Las 17 están «Confirmado» en el DGH.
- En las 17, el número de nota, la factura y el valor del PDF son los del
  reporte del DGH.
- El lector del bot del acta lee bien los 17 PDF separados: nota
  electrónica, nota interna y factura.
- 15 nombran en su texto el valor que aceptan, y cuadra. Dos no nombran un
  valor: la 338197 (HUS0000458682, $659.100) y la 338302 (HUS0000461923,
  $66.105). Esas se comprueban contra el acta en el paso 3.
- En la numeración del 23-11 falta la NCDGH338295, que no está en el reporte
  del Dispensario. Si el acta tiene 18 facturas, puede ser esa.

**Lo que falta: el Excel del acta 918.** El bot de las notas de un acta
(`tools/notas_acta_dispensario.py`) compara el valor de cada nota con lo que
el acta acepta, y no deja LISTA la que no cuadra. Se le pidió guardar el
Excel como `ACTA_918.xlsx` en esa carpeta.

**Sin el Excel del acta, con el reporte (23-11, tarde).** Yesid corrió el
paso 3 sin el Excel. El bot se cayó con un error de Python, porque no
encontraba `ACTA_918.xlsx`. Él dijo: «no tengo el excel del acta, hagalo con
el reporte». Se le hicieron tres cambios a `tools/notas_acta_dispensario.py`:
- **`--reporte-dgh` y `--numero-acta`.** Lee el reporte CRRPNOTA en lugar del
  acta. Toma las notas «Confirmado» de crédito cuya observación nombra el
  acta, con su factura, su valor y su número interno. Todo lo demás es
  igual: el PDF, el share, el RIPS, el CUV y la carpeta. La diferencia la
  dice la salida: el valor de la nota (XML) se compara con su valor en el
  DGH, no con lo que acepta el acta. Una nota del acta que siga «Registrado»
  sale con «OJO» y no entra.
- **Si falta el acta, el reporte o la carpeta de los PDF,** el bot lo dice y
  para, en vez de caerse.
- **Las carpetas van con el número completo** (`NCDGH338192\`,
  `NC_NCDGH338192_HUS456714.pdf`…), como pide DS-23 desde el 10-11. Era un
  pendiente de la nota del 10-11.

Con los archivos reales (el reporte y los 17 PDF separados), el bot lee las
17 notas del acta 918 por $26.125.821, y cada PDF cuadra con su factura y su
número interno. Aquí no hay share, así que el CUV y el XML se comprueban en
el PC. Las pruebas del bot pasaron de 24 a 34. Las 10 nuevas fallan con el
bot de antes.

**En el PC, con el reporte (23-11, PR #1250 fusionado).** El reporte no
estaba en Descargas: se le devolvió el mismo `notas_dispensario.xlsx` y lo
guardó ahí. Yesid corrió el bot con `--reporte-dgh` y salió:
- «Reporte del DGH, acta 918: 17 facturas con nota confirmada, por
  $26.125.821»;
- los 17 PDF leídos, cada uno con su nota electrónica, su nota interna y su
  factura;
- **«LISTAS PARA SUBIR: 17 de 17 notas, por $26.125.821»**: todas con CUV,
  con el RIPS de la misma factura y con el valor del XML igual al del DGH;
- piloto sugerido: la 338198 (HUS0000456714, $31.110).

Esa corrida es la prueba con el caso real del cambio nuevo, con el share de
verdad.

**Batería completa: VERDE.** Corrió `bash scripts/verificar.sh` sobre
`5b54e757`, que es el código del #1250. Terminó después de la fusión, así:
- formato y errores, bien;
- juego dorado, 297 de 297;
- 31.937 pruebas pasaron y 153 se omitieron, en 16 minutos.

**El piloto de la 338198 y el arreglo del robot del SIMED (23-11, tarde).**
- **Primer intento (14:42):**
  - La pasada 1 subió los tres soportes al 100 %. No quedaron «Activo»; el
    robot dio Confirmar a la ventanita y no salió «RESULTADO DE ERRORES».
  - La pasada 2 guardó la NCDGH338198 en la fila 1.
  - La pasada 3 paró con TIMEOUT, porque el Enter sobre el buscador del
    filtro no encontró la casilla.
  - El pantallazo mostró la grilla ya filtrada en la HUS456714, con su fila
    y el botón verde: el portal aplicó el filtro solo y cerró el buscador.
- **Segundo intento (14:55):** paró en la pasada 1, buscando el campo de
  antes. El pantallazo mostró la nota guardada como texto en la fila 1
  («x NCDGH338198»), sin casilla, y las filas 2 a 6 como casillas vacías.
  - El robot solo leía las casillas visibles y esperaba ver la de la fila 1.
    Por eso creyó que la página no tenía tabla.
  - Si la casilla escondida no hubiera estado, habría escrito la nota otra
    vez en la fila 2. Habría quedado duplicada.
- **El arreglo, en `tools/cargar_soportes_simed.py`:**
  - lee también las casillas escondidas y el texto del renglón de cada botón
    de soportes, para reconocer la nota guardada;
  - espera a que la tabla esté, no a ver la primera casilla;
  - si el portal aplica el filtro solo, sigue sin el Enter.
- La HUS456714 quedó con la nota guardada y los soportes arriba, pero sin
  enviar. La próxima corrida reconoce la nota, no la reescribe ni duplica los
  soportes, y pulsa el botón verde.
- Pruebas: 6 nuevas en `tests/test_tools/test_simed_tabla_de_notas.py`, con
  la página como la mostraron las fotos. Las 6 fallan con el robot de antes.
  Las 112 del robot siguen pasando.
- Lo mismo pudo pasar el 09-11 con la 337442 del acta 910, que también dio
  TIMEOUT. Sin su pantallazo no se puede afirmar.
- **Batería completa del arreglo (PR #1253): VERDE.** Corrió sobre
  `998f06e6` y terminó después de la fusión:
  - formato y errores, bien;
  - juego dorado, 297 de 297;
  - 32.004 pruebas pasaron y 153 se omitieron, en 16 minutos.

**El piloto, con el robot nuevo: OK (23-11, 15:28).**
- El primer reintento después de fusionar el #1253 (15:04) corrió todavía
  el robot viejo: el autodespliegue se había lanzado 12 segundos después
  de la fusión. Se le dio un comando que actualiza, muestra el registro y
  solo corre el piloto si el robot ya es el nuevo.
- Con el robot nuevo, la pasada 2 dijo: «la nota NCDGH338198 ya está en la
  fila 0001; no se escribe otra vez».
- La pasada 3 pulsó el botón verde, y el portal dijo «Registro completado».
- El pantallazo quedó en `EVIDENCIA\HUS456714_20261123_152806.png`.
- Es la prueba con el caso real del arreglo (mandamiento 12): la nota
  guardada se reconoce y no se duplica.
- A las 15:28 arrancó el resto, con las 17 de la lista. La 338198 sale
  YA_PROCESADA.

**El cargue de las 17 (23-11, 15:28 a 15:47).**
- **Lote de las 17 (15:28 a 15:39, 11,5 min):**
  - 9 OK con «Registro completado»: 338192 a 338197, 338293, 338294 y 338296;
  - 6 YA_PROCESADA: la 338198, que ya estaba enviada en el piloto, y de la
    338299 a la 338303;
  - 1 SIN_CONFIRMACION y 1 TIMEOUT, en la 338297 y la 338298.
- **Algo no cuadraba.** Desde la 338297, ninguna volvió a salir bien.
- **Segunda pasada con las 7 sin pantallazo (15:42 a 15:47):**
  - 6 OK, de la 338298 a la 338303, cada una con su pantallazo;
  - la 338297 (HUS452537, $1.316.700) sigue «no aparece en la grilla».
- Las cinco YA_PROCESADA de la 338299 a la 338303 **no estaban
  procesadas**: después del SIN_CONFIRMACION y el TIMEOUT, la página quedó
  trabada, y el filtro decía «No se encontraron registros» sin ser cierto.
  Es un defecto del robot: tras una falla, una YA_PROCESADA no es confiable.
- **Van 16 de 17 con pantallazo de cierre** en `EVIDENCIA\`.
- La 338297 fue, muy probablemente, la del SIN_CONFIRMACION. Se pulsó el
  botón verde, el portal no mostró mensaje y la factura salió de la grilla.
  Lo más probable es que quedó enviada, pero sin el pantallazo, que es la
  prueba (DS-19). Sin comprobar todavía.

#### PENDIENTE

- La 338297 (HUS452537): **quedó enviada**. Su pantallazo de diagnóstico de
  las 15:36:29 muestra «Registro completado» (ver la nota
  `2026-11-23_1559_robot-de-notas-del-simed-sin-ya-procesada-falsas.md`).
  Ya está en `EVIDENCIA\`: el conteo de la noche dio 22 de 22 pantallazos
  para el acta entera (ver la nota
  `2026-11-23_1658_dispensario-acta-918-las-5-notas-que-faltaban.md`).
- ~~El robot: después de una falla, recargar la página antes de la siguiente
  factura, o no dar por buena una YA_PROCESADA sin volver a filtrar.~~
  Hecho el mismo 23-11: ver la nota
  `2026-11-23_1559_robot-de-notas-del-simed-sin-ya-procesada-falsas.md`.
- Las 16 notas de glosas aceptadas en trámite: quedó por ver cuáles faltan
  por subir. Se mencionan en la bitácora la 336132, la 336292, la 337493 y la
  337521.

#### LO QUE SIGUE

- Con la salida del paso 3:
  - si alguna sale CUV_RECHAZADO, clasificar el rechazo (DS-24) y redactar
    el correo a SISTEMAS;
  - si alguna sale VALOR_NO_CUADRA, mirar la diferencia contra el acta.
- Los scripts que armaron el paquete están en el scratchpad de la sesión
  (`notas_2311/scripts/`): `clasificar_notas.py`, `mapa_pdf.py` y
  `armar_acta_918.py`. No se commitean, porque llevan datos reales.

#### CHANGELOG

- `tools/notas_acta_dispensario.py`:
  - `leer_reporte_dgh()`, más `--reporte-dgh` y `--numero-acta` (excluyente
    con `--acta`);
  - `FacturaActa.fuente`, para que los mensajes digan «el reporte del DGH»;
  - `Resultado.numero_carpeta`: la carpeta y la lista llevan el número del
    XML (`numero_nota_xml`) o el de la carpeta del share;
  - avisa y para si falta el acta, el reporte o la carpeta de los PDF.
- `tests/test_tools/test_notas_acta_dispensario.py`: 10 pruebas nuevas, y la
  de la carpeta con prefijo ahora espera `NCDGH340116\` (DS-23).
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: el modo sin acta y las carpetas
  NCDGH.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo anterior, en DS-23, con la frase de
  Yesid.
- `tools/cargar_soportes_simed.py`:
  - `_filas_de_la_tabla()` lee las casillas escondidas con valor y el texto
    del renglón de cada botón de soportes (`_texto_del_renglon`,
    `_SEL_SOPORTES_TABLA`);
  - `fila_de_la_nota()` espera la tabla «attached», hasta 10 s;
  - `filtrar_por_factura()` no pulsa Enter si el buscador ya se cerró.
- `tests/test_tools/test_simed_tabla_de_notas.py`: 6 pruebas nuevas.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: la nota guardada como texto y el
  filtro que se aplica solo.
