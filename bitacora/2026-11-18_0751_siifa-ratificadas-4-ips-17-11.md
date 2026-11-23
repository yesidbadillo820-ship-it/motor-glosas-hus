### SIIFA — las glosas ratificadas de las cuatro IPS: ninguna espera subsanación (18-11)

**Lo que pidió el auditor (17-11):** «necesitamos mirar si de todo lo que hemos
subido que han ratificado de estas respuestas para enviar su respuesta». El
18-11 mandó los cuatro `RATIFICADAS_17NOV.xlsx`. Se armaron con
`siifa_reporte_seguimientos.py --desde 2026-06-01` y `siifa_estado_tramite.py
--solo-accion-hus`, así que traen solo lo que le toca hacer al hospital.

**Resultado: ninguna glosa ni devolución ratificada espera subsanación**, ni en
Socorro, ni en Girón, ni en Guane, ni en el HUS. Lo único que sale es «sin
responder»:
- **Girón y Guane:** los dos archivos salieron vacíos.
- **HUS:** 62 glosas, por $10.928.095 en 24 facturas. Todas estaban ya en el
  cruce con Dinámica del 28-10, así que no hay nuevas:
  - 39 de FAMISANAR ($8.890.676) y 22 de SANITAS ($1.394.882, factura
    HUS557819), sin respuesta en Dinámica;
  - la 31330670 de Salud Mía ($642.537), que espera el texto del auditor.
- **Socorro:** 771 ítems, por $35.973.620:
  - **763 son exactamente las nuevas de SANITAS que se subieron el 17-11**
    (352 facturas, $34.626.046). La verificación de las 11:22 las encontró
    registradas. Lo más probable, aunque no está comprobado, es que esa parte
    del informe se bajó antes del cargue: el resto de lo subido ese día sí sale
    respondido. Para confirmarlo, se baja otra vez lo pendiente de Socorro;
  - 8 devoluciones sin respuesta de la clínica ($1.347.574). El 13-11 eran 9;
    la otra, de SANITAS por $125.160, se creó antes de junio y este informe no
    la alcanza.

**Lo que se entregó:** `INFORME_RATIFICADAS_SIIFA_17NOV.docx`, sin membrete y
de 2 páginas, en la carpeta de trabajo del chat. Explica el alcance:
- son glosas creadas desde el 01-06-2026;
- no cuenta las ratificadas ya subsanadas ni las que la EPS levantó;
- los «vencidos» que marca el programa no se usan, porque cuenta desde la
  formulación y sin festivos.

#### PENDIENTE
- Bajar otra vez lo pendiente de Socorro (`--sin-respuesta`) para confirmar
  que las 763 del 17-11 salen respondidas.
- HUS: el texto de las 61 sin respuesta en Dinámica y el de la 31330670.
- Socorro: las 9 devoluciones sin respuesta de la clínica.

#### LO QUE SIGUE
- Si el auditor quiere saber cuántas ratificó la EPS en total, se necesitan
  los `INFORME_TODO_17NOV.xlsx`, o correr `siifa_estado_tramite.py` sin
  `--solo-accion-hus`.
- **23-11: revisión de la semana.** El auditor pidió «dame los codigos para
  ejecutar lo pendiente en siffa». Se le dieron los comandos de tres cosas:
  - lo sin responder de las 4 IPS, de todas las fechas
    (`PENDIENTES_23NOV.xlsx`);
  - la verificación de las 2 de EPS SURA de Socorro, con su constancia;
  - las ratificadas desde el 01-06 (`INFORME_TODO_23NOV.xlsx` y
    `RATIFICADAS_23NOV.xlsx`).

  Cuando lleguen, se cruzan con todo lo subido. Hay que confirmar tres
  cosas: que las 763 de SANITAS del 17-11 ya no salen, qué código tienen las
  devoluciones FE108237 y FE96275 de Girón, y si hay ratificadas por
  subsanar.
