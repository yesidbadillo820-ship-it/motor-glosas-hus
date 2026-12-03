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

**Lo que salió con los 204 lotes de verdad** (Excel de las 2:45 p. m. que subió Yesid;
trae lo que Mis Radicaciones dice de cada lote vacío):

| De los 204 lotes vacíos | |
|---|---|
| Coinciden con un solo lote que sí quedó radicado | 169 |
| Coinciden con varios | 11 |
| No coinciden con ninguno | 24 |

- **Los 169:** 122 quedaron radicados el mismo día (la mitad, a menos de 8 minutos) y 47
  entre 1 y 5 días después. Ninguno antes. Son 115 lotes radicados distintos: el mismo
  cargue se subió varias veces. Por ejemplo, 21 facturas por $ 9.173.925 se subieron 11
  veces el 13-11-2025 y quedaron radicadas el 18-11-2025 en el lote 90188.
- **Los 11 con varios** son lotes de una sola factura de precio fijo ($ 106.697,
  $ 254.500, $ 12.168.807). En todos, el lote más cercano es del mismo día o del siguiente.
- **Los 24 sin coincidencia** son 11 cargues: 75 facturas por $ 2.247.983.356. En los 11
  hay un lote radicado ese mismo día, entre 5 y 46 minutos después, con la misma cantidad
  de facturas y un total entre $ 1.861 y 5,53 % distinto. Parece el mismo cargue con un
  valor corregido. **No está comprobado**, salvo uno: los lotes 121299 y 121332 son las 9
  facturas que radicó el 121254 (se sabe por el lote 121277, que las lista).

**El examen del cruce, donde sí hay respuesta.** Hay 25 lotes que traen todas sus
facturas como NO RADICADAS. De esos se saben las facturas, así que se sabe dónde
quedaron de verdad:
- **23 son el cargue completo de otro lote que sí quedó radicado** ese mismo día (por
  ejemplo, las 24 del lote 23897 son las 24 que radicó el 23852).
- Los otros 2 se subieron el 2 de diciembre de 2026, a las 7:33 y a las 8:22 a. m.
  (lotes 718245 y 718393): sus 39 facturas, por $ 9.392.711, no están radicadas en ningún
  lote de los que se bajaron el 3 de diciembre. Puede que se hayan vuelto a subir después.
- **El cruce por cantidad y total, sin mirar las facturas, halló el lote correcto en 20,
  no se equivocó en ninguno y en 3 no halló nada**, porque el total había cambiado entre
  un cargue y otro (la misma factura con otro valor: 2,00 % y 7,75 % de diferencia).
- **Las 43 facturas «no radicadas» que no están radicadas en ningún lote**
  ($ 24.123.605) son esas 39 y 4 más, de los lotes 250151, 256458, 668465 y 718562
  ($ 14.730.894).

**Qué se hizo (versiones 03-12-2026-G y H del consolidado; el robot sigue en la F).**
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
- Comprobado con los datos de verdad: el cruce se corrió sobre los 7.671 lotes y se
  examinó en los 25 lotes donde se conocen las facturas (arriba).
- Las pruebas del robot y del consolidado pasan: 189 sin navegador y, con Chromium, las
  50 que arman el consolidado. El código se dañó a propósito de 30 formas y las pruebas
  notaron las 30.
- La batería completa dio VERDE sobre la versión G (8c89b9cb, ya unida con lo último de
  la rama base): 36.792 pruebas pasaron, 218 se saltaron y ninguna falló, en 13 min 18 s.
- **Sin comprobar: los 24 lotes de la pista.** Que sea el mismo cargue con el valor
  corregido es lo que parece, no lo que se sabe. Se comprueba con las facturas que el
  hospital subió esos días.
- Sin comprobar: las cifras en el PC. Aquí el cruce no conocía lo de Mis Radicaciones de
  los lotes normales (el Excel solo lo trae para los 229 sin facturas radicadas); en el
  PC sí, y pueden variar en uno o dos lotes.
- Sin comprobar: qué baja el «registro de información transaccional» en un lote vacío.
- Se midió y se descartó un segundo escalón sin tope de horas (misma cantidad, mismo día,
  total parecido): entre lotes radicados distintos pasa por casualidad en 12 a 39 de cada
  100 lotes de 10 facturas o más. Por eso la pista se queda en pista.

#### PENDIENTE

- **En el PC:** desempacar `ROBOT_CERTIFICADOS_NUEVA_EPS_H.zip` y correr el consolidado
  (1 a 2 minutos, sin entrar al portal). Yesid ya tiene el ZIP y los comandos. El Excel
  que subió a las 3:18 p. m. era todavía el de la versión F.
- **Para que decida Yesid (P-304):**
  - los 24 lotes vacíos sin lote igual (11 cargues, $ 2.247.983.356): comprobar la pista
    con las facturas que el hospital subió esos días;
  - los lotes 718245 y 718393 (39 facturas, $ 9.392.711), que no están radicados en
    ningún lote, y las otras 4 facturas sueltas ($ 14.730.894).
- Sigue pendiente la carpeta `MAPA_RESUMEN_NUEVA_EPS.zip` (ya armada en Descargas), para
  que el robot reconozca los campos de la pestaña «Lote».
- **Para que decida Yesid:** la liquidación trae, por factura, lo aprobado y lo glosado.
  El robot podría bajarla de todos los lotes, pero son 7.671 descargas más: horas de
  robot por cuenta. No se hace sin su orden.

#### LO QUE SIGUE

- Revisar el Excel de la versión H cuando Yesid lo suba: que las cifras del PC sean las
  de aquí (169, 11 y 24) o decir por qué cambian.
- Los 24 lotes de la pista y las 43 facturas sin radicar: lo que decida Yesid (P-304).

#### CHANGELOG

- `tools/consolidar_certificados_nueva_eps.py` (versión 03-12-2026-H; el lector de los
  PDF sigue en la D, no se relee nada):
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
  `TestElLoteDeNoRadicadasConLasCifrasDelVacio` y `TestElExcelConElCruceDeLosVacios`.
