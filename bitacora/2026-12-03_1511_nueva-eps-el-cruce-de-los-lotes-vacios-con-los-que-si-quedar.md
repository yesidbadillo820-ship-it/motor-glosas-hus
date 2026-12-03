### NUEVA EPS: el cruce de los lotes vacíos con los que sí quedaron radicados (03-12)

**De dónde salió.** Yesid subió dos archivos que bajó del menú «Acciones» del «Resumen»
del lote 657906: `Liquidacion_657906.xlsx` y
`registro_informacion_transaccional_657906.xlsx`. Ese lote es normal (18 facturas
radicadas), no uno vacío, así que sirvieron para conocer el formato:

- **Registro de información transaccional:** una fila por factura. Trae el número de
  radicación, el código del servicio, la factura, la fecha de emisión, la fecha de
  presentación, el valor de la factura y el «Valor glosa inicial».
- **Liquidación:** una fila por factura, con lo que NUEVA EPS aprobó y lo que glosó. En
  ese lote: $ 6.516.200 facturados, $ 3.915.612 glosados y $ 2.600.588 aprobados; 16
  facturas «Aprobado Parcial», 1 «Aprobado» y 1 «No Aprobado».
- **El consolidado quedó comprobado contra el portal:** las 18 facturas del registro son
  las mismas 18 que se habían leído del certificado, con el mismo radicado y el mismo
  valor.

Tres cosas que no cuadran en esos archivos, tal cual los entrega el portal:
- el registro trae al hospital como «entidad responsable del pago», y «NI» donde va el NIT;
- el «Valor glosa inicial» solo viene en la primera factura ($ 254.500), que en la
  liquidación sale «Aprobado» y sin glosa;
- la «fecha de presentación» del registro (20, 21 y 28 de octubre de 2026) es anterior
  a la fecha de radicación del certificado (5 de noviembre).

**La pista.** Mis Radicaciones dice del lote vacío 23866: 8/10/2025 3:04 p. m., 24
facturas y $ 6.840.642. El lote 23852 quedó radicado ese mismo día a las 3:18 p. m., con
24 facturas y $ 6.840.642. Lo más probable es que sea el mismo cargue subido dos veces: el
portal no radica dos veces la misma factura (de 77.785 facturas radicadas, ninguna sale
en dos lotes), y el segundo cargue queda vacío. No es una certeza: el portal no lo dice.

**Qué se hizo (versión 03-12-2026-G del consolidado; el robot sigue en la F).**
- **El consolidado cruza cada lote vacío con los lotes que sí quedaron radicados.** Busca
  el que tiene la misma cantidad de facturas y el mismo total que Mis Radicaciones dice
  del lote vacío. No entra al portal: usa lo que el robot ya anotó al listar los lotes.
- **Hoja CRUCE DE LOTES VACÍOS**, un renglón por lote vacío: cuántos lotes radicados
  coinciden, cuál es el más cercano en fecha, cuándo quedó radicado, a cuántos días, y
  cuánto radicó. También dice qué otros lotes vacíos tienen esas mismas dos cifras, que
  son el mismo cargue subido varias veces. En amarillo, los que no coinciden con un solo
  lote.
- **Hoja FACTURAS DEL CRUCE**: las facturas del lote que coincide, con su radicado y su
  valor. Solo cuando coincide un lote: si coinciden varios, no se sabe cuál es.
- **El Excel y la pantalla dicen cuántos coinciden** con un lote, con varios y con
  ninguno, y de los que no coinciden con ninguno, cuántos cargues distintos son y cuánto
  dicen.
- **Un arreglo de redacción:** cuando el «Resumen» de los vacíos viene sin facturas, la
  pantalla ya no dice «Traían 0 facturas: 0 radicadas en otro lote y 0 sin radicar», que
  sonaba a buena noticia. Dice que ninguno trae facturas y que esa pestaña solo lista lo
  radicado.

**Qué tan confiable es la coincidencia** (medido con los 7.442 lotes radicados del Excel
que subió Yesid el 03-12):
- 95 de cada 100 lotes radicados tienen una cantidad y un total que ningún otro lote
  tiene. Con 5 facturas o más, casi todos (99 o 100 de cada 100).
- Entre los lotes de una sola factura son 72 de cada 100: una consulta del mismo precio
  da el mismo total. La más repetida, una factura de $ 117.300, está en 33 lotes.
- De los 204 vacíos, 24 dicen una sola factura. Ahí la coincidencia vale menos.

**Qué quedó comprobado y qué no.**
- Comprobado: el cruce encuentra el caso real. Con los 7.671 lotes del Excel de Yesid y
  lo de Mis Radicaciones del 23866, dice «coincide un solo lote radicado», el 23852,
  el mismo día, con sus 24 facturas.
- Las pruebas del robot y del consolidado pasan: 173 (26 más necesitan un navegador y se
  corren aparte). El cruce se dañó a propósito de 14 formas y las pruebas notaron las 14.
- Sin comprobar: cuántos de los 204 coinciden. De Mis Radicaciones aquí solo se conoce
  el lote 23866; los otros 203 están en el PC. Se sabrá cuando Yesid corra el consolidado.
- Sin comprobar: qué baja el «registro de información transaccional» en un lote vacío.

#### PENDIENTE

- **En el PC:** desempacar `ROBOT_CERTIFICADOS_NUEVA_EPS_G.zip` y correr el consolidado
  (1 a 2 minutos, sin entrar al portal). Mandar los dos renglones del cruce.
- **Con lo que salga:** mirar cuántos coinciden y a cuántos días. Si muchos quedan en
  «varios» o en «ninguno», ver qué más se puede cruzar (por ejemplo, contra los lotes que
  traen todas sus facturas como NO RADICADAS).
- Sigue pendiente la carpeta `MAPA_RESUMEN_NUEVA_EPS.zip` (ya armada en Descargas), para
  que el robot reconozca los campos de la pestaña «Lote».
- **Para que decida Yesid:** la liquidación trae, por factura, lo aprobado y lo glosado.
  El robot podría bajarla de todos los lotes, pero son 7.671 descargas más: horas de
  robot por cuenta. No se hace sin su orden.

#### LO QUE SIGUE

- Leer el resultado del cruce con los 204 lotes y ajustar lo que haga falta.
- Los lotes vacíos que no coincidan con ninguno: de esos no hay cómo saber aquí qué
  facturas eran. Se revisa con lo que el hospital subió ese día o se le pregunta a
  NUEVA EPS (P-304).

#### CHANGELOG

- `tools/consolidar_certificados_nueva_eps.py` (versión 03-12-2026-G; el lector de los
  PDF sigue en la D, no se relee nada):
  - `clave_de_cargue`, `Consolidado.lotes_por_cargue` y `Consolidado.cruce_de_vacios`;
  - `LoteQueCoincide`, `CruceDelVacio` y las cuatro salidas del cruce (`CRUCE_UNO`,
    `CRUCE_VARIOS`, `CRUCE_NINGUNO`, `CRUCE_SIN_DATOS`);
  - `_hojas_del_cruce`: las hojas CRUCE DE LOTES VACÍOS y FACTURAS DEL CRUCE;
  - `Cifras` con las cuentas del cruce; `lineas_del_cruce` para el LEEME y la pantalla;
  - `_lo_del_resumen`: la frase del «Resumen» cuando viene sin facturas.
- `tools/LEEME_certificados_nueva_eps.txt`: lo que se vio el 03-12 en el portal y la
  sección «EL CRUCE DE LOS LOTES VACÍOS».
- `tests/test_tools/test_certificados_nueva_eps.py`: `TestLaClaveDeUnCargue`,
  `TestElCruceDeLosLotesVacios` (con el caso real del 23866) y
  `TestElExcelConElCruceDeLosVacios`.
