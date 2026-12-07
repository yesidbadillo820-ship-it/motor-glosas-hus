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

**Lo propuso Claude; no es decisión del auditor:**
- **El código sale de lo que el ISABU aceptó:** no acepta nada, RE9901; acepta
  todo, RE9702; acepta una parte, RE9801. El valor aceptado va en el texto del
  ISABU.
- **Las que alegan glosa extemporánea van a DECIDE_EL_AUDITOR:** RE9502 o
  RE9901. La guía dice que el código tiene que seguir el argumento del
  hospital.
- **La fecha de respuesta es la FECHA DE ENVIO del ISABU.** La guía ya lo
  dice: va el día en que el hospital respondió de verdad, no el del cargue.

#### PENDIENTE
- Que el auditor suba `PENDIENTES_GLOSA_07DIC.xlsx` cuando termine de bajar.
  Con ese se corre el cruce definitivo y sale el archivo de cargue, con su
  piloto.
- Que el auditor decida dos cosas:
  - si se suben las 953 de confianza media (hoja POR_APROBAR);
  - si se suben como aceptadas las 56 que el ISABU aceptó, por $90.861.147.
- Las devoluciones del ISABU: el informe no las trae. Hay que pedirle al ISABU
  sus respuestas a las devoluciones de SANITAS.
- Para el ISABU: las 33 de 5 facturas que su informe no trae, y las 29 que no
  cuadran.
- Pasar el cruce a una herramienta del repositorio, con sus pruebas, cuando el
  caso real lo confirme. Hoy vive en la carpeta de trabajo del chat y se
  pierde si la máquina se reinicia.

#### LO QUE SIGUE
- Después del piloto, ver si al responder un registro repetido se cierran los
  otros. De eso depende cuánto tarda el cargue de las devoluciones.
