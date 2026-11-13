### ADRES 31112: los 37 detallados sin lo aceptado y en PDF (13-11)

Yesid subió el Excel del motor del paquete **31112**, sacado ese mismo día a
las 11:02 (`RTA_GLOSA_ADRES_PAQ_31112_13-11-2026.xlsx`, AD-07). Pidió quitarle
lo aceptado a los 37 detallados del 12-11 y después pasarlos a PDF. Dijo además:
«en ese excel abran unas que salgan en (proceso) pero de esas van a quedar
igual ya que no se va aceptar nada».

**Se entregó** `DETALLADOS_SIN_ACEPTADO_ADRES_31112_13-11-2026.zip`:
- `DETALLADOS_31112_SIN_ACEPTADO\`: 37 Excel;
- `DETALLADOS_31112_PDF\`: 37 PDF, 57 páginas en hoja carta;
- `DETALLADOS_31112_DESCUENTOS.csv`: la bitácora del descuento;
- `CUADRE_SIN_ACEPTADO_31112.xlsx`: factura por factura, con la hoja REVISAR;
- el LEEME.

Los nombres de las carpetas son los mismos que deja el bot de doble clic.

**Las cifras.**
- Los 37 detallados del 12-11 valían $261.809.069.
- En las 31 facturas CERRADAS se aceptaron **$8.525.745**.
- Se sigue reclamando **$253.283.324**.
- 13 facturas tienen descuento, y todas cuadran con lo aceptado.
- 18 facturas cerradas no tienen nada aceptado: quedan iguales, byte a byte.
- 6 facturas siguen EN PROCESO (HUS462496, 462678, 463426, 465452, 465872 y
  468782). Quedan iguales por orden de Yesid, aunque en la página tienen
  **$782.563** marcados SE ACEPTA.

Comprobado sobre los archivos que salieron:
- cada subtotal se explica con sus renglones, y el total de la orden es igual;
- el total en letras sigue vacío;
- cada PDF trae su factura, el título y el subtotal impreso.

**Un valor mal tecleado en la página.** En la **HUS466438** (EQUIPO DE BOMBA
DE INFUSIÓN) el gestor puso «138.829» con punto. El sistema lo
leyó $138,83, y la RTA GLOSA COMPLETA dice «POR VALOR $139». El ADRES reconoce
$629.471 de $768.300, así que la diferencia es $138.829. Se le preguntó a Yesid
y escogió **$138.829**: el renglón queda en $629.471 y la factura en $999.871.
**En la página hay que corregirlo** antes de sacar las respuestas y el trámite.

**Lo que se le arregló al bot** (`tools/descontar_aceptado_detallado.py`). Son
dos cruces que daban mal en este paquete:
1. **El laboratorio arterial (HUS463165).** El ADRES reclama el sodio
   (`19891`, $40.500) y el sodio arterial (`19891G`, $41.900) con el mismo
   código, y glosó el arterial por mayor valor. El cruce por código se iba al
   sodio normal, que ya vale la tarifa, y lo daba por «ya descontado». Así, los
   **$5.300** de sodio, potasio, cloruro y calcio no salían de ninguna parte.
   Ahora salen del renglón que trae el valor reclamado (`codigo-variante`).
2. **La cirugía que nombra el ADRES (HUS462534).** Una rizotomía y dos bloqueos
   simpáticos son del grupo 12, con los mismos honorarios, sala y materiales.
   Lo aceptado ($1.744.100) era de uno de los bloqueos, como dice la anotación
   («… - 1503 - BLOQUEOS SIMPÁTICOS POR REGIONES»). Pero el bot se lo quitaba a
   la rizotomía. El total daba igual y el documento no. Ahora el bot lee la
   anotación (`procedimiento-de-la-anotacion`).

En los dos casos, si hay dos candidatos, no se adivina.

**Y al de los PDF** (`tools/excel_a_pdf.py`). En la nube, LibreOffice arrancaba
en inglés y los pesos salían «$ 999,871.00». Ahora, fuera de Windows, arranca
en español de Colombia: «$ 999.871,00», como el Excel del PC. Los PDF del 31068,
que también se hicieron con LibreOffice en la nube, pudieron salir así; no se
comprobó.

#### PENDIENTE

- HUS466438: corregir en la página el valor aceptado de la bomba de infusión, de
  «138.829» a $138.829. Si no, la respuesta y el trámite dicen $139.
- Las 6 facturas EN PROCESO: si al cerrarlas se acepta algo, hay que volver a
  sacar su detallado y su PDF.
- HUS466438: el hemograma 19304 sigue «3 x $34.300 = $200», como desde el 12-11.

#### LO QUE SIGUE

- Las respuestas por factura (AD-17), los folios (AD-18,
  `UNIR_SOPORTES_ADRES.cmd`), el trámite en DGH y la radicación del 31112.
- La causa del «138.829» —la página de Glosas ADRES leía la casilla con
  `parseFloat`— se arregló en el mismo chat, a pedido de Yesid. Está en
  `bitacora/2026-11-13_1148_glosas-adres-el-valor-aceptado-con-punto-de-miles.md`.

#### CHANGELOG

- `tools/descontar_aceptado_detallado.py`:
  - lee la anotación del ADRES (columna P de la macro, `COL_DESC_ANOTACION`);
  - funciones nuevas `es_variante()` y `preferir_la_variante_con_su_valor()`
    para el código con letra al final (`19891G`);
  - funciones nuevas `procedimiento_de_la_anotacion()` y
    `preferir_el_procedimiento_de_la_anotacion()` para la cirugía que nombra el
    ADRES;
  - las dos corren en `procesar_archivo()`, justo después de `emparejar()`.
- `tools/excel_a_pdf.py`: `entorno_para_libreoffice()`. Fuera de Windows abre
  LibreOffice con `LANG` y `LC_ALL` en `es_CO.UTF-8`.
- Pruebas:
  - `TestElLaboratorioArterial` (9) y `TestLaCirugiaQueNombraElADRES` (8), en
    `tests/test_tools/test_descontar_aceptado_detallado.py`;
  - `TestLosPesosComoEnColombia` (3), en `tests/test_tools/test_dividir_y_pdf.py`.
  - Sin el arreglo, fallan.
- `tools/README_descontar_aceptado_detallado.md` (sección del 31112) y
  `tools/README_por_factura_y_pdf.md` (los pesos de Colombia).
- `docs/DECISIONES_DEL_AUDITOR.md`: lo de las facturas EN PROCESO, en AD-07.
