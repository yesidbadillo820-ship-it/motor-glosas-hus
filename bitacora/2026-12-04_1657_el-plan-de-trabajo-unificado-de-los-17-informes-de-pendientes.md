### El plan de trabajo unificado de los 17 informes de pendientes (04-12)

**04-12-2026.** Yesid pidió primero «hazme un informe de lo que tenemos pendiente y que
hace falta» y «generame un word con esta informacion de lo que hace falta». Después subió
un ZIP con los informes de pendientes de todos los chats y pidió: «estos son todos los
pendientes de todos los chats que tenemos puedes unificar estos pendientes en word con un
esquema y plan de trabajo para hcer todos y quedar al dia con todo».

Se entregaron dos Word con el membrete de SINAC. Van por el chat y no se guardan en el
repositorio:

- `INFORME_PENDIENTES_MOTOR_04122026.docx`: lo pendiente del motor. Sale de la bitácora,
  de `PROYECTO.md` y de la sección 7 del registro.
- `PLAN_DE_TRABAJO_PENDIENTES_04122026.docx` (20 hojas): junta los 17 informes del ZIP,
  sin repetidos. Trae:
  1. el esquema en una hoja (12 frentes) y lo que más plata tiene en juego;
  2. el plan día por día, del 4 de diciembre a enero de 2027 (el 8 y el 25 de diciembre
     y el 1 de enero son festivos);
  3. las facturas por vencer y las radicaciones a medio cerrar;
  4. el detalle por frente;
  5. las decisiones que le tocan a Yesid;
  6. lo que espera a otras personas;
  7. lo que hace Claude;
  8. de qué informe sale cada punto (el código va entre paréntesis).

Cada valor y cada número de factura del plan se cotejó contra los 17 informes. El único
que no está escrito en ellos es $ 106.216.790: es la suma de las 7 facturas que vencen el
14 y el 15-12, y el Word dice de dónde sale.

Para tener en cuenta:

- El informe de septiembre (SEP) es del 17-09. Sus puntos van «por verificar».
- El Word no lleva firma: lo preparó Claude.
- El PDF de muestra salió sin la letra Bookman Old Style. Para un PDF con la letra exacta,
  se abre el Word en Windows y se guarda como PDF.
- El script del membrete (`.claude/skills/oficios-sinac/scripts/armar_oficio.py`) no deja
  cada título pegado al párrafo que sigue, y dos títulos quedaban solos al pie de la hoja.
  En este Word se arregló a mano: a los 27 títulos se les puso «conservar con el
  siguiente». Falta arreglarlo en el script, para que no vuelva a pasar en otros oficios.
- Esta nota se escribió a mano y no con `tools/juntar_bitacora.py`, porque el disco de la
  máquina de esta sesión en la nube dio errores de lectura: no se podían leer algunos
  archivos de `tests/`, de `bitacora/` y el propio `juntar_bitacora.py`. El problema es
  de esa máquina, no del repositorio en GitHub. Una sesión nueva arranca con una copia
  sana.

#### PENDIENTE

- Que Yesid revise el plan y diga si el orden de los días le sirve. Lo urgente de hoy:
  - cambiar la clave de Horus y borrar el renglón GLOSAS_CORREO_CLAVE= del `.env` del PC;
  - correr las dos lecturas de P-307 y la medición de P-309;
  - mirar si quedaron radicadas las 5 facturas sin constancia.
- Arreglar el script del membrete para que los títulos no queden solos al pie de la hoja
  (lo propuso Claude). Se hace en una sesión con el disco sano, con su prueba y la
  batería en VERDE.
- Lo demás está en el plan, frente por frente.

#### LO QUE SIGUE

- Con las lecturas de P-307: decidir el tope, aplicar y correr el robot con el piloto de 1.
- El lunes 7-12: las 5 facturas que vencen el 11-12, marcar las radicadas, los 3 cargues a
  DGH, las 43 facturas de NUEVA EPS y SIIFA.
