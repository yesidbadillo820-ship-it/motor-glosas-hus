### ADRES 31112: el armado entero, la nota crédito y los finales en 4. SOPORTES (17-11)

**Lo que pasó el 17-11-2026, pasado el mediodía.** Con la versión `17-11-2026-B` ya en
el PC, Yesid corrió el piloto y después el paquete entero.

**Lo que salió.** 20 expedientes armados y comprobados, 17 pendientes.
- El arreglo de las páginas funcionó: pasaron 20 de las 23 que se intentaron.
- Los 5 XML «PR…» son la factura del proveedor del material de osteosíntesis
  (`…_FACOSTE.xml`, de PRECIMEC). El bot ya lo dice y no frena por eso.
- 14 quedaron pendientes por una nota crédito que nombra otra factura.
- 3 no pasaron la comprobación: HUS461890, HUS463402 y HUS465872.

**Lo que Yesid esperaba.** Miró las carpetas de `4. SOPORTES` y las vio igual:
«nada no a echo nada los comando y necesito eso para ya mismo». Los finales
estaban en `D:`, como había pedido por la mañana. Mandó entonces la ruta de
`4. SOPORTES` y: **«necesito que los cambios queden aca»**. Subió el inventario
y el control de la corrida.

**Lo que mostró el inventario de verdad** (los 37 expedientes, uno por uno).
- **A los 20 «completos» les faltaba la nota crédito.** Cada gestor armó su
  `…_FACTURA.pdf` con la factura, el detallado, la representación gráfica y,
  de última, la nota crédito de la factura anterior (la que se anuló para
  volver a facturar). Así vienen 34 de las 37. El folio nuevo se armaba solo
  con la factura, el detallado y la representación gráfica. Nada de eso se
  alcanzó a pasar al servidor.
- Las 14 pendientes eran esa misma nota, que OSCAR deja además suelta en la
  carpeta (`265386.pdf`). Nombra la factura vieja y no la nueva.
- En 3 de las armadas el `…_FACOSTE.pdf` quedó metido dentro del folio de la
  factura, tomado por una representación gráfica.
- La **HUS461890** trae en `2.FACTURA-XML` la representación gráfica de la
  **HUS461980**: el mismo número con dos cifras cambiadas. Por eso el bot
  avisaba que el CUFE del XML no era el del PDF.
- La HUS461861 y la HUS462372 traen la nota crédito de la misma factura vieja
  (HUS312780).

**Lo que se hizo** (versión `17-11-2026-C`).
- **El folio de la factura queda como lo arman los gestores**: factura,
  detallado vigente, representación gráfica y la nota crédito, que sale del
  folio del gestor. La nota suelta que es la misma no se repite.
- **Una hoja de otra factura del paquete dentro de la factura** deja la factura
  pendiente (la HUS461890).
- **Los `FACOSTE` se copian tal cual**, como archivos propios.
- **`--publicar`**: los finales de cada factura completa quedan en su carpeta
  de `4. SOPORTES`. Lo que reemplazan no se borra: pasa a `4. SOPORTES -
  ANTERIOR <fecha>`, al lado.
- **El error de la HUS465872**: el tope de objetos por grupo era de todo el
  archivo y se acababa a mitad de una historia de 550 páginas.
- **Un segundo intento** para la página que no queda igual, con sus notas y
  campos ya fijos. Si tampoco, el motivo dice qué trae esa página.
- Los renglones «AYUDA DIAGNOSTICO», «INTERCONSULTAS» y «ORDEN MEDICA» de las
  portadas viejas ya no caen en OTROS.

#### PENDIENTE

- **Falta la corrida de verdad con la versión C.** Lo esperado, por el
  inventario: 34 o 35 completas.
- **HUS461890:** hay que cambiar en `2.FACTURA-XML` la representación gráfica,
  que es la de la HUS461980. Eso lo arregla una persona, no el bot.
- **HUS464163:** tiene una nota crédito suelta (`265326.pdf`, de la HUS258036)
  y su folio no trae nota. Falta que Yesid diga si es de esa factura.
- **HUS463402:** no se sabe por qué no pasa la página 2 de su factura. Es de
  las tres que no pasaron por Ghostscript. Si el segundo intento no la
  arregla, el motivo dirá qué trae la página.
- **HUS468889:** la nota suelta (`CRRPNota.pdf`, de la HUS267378) no es la que
  trae el folio (HUS252051). Entra la del folio; falta confirmar cuál es.
- **HUS461861 y HUS462372:** las dos traen la nota de la HUS312780.
- La HUS461922 está solo en la carpeta de facturas.
- No se comprobó con archivos de verdad que las páginas de la nota se dejen
  copiar igual: es la primera vez que se copian.
- Yesid no contestó tres preguntas (dónde quedan los finales, qué hacer con
  las notas, cómo va el FACOSTE). Lo primero lo dijo después con sus palabras.
  Lo otro quedó como propuesta de Claude en AD-24.

#### LO QUE SIGUE

1. Fusionar el PR y `autodeploy_motor_local.cmd YA`. La primera línea debe
   decir `versión 17-11-2026-C`.
2. Piloto con `--piloto 3 --aplicar --publicar`, mirar una carpeta, y después
   todo con `--aplicar --publicar`.
3. Resolver a mano las que queden pendientes, con el motivo que dé la pantalla.

#### CHANGELOG

- `tools/expedientes_adres.py`:
  - `_notas_del_gestor()`: la nota crédito del folio del gestor; `planear_factura()`
    la agrega al final y `_extras_de_la_factura()` no repite la suelta;
  - `_factura_base()`: la hoja de otra factura del paquete;
  - `es_del_proveedor()`, `_apartar_lo_del_proveedor()` y `CLASE_PROVEEDOR`:
    el `FACOSTE`; `asentar()` copia y comprueba cualquier archivo «tal cual»;
  - `publicar()`, `carpeta_de_lo_anterior()`, `_sin_pisar()` y `--publicar`;
  - `_injertar()`: el tope es de cada grupo;
  - `armar_pdf(..., fijas)`, `comprobar_folio()` devuelve las páginas distintas,
    `lo_que_trae_la_pagina()`;
  - `_RENGLONES_DEL_GESTOR`;
  - columna «¿Quedó en la carpeta del gestor?» en el control;
  - `VERSION = "17-11-2026-C"`.
- `tests/test_tools/test_expedientes_adres.py`: de 138 a 159 pruebas.
- `tools/README_expedientes_adres.md` y `docs/DECISIONES_DEL_AUDITOR.md` (AD-24).
