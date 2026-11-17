### SIIFA Socorro — el cargue de las 1.016 glosas pendientes al 13-11, con las respuestas de la clínica (17-11)

**Lo que pidió el auditor:** «tenemos para subir de socorro». Mandó
`PENDIENTES_13NOV.xlsx`, el informe de SIIFA de lo que Socorro tenía sin
responder (`--sin-respuesta`). La clínica le llenó el código y el texto de
respuesta, y se guardó el 17-11.

**Lo que trae:**
- 1.018 glosas, todas sin respuesta en SIIFA.
- Las 9 devoluciones del informe salen en la hoja RESUMEN, pero no en la hoja
  SEGUIMIENTOS. Siguen sin respuesta: 7 de SANITAS, 1 de Seguros de Vida SURA
  y 1 de EPS SURA, esta última nueva.
- No está ninguna de las 303 del 03-11, así que ese cargue entró.

**El archivo**, `CARGAR_SOCORRO_17NOV.xlsx`, no va al repositorio; queda en la
carpeta de trabajo del chat. La hoja RESPUESTAS trae 1.016 glosas, por
$66.981.101 en 460 facturas, con el código y el texto de la clínica:
- **763 nuevas de SANITAS** ($34.626.046). Las subió a SIIFA del 23-10 al 06-11.
- **222 de SANITAS con fecha 09-11-2026** ($6.203.079, 79 facturas). Coinciden
  en número, facturas y valor con las que estaban apartadas desde el 19-10. Ya
  se pueden cargar.
- **28 de EPS SURA de marzo** ($25.932.576). Siguen sin respuesta en SIIFA,
  así que el cargue del 27-10 no entró o no se corrió. Van como dijo la clínica
  (OT-08).
- **3 de FAMISANAR**, factura DHMB1202123 ($219.400). Vencieron el 22-10.

**Vencimientos**, a 15 días hábiles desde que la EPS las subió a SIIFA:
- **68 vencen el 17-11, el mismo día del cargue**;
- 277 vencen el 18-11, 373 el 19-11, 41 el 20-11, 1 el 23-11 y 3 el 30-11.

Van primero las que vencen hoy. El piloto es la 34461262 (DHMB1210400, TA0801,
$4.900), en la primera fila.

**Revisión.** El archivo se revisó con `revisar()`. El bot lo lee y saca las
1.016 filas. Código y texto son iguales a los de la clínica en todas, salvo
un recorte:
- un texto de 1.722 caracteres (DHMB1196444, SA5601, $34.888) se cortó por el
  medio con «[...]» y conserva entera la conclusión. Lo hizo Claude, como en el
  HUS el 28-10;
- 1 glosa la acepta la clínica con RE9702 (DHMB1224861, $5.000);
- avisos que van tal cual: 59 glosas que no son de tarifa llevan el texto de
  tarifas, y 60 dicen «SE ADJUNTA SOPORTE».

**Para decidir el auditor:** las 2 de EPS SURA de marzo DHMB1049970 y
DHMB1057270 (AU2103, $1.997.046) están en la hoja DECIDE_EL_AUDITOR, sin
código. La clínica puso RE9701, que es de devolución, y SIIFA no lo recibe en
una glosa. El texto dice «IPS ACEPTA GLOSA» y termina en «SUBSANADA». Antes,
en el archivo del 22-10, la clínica las tenía como «NO SE ACEPTA». Se le
preguntó si van con RE9702 o con RE9901.

**El piloto falló (17-11, 10:43).** SIIFA contestó: «La fecha de respuesta no
puede ser superior a la fecha actual». El archivo iba sin fecha, y en ese caso
el bot manda la hora del PC en UTC (`siifa_client._ahora_iso`). Se rehízo con
FECHA_RESPUESTA = 17-11-2026 en las 1.016 filas, que es el día en que la
clínica guardó sus respuestas. El bot la manda como «17-11 a las 12:00 UTC».

La causa no está comprobada. Hay dos explicaciones posibles:
- el reloj del PC va unos segundos adelante del de SIIFA;
- SIIFA compara contra la hora de Colombia sin tener en cuenta la «Z».

**Se comprobó:** con la fecha escrita (17-11, 12:00 UTC) el piloto volvió a
fallar a las 10:49, y el reloj del PC estaba bien. SIIFA ve «12:00» como
posterior a las 10:49 de Colombia. La validación es nueva, porque hasta el
03-11 las cargas sin fecha entraban.

Además, el auditor corrió el cargue completo sin que el piloto saliera bien.
Lo paró con Ctrl+C después de 17 errores, sin que se subiera nada.

**Arreglo del bot** (`siifa_client.fecha_respuesta_iso`): la fecha de hoy va a
las 05:00 UTC, que es la medianoche de Colombia. Así queda en el pasado y en
el mismo día, lea SIIFA la hora como UTC o como hora de Colombia. Las fechas
pasadas siguen a las 12:00 UTC, como siempre. Ya no hace falta cargar «antes
de las 7 de la noche».

**El auditor pidió también** saber qué glosas ya respondidas ratificó la EPS,
para mandar la subsanación. Se le dieron los comandos para bajar el informe
completo de cada IPS y pasarlo por `siifa_estado_tramite.py
--solo-accion-hus`.

**Cargue hecho y verificado (17-11, 11:22)**, ya con el bot arreglado (PR
#1171) y el autodespliegue corrido:
- el piloto salió OK, y las demás dieron «1015 OK, 0 con error»
  (`reporte_socorro_17nov.csv`);
- la verificación dio 1.016 registradas en SIIFA, 0 con diferencias, 0 sin
  respuesta y 0 que no aparecen;
- quedaron 460 constancias en PDF en
  `D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\EVIDENCIAS_17NOV`;
- las 68 que vencían el 17-11 entraron ese mismo día.

**Las 2 de EPS SURA (17-11).** El auditor decidió «RE9901 las dos de SURA».
Quedó en OT-08 del registro de decisiones. Se entregó
`CARGAR_SOCORRO_SURA2_17NOV.xlsx`, con las 2, RE9901 y el texto de la clínica
sin cambios. Se le avisó que ese texto empieza «IPS ACEPTA GLOSA», mientras
que RE9901 dice que el hospital no acepta.

**Las 2 de EPS SURA se subieron (17-11).** El auditor dijo «ya pase esa»; no
se vio la pantalla de la verificación.

**Informe en Word, sin membrete (17-11).** El auditor pidió «el informe en word
sin formato de sinac de que ya todo se subio». Se entregó
`INFORME_CARGUE_SIIFA_17NOV_SOCORRO_GIRON.docx`, de 3 páginas, en la carpeta
de trabajo del chat:
- Socorro: 1.018 glosas, 462 facturas, $68.978.147;
- Girón: 11 glosas, 7 facturas, $953.265;
- total: 1.029 glosas, por $69.931.412.

Trae la verificación, los plazos, las decisiones del auditor y lo único
pendiente: 9 devoluciones de Socorro por $1.472.734, sin respuesta de la
clínica.

#### PENDIENTE
- Los informes de las glosas ratificadas de las 4 IPS, para armar la subsanación.
- La pantalla de la verificación de las 2 de EPS SURA (el auditor dijo que ya las subió).
- Las 9 devoluciones de Socorro siguen sin respuesta de la clínica.
- Los informes de Guane y HUS del 13-11 (el de Girón ya se cargó el 17-11).

#### LO QUE SIGUE
- Sumar las 1.029 del 17-11 (Socorro y Girón) al informe de cargues de noviembre.

#### CHANGELOG
- `tools/siifa_client.py`: nueva `fecha_respuesta_iso(dia, hoy=None)` y la
  constante `COLOMBIA` (UTC-5 fijo, sin depender de `tzdata`). `_ahora_iso()`
  manda hoy a las `T05:00:00Z`, ya no la hora UTC del momento.
- `tools/responder_glosas_siifa.py`: `_fecha_iso()` usa
  `fecha_respuesta_iso()`.
- `tests/test_tools/test_responder_glosas_siifa.py`: 5 pruebas: fecha pasada,
  fecha de hoy, fecha futura, archivo sin fecha y la fecha del Excel.
- `docs/CONTEXTO_SIIFA.md`: la nueva validación de SIIFA.
