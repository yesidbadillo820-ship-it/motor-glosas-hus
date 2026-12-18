### SANITAS: la factura contestada en DGH va en el mismo Excel (17-12)

**Lo que pasó.** El `900006037.xlsx` de SANITAS del 17-12 trae 17 renglones de la
**HUS581265**. Esa factura no se contestó en el motor: su respuesta está en DGH (trámite de
objeción 198582, confirmado el 04-12-2026). Yesid mandó el reporte de ese trámite
(`HUS0000581265.xlsx`, CRRPTRAMITEOBJECION) y dijo: «esta es la respuesta que debe llevar
esa factura». Con lo fusionado en el #1560, el motor pedía que la 581265 estuviera en la
Bandeja y contestada: no habría salido nada.

**Lo que se hizo.**
- El motor llena los renglones de SANITAS de una factura contestada en DGH con la
  respuesta del trámite (`tools/llenar_excel_sanitas_con_dgh.py`):
  - cada renglón se busca por el servicio y, si no alcanza, por el código y el valor;
  - ACEPTA lleva lo aceptado en DGH; NO_ACEPTA, lo glosado menos eso; y
    OBSERVACIONES_RESPUESTA_GLOSA, el texto de DGH en un renglón, sin el «_x000d_»;
  - no adivina entre respuestas distintas, no reparte lo aceptado, no pisa lo escrito y no
    toca las otras facturas. Si un renglón no tiene una respuesta segura, no guarda nada y
    dice cuál.
- La factura que ya trae en el Excel todas sus respuestas va en el correo de la otra tal
  como quedó, sin su PDF, y no se radica en el motor con ese GI. Antes el motor la exigía
  en la Bandeja.
- **Probado con el caso real** (el `900006037.xlsx` y el reporte de DGH que subió Yesid):
  - 17 de 17 renglones llenos: ACEPTA $ 0 y NO_ACEPTA $ 5.241.000;
  - comparado celda por celda, solo cambiaron esas 51 celdas (17 renglones × 3 columnas).
    Los 39 renglones de la HUS585496 quedaron vacíos: esos los llena el envío con la
    Bandeja;
  - DGH junta renglones, y cuadran: 4 glucometrías de $ 2.350 en 2 conceptos de $ 4.700,
    4 internaciones de $ 213.250 en 2 de $ 426.500, 2 anticuerpos irregulares de $ 10.800 en
    1 de $ 21.600, y 2 lactato/piruvato de $ 49.300 en 1 de $ 98.600.
- Lo que no cuadra se llenó igual, con su nota:
  - la radiografía de húmero: SANITAS la glosó en $ 127.100 y DGH la tiene en $ 127.700.
    NO_ACEPTA lleva los $ 127.100 de SANITAS. Por eso el total de DGH ($ 5.241.600) tiene
    $ 600 más que el del Excel;
  - la toracostomía: SANITAS la glosó con SO2103 y DGH la registró con SO0801;
  - el texto de DGH de las glucometrías dice «POR VALOR OBJETADO $ 4.700,00», y en el Excel
    cada renglón es de $ 2.350. Va el texto de DGH tal cual.
- Según DGH, la objeción de la 581265 se recibió el 24-11-2026. Con 15 días hábiles, el plazo
  fue el 16-12, el mismo de la 585496.

#### PENDIENTE
- En el PC, después de fusionar y del autodespliegue (`tools\autodeploy_motor_local.cmd
  YA`, sesión normal): Bandeja → HUS0000585496 → «Marcar radicada» → el GI → «El Excel
  para SANITAS». Ahí se sube el `900006037.xlsx` lleno que se entregó en el chat, y luego
  «🔎 Revisar qué va» y «Enviar a SANITAS», o «Enviar igual a SANITAS».
- Esto reemplaza el pendiente de la nota de las 15:27: la HUS581265 ya no tiene que estar
  en la Bandeja.
- Si la HUS581265 está en la Bandeja del motor, ahí queda sin radicar, porque su respuesta
  va en el Excel.

#### LO QUE SIGUE
- Que la ventana reciba el reporte de DGH: en «El Excel para SANITAS», un segundo archivo
  (el trámite de DGH de la otra factura), para que el motor la llene sin la herramienta de
  consola.
- Salud Mía 586304 y 586319, por correo, desde «Marcar radicada».

#### CHANGELOG
- `app/services/sanitas_con_la_respuesta_de_dgh.py` (nuevo): `leer_el_tramite()` y
  `llenar()`.
- `tools/llenar_excel_sanitas_con_dgh.py` (nuevo): la herramienta de consola. Guarda el
  Excel aparte, en `LLENO_CON_DGH`, y no muestra datos del paciente.
- `app/services/sanitas_desde_la_bandeja.py`:
  - `facturas_del_excel(por_contestar=True)`;
  - `armar` da por completa la factura que ya trae todas sus respuestas, aunque no esté en
    la Bandeja.
- `app/services/envio_de_la_respuesta.py`:
  - `_con_las_otras_del_excel` no agrega la que ya trae sus respuestas;
  - `_el_excel_de_la_entidad` no la pide en el correo.
- `static/v2/v2-bandeja.js`: «🔎 Revisar qué va» dice que la factura que ya trae sus
  respuestas «va en el archivo como vino» (antes diría «0 con la respuesta de la Bandeja»).
- Docs: `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (SANITAS) y `docs/DECISIONES_DEL_AUDITOR.md`
  (PN-99).
- Pruebas:
  - `tests/test_services/test_sanitas_con_la_respuesta_de_dgh.py` (17);
  - 6 nuevas en `tests/test_services/test_sanitas_dos_facturas_en_un_excel.py`. Sin el
    arreglo, fallan 4.
