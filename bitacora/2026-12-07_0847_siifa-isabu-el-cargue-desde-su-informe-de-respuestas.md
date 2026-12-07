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

#### PENDIENTE
- El resultado del cargue de devoluciones del ISABU, que corre el auditor en
  el PC:
  - el piloto, y ver en la factura ISFE7150450 si las otras 167 copias
    quedaron respondidas o siguen abiertas;
  - las hojas de devoluciones: REPRESENTANTES, PARTE_1 a PARTE_4,
    TEXTO_GENERAL y, de últimas, YA_DECIDIDAS_POR_LA_EPS.
- Al terminar, bajar otra vez los pendientes de glosas y de devoluciones del
  ISABU, para ver qué quedó sin responder.
- Que el auditor decida dos cosas de las glosas:
  - si se suben las 953 de confianza media (hoja POR_APROBAR);
  - si se suben como aceptadas las 56 que el ISABU aceptó, por $90.861.147.
- Para el ISABU:
  - las 33 de 5 facturas que su informe no trae, y las 29 que no cuadran;
  - el argumento de fondo para las 117 devoluciones que fueron con la frase
    general, si lo tiene.
- Arreglos del bot de cargue (`tools/responder_glosas_siifa.py`), con su
  prueba:
  - que `--saltar-csv` también salte los renglones «YA_OK_PREVIO»;
  - que el reporte se guarde renglón por renglón, para no perder los últimos
    si se cierra la ventana.
- Arreglos del bot del informe (`tools/siifa_reporte_seguimientos.py`): el
  último renglón dice «sin respuesta del HUS» aunque la IPS sea otra, y la
  caída a mes por mes.
- Pasar el cruce de glosas y el armado de devoluciones a herramientas del
  repositorio, con sus pruebas, cuando el caso real los confirme. Hoy viven
  en la carpeta de trabajo del chat y se pierden si la máquina se reinicia.

#### LO QUE SIGUE
- Con el resultado del piloto de devoluciones se sabe si hay que cargar todas
  las copias o basta una por devolución.
- Si los cargues salen bien, armar el segundo cargue de glosas con lo que el
  auditor apruebe (las 953 y las 56).
