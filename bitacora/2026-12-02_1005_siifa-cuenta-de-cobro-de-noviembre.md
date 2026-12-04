### SIIFA — la cuenta de cobro de noviembre de Socorro, Girón y Guane (02-12)

**Lo que pidió el auditor:** «HAZME UNA CUENTA DE COBRO COLOCANDO LO QUE SE
ENVIO ESTE MES DE RESPUESTA A GLOSAS PARA SOCORRO, GUANE Y GIRON». Se tomó
noviembre, el mes que acaba de cerrar. En diciembre todavía no se ha subido
nada.

**El modelo.** El de las cuentas de septiembre y octubre se perdió otra vez
cuando se reinició la máquina del chat, el 26-11. Era la cuenta de una persona
natural a ADMINISTRATIVO ELITE, con el concepto «Cargue en la plataforma
SIIFA de glosas y devoluciones», a $20 por ítem. Se armó con esa misma
estructura y en Bookman Old Style.
- **Sin el membrete de SINAC:** G-36 no aplica, porque no cobra SINAC sino
  una persona natural.
- **Entre corchetes:** el nombre, la cédula, el NIT de ADMINISTRATIVO ELITE,
  la cuenta bancaria, la dirección y el celular.

**Primera entrega, descartada.** Se partió de que en octubre se había cobrado
la cuenta del 06-11, la que ya traía lo del 03-11. Con eso salieron dos
cuentas:
- 1.029 ítems y $20.580;
- 999 ítems y $19.980, sin las 30 de EPS SURA de marzo de Socorro, que la
  cuenta del 06-11 contaba como subidas el 27-10.

**Lo que aclaró el auditor (02-12):** «Si de octubre solo cobró la del 23-10,
NO MAS». De octubre solo se cobró la cuenta del 23-10: 3.475 ítems y $69.500,
con corte el 23-10. Las del 06-11 (3.852 cargados y 6.960 revisados) no se
presentaron. Por eso lo subido después del 23-10 nunca se había cobrado, y las
dos cuentas de antes quedaron descartadas.

**La cuenta corregida:** `CUENTA_DE_COBRO_NOVIEMBRE_2026_1372_ITEMS.docx`, de
una hoja, con fecha 2 de diciembre de 2026 y los datos entre corchetes.
Después se pasó al modelo del auditor (ver «En su modelo», abajo). No va al
repositorio; queda en la carpeta de trabajo del chat. Cobra todo lo subido
después del corte del 23-10:

| Clínica | Cargue | Glosas subidas | Ítems | A $20 |
|---|---|---|---|---|
| Girón | 27-10 | 8 de EPS SURA (FE105790 y las 7 de marzo) y 3 de la consulta | 11 | $220 |
| Socorro | 03-11 | 303 de SANITAS | 303 | $6.060 |
| Guane | 03-11 | 29 de EPS SURA | 29 | $580 |
| Socorro | 17-11 | 985 de SANITAS (763 nuevas y 222 apartadas desde el 19-10), 28 de EPS SURA de marzo y 3 de FAMISANAR | 1.016 | $20.320 |
| Girón | 17-11 | 11 de SANITAS | 11 | $220 |
| Socorro | 23-11 | 2 de EPS SURA de marzo | 2 | $40 |
| **Total** | | | **1.372** | **$27.440** |

- El valor en letras es «VEINTISIETE MIL CUATROCIENTOS CUARENTA PESOS».
- Por clínica: Socorro 1.321 ítems ($26.420), Girón 22 ($440) y Guane 29
  ($580).
- Las 1.361 subidas en noviembre suman $77.472.404 glosados, lo mismo que la
  cuenta del 26-11.
- Las 30 de EPS SURA de marzo de Socorro van una sola vez: la cuenta del 23-10
  no las traía, y se subieron el 17 y el 23-11.
- **Ninguna de las 1.372 sigue pendiente en SIIFA.**
  - Las del 17 y el 23-11 se verificaron una por una, y todas están
    registradas.
  - Las del 27-10 y el 03-11 ya no salían como pendientes en las consultas del
    13-11 y el 23-11.
- **No van las 4 de Salud Mía de Guane del 03-11** ($80): no se sabe si
  entraron, porque SIIFA ya no las tenía el 13-10.
- **Las 11 de Girón del 27-10 son de octubre, pero van aquí** porque quedaron
  después del corte. Lo propuso Claude, y se le dijo al auditor en el chat.

**Cómo se comprobó.** Un script aparte, que no usa el que armó el Word:
- sacó de las notas de cada cargue lo que cobró la cuenta del 23-10, lo que
  quedó después del corte (41 + 303 + 33 = 377) y cada cargue de noviembre;
- lo volvió a sumar y pasó el valor a letras con su propio código;
- lo comparó con el texto del Word.

Todo cuadró. Se abrió con una letra más ancha que la Bookman, y aun así cabe
en una hoja.

**En su modelo (02-12).** El auditor subió
`CUENTA_DE_COBRO_OCTUBRE_2026_6960_.docx` y pidió «ASI EN ESTE MODELO».
- **El modelo:** no tiene tabla. Va en Calibri de 14 puntos, no en Bookman, y
  trae los datos de quien cobra: nombre, cédula, cuenta, dirección y celular.
  Esos datos no van al repositorio ni a esta nota.
- **Lo que se cambió:** se editó el mismo Word, y solo cambiaron tres
  párrafos:
  - la suma: «VEINTISIETE MIL CUATROCIENTOS CUARENTA PESOS ($27.440,oo)
    M/CTE»;
  - el concepto, con el estilo del modelo: las respuestas de noviembre (1.361)
    y las 11 de Girón del 27-10, después del corte de octubre, que dan 1.372
    ítem cargados. Por clínica: Socorro 1.321, Girón 22 y Guane 29. Ya no va
    la frase «Reemplaza la cuenta… del 23 de octubre»;
  - la fecha: «a los dos (2) días del mes de diciembre de 2026».
- **El archivo:** `CUENTA_DE_COBRO_NOVIEMBRE_2026_1372.docx`, que reemplaza el
  de los corchetes.
- **Se comprobó con otro script:**
  - las otras 11 partes del Word son idénticas al modelo, byte por byte;
  - de los 27 párrafos, solo cambiaron esos 3, y los márgenes son los mismos;
  - las cifras suman, y el valor en letras sale igual con otro código.

  Cabe en una hoja, como el modelo.
- **La firma decía «ORTERA» y el encabezado «ORTEGA».** Se le avisó, y el
  auditor pidió «si es ORTEGA corrígela» (02-12). Se corrigió: ahora la firma
  es igual al encabezado.
  - Con eso cambian 4 de los 27 párrafos del modelo.
  - Se volvió a comprobar que las demás partes siguen idénticas y que cabe en
    una hoja.
- **El registro:** quedó como OT-16 en `docs/DECISIONES_DEL_AUDITOR.md`, con
  el modelo, los $20 por ítem, la firma y el corte de octubre.

**Octubre y noviembre en una sola cuenta (02-12).** El auditor pidió «sumar
estos valores mas los de la cuenta de cobro de octubre».
- Se sumó la del 23-10, que es la única que cobró de octubre: 3.475 ítems y
  $69.500, con Socorro 3.382 y Guane 93. Su corte termina donde empieza la de
  noviembre, así que no se repite ningún ítem.
- No se usaron la de 6.960 ni la de 3.852: repiten 373 ítems que ya van en
  noviembre (las 303 de Socorro y las 29 de Guane del 03-11, las 11 de Girón
  del 27-10 y las 30 de EPS SURA).
- **El archivo:** `CUENTA_DE_COBRO_OCTUBRE_Y_NOVIEMBRE_2026_4847.docx`, en su
  modelo y firmado ORTEGA.
  - 4.847 ítem cargados, por $96.940 («NOVENTA Y SEIS MIL NOVECIENTOS CUARENTA
    PESOS»): Socorro 4.703, Girón 22 y Guane 122.
  - El concepto dice que reemplaza la del 23-10, como decía el modelo de
    octubre.
  - Cambian 4 de los 27 párrafos del modelo, y cabe en una hoja.
  - Se comprobó con otro script: las cifras de octubre salen de la nota del
    23-10, y suman bien.
- **Se le avisó:** si la del 23-10 ya se pagó, esta cobra otra vez los
  $69.500. En ese caso va solo la de noviembre ($27.440).

**Octubre con los 6.960 (02-12), la cuenta que vale.** El auditor corrigió:
«arreglala porque la de octubre se cargaron 6.960 items pero esa cuenta de
cobro me habia quedado mal solo era el ejemplo de como tenia que salir».
- Octubre se cuenta como en su cuenta de 6.960: los seis archivos de octubre,
  archivo por archivo, con Socorro 6.804, Girón 30 y Guane 126. Sale de la
  nota del 06-11, y lo mismo dice el modelo que mandó.
- **Noviembre baja de 1.372 a 1.029.** Las 343 subidas el 27-10 y el 03-11
  vienen de archivos de octubre, y ya están en los 6.960:
  - las 303 de Socorro, del archivo del 27-10;
  - las 29 de Guane, dentro de sus 126;
  - las 11 de Girón, dentro de sus 30.

  Quedan los archivos de noviembre, cargados el 17 y el 23-11: Socorro 1.018 y
  Girón 11. Entre esos 1.029 hay 252 que ya venían en archivos de octubre: las
  222 de SANITAS apartadas y las 30 de EPS SURA de marzo. Se cuentan otra vez
  porque llegaron en el archivo de noviembre, igual que en octubre se contó
  cada archivo (los 2.007 repetidos de Socorro).
- **El archivo:** `CUENTA_DE_COBRO_OCTUBRE_Y_NOVIEMBRE_2026_7989.docx`, en su
  modelo y firmado ORTEGA. Reemplaza el de 4.847, que queda descartado.
  - 7.989 ítems por $159.780 («CIENTO CINCUENTA Y NUEVE MIL SETECIENTOS
    OCHENTA PESOS»): Socorro 7.822, Girón 41 y Guane 126.
  - El concepto dice «6.960 ítem revisados, de los cuales 3.852 se cargaron
    en SIIFA», como su modelo de octubre. Se le avisó que cargados son 3.852
    y no 6.960; el cobro va por los 6.960.
  - El concepto dice también que reemplaza la del 23-10. Si esa ya se pagó,
    se cobra la diferencia: $90.280.
- **Se comprobó con otro script:**
  - las cifras de octubre salen de la nota del 06-11 y del modelo;
  - las 343 están dentro de los 6.960;
  - noviembre sale de las notas de cada cargue;
  - solo cambian 4 de los 27 párrafos del modelo.

  Todo cuadró, y cabe en una hoja.

**El saldo, lo que hace falta (04-12).** El auditor pidió: «generame un word
con esta informacion de lo que hace falta». Se entendió como el saldo que se
le había ofrecido el 02-12: los $159.780 de octubre y noviembre, menos los
$69.500 que ya cobró con la cuenta del 23-10. Lo leyó así Claude; él no dijo
si esa cuenta ya se pagó.
- **El archivo:** `CUENTA_DE_COBRO_OCTUBRE_Y_NOVIEMBRE_2026_SALDO_4514.docx`,
  en su modelo y firmado ORTEGA, con fecha 4 de diciembre de 2026.
  - Por $90.280 («NOVENTA MIL DOSCIENTOS OCHENTA PESOS»): 7.989 ítems por
    $159.780, menos los 3.475 ($69.500) de la del 23-10, dan 4.514 ítems.
  - Por clínica, el saldo es Socorro 4.440 (7.822 − 3.382), Girón 41 y Guane
    33 (126 − 93).
  - Ya no dice «Reemplaza»: la del 23-10 sigue valiendo.
- **Se comprobó con otro script:**
  - lo cobrado el 23-10 sale de su nota, y octubre de la del 06-11;
  - el saldo por clínica cuadra;
  - solo cambian 4 de los 27 párrafos del modelo.

  Cabe en una hoja.
- Si se presenta esta, no se presenta la de 7.989, y al revés.

#### PENDIENTE
- Escoger cuál se presenta. Si la del 23-10 ya se cobró, va la del saldo,
  $90.280. Si se retira la del 23-10, va la completa, $159.780, que la
  reemplaza.
- Las 4 de Salud Mía de Guane ya van dentro de los 126 de Guane de octubre.
  Falta saber si de verdad entraron a SIIFA.
- El modelo vive en el PC del auditor, no aquí. Para la cuenta de diciembre,
  que suba la de octubre y noviembre como modelo.

#### LO QUE SIGUE
- La cuenta de diciembre: los archivos que lleguen desde el 24-11, contados
  archivo por archivo. Por ejemplo, las devoluciones de SANITAS de las tres
  clínicas, cuando las devuelvan llenas. La bitácora no muestra nada subido
  entre el 24 y el 30-11; si se subió algo, va en esa cuenta.
