### pago 1863 regional 5 a excel (03-12)

Yesid subió el PDF del **pago 1863** de la Regional de Aseguramiento en Salud
No. 5 (NIT 804012688) al HUS: fecha del pago 13/11/2026, periodo 202611, 11
páginas, por $1.351.954.811. Pidió pasar a Excel dos tablas: «Facturas
Relacionadas» en una hoja y «Resumen Ordenes de Pago - Retenciones» en otra.

Se le entregó en el chat `PAGO_1863_FACTURAS_Y_RETENCIONES.xlsx`. No está en el
repositorio porque son datos reales.

- **Hoja «Facturas Relacionadas»** (páginas 2 a 7 del PDF): 354 facturas en el
  orden del PDF, con N.º, prefijo, número, fecha, valor y página.
  - HUS: 347 facturas por $1.371.879.011.
  - LEVANTADO: 7 facturas por $18.339.800.
  - Total: $1.390.218.811.
- **Hoja «Resumen OP - Retenciones»** (páginas 7 y 8): 29 renglones.
  - 21 BASE, una por cada orden de pago, que suman $1.390.218.811.
  - 8 «GLOSAS F.E.», de clase OTROS DESCUENTOS, que suman $38.264.000.
  - Reintegros: $0.

Todo cuadra con el PDF, y cada cuadre queda escrito con fórmulas en el Excel:

- La suma de las facturas da lo mismo que el total de Bases.
- Los totales del resumen dan lo mismo que el renglón de totales de la página 8.
- Bases menos Descuentos da $1.351.954.811, el valor del pago escrito en letras
  en la página 2.
- Los 21 renglones BASE son las 21 órdenes de pago que listan las páginas 1 y 2.

Lo que llamó la atención, visto pero sin comprobar: las 7 facturas LEVANTADO
cuadran en valor con 4 órdenes BASE.

| Orden BASE | Facturas LEVANTADO |
|---:|---|
| 9.613.000 | 569131, 570624, 570830 y 569593 |
| 7.708.200 | 572759 |
| 617.100 | 566017 |
| 401.500 | 563918 |

Además, dos descuentos «GLOSAS F.E.» tienen justo esos valores: 7.708.200 y
9.613.000. Puede ser la misma glosa descontada y levantada en el mismo pago. Se le
dijo así a Yesid, como algo que no está comprobado.

#### PENDIENTE

- Nada de lo que se pidió.

#### LO QUE SIGUE

- Si Yesid lo pide: confirmar en DGH o en la cartera si los dos descuentos
  «GLOSAS F.E.» (7.708.200 y 9.613.000) son de las mismas facturas que salen
  como LEVANTADO.

#### CHANGELOG

- Sin cambios de código en el repositorio. Las tablas se sacaron con dos scripts
  de un solo uso que quedaron en el chat, no en el repositorio.
  - `extraer.py` lee el PDF con pymupdf, palabra por palabra. Arma cada renglón
    por su altura en la hoja y cada columna por su posición, porque el texto
    plano del PDF sale columna por columna.
  - `armar_excel.py` arma el libro con openpyxl. Los cuadres se recalcularon con
    LibreOffice y quedaron con 0 errores.
