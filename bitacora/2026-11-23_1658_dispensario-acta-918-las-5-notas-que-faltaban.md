### Dispensario: acta 918, las 5 notas que faltaban (23-11, noche)

**Qué pidió Yesid.** Mandó `NOTAS.xlsx` y `NOTAS-DISPENSARIO.zip`: «tengo
estas notas de dispensario para subir a la pagina hay que hacerle todo el
trabjo organizar las carpetas tipificar y demas».

**Qué llegó.**
- `NOTAS.xlsx`, hoja Hoja2: las 22 notas del acta de conciliación N° 918 del
  18-11-2026. Trae factura, observación, valor por concepto, nota interna,
  nota electrónica y VR TOTAL NOTA. En total son $33.401.492.
- `NOTAS-DISPENSARIO.zip`: los 22 PDF de esas notas, uno por nota, del
  reporte CRRPNota del DGH (`NC 277832-FRA426013.pdf`…).

**Lo que se encontró.**
- **17 de las 22 ya se habían subido esa misma tarde**, con el paquete
  `DISPENSARIO_ACTA_918`: de la 338192 a la 338198, la 338293, la 338294 y
  de la 338296 a la 338303, por $26.125.821. No se vuelven a subir.
- **5 son nuevas**, por $7.275.671. Las cinco quedaron «Confirmado» el 23-11
  y no estaban en el reporte del DGH de la tarde, ni siquiera como
  «Registrado»:

  | Nota interna | Nota electrónica | Factura | Valor |
  |---|---|---|---|
  | 277942 | NCDGH338306 | HUS0000465618 | $101.344 |
  | 277943 | NCDGH338307 | HUS0000465823 | $2.320.600 |
  | 277944 | NCDGH338308 | HUS0000465836 | $2.677.455 |
  | 277945 | NCDGH338309 | HUS0000465842 | $2.113.500 |
  | 277946 | NCDGH338310 | HUS0000466783 | $62.772 |

- Los 22 PDF cuadran con el Excel: en cada uno coinciden la nota interna, la
  nota electrónica, la factura y el valor. Las 22 son crédito, están
  «Confirmado», son del Dispensario (901541137) y nombran el acta 918.
  17 + 5 = 22, y $26.125.821 + $7.275.671 = $33.401.492, el total del Excel.
- **Lo que no cuadra: la 338308 (HUS0000465836).** La nota es por
  $2.677.455, pero sus seis conceptos, como los escribe el texto, suman
  $2.677.458. En tres el texto dice 1 peso más que la columna VALOR del
  Excel ($979.289, $601.859 y $184.410, contra $979.288, $601.858 y
  $184.409). La columna VALOR sí suma lo de la nota. Lo más probable es un
  redondeo de centavos, sin comprobar. Se sube la nota como está; si el
  SIMED la rechaza por el valor, sale RECHAZADA y se ve con Cartera.
- En la 338308 y la 338309, el PDF del DGH no nombra todos los conceptos:
  la observación se corta. Los completos están en el Excel.

**El paquete, `DISPENSARIO_ACTA_918_NUEVAS.zip`.** Se desempaca en
`D:\USUARIO CARTERA\Documents\DISPENSARIO_ACTA_918\`, la misma carpeta del
acta. Trae:
- `PDF_NC_NUEVAS\NC277942.pdf` … `NC277946.pdf`, sin cambios;
- `REPORTE_NOTAS_918_NUEVAS.xlsx`;
- `NOTAS_ACTA_918_CONTROL_22.xlsx`: las 22, cuáles ya están en el SIMED y
  cuáles van ahora;
- `LEEME_DISPENSARIO_ACTA_918_NUEVAS.txt`, con los pasos.

Sobre el reporte y las carpetas:
- **El reporte no es un export del DGH.** `NOTAS.xlsx` no tiene ninguno de
  los dos formatos que lee `notas_acta_dispensario.py`: ni el Excel del acta
  ni el CRRPNOTA. Se armó un Excel con las columnas del CRRPNOTA, copiando
  cada dato del PDF CRRPNota de su nota y cruzándolo con `NOTAS.xlsx`. Su
  hoja DE_DONDE_SALE lo dice. Con él corre `--reporte-dgh` sin tocar el
  código.
- **Las 5 van en carpetas aparte** (`PDF_NC_NUEVAS\` y `NOTAS_NUEVAS\`). El
  bot escribe `lista_notas_acta_918.csv` y `reporte_notas_acta_918.csv`: en
  la carpeta `NOTAS\` habría sobrescrito los de las 17. Los pantallazos sí
  van a la misma `EVIDENCIA\`.

**Prueba con el bot real, en la nube.** Se corrió `notas_acta_dispensario.py
--reporte-dgh` con el reporte nuevo y los 5 PDF, contra un share vacío.
- Leyó «acta 918: 5 facturas con nota confirmada, por $7.275.671».
- De cada PDF sacó la nota electrónica, la nota interna y la factura.
- Paró en SIN_NOTA_EN_SHARE, que es lo esperado sin el share.
- El CUV, el RIPS y el XML se revisan en el PC (PASO 1 del LEEME).

**Los pasos que se le dieron** (sesión normal, una línea cada uno):
1. Desempacar y armar las carpetas con `notas_acta_dispensario.py
   --reporte-dgh … --numero-acta 918 --pdfs …\PDF_NC_NUEVAS --destino
   …\NOTAS_NUEVAS`. Debe decir «LISTAS PARA SUBIR: 5 de 5 notas, por
   $7.275.671».
2. Piloto con la 338310 (HUS0000466783, $62.772). El comando revisa antes
   que el robot del PC ya tenga los arreglos de esta noche (#1254 y #1255),
   y si no, corre el autodespliegue.
3. Las otras cuatro, con la lista. La 338310 sale YA_PROCESADA porque ya se
   envió en el piloto.

**El cargue de las 5 (23-11, 17:04 a 17:07).** Yesid corrió los pasos y
pegó el final del PASO 3 (la lista de las 5, 3,5 minutos):
- **OK: 4**, de la 338306 a la 338309, cada una con «Registro completado» y
  su pantallazo en `EVIDENCIA\` (la 338309, por ejemplo,
  `HUS465842_20261123_170719.png`). La 338308, la de los 3 pesos, también
  salió OK: el SIMED no la rechazó.
- **YA_PROCESADA: 1**, la 338310 (HUS466783), que se envió en el piloto. El
  robot nuevo la confirmó antes de darla por procesada: «No aparece en la
  grilla: la recargo y filtro otra vez para confirmarlo». Es el primer caso
  real de esa parte del #1254, y dio lo que tenía que dar.
- Ninguna falla en el lote, así que la sesión nueva y la espera de la
  ventanita tarde (#1254 y #1255) todavía no tienen caso real.
- La salida del PASO 1 y la del piloto no se vieron en el chat: que las 5
  quedaron LISTAS se deduce de que el robot las encontró armadas.

#### PENDIENTE

- Contar los pantallazos del acta en `EVIDENCIA\`: tienen que ser 22, uno
  por factura (DS-19). Se le dio un comando que copia el de la 338297 si
  falta, cuenta los 22 y dice cuál no tiene.

#### LO QUE SIGUE

- Con el conteo de los pantallazos: si da 22 de 22, el acta 918 queda
  cerrada en el SIMED; si falta alguno, se captura a mano en el SIMED (DS-19).
- Lo propone Claude: que `notas_acta_dispensario.py` lea la lista de notas
  directamente de los PDF CRRPNota, sin Excel. Los PDF ya traen todo lo que
  usa del reporte: consecutivo, estado, naturaleza, valor, factura y la
  observación con el acta. Así no hace falta armar un reporte a mano cuando
  llegue otro Excel como este. Falta que Yesid diga si se hace.
- Los scripts que armaron el paquete están en el scratchpad de la sesión
  (`notas_2311c/scripts/`: `leer_pdfs.py` y `armar_918_nuevas.py`). No se
  commitean, porque llevan datos reales.
