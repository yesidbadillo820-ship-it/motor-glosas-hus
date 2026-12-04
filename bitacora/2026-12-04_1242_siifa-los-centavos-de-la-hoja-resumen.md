### SIIFA: los centavos de la hoja RESUMEN (04-12)

**04-12-2026.** Es uno de los puntos de la parte 7 del plan de trabajo del 04-12 («Lo que
hace Claude»), del frente de SIIFA. Lo hizo el chat del motor, porque Yesid pidió
«ejecuta todo lo del plan de trabajo» y este arreglo no necesita el portal.

**Qué pasaba.** El 25-11 el chat de SIIFA vio que la hoja RESUMEN del informe de
seguimientos daba $464.549.746 para las glosas del ISABU, y la suma exacta era
$464.549.784: $38 menos. Había 89 glosas con centavos.

**Por qué.** La suma (`valor_total`, en `tools/siifa_novedades.py`) recortaba cada renglón
a pesos enteros antes de sumar. El recorte lo hace `a_entero`, que recorta a propósito
para los archivos que se suben al ERP, y que usan también los bots de OBJECIONES.

**Qué se hizo.** `a_entero` no se tocó. En la suma de SIIFA, cada renglón entra con sus
centavos y solo el total se recorta a pesos. Las devoluciones se siguen contando una vez
por factura. La misma suma sirve a la hoja RESUMEN del informe de seguimientos, al
informe de novedades y al informe del cargue.

**Cómo se probó:**

- 3 pruebas nuevas, con datos inventados: cuatro renglones de $1.000,50 dan $4.002 (antes,
  $4.000); el valor como texto con coma decimal; el total que se recorta y no se redondea;
  y las devoluciones con centavos.
- Sin el arreglo, las 3 fallan. Con el arreglo pasan las 52 de los tres informes.
- **Sin comprobar:** con un informe real de SIIFA. El del ISABU lo tiene el chat de SIIFA:
  al volver a correr su informe, las glosas deben dar $464.549.784 o un peso menos, según
  los centavos del total.

#### PENDIENTE
- Que el chat de SIIFA lo compruebe con el informe del ISABU.
- La batería completa de esta rama: corre con el siguiente cambio de código (una rama de
  solo este arreglo no lleva PR propio).
- Del mismo punto del plan sigue sin hacer: que el informe no vuelva a bajar lo ya bajado
  y que se pueda retomar. Ese sí necesita el portal.

#### LO QUE SIGUE
- Sumarlo al próximo lote de este chat.

#### CHANGELOG
- `tools/siifa_novedades.py`: `valor_total` suma con `a_numero`, en decimales exactos, y
  recorta solo el total.
- Pruebas: `tests/test_tools/test_siifa_novedades.py` y
  `tests/test_tools/test_siifa_reporte_seguimientos.py`.
