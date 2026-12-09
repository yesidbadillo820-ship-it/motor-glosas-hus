### SIIFA ISABU — su informe de respuestas, y el cruce listo para armar el cargue (07-12)

**Lo que pidió el auditor:** «ya tengo el de isabu para cargarlos a la
plataforma». Mandó `2026_INFORME_RTA.xlsx`.

**Lo que trae.** No es la hoja POR_RESPONDER del Excel del 25-11. Es el
registro propio del ISABU, con sus respuestas a todas las EPS en 2026:
- 184.579 renglones de 66.278 facturas, enviados del 14-01 al 04-12-2026;
- por cada renglón: factura, entidad, valor de la glosa, causal, lo que dijo la
  EPS, la respuesta, el valor aceptado y el no aceptado, el consecutivo GI y
  la fecha de envío;
- casi todo es de COOSALUD (129.585) y NUEVA EPS (46.196). De SANITAS hay 988,
  de EPS SURA 950, de FAMISANAR 1.856 y de Salud Mía 468.

| Lo que respondió el ISABU | Renglones |
|---|---|
| No acepta nada | 183.353 |
| Acepta todo | 786 |
| Acepta una parte | 430 |
| Glosa en cero | 10 |

Lo que no se puede subir tal cual:
- 1.601 renglones no traen respuesta, y 72 dicen «FALTA RESPUESTA
  PERTINENCIA», que no es una respuesta;
- 9 textos pasan de 1.500 caracteres, que es el tope de SIIFA;
- 17 respuestas alegan que la glosa es extemporánea.

**Dos cosas que le faltan al archivo:**
- **No trae devoluciones.** No hay ningún código DE, y los 988 renglones de
  SANITAS son glosas. Las 597 devoluciones que el ISABU tenía sin responder en
  SIIFA el 24-11 (51.983 registros, casi todas de SANITAS) no se pueden
  responder con este archivo.
- **No trae el número de seguimiento de SIIFA.** Hay que cruzarlo con el
  pendiente por factura, causal y valor.

**Hace falta el pendiente de hoy.** Los informes del 24-11 se borraron cuando
se reinició la máquina del chat, y el cargue necesita los números de
seguimiento de hoy. Se le dio al auditor el comando para bajar solo las glosas
(`PENDIENTES_GLOSA_07DIC.xlsx`), que tarda unos 10 minutos.

**El cruce ya está escrito y probado.** Está en la carpeta de trabajo del chat
(`cruzar_isabu_rta.py`), no en el repositorio. Sigue el orden de
`docs/CONTEXTO_SIIFA.md`:
1. EXACTO: misma factura, misma causal y mismo valor.
2. SUMA: misma factura y causal, y la suma de los servicios del ISABU da el
   valor de SIIFA.
3. Lo que no cuadra con ninguna de las dos no se sube.

Deja un Excel con estas hojas:
- RESPUESTAS, la primera, con el piloto arriba;
- LEEME;
- DECIDE_EL_AUDITOR;
- REVISAR;
- SIN_RESPUESTA_ISABU;
- NO_VAN.

Se probó con un pendiente armado a propósito, de 14 registros hechos con
renglones reales del ISABU, y cada caso cayó donde debía:
- exacto, también repetido tres veces;
- suma de dos servicios;
- acepta todo y acepta una parte;
- extemporánea;
- sin texto;
- factura que no está;
- valor distinto;
- respuesta anterior a la formulación;
- devolución;
- dos respuestas distintas para lo mismo;
- factura y causal escritas con otro formato.

El revisor del repositorio (`revisar()`) no dejó ninguna por fuera, y el
lector del bot de cargue leyó la hoja.

**El cruce con datos reales (07-12, con el pendiente del 24-11).** El auditor
subió otra vez los dos informes del 24-11, mientras bajaba el de hoy. SIIFA
dice hoy 2.603 glosas sin responder, el mismo número de ese día. En el informe
del 24-11 suman $464.549.784, contando los repetidos. Falta comprobar con el
informe de hoy que son los mismos registros. El primer cruce solo encontró 512, y eso mostró tres
cosas del ISABU que cambiaron las reglas:
- **SIIFA parte lo que el ISABU junta.** SIIFA trae un registro por servicio, y
  el ISABU respondió la causal entera en un renglón. Las sumas cuadran peso a
  peso.
- **La EPS subió el mismo paquete varias veces.** SANITAS reportó las mismas
  glosas el 06-05 y otra vez el 07-05, registro por registro. Por eso SIIFA
  suma el doble de lo que respondió el ISABU. Se comprobó con las fechas de
  reporte.
- **El código de la causal no coincide.** SIIFA dice CO2301 y el ISABU anotó
  CO0801, por ejemplo, con el mismo texto de la EPS. En 841 de 874 registros
  que no aparecían, la factura sí estaba, con otra causal.

Las reglas quedaron en dos niveles:
- **Confianza alta:** la misma causal, con el valor exacto o con sumas que
  cuadran peso a peso. También vale cuando cada subida de la EPS suma lo que
  respondió el ISABU.
- **Confianza media:** la factura y el valor cuadran, pero la causal es otra,
  o la suma difiere por pesos de redondeo. Van a una hoja aparte, con la
  respuesta puesta, y no se cargan sin que el auditor las apruebe.

| Hoja | Registros | Valor glosado |
|---|---|---|
| RESPUESTAS (alta, RE9901) | 1.532 | $316.031.524 |
| POR_APROBAR (media, RE9901) | 953 | $53.559.820 |
| ACEPTADAS_POR_EL_ISABU | 56 | $91.142.013 |
| REVISAR (no cuadran) | 29 | $1.651.819 |
| SIN_RESPUESTA_ISABU | 33 | $2.164.608 |
| **Total** | **2.603** | **$464.549.784** |

- **Las aceptadas van aparte.** El ISABU aceptó $90.861.147: 16 glosas
  completas y 40 en parte. Una sola es de $90.384.633 (ISFE7124701, FA2805, de
  SANITAS), aceptada «bajo acta AUD912025 del 01/DIC/2025». Con RE9702 o
  RE9801 esa plata ya no se pelea, y SIIFA no deja cambiar la respuesta. No se
  cargan hasta que el auditor lo confirme.
- **De las 1.532, 1.339 son de SANITAS.** Las otras son 107 de Salud Mía, 50
  de EMSSANAR, 16 de EPS SURA, 16 de FAMISANAR y 4 de Seguros de Vida SURA. El
  ISABU las respondió entre febrero y noviembre.
- **El piloto** es la 25891143 (ISFE7127226, SO6101, $365).
- **Ninguna alega glosa extemporánea** entre las que están en SIIFA.
- **Las 33 sin respuesta** son de 5 facturas de SANITAS que el informe no trae.
- **En POR_APROBAR el parecido del texto dice poco:** SANITAS pone en SIIFA un
  texto genérico y en su plataforma el motivo real. Lo que sostiene esos
  cruces es la factura y el valor.

Se entregó `ISABU_CRUCE_PRELIMINAR_24NOV.xlsx`, fuera del repositorio. No es
el de cargar: el definitivo sale con el pendiente de hoy.

**Cómo se comprobó.**
- El cruce se probó con 48 registros armados a propósito con renglones reales
  del ISABU, y todos cayeron donde debían.
- Un script aparte, que no usa el del cruce, volvió a leer los dos archivos.
  Comprobó fila por fila la factura, la causal, las sumas de cada grupo, el
  texto, el código y la fecha, y que las 2.603 estén una sola vez.
- El revisor del repositorio (`revisar()`) no dejó ninguna por fuera.

**La bajada de hoy** se cortó en la página 5 y pasó a mes por mes, la falla
ya conocida. Con 2.603 glosas va a tardar unos 30 minutos en vez de 10.

**Las devoluciones (07-12).** El auditor pidió seguir con las devoluciones
mientras se cargan las glosas. El informe de SIIFA del 24-11 trae 51.983
registros, que son 597 devoluciones distintas de 560 facturas, por
$115.025.039 contando cada factura una vez. Casi todas son de SANITAS, que
reportó cada una hasta 170 veces.

| Causal | Lo que alega la EPS | Devoluciones | Registros | Valor |
|---|---|---|---|---|
| DE4401 | El prestador no está vigente en la red | 401 | 43.276 | $78.531.005 |
| DE5601 | Radicación fuera de plazo, o el XML | 94 | 2.095 | $27.129.480 |
| DE1601 | El usuario no estaba activo o afiliado | 76 | 6.586 | $10.733.608 |
| DE5001 | La factura ya fue pagada (EPS SURA) | 26 | 26 | $734.084 |

- **El informe del ISABU no las responde.** Solo trae 61 de las 560 facturas,
  y como glosas.
- SANITAS ya decidió 210 registros sin respuesta del hospital: 163 levantadas,
  46 reiteradas y 1 que dio por aceptada por respuesta fuera de términos
  (RE2201). Es una sola copia de cada devolución; las demás copias siguen
  abiertas (ver «Dale a todo», más abajo).
- Son 23 motivos distintos, y uno solo cubre 395 devoluciones.

**Las respuestas las armó Claude, por orden del auditor:** «vamos hacer una
cosas acorde a estas respuestas arma tu las respuestas de las devoluciones
para todas». Se buscó en el informe del ISABU qué respondió cuando una EPS le
alegó lo mismo, y se tomaron sus palabras. Solo se cambió «GLOSA» por
«DEVOLUCIÓN».
- **Afiliación (DE1601, SANITAS):** la respuesta que el ISABU usó 670 veces
  con SANITAS: que el paciente estaba activo en ADRES y en la plataforma de la
  EPS en la fecha de prestación, y que se enviaron los anexos técnicos.
- **Red (DE4401, SANITAS):** lo que respondió cuando SANITAS alegó que la
  prestación no estaba contratada: que está facturado y contratado según el
  contrato IBUGCU-1713. Ese contrato lo cita 108 veces, de febrero a
  noviembre, en facturas del mismo período de las devueltas.
- **Sin propuesta:** la radicación fuera de plazo, el XML y la factura ya
  pagada. El ISABU nunca respondió esos motivos en su informe, y no se inventó
  un argumento.

| | Motivos | Devoluciones | Registros | Valor de las facturas |
|---|---|---|---|---|
| Con propuesta (RE9601) | 13 | 480 | 50.032 | $89.097.981 |
| Sin propuesta | 10 | 117 | 1.951 | $27.806.624 |

Se entregó `DEVOLUCIONES_ISABU_RESPUESTAS_PROPUESTAS_24NOV.xlsx`, fuera del
repositorio, con las hojas LEEME, POR_MOTIVO y POR_FACTURA. Un script aparte
comprobó los conteos contra el informe de SIIFA, y que cada frase de las
propuestas está tal cual en las respuestas del ISABU a SANITAS.

**Se le avisó al auditor:** cada texto afirma un hecho de cada factura (que
el usuario estaba activo, que el contrato estaba vigente) que nadie revisó
factura por factura. Son propuestas hasta que él o el ISABU las confirmen,
porque SIIFA no deja cambiar una respuesta enviada.

**Lo propuso Claude; no es decisión del auditor:**
- **El código sale de lo que el ISABU aceptó:** no acepta nada, RE9901; acepta
  todo, RE9702; acepta una parte, RE9801. El valor aceptado va en el texto del
  ISABU.
- **Las que alegan glosa extemporánea van a DECIDE_EL_AUDITOR:** RE9502 o
  RE9901. La guía dice que el código tiene que seguir el argumento del
  hospital.
- **La fecha de respuesta es la FECHA DE ENVIO del ISABU.** La guía ya lo
  dice: va el día en que el hospital respondió de verdad, no el del cargue.

**«Dale a todo» (07-12, tarde).** El auditor: «tenemos como 52.000 items por
contestar de devoluciones porque me das dan poco dale a todo y dame los
codigos para ir cargando glosas».

- **No era poco.** Las 480 devoluciones con propuesta ya eran 50.032 de los
  51.983 registros. Se le aclaró.
- **Las 117 que no tenían propuesta ahora llevan la frase general del ISABU:**
  «ESE ISABU NO ACEPTA DEVOLUCIÓN DEBIDO A QUE SE PRESTARON LOS SERVICIOS.»
  - Sale de una respuesta que el ISABU usó 14 veces con aseguradoras (HDI y
    Suramericana): «… SE MANTIENE RESPUESTA DEBIDO A QUE SE PRESTARON LOS
    SERVICIOS».
  - **No contesta lo que alega la EPS** (radicación fuera de plazo, XML o
    factura ya pagada). El texto lo propuso Claude; se le avisó al auditor.
    Son 1.951 registros, $27.806.624.
- **Cada copia es un registro aparte en SIIFA.** De las 597 devoluciones, 309
  están 100 veces o más (la que más, 170). De esas copias, SANITAS decidió
  una sola por devolución y las otras quedaron abiertas. Por eso lo más
  probable es que haya que responder los 51.983 registros uno por uno. El
  piloto lo confirma.
- **Lo que se entregó**, fuera del repositorio:
  - `CARGAR_ISABU_GLOSAS_07DIC.xlsx`. La hoja RESPUESTAS trae las 1.532
    seguras, de 381 facturas, por $316.031.524, todas RE9901 y con la fecha
    de envío del ISABU. El piloto es el seguimiento 25891143 (ISFE7127226).
    Las hojas POR_APROBAR (953) y ACEPTADAS_POR_EL_ISABU (56) siguen
    esperando la decisión del auditor.
  - `CARGAR_ISABU_DEVOLUCIONES_07DIC.xlsx`, con los 51.983 registros, todos
    RE9601 y sin fecha (el bot pone la del día del cargue, porque el ISABU
    nunca las había respondido):

    | Hoja | Registros | Qué trae |
    |---|---|---|
    | REPRESENTANTES | 474 | Una copia de cada devolución de afiliación o de red |
    | PARTE_1 a PARTE_4 | 12.416, 12.258, 12.258 y 12.416 | Las demás copias, repartidas para 4 ventanas |
    | TEXTO_GENERAL | 1.951 | Las 117 con la frase general |
    | YA_DECIDIDAS_POR_LA_EPS | 210 | Las que SANITAS ya decidió; van aparte y de últimas |

    El piloto es el seguimiento 3742797 (ISFE7150450, DE4401, $6.894): esa
    devolución está 168 veces y la EPS no ha decidido ninguna.
  - `DEVOLUCIONES_ISABU_RESPUESTAS_PROPUESTAS_07DIC.xlsx`, con el detalle por
    motivo. Reemplaza al del 24NOV.
- **Con qué números se armó.** Con los del informe de SIIFA del 24-11. La
  bajada de glosas de hoy dio las mismas 2.603; el auditor no alcanzó a
  subirla. Un número que ya no exista sale con error en su renglón y no daña
  nada.
- **Cómo se comprobó el de devoluciones.** Un script aparte, que no usa el que
  lo armó, revisó:
  - que los 51.983 números del informe estén una sola vez, y ninguno en dos
    hojas;
  - que cada renglón conserve la factura, el valor, la causal y el texto de
    la EPS;
  - que cada devolución tenga una sola respuesta, y la que le toca por lo que
    alega la EPS;
  - que las frases estén en el informe del ISABU: la de afiliación, 672 veces
    con SANITAS; la del contrato, 18; la general, 14.

  El revisor del repositorio no dejó ninguna por fuera, y el lector del bot
  las lee todas como devoluciones.
- **Se le avisó al auditor:**
  - Las devoluciones son casi todas de marzo y abril. El plazo del hospital
    para responder era de 5 días hábiles, así que SANITAS puede contestar que
    la respuesta llegó fuera de términos (RE2201). Ya lo hizo con una.
  - En una sola ventana son unas 17 horas. En 4 ventanas, unas 4 a 5.
  - Si un cargue se corta, al relanzarlo hay que pasarle con `--saltar-csv`
    **todos** los reportes anteriores, no solo el último. El bot solo salta
    los renglones que dicen OK, y en el reporte siguiente los ya cargados
    quedan como «YA_OK_PREVIO».

**Las glosas ya están en SIIFA (07-12, 10:12).** El auditor corrió el piloto y
el cargue, y subió el reporte (`glosas_cargue.csv`):

- **1.532 respuestas cargadas y 0 errores:** 1.531 en la corrida completa y la
  del piloto, que el bot saltó. Son $316.031.524 en 381 facturas: SANITAS
  1.339, Salud Mía 107, EMSSANAR 50, EPS SURA 16, FAMISANAR 16 y Seguros de
  Vida Sura 4.
- El reporte trae los mismos 1.532 números del archivo de cargue, en el mismo
  orden. Los números de seguimiento del 24-11 servían todos.
- **Tardó 3 minutos 45 segundos:** 0,15 segundos por respuesta, unas 7 por
  segundo. Se le habían calculado 30 minutos con el ritmo de Socorro del
  17-11. Con el ritmo de hoy, las 51.983 devoluciones son unas 2 horas en una
  sola ventana, y cada PARTE, unos 30 minutos. Se le avisó.
- Este es el caso real que confirma el cruce: lo que armó entró completo.

**La PARTE_1 de devoluciones entró completa (07-12, 10:41).** El auditor
subió el reporte (`dev_PARTE_1.csv`):

- **12.416 de 12.416, sin errores**, en 31 minutos: 0,15 segundos por
  respuesta, el mismo ritmo de las glosas. Son las copias de 75 facturas.
- **Cada copia se responde por aparte.** Las otras 167 copias de la factura
  del piloto (ISFE7150450) estaban en esa hoja, y entraron todas: ninguna
  salió con «ya tiene un registro previo». Queda resuelta la duda: hay que
  cargar todas las hojas.
- Se le dieron los comandos de PARTE_2, PARTE_3 y PARTE_4, uno por ventana y
  con la hoja ya escrita, como los pidió. También los de REPRESENTANTES,
  TEXTO_GENERAL y YA_DECIDIDAS_POR_LA_EPS.

**Lo que haya llegado después del 24-11.** El auditor pidió los comandos
«para saber que queda pendiente por si despues del 24 subieron algunas glosas
o devoluciones». Se le dieron los dos del informe de pendientes
(`siifa_reporte_seguimientos.py --sin-respuesta`), uno por tipo:
- el de glosas, para correr ya. Antes de cargar lo que faltaba, lo esperado
  eran 1.071; si salen más, la diferencia es lo nuevo;
- el de devoluciones, para cuando terminen todas las hojas. Si no queda
  ninguna, el bot dice que SIIFA no devolvió registros y no guarda archivo.

**«Arma las respuestas para que se suban de una vez» (07-12).** El auditor
preguntó por las 1.071 glosas que quedaban: «porque esas 1071 no se subieron
arma las respuestas para que se suban deuna vez». Se le explicó por qué
habían quedado aparte y se le dio todo para cargarlas:

| Grupo | Glosas | Valor glosado | Qué se le entregó |
|---|---|---|---|
| POR_APROBAR | 953 | $53.559.820 | El comando: ya estaban en una hoja cargable |
| Las 62 | 62 | $3.816.427 | Archivo nuevo, con su comando |
| Aceptadas por el ISABU | 56 | $91.142.013 | Los comandos, con piloto de una pequeña |

- **Las 62** van en `CARGAR_ISABU_GLOSAS_07DIC_LAS_62.xlsx`, fuera del
  repositorio. Todas son «no acepta» (RE9901), con palabras del ISABU:
  - **29 ($1.651.819):** el ISABU sí había respondido esas facturas. El cruce
    las había apartado porque el valor no cuadraba peso a peso: diferencias
    de 1 a 4 pesos, registros que suman la mitad, o la misma glosa con otra
    causal. Van con la respuesta que el ISABU dio en esa misma factura a lo
    que alega la EPS (10 por la misma causal y 19 por otra), y con su fecha
    de envío.
  - **2 de esas 29 van con la fecha de formulación.** Son de EPS SURA
    (ISFE7135653 e ISFE7136771, $20.682). El ISABU respondió el 24-03-2026 y
    SURA puso en SIIFA que formuló el 30-03. SIIFA no recibe una respuesta
    anterior a la formulación. Lo propuso Claude; se le avisó al auditor.
  - **33 ($2.164.608):** son 5 facturas de SANITAS que el informe del ISABU no
    trae. Llevan lo que el ISABU le responde a SANITAS cuando alega eso
    mismo. Van sin fecha: el bot pone la del cargue, y SIIFA las va a mostrar
    fuera de término, porque son glosas de junio y agosto.

    | Lo que alega SANITAS | Glosas | Respuesta del ISABU que se tomó | Veces que la usó |
    |---|---|---|---|
    | Contratada en un modelo diferente a evento | 11 | «No acepta glosa por facturación…» | 10 de 20 |
    | No está vigente en el modelo del prestador | 6 | La del contrato IBUGCU-1713 | 3 de 3 |
    | La prestación no se encuentra contratada | 6 | La del contrato IBUGCU-1713 | 14 de 19 |
    | Nebulización no facturable | 3 | La de paciente activo en ADRES | 5 de 5 |
    | Falta de volante de autorización | 2 | La de la Circular 019 de 2025 | 53 de 69 |
    | El procedimiento no existe en prestaciones por plan | 2 | La de paciente activo en ADRES | 2 de 2 |
    | El procedimiento no está vigente para el producto | 2 | La de la «Glosa Calculada» en general | Sin respuesta exacta |
    | Interconsulta: valoración inicial intrahospitalaria | 1 | «No acepta glosa por pertinencia médica…» | 1 de 2 |

    Qué respuesta tomar cuando el ISABU usó dos lo propuso Claude. Cada
    renglón del archivo dice de dónde salió la suya (columna DE_DONDE_SALE).
- **Las 56 aceptadas.** Son 16 aceptadas del todo (RE9702) y 40 en parte
  (RE9801): $90.861.147 aceptados. La primera de la hoja es la de
  $90.384.633 (ISFE7124701, «acepta glosa bajo acta AUD912025»). Por eso el
  piloto se le dio con una de $73.800 (seguimiento 15124999). Se le repitió
  que cargarlas es reconocerle esa plata a la EPS y que no se deshace.
- **Cómo se comprobó el archivo de las 62.** Un script aparte, que no usa el
  que lo armó, revisó:
  - que sean exactamente las 29 y las 33, una vez cada una, y que con las
    otras hojas den las 2.603;
  - que cada texto esté tal cual en el informe del ISABU: en esa misma
    factura para las 29, y entre sus respuestas a SANITAS para las 33;
  - que en ninguna de esas respuestas el ISABU haya aceptado algo;
  - que las fechas no sean anteriores a la formulación ni futuras.

  El revisor del repositorio no dejó ninguna por fuera, y el lector del bot
  las lee todas como glosas.

**Las 1.071 glosas, cargadas menos una (07-12, 11:09).** El auditor pegó la
pantalla de los tres cargues:

| Cargue | Resultado |
|---|---|
| POR_APROBAR (953) | 952 OK y 1 con error |
| Las 62 | 62 OK, 0 errores |
| Aceptadas por el ISABU (56) | 56 OK: 1 en el piloto y 55 en el resto |

- Con las 1.532 de la mañana, van **2.602 de las 2.603 glosas** en SIIFA.
- Entre las aceptadas entró la de $90.384.633 (ISFE7124701).
- Las 2 de EPS SURA que iban con la fecha de formulación entraron: SIIFA
  recibió esa fecha.
- **La que dio error** es el seguimiento 26718769 (ISFE7178792, SANITAS,
  FA0203, $122.300). En el reintento (11:12) SIIFA contestó: «ya tiene un
  registro previo de respuesta y no se puede modificar».
  - El 24-11 esa glosa no tenía respuesta, y las otras 9 de esa factura
    entraron hoy sin problema.
  - Lo más probable es que el primer intento sí haya entrado y SIIFA haya
    contestado tarde. **No está comprobado:** falta ver qué quedó registrado
    (código, texto y fecha), con la consulta de esa factura que se le dio.
  - En cualquier caso, la glosa ya tiene respuesta en SIIFA y no hay nada más
    que mandarle: las 2.603 del listado quedaron respondidas.
  - **Confirmado a las 11:21** con la consulta de esa factura: SIIFA devolvió
    sus 10 glosas y ninguna sin respuesta. La pantalla no muestra el texto;
    para saber si es el del bot falta el archivo `ISFE7178792.xlsx`.

**Las otras tres partes de devoluciones (07-12, 11:28).** El auditor pegó el
final de las tres pantallas:

| Hoja | Registros | OK | Con error |
|---|---|---|---|
| PARTE_1 | 12.416 | 12.416 | 0 |
| PARTE_2 | 12.258 | 12.257 | 1 |
| PARTE_3 | 12.258 | 12.256 | 2 |
| PARTE_4 | 12.416 | 12.415 | 1 |
| **Las cuatro** | **49.348** | **49.344** | **4** |

- Corrieron tres a la vez, de 10:46 a 11:28. Cada respuesta tardó 0,20
  segundos; sola, la PARTE_1 iba a 0,15.
- **Los 4 errores, con los reportes y el reintento de las 11:30:**

  | Hoja | Seguimiento | Factura | Primer intento | Reintento |
  |---|---|---|---|---|
  | PARTE_2 | 16679054 | ISFE7140714 | 10:59:18, error de SIIFA: se quedó sin conexiones a su base de datos | **OK** |
  | PARTE_3 | 16093708 | ISFE7140549 | 10:59:50, «ya tiene un registro previo» | Lo mismo |
  | PARTE_3 | 17769641 | ISFE7140727 | 11:02:49, «ya tiene un registro previo» | Lo mismo |
  | PARTE_4 | 14028195 | ISFE7140551 | 11:00:25, «ya tiene un registro previo» | Lo mismo |

  - El primero no había entrado: SIIFA contestó «Timeout expired… obtaining a
    connection from the pool». Con el reintento entró.
  - Los otros tres ya tienen respuesta en SIIFA y no se pueden cambiar. Los
    tres salieron así desde el primer intento, en los mismos cuatro minutos
    en que SIIFA estuvo atragantado. Lo más probable es que la respuesta haya
    entrado, SIIFA haya devuelto un error y el propio bot, al repetir, haya
    recibido el «registro previo». **Muy probable, sin comprobar:** falta ver
    el texto que quedó, o que no salgan en el informe de pendientes.
- **Las cuatro partes quedan completas:** 49.345 con OK del bot y 3 que SIIFA
  dice que ya tienen respuesta. Son los 49.348.
- Tres ventanas a la vez son lo máximo que aguantó SIIFA sin tropezar más que
  eso: 4 tropiezos en 36.932 respuestas.
- Faltan REPRESENTANTES (473, sin la del piloto), TEXTO_GENERAL (1.951) y
  YA_DECIDIDAS_POR_LA_EPS (210), si no las ha corrido.

**Lo que SIIFA muestra pendiente después del cargue (07-12, 11:56).** El auditor
corrió los dos informes de pendientes y subió el de devoluciones
(`PENDIENTES_DEV_07DIC_DESPUES.xlsx`).
- **Glosas: ninguna pendiente.** La consulta completa se cortó y pasó a mes por
  mes; los 24 meses (enero de 2025 a diciembre de 2026) vinieron vacíos. Las
  2.603 se subieron a SIIFA entre el 15-04 y el 06-11-2026, dentro de ese
  período.
- **Devoluciones: 3.014 pendientes,** y el informe salió completo («SIIFA dice
  que hay 3014 seguimientos; el informe trae 3014»).
  - **De las cuatro partes (49.348) no queda ninguna pendiente.** Tampoco el
    piloto. Eso incluye las 3 devoluciones que SIIFA rechazó con «registro
    previo»: tienen respuesta. Sigue sin confirmarse que el texto sea el del
    archivo.
  - 2.634 son las tres hojas pequeñas, que no se habían cargado:
    REPRESENTANTES (473), TEXTO_GENERAL (1.951) y YA_DECIDIDAS_POR_LA_EPS
    (210).
  - **380 son nuevas:** las EPS las subieron después del 24-11 (253 en
    noviembre y 127 en diciembre).

**Las 380 nuevas (07-12).** El auditor: «de una vez armar las respuestas para
estas 3014». Son 182 devoluciones de 182 facturas, por $121.449.209 (cada
factura una vez):

| EPS | Lo que alega | Devoluciones | Registros | Valor |
|---|---|---|---|---|
| MUTUAL SER | Quien ordenó el servicio no es de su red (DE4401) | 108 | 253 | $107.709.523 |
| MUTUAL SER | La factura ya estaba radicada y en trámite (DE5002) | 38 | 71 | $5.106.453 |
| MUTUAL SER | El usuario era de otro pagador (DE1601) | 33 | 53 | $8.559.866 |
| EPS SURA | La factura ya fue pagada completa (DE5001) | 3 | 3 | $73.367 |

- Se entregó `CARGAR_ISABU_DEVOLUCIONES_07DIC_NUEVAS_380.xlsx` (hojas NUEVAS,
  POR_MOTIVO y LEEME) y los comandos: piloto de 1 y las otras 379.
- **Todas llevan RE9601 y la frase general del ISABU.** Es la misma regla de
  la mañana (OT-08: en el ISABU no se deja una devolución sin respuesta). El
  ISABU nunca le respondió esos motivos a MUTUAL SER ni a EPS SURA: de las 182
  facturas, su informe solo trae 1, y sus respuestas a MUTUAL SER son de
  tarifas y de autorización. Se le avisó al auditor que la frase no contesta
  lo que alega la EPS.
- Se comprobó leyendo el archivo con el lector del bot de cargue: 380 filas,
  todas DEVOLUCION y RE9601, sin números repetidos. Las 380 y las 2.634 dan
  las 3.014, sin repetir ninguna y sin dejar ninguna por fuera.
- El auditor no veía los comandos que se le escribían mientras el chat seguía
  trabajando: los pidió tres veces. Solo le llegaron al cerrar el mensaje.

**El informe en Word, sin membrete (07-12).** El auditor: «mientras vaya
armando el informe de word sin menbrete de todo lo cargado». Se entregó
`INFORME_CARGUE_SIIFA_07DIC_ISABU.docx`, de 4 páginas, en hoja carta y en
Bookman Old Style, con corte a las 11:56:
- glosas: 2.603 respondidas, de 675 facturas, por $464.549.784. No aceptadas
  2.547; aceptadas 56 (16 completas y 40 en parte), por $90.861.147;
- devoluciones: 49.349 registros respondidos de los 51.983 del 24-11 (597
  devoluciones de 560 facturas, $115.025.039), y las 3.014 en cargue;
- cómo se comprobó, lo que hay que tener en cuenta y de qué archivo sale cada
  cifra.

El valor aceptado se cuenta una vez por renglón del informe del ISABU. Sumado
glosa por glosa daba $91.331.653, que es más que lo glosado en esas 56
($91.142.013): 6 renglones del ISABU quedaron repartidos en varias glosas de
SIIFA.

**«Que en el informe salga que ya respondimos todas» (07-12).** Lo pidió el
auditor después de recibir los comandos de las 3.014. Se le entregó el Word
otra vez, con el mismo nombre: dice que quedaron respondidas las 2.603 glosas
y los 52.363 registros de devoluciones (51.983 del 24-11 y 380 nuevos).
- **Va por lo que dijo el auditor.** Claude no vio el resultado de las cinco
  líneas de las últimas 3.014, y se le avisó: si alguna terminó con error, el
  Word se corrige. La que puede traer errores es la de
  YA_DECIDIDAS_POR_LA_EPS (210).
- Lo que sí está comprobado contra SIIFA es lo de las 11:56: las glosas y los
  49.349 registros de las tandas grandes.

**La cuenta de cobro y el Excel resumido (09-12).** El auditor: «sacame la
cuenta de cobro de estas 54 mil de isabu y sacame un excel de lo que se subio
pero muy corto y resumido».
- **La cuenta:** `CUENTA_DE_COBRO_DICIEMBRE_2026_ISABU_54966.docx`, en su
  modelo (OT-16), de una hoja y con fecha 9 de diciembre de 2026.
  - 54.966 ítems a $20: $1.099.320 («UN MILLÓN NOVENTA Y NUEVE MIL
    TRESCIENTOS VEINTE PESOS»). Son las 2.603 glosas y los 52.363 registros
    de devoluciones.
  - Se editó la última cuenta armada en su modelo, y solo cambiaron tres
    párrafos: la suma, el concepto y la fecha. Los datos de quien cobra no se
    tocaron, y no van al repositorio ni a esta nota.
  - Claude la dirigió primero al mismo de las cuentas de las clínicas, y se
    le dijo al auditor. **Él la corrigió el mismo 09-12:** mandó los datos de
    Socicontrol CTA (nombre, NIT y dirección, en Cúcuta) y pidió «arregleme
    la cuenta de cobro con estos datos».
    - La que vale es
      `CUENTA_DE_COBRO_DICIEMBRE_2026_ISABU_54966_SOCICONTROL.docx`. La
      anterior, sin ese nombre al final, queda descartada.
    - Solo cambió el encabezado: el nombre, el NIT y un renglón nuevo con
      la dirección. Lo demás quedó igual, y sigue en una hoja.
    - Del texto que mandó se arreglaron dos cosas de ortografía: «Cúcuta»
      con tilde y «Santander» con mayúscula. Se le dijo.
  - **El valor lo fijó el auditor: $824.950.** Claude la había armado a $20
    el ítem ($1.099.320), y él pidió: «y que el valor a cobrar sea 824950».
    - La que vale es
      `CUENTA_DE_COBRO_DICIEMBRE_2026_ISABU_SOCICONTROL_824950.docx`:
      «OCHOCIENTOS VEINTICUATRO MIL NOVECIENTOS CINCUENTA PESOS». Las dos
      anteriores quedan descartadas.
    - Solo cambió el párrafo de la suma. El concepto sigue diciendo 54.966
      ítem.
    - No dijo cómo sale la cifra. Da $15,01 por ítem; a $15 exactos serían
      $824.490. Se le avisó.
    - El Excel resumido se volvió a sacar con el total a cobrar en $824.950
      y sin el valor por ítem.
  - Los 54.966 incluyen los 3.014 de las últimas tandas, por lo que dijo el
    auditor el 07-12. Comprobados en SIIFA hay 51.952. También se le dijo.
- **El Excel:** `RESUMEN_CARGUE_SIIFA_07DIC_ISABU.xlsx`, de una sola hoja y
  una página: el total, las glosas por EPS, las devoluciones por EPS, los
  códigos de respuesta y la cuenta de cobro. Los totales van con fórmula.
  - Devoluciones juntas (las del 24-11 y las nuevas): 52.363 registros, 779
    devoluciones de 742 facturas, por $236.474.248.
  - Ninguna factura tiene glosa y devolución a la vez: son 1.417 facturas
    distintas.
- **Se comprobó con otro script:**
  - de las 12 partes del Word, 11 son idénticas a las del modelo del auditor,
    byte por byte;
  - de los 27 párrafos solo cambian esos 3, además de la firma que él mandó
    corregir;
  - la suma en letras sale igual por otro camino, que también reproduce la
    de su modelo;
  - las cifras del Excel son las mismas del Word del informe y de la cuenta.

Los dos archivos quedaron en la carpeta de trabajo del chat y se le mandaron.

#### PENDIENTE
- El final de las cinco líneas de las últimas 3.014 («Terminado: … OK, … con
  error»): REPRESENTANTES, TEXTO_GENERAL, YA_DECIDIDAS_POR_LA_EPS y las dos
  de NUEVAS. Con eso se confirma el Word, o se corrige.
- Bajar otra vez el informe de pendientes de devoluciones, para dejar la
  constancia de que no queda ninguna.
- Las 4 que SIIFA rechazó con «registro previo» (la glosa 26718769 y las
  devoluciones 16093708, 17769641 y 14028195): ya no figuran como pendientes,
  pero falta ver que el texto que quedó sea el del archivo. Cuando el arreglo
  del bot esté fusionado se hace con `siifa_verificar_cargue.py
  --solo-ya-tenian`.
- Para el ISABU: el argumento de fondo de las devoluciones que fueron con la
  frase general (las 117 del 24-11 y las 182 nuevas de MUTUAL SER y EPS
  SURA), si lo tiene.
- Arreglos del bot del informe (`tools/siifa_reporte_seguimientos.py`): el
  último renglón dice «sin respuesta del HUS» aunque la IPS sea otra, y la
  caída a mes por mes.
- Pasar el cruce de glosas y el armado de devoluciones a herramientas del
  repositorio, con sus pruebas, cuando el caso real los confirme. Hoy viven
  en la carpeta de trabajo del chat y se pierden si la máquina se reinicia.

#### LO QUE SIGUE
- Confirmar el resultado de las cinco líneas cuando el auditor lo mande, y
  dejar en firme el Word, el Excel y la cuenta de cobro. Si alguna tanda
  tuvo errores, las tres cosas se corrigen con el número que entró.
- Para la próxima cuenta del ISABU: preguntar la tarifa por ítem. Esta fue
  por un valor que dio el auditor ($824.950), no por una tarifa.
