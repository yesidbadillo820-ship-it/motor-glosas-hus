### FAMISANAR: el botón pone el tope del copago, completa lo que no cabe y aplica los dobles (23-11)

**El pedido.** Los lotes de FAMISANAR del 11-NOV y del 18-NOV volvieron de DGH
por el copago, y se arreglaron a mano (ver
`bitacora/2026-11-23_1108_famisanar-errores-del-lote-del-18-nov-por-el-copago.md`).
Se le ofreció a Yesid que el botón lo hiciera solo, y contestó: «dale,
póngaselo al botón de famisanar».

**Lo que hace ahora el botón de FAMISANAR** (pantalla «Objeciones DGH» y
consola):
- **Avisa el copago desde el primer armado.** Si el saldo de una factura
  (`SALDO_FACT` del export) es menor que lo facturado, lo dice y explica qué
  hacer si DGH lo devuelve.
- **Recibe el archivo de errores de DGH.** Es la casilla nueva «3. Errores de
  DGH (opcional)». Se suben los mismos dos archivos del lote y el de errores
  (la hoja VALIDACIONIMPORTACION).
  - Con eso pone el tope de cada servicio (P-241).
  - Lo que baja lo completa en insumos y medicamentos de la misma factura que
    FAMISANAR no glosó (OT-11). Esos renglones van a «Para revisar» como
    «COMPLETADO POR EL COPAGO», y el archivo da el total de FAMISANAR.
  - Por consola es `--errores-dgh`, con `--consolidado`.
- **Aplica la regla de los dobles (DGH-19) en todos los lotes.** El servicio
  glosado por su valor completo más veces de las que está facturado queda una
  vez por línea, con la nota. El que sobra sale del archivo y va a «Para
  revisar» como «NO VA EN EL OBJECIONES».

**Comprobado con los dos lotes reales** (en el chat; los lotes no van al
repositorio porque traen datos de pacientes):
- **Lote del 18-NOV.** Se corrió con `FAMISANAR_18_NOV.xlsx`,
  `SERVICIOS_FACTURADOS_DGH_22.xlsx` y `ERRORES_2.xlsx`. Dio el mismo archivo
  que se entregó a mano, celda por celda: 65 renglones, $2.939.600.
- **Lote del 11-NOV.** Se corrió con `FAMISANAR_11_NOV.xlsx`,
  `SERVICIOS_FACTURADOS_DGH..xlsx` y `ERRORES_1.xlsx`: 205 renglones,
  $9.486.762, con los mismos totales por servicio y por glosa que lo entregado.
  En la HUS0000580335 cambian 15 renglones en cómo se reparte el tope entre los
  renglones de un mismo servicio. Ahora cada uno queda con lo de su línea, como
  en el del 18-NOV. DGH mide la suma del servicio, y esa es la misma.
- **Sin el archivo de errores** el botón avisa el copago de la HUS0000580335 y
  de la HUS0000580161 ($373.700 en cada una).
- `bash scripts/verificar.sh`: VERDE (ver el CHANGELOG).

**Lo que propuso Claude y Yesid no ha confirmado** (está en el registro, OT-11):
- el porcentaje del copago sale de los mensajes de DGH; si ninguno cuadra, se
  toma el 23 %;
- lo completado va solo a insumos (FMQ, FMO, OPF) y a medicamentos con CUM;
- si la factura no muestra copago, se pone el tope pero no se completa: queda
  como NO CUADRA. Completar se decidió para el copago, y eso no se estiró sin
  preguntarle.

**Un error de entrega en el camino.** El archivo que juntaba los lotes del 11 y
del 18-NOV ($12.426.362) estaba mal: «la glosa es por 2 millones y algo y
ahora me suman 12 millones». Se le mandó el del 18-NOV solo, armado con el
botón nuevo: $2.939.600, idéntico al que se había entregado a mano, con el
CRUCE de las tres hojas de siempre. Quedó en el registro: cada lote va en su
propio archivo (OT-11).

#### PENDIENTE
- El resultado del cargue del lote del 18-NOV
  (`OBJECIONES_FAMISANAR_18112026.xlsx`, $2.939.600). Es lo que confirma, con
  DGH, la regla del tope.
- El lote del 11-NOV va aparte. El archivo que se le mandó antes
  (`OBJECIONES_FAMISANAR_11112026.xlsx`, $9.486.762) sigue sirviendo. Si lo
  quiere con el CRUCE de las tres hojas, sale del botón con sus tres
  archivos.
- DGH-19 en los bots de las demás entidades: hoy solo la aplica FAMISANAR.
- Que Yesid confirme lo que propuso Claude (arriba).

#### LO QUE SIGUE
- En el PC de cartera el cambio llega solo con el autodespliegue, cuando se
  fusione el PR. Para tenerlo ya:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin bots corriendo).
- El próximo lote de FAMISANAR con copago se arma en la pantalla. Si DGH lo
  devuelve, se vuelve a armar con su archivo de errores en la casilla 3.

#### CHANGELOG
- `tools/_topes_dgh.py` (nuevo).
  - `aplicar_dobles` (DGH-19).
  - `leer_saldos` y `facturas_con_copago`.
  - `leer_errores_al_grabar`, el lector de VALIDACIONIMPORTACION, que ahora
    usa también AXA.
  - `tasa_del_copago`, `topes_del_documento` (el mismo cálculo que el guion
    del 18-NOV), `completar` y `topar_y_completar`.
  - `avisos_del_copago` y `aviso_de_los_dobles`.
- `tools/organizar_objeciones_famisanar.py`:
  - nueva `ajustar_lo_que_dgh_no_deja()`, que también vuelve a calcular
    CROTIPOBJ por factura;
  - la consola gana `--errores-dgh`;
  - el aviso del TOTAL del pie se calcula antes de ajustar.
- `tools/_cruce_dgh.py`: `escribir_reporte_cruce(..., fuera=)` pone lo que
  sale del archivo al final de REVISAR, sin contarlo en CRUCE ni en RESUMEN.
- `tools/organizar_objeciones_axa.py`: `_mensajes_al_grabar` usa el lector
  común.
- `app/services/objeciones_dgh_service.py`:
  - `procesar(..., errores=)` y `CON_ERRORES_DGH = {"famisanar"}`; otra
    entidad con archivo de errores recibe un aviso claro;
  - lo que no va en el archivo sale en `revisar` y en la hoja REVISAR.
- `app/api/routers/objeciones_dgh.py`: `archivo_errores` (hasta 10, solo
  .xlsx).
- `static/index.html`:
  - la casilla «3. Errores de DGH (opcional)», y `objProcesar` la manda;
  - `objLoQueFaltaDelServicio` ya no cuenta lo completado por el copago como
    regla 3.
- Documentación: `docs/OBJECIONES_DGH_WEB.md` (sección 4.1),
  `tools/README_organizar_objeciones_famisanar.md` (sección 3 ter) y el
  inventario de `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`.
- Pruebas nuevas:
  - `tests/test_tools/test_topes_dgh.py` (40);
  - `tests/test_tools/test_famisanar_el_copago_y_los_dobles.py` (7);
  - `tests/test_frontend/test_objeciones_sube_los_errores_de_dgh.py` (4);
  - más casos en `test_objeciones_dgh_service.py` (5),
    `test_api/test_objeciones_dgh.py` (4) y `test_cruce_dgh.py` (1).
