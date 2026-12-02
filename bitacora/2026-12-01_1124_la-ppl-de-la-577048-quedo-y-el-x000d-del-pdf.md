### La PPL de la HUS0000577048 quedó, y el «_x000D_» del PDF (01-12)

**01-12-2026.** Yesid: «ppl ya quedo». La HUS0000577048 (PPL, SIAIS de Fiduprevisora)
quedó contestada en SIAIS. Él no dijo si fue con el robot
(`tools/radicar_ppl_siais.py`) o a mano, ni cuántos renglones fueron.

**El «_x000D_» del PDF.** La nota de las 10:41
(`2026-12-01_1041_el-freno-de-lo-que-pide-la-entidad-se-vuelve-a-mirar.md`) decía que
los escritos de esta factura hechos antes del 01-12 traían «N° Radicado:
VCO-FIDUPREVISORA-2024-R1-18931_x000D_», y que eso salía en el PDF que se le entrega a la
entidad. Yesid dio la orden: «dale quítale el _x000D_ al PDF». Antes de cambiar
nada, se miró de dónde salía:
- **El PDF imprime en la ficha el radicado que tiene guardado la glosa**, no el del
  escrito (`dictamen_pdf.generar_pdf_dictamen`). Así es en el PDF de una glosa y en el
  consolidado, que es el de esta factura. En el consolidado, cada hoja toma el de la
  glosa del libro (`respuesta_del_concepto._hoja_del_concepto`).
- **Ese dato ya está limpio.** Lo limpió al arrancar el motor la migración del 30-11
  (#1334, `recepcion_service.limpiar_radicados_guardados`).
- **El «_x000D_» sigue dentro de los escritos viejos**, en el renglón «N° Factura | N°
  Radicado» del cuadro de arriba (`glosa_service._generar_dictamen_html`). Ese renglón
  no sale en el PDF, por dos razones:
  - la ficha no lo usa;
  - el detalle solo toma los renglones de tres columnas.
- **Lo que el robot escribe en SIAIS es solo el cuerpo del escrito**
  (`escrito_del_dictamen`), sin ese cuadro.
- **La prueba.** Se armó un escrito con ese renglón sucio y se sacó el PDF:
  - con el radicado de la glosa limpio, el PDF no trae «x000D»;
  - con el radicado de la glosa sucio, sí lo trae.

Por eso **no se cambió código**. Con el código de hoy, el encabezado del escrito no va
en el PDF, como sí decía la nota de las 10:41.

#### PENDIENTE
- **Yesid:** en el PDF real de la HUS0000577048, mirar que la línea «N° Radicado» de la
  ficha diga `VCO-FIDUPREVISORA-2024-R1-18931`, sin nada al final.
- **«Marcar radicada» de la HUS0000577048 en el motor, con su GI.** El robot de SIAIS
  contesta en el portal, pero no marca la glosa en el motor. Sin esa marca, la factura
  no sale en «Control de envíos» y sigue como pendiente en «Cómo va cada entidad».
- **Un riesgo que no se vio:** si algún escrito viejo no tuviera el cuadro de «CÓDIGO
  GLOSA», el renglón del radicado saldría en el cuerpo del PDF. Si aparece uno, se
  arregla con su prueba.

#### LO QUE SIGUE
- La primera prueba real de «Cómo va cada entidad» y de «Control de envíos» (#1349), con
  el libro del 30-11 (PRC-20261130-c9cb72).
- La 3 del 01-12: radicar por entidad, todo lo LISTO de una vez, con piloto y con orden.
