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
  siguiente». Después se vio que en GitHub ya estaba arreglado (ver abajo): la copia de
  esta máquina era de antes del arreglo.
- Esta nota se escribió a mano y no con `tools/juntar_bitacora.py`, porque el disco de la
  máquina de esta sesión en la nube dio errores de lectura: no se podían leer algunos
  archivos de `tests/`, de `bitacora/` y el propio `juntar_bitacora.py`. El problema es
  de esa máquina, no del repositorio en GitHub. Una sesión nueva arranca con una copia
  sana.

**Los títulos del membrete (04-12, después).** Claude propuso arreglar en el script que
los títulos no quedaran solos al pie de la hoja, y Yesid dijo: «Haz esta tarea aquí:
“Pegar los títulos a su texto en el membrete SINAC”». No hubo que cambiar nada: otro
chat ya lo había hecho el mismo 04-12, en el PR #1415 (rama
`claude/invoice-audit-bot-qa2koy`, fusionado). Con ese arreglo:

- los títulos (`#` y `##`) y los renglones que van enteros en negrita quedan pegados a lo
  que sigue;
- cada columna de una tabla mide lo que pide su contenido;
- trae sus pruebas en `tests/test_tools/test_oficios_sinac.py`: las 27 pasan;
- `SKILL.md` ya lo explica.

Se comprobó con el caso real: el plan, armado con el script de GitHub, sale en 19 hojas
(antes 20), sin ningún título solo al pie de la hoja y con las columnas a la medida. Esa
versión es la que quedó entregada a Yesid. El trabajo se hizo en una copia nueva del
repositorio, porque la de la máquina tenía el disco dañado.

Ojo: la copia de la habilidad que Yesid tiene en su cuenta de claude.ai
(«anthropic-skills:oficios-sinac») es aparte. Si es anterior al 04-12, no trae este
arreglo: hay que volver a empacarla con `tools/EMPAQUETAR_SKILLS_CLAUDE.cmd` y subirla.

#### PENDIENTE

- Que Yesid revise el plan y diga si el orden de los días le sirve. Lo urgente de hoy:
  - cambiar la clave de Horus y borrar el renglón GLOSAS_CORREO_CLAVE= del `.env` del PC;
  - correr las dos lecturas de P-307 y la medición de P-309;
  - mirar si quedaron radicadas las 5 facturas sin constancia.
- Si Yesid usa la habilidad del membrete en claude.ai: volver a empacarla y subirla (ver
  arriba).
- Lo demás está en el plan, frente por frente.

#### LO QUE SIGUE

- Con las lecturas de P-307: decidir el tope, aplicar y correr el robot con el piloto de 1.
- El lunes 7-12: las 5 facturas que vencen el 11-12, marcar las radicadas, los 3 cargues a
  DGH, las 43 facturas de NUEVA EPS y SIIFA.
