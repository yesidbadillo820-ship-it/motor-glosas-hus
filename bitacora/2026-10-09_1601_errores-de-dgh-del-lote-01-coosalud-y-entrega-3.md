### DGH rechazó el LOTE 01 de COOSALUD y se entregó la versión corregida (09-10, tarde)

Yesid subió a DGH el LOTE 01 del OBJECIONES del paquete COOSALUD del 09-10 (la
entrega 1) y DGH lo rechazó: «ESTOS ERRORES ME SALIERON DEL PRIMER LOTE»
(`ERRORES_LOTE_1.xlsx`). DGH valida el archivo entero y no graba nada si hay
errores. Fueron 9 renglones de 4 facturas, todos con «la cuenta por cobrar no
tiene asociado el servicio»:

- **7 renglones con FMQ0463** (HUS548741 x4, HUS551003 x3). La base que se
  armó juntando 5 exports a mano traía el mismo servicio dos veces: con
  FMQ0463 (export del 15-09) y con FMQ3370-1 (export del 22-09). Eran 54
  servicios repetidos en 24 facturas. La revisión en contra del buscador de
  bases ya lo había encontrado; DGH lo confirmó.
- **1 renglón con 37915AV** (HUS362378, inserción de catéter central,
  $1.587.222). En la base el código trae un espacio duro (carácter 160) y el
  OBJECIONES lo escribió limpio. DGH no lo reconoce así. La revisión lo había
  marcado como riesgo «sin comprobar»; DGH lo comprobó.
- **1 renglón con FMQ0180** (HUS548098, jeringa para gases arteriales,
  $18.700). DGH ya no tiene ese código en la cuenta: lo cambió después del
  export del 15-09. Nadie lo había previsto.

Lo que dejó claro la respuesta de DGH (verificado con el archivo):
- **DGH aceptó todo lo demás del LOTE 01.** Aceptó, por ejemplo, los 418
  renglones con FMQ0178-5: el cambio de códigos fue renglón por renglón, no de
  todo el catálogo.
- El LOTE 02 traía otros 18 renglones con FMQ0463; ya no.

**Arreglo de la causa, en el consolidado** (`tools/consolidar_coosalud.py`):
- Opción `--rechazados "<Excel de errores de DGH>"`: los códigos que DGH dijo
  que la cuenta no tiene no se vuelven a escribir en esa factura. Su glosa se
  completa con otro renglón de la misma factura (regla 3) y todo queda en la
  hoja nueva NO_ACEPTADOS_DGH del REVISAR.
- Los códigos que en la base traen espacio duro quedan fuera del cruce desde
  el principio.
- Lo que quedaba de la revisión del arreglo de la mañana:
  - **regla 6:** una glosa que cruza con su código exacto se queda en él,
    salvo que ese renglón no alcance para todas las que cruzan con él;
  - el copago se reserva desde el principio;
  - cuando limita el copago o el saldo, la glosa entra recortada en otro
    renglón del mismo servicio en vez de quedar por fuera (regla 5);
  - «otra presentación» vale solo entre medicamentos (una interconsulta de
    nefrología no pasa a gastroenterología);
  - si falta `verificar_objeciones_dgh.py` junto al bot, avisa y no se cae.
- 10 pruebas nuevas que fallan con el código anterior.

**Entrega 3** (base del 09-10 sin los 54 renglones repetidos: 47.954 filas, y
`--rechazados ERRORES_LOTE_1.xlsx`):
- LOTE 01: 280 facturas, 24.474 renglones, $2.173.753.911.
- LOTE 02: 99 facturas, 17.995 renglones, $1.451.057.590.
- Verificador VERDE en los dos, contra la base y contra el modelo del auditor.
- Ninguno de los 9 renglones rechazados vuelve, y no queda ningún FMQ0463.
- De las 9.743 combinaciones factura-código del LOTE 01, 9.720 ya las aceptó
  DGH. Las 23 nuevas (55 renglones) son los arreglos del día; 2 de ellas
  (HUS549037: 461301H y 869501H) salen del export del 15-09.
- El catéter de la HUS362378 quedó en 030226B y la jeringa de la HUS548098
  en 903839 GASES ARTERIALES; los dos están en COMPLETADOS para que Yesid
  los confirme. (Corregido en la noche: el catéter también cabe completo en
  el 110A01; ver la nota de la revisión de la entrega 3.)
- Se le entregó con su LEEME. Lo revisa en contra un workflow aparte.

#### PENDIENTE

- **Que Yesid suba la entrega 3** (los dos OBJECIONES) y mande el resultado.
  Si DGH devuelve otro error, se corre otra vez con `--rechazados` y se
  entrega el archivo COMPLETO.
- **Confirmar el catéter de la HUS362378:** si en DGH se ve el código real del
  catéter en esa cuenta, se pone ese en vez del 030226B.
- **LOTE 03 con 11 facturas:** Yesid ya sacó `BASE_DGH_12_FACTURAS.xlsx` del
  Escritorio (11 de 12), pero falta que lo suba al chat. La HUS356346 hay que
  buscarla en DGH por número.
- Las 2 observaciones de 4.848 caracteres del LOTE 02 (HUS554153): no se sabe
  si DGH las acepta.
- `respuesta_tramites_dgh.py` todavía cuenta la extemporaneidad con la fecha
  del cargue. Viene de antes.

#### LO QUE SIGUE

- Con la respuesta de DGH a la entrega 3, cerrar o corregir.
- Armar el LOTE 03 en cuanto llegue la base de las 11 facturas.

#### CHANGELOG

- `tools/consolidar_coosalud.py`:
  - funciones nuevas: `leer_rechazados_dgh` (busca el mensaje en cualquier
    celda de cualquier hoja) y `cargar_base_dgh(..., rechazados)`;
  - `cruces` trae ahora `meds` y `no_aceptados`; la constante es
    `ESPACIO_DURO`;
  - en `generar_objeciones`: reserva de copago de entrada, `objetable`,
    `exacto` / `disputado` (regla 6) y `propio` en `_reubicar_en_la_factura`;
  - hoja NO_ACEPTADOS_DGH, import del verificador protegido y opción
    `--rechazados`.
- `tests/test_tools/test_coosalud_reubicar_y_cupos.py`: casos T1 a T6 del
  revisor, caso real del FMQ0180 y del 37915AV, y la prueba de punta a punta
  sin el verificador.
- Documentación:
  - `tools/README_consolidar_coosalud.md`: hoja NO_ACEPTADOS_DGH, regla 6 y
    paso con `--rechazados`;
  - `docs/ENTREGA_MODULO_COOSALUD.md`: CRDOBSERV va completa;
  - `docs/CONTEXTO_COOSALUD.md` §3.1: verificador versionado, hojas del
    REVISAR y el ciclo con los errores de DGH;
  - `tools/coosalud_todo.py`: nombra los 5 archivos que deben ir juntos.
