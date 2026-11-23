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

#### PENDIENTE

- Que Yesid desempaque el paquete y guarde `ACTA_918.xlsx`.
- Que corra el paso 3 (`notas_acta_dispensario.py`) y pegue la salida.
- Después, el piloto (338198 o la que sugiera el bot) y el resto con la
  lista. Nunca `--todas` (DS-23).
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
