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

**Lo que salió con los 204 lotes de verdad, en el PC de cartera** (versión H, Excel hecho
a las 3:46 p. m.; allá el programa conoce lo de Mis Radicaciones de todos los lotes):

| De los 204 lotes vacíos | |
|---|---|
| Coinciden con un solo lote que sí quedó radicado | 193 |
| Coinciden con varios | 11 |
| No coinciden con ninguno | 0 |

- **Los 193:** 146 quedaron radicados el mismo día (la mitad, a menos de 9 minutos) y 47
  entre 1 y 5 días después. Ninguno antes. Son 126 lotes radicados distintos: el mismo
  cargue se subió varias veces. Por ejemplo, 21 facturas por $ 9.173.925 se subieron 11
  veces el 13-11-2025 y quedaron radicadas el 18-11-2025 en el lote 90188.
- **Los 11 con varios** son lotes de una sola factura de precio fijo ($ 106.697,
  $ 254.500, $ 12.168.807). El lote más cercano es del mismo día o del siguiente.
- **Ese Excel es el archivo final que pidió Yesid:** 7.671 certificados, 77.785 facturas
  radicadas por $ 339.421.754.551,25, ninguno en REVISAR, y los 204 vacíos cruzados.

**Una cuenta que se dio mal y se corrigió.** Antes de que Yesid corriera la versión H, el
cruce se corrió aquí con su Excel de las 2:45 p. m., que solo trae lo de Mis Radicaciones
de los 229 lotes sin facturas radicadas. Así dio 169, 11 y 24, y se le dijo que 24 lotes
(11 cargues, $ 2.247.983.356) no coincidían con ninguno y que «el total había cambiado
entre un cargue y otro». No era eso: en el PC esos 24 coinciden con un solo lote. Lo que
pasa está en el punto siguiente.

**Los dos totales de un lote (hallazgo, sin explicar).** El «Total Facturado» de Mis
Radicaciones y lo que suma el certificado de un mismo lote no siempre son iguales:
- **En 11 lotes radicados el certificado suma $ 2.284.634.593 y el «Total Facturado» es
  $ 2.247.983.356.** Son $ 36.651.237 de diferencia neta: en 9 lotes el certificado suma
  de más ($ 36.753.737) y en 2 de menos ($ 102.500). Son los lotes 96026, 121254, 121474,
  136629, 139621, 205937, 206110, 210147, 298598, 616485 y 622462.
- **De 340 facturas que salen como NO RADICADAS en un lote y como radicadas en otro, 12
  traen otro valor:** en 10 el valor radicado es mayor (entre 0,95 % y 7,75 %) y en 2,
  un poco menor.
- Cuántos lotes más tienen esa diferencia no se sabe todavía: esos 11 son solo los que
  coincidieron con un lote vacío. La versión I lo dice de todos los lotes.
- Por qué pasa, no lo dice el portal. Es para preguntarle a NUEVA EPS.

**El examen del cruce, donde sí hay respuesta.** Hay 25 lotes que traen todas sus
facturas como NO RADICADAS. De esos se saben las facturas, así que se sabe dónde
quedaron de verdad:
- **23 son el cargue completo de otro lote que sí quedó radicado** ese mismo día (por
  ejemplo, las 24 del lote 23897 son las 24 que radicó el 23852).
- Los otros 2 se subieron el 2 de diciembre de 2026, a las 7:33 y a las 8:22 a. m.
  (lotes 718245 y 718393): sus 39 facturas, por $ 9.392.711, no están radicadas en ningún
  lote de los que se bajaron el 3 de diciembre. Puede que se hayan vuelto a subir después.
- **Sin lo de Mis Radicaciones de los lotes radicados** (como se corrió aquí), el cruce
  halló el lote correcto en 20, no se equivocó en ninguno y en 3 no halló nada, por los
  dos totales. Con esos datos, en el PC, falta verlo: la versión I lo calcula sola en
  cada corrida y lo escribe en el Excel.
- **Las 43 facturas «no radicadas» que no están radicadas en ningún lote**
  ($ 24.123.605) son esas 39 y 4 más, de los lotes 250151, 256458, 668465 y 718562
  ($ 14.730.894).

**Qué se hizo (versiones 03-12-2026-G, H e I del consolidado; el robot sigue en la F).**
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
- **(Versión H) La pista para los que no coinciden con ninguno:** los lotes radicados a
  menos de 24 horas con la misma cantidad de facturas y un total que no se aleja más de
  10 %. Es solo una pista, y así lo dice el Excel: en el examen señaló el lote correcto en
  los 3 que faltaban, pero también señaló uno equivocado en 1 de los 2 que no estaban
  radicados. Se intentó sin el tope del total y traía lotes de la mitad o del doble del
  valor.
- **(Versión H) De los lotes con facturas «no radicadas»,** la hoja SIN FACTURAS
  RADICADAS dice cuántas quedaron radicadas en otro lote y en cuál. Va por el número de la
  factura. La pantalla dice cuántas no están radicadas en ninguno y cuánto suman.
- **(Versión H) El lote con todas no radicadas que tiene las dos cifras de un vacío**
  sale en el cruce, con el lote donde quedaron sus facturas: ahí sí se ve cuáles eran.
- **(Versión I) Lo que Mis Radicaciones dice del lote que coincide** va en el cruce, al
  lado de lo que radicó. Sin eso, 24 renglones decían «coincide» con otro total y no se
  podía comprobar por qué.
- **(Versión I) RESUMEN POR LOTE compara cada lote con Mis Radicaciones:** cuánto suma el
  certificado (radicadas y no radicadas) de más o de menos que el «Total Facturado». La
  pantalla y el LEEME dicen en cuántos lotes no cuadra y por cuánto.
- **(Versión I) El cruce se examina solo en cada corrida,** con los lotes de los que sí se
  saben las facturas, y el Excel dice cómo le fue. Así el dato no queda escrito a mano con
  una fecha vieja, que fue lo que pasó con la versión H.
- **(Versión I) Los textos del LEEME y de la guía** quedan con lo que se supo en el PC.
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
- Comprobado en el PC, con todos los datos: los 204 lotes vacíos coinciden (193 y 11).
- Comprobado: en 10 de los 11 cargues que aquí no coincidían, el lote correcto era el
  primero de la pista; en 1, el segundo. Y en el examen la pista señaló un lote en 1 de
  los 2 que no estaban radicados en ninguno. Por eso se queda en pista.
- Las pruebas del robot y del consolidado pasan: 203 sin navegador. El código se dañó a
  propósito de 48 formas y las pruebas las notaron todas.
- La batería completa dio VERDE sobre la versión H (a338f15d): 36.808 pruebas pasaron,
  218 se saltaron y ninguna falló, en 13 min 06 s.
- **Sin comprobar: por qué el certificado suma distinto del «Total Facturado»,** y en
  cuántos lotes pasa en total.
- Sin comprobar: cómo le va al examen del cruce en el PC con la versión I.
- Sin comprobar: qué baja el «registro de información transaccional» en un lote vacío.
- Se midió y se descartó un segundo escalón sin tope de horas (misma cantidad, mismo día,
  total parecido): entre lotes radicados distintos pasa por casualidad en 12 a 39 de cada
  100 lotes de 10 facturas o más.

**La versión I, corrida en el PC (Excel de las 4:09 p. m.; lo subió Yesid y se revisó
hoja por hoja).** Es el archivo final:
- 7.671 certificados, 77.785 facturas radicadas por $ 339.421.754.551,25. Ningún
  radicado ni ninguna factura se repite, todos los lotes cuadran y REVISAR está vacía.
- **El examen del cruce, con todos los datos: de 25 lotes, halló el lote correcto en 23,
  no se equivocó en ninguno y no dejó ninguno sin hallar.** Los otros 2 son los del 2 de
  diciembre, que no están radicados en ningún lote.
- **Los dos totales, en todos los lotes: de 7.464 comparados, en 238 el certificado no
  suma el «Total Facturado» de Mis Radicaciones.** En 172 suma de más ($ 896.985.671,25)
  y en 66 de menos ($ 17.213.575,00). En los 238 la cantidad de facturas es la misma.
  - Los de más son casi todos de octubre de 2025 a mayo de 2026 (166 de 172), y la
    diferencia va casi siempre del 1 % al 5 % del total (102 lotes). El mayor es el lote
    316682: el certificado suma $ 566.996.917 y Mis Radicaciones dice $ 539.856.551.
  - Los de menos son casi todos de pesos o centavos (57 de 66 no llegan al 0,1 %). El
    mayor es el lote 523266: $ 32.796.928 contra $ 45.080.460.
  - Por qué pasa, no lo dice el portal. Están en RESUMEN POR LOTE, columna «LO DEL
    CERTIFICADO MENOS EL TOTAL FACTURADO».
- Yesid subió además un archivo `…03122026.13512.tmp.xlsx`: es el mismo Excel a medio
  escribir (solo trae las dos primeras hojas), de una corrida que no había terminado o que
  se cortó. No sirve y se puede borrar.
- La batería completa dio VERDE sobre la versión I (96806554): 36.822 pruebas pasaron,
  218 se saltaron y ninguna falló, en 13 min 39 s. Yesid fusionó el PR #1406 cuando la
  batería iba en 33 %; el veredicto llegó después.

**Lo que dijo Yesid al final del día (03-12-2026):** «rapido que llevo ya todo el dia en
esto llevo puros zip con todo el abcedario y aun no tenemos a el archivo final». Tenía
razón: se le mandaron los ZIP G y H en menos de una hora, y los comandos iban en mensajes
intermedios que no le llegaban. El archivo final ya lo tenía (el de la versión H). La
versión I no se le mandó en ZIP: va en el PR y llega sola al PC al fusionarlo.

#### PENDIENTE

- El PR #1406 ya está fusionado y la versión I ya corrió en el PC. El consolidado se
  corre desde el motor, sin ZIP:
  `venv\Scripts\python.exe tools\consolidar_certificados_nueva_eps.py`.
- **Para que decida Yesid (P-304):**
  - las 43 facturas «no radicadas» que no están en ningún lote ($ 24.123.605): las 39
    de los lotes 718245 y 718393, del 2 de diciembre, y 4 sueltas;
  - los 238 lotes donde el certificado no suma el «Total Facturado» ($ 896.985.671,25
    de más en 172 y $ 17.213.575,00 de menos en 66): es para preguntarle a NUEVA EPS;
  - si quiere la liquidación (lo aprobado y lo glosado por factura) de todos los lotes:
    son 7.671 descargas más, horas de robot por cuenta. No se hace sin su orden.
- Sigue pendiente la carpeta `MAPA_RESUMEN_NUEVA_EPS.zip` (ya armada en Descargas), para
  que el robot reconozca los campos de la pestaña «Lote».

#### LO QUE SIGUE

- Lo que decida Yesid sobre las 43 facturas sin radicar y los 238 lotes de los dos
  totales (P-304).
- **Una regla para los próximos trabajos, sacada de este día:** los comandos para el PC
  van en el mensaje final, nunca solo en uno intermedio; y no se manda un ZIP por cada
  mejora: se junta lo que falte y se entrega una sola vez, o por el PR.

#### CHANGELOG

- `tools/consolidar_certificados_nueva_eps.py` (versión 03-12-2026-I; el lector de los
  PDF sigue en la D, no se relee nada):
  - `Consolidado.diferencia_con_lo_facturado` y `examen_del_cruce`; `Examen`;
    `lineas_del_examen` y `lineas_de_los_dos_totales`; las columnas de Mis Radicaciones
    en RESUMEN POR LOTE y en CRUCE DE LOTES VACÍOS;
  - `Consolidado.donde_quedaron`, `sin_radicar_por_cargue`, `_los_que_radicaron` y
    `_radicados_por_cantidad`; la pista (`SEGUNDOS_DE_LA_PISTA`, `MARGEN_DE_LA_PISTA`,
    `MAX_PISTAS`, `_las_pistas`, `_cuanto_mas`); `lineas_de_no_radicadas`;
  - `clave_de_cargue`, `Consolidado.lotes_por_cargue` y `Consolidado.cruce_de_vacios`;
  - `LoteQueCoincide`, `CruceDelVacio` y las cuatro salidas del cruce (`CRUCE_UNO`,
    `CRUCE_VARIOS`, `CRUCE_NINGUNO`, `CRUCE_SIN_DATOS`);
  - `_hojas_del_cruce`: las hojas CRUCE DE LOTES VACÍOS y FACTURAS DEL CRUCE;
  - `Cifras` con las cuentas del cruce; `lineas_del_cruce` para el LEEME y la pantalla;
  - `_lo_del_resumen`: la frase del «Resumen» cuando viene sin facturas.
- `tools/LEEME_certificados_nueva_eps.txt`: lo que se vio el 03-12 en el portal y la
  sección «EL CRUCE DE LOS LOTES VACÍOS».
- `tests/test_tools/test_certificados_nueva_eps.py`: `TestLaClaveDeUnCargue`,
  `TestElCruceDeLosLotesVacios` (con el caso real del 23866),
  `TestLasNoRadicadasDeUnLote` (el 23897), `TestLaPistaDeUnLoteVacioSinLoteIgual` (los
  casos reales del 121299, el 622479 y la pista falsa del 718393),
  `TestElLoteDeNoRadicadasConLasCifrasDelVacio`, `TestLosDosTotalesDeUnLote` (el 121254
  como salió en el PC), `TestElExamenDelCruce` y `TestElExcelConElCruceDeLosVacios`.
