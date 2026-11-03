### SIIFA Socorro — el cargue de las respuestas del 22-10 (23-10)

**Lo que pidió el auditor:** subir a SIIFA las respuestas de la clínica Socorro
que venían en `OCT_SOCORRO_22102026_1.xlsx`, hoja SEP_OCT: 3.557 glosas, todas
con RE9901 y con el texto de la clínica.

**Lo que se encontró:** la hoja SEP_OCT junta glosas reportadas en septiembre y
octubre, y la mayoría ya estaba cargada en SIIFA. Todas dicen «sin respuesta»,
pero ese dato es viejo. Por la nota de OpenCode del 22-10 sobre Girón, la hoja
sale de juntar informes viejos de la carpeta, porque SIIFA no deja bajar uno
nuevo.

| Grupo | Glosas | Qué se hace |
|---|---|---|
| Ya cargadas el 19-10 | 1.784 | No se mandan otra vez |
| Ya cargadas el 30-09 | 860 | No se mandan otra vez |
| Fecha de formulación 09-11-2026 | 222 | Se cargan desde el 09-11 |
| EPS SURA, formuladas en marzo y subidas a SIIFA el 07-10 | 30 | Decide el auditor |
| **Nuevas: se cargan** | **661** | RE9901, $37.593.626, 223 facturas |

**Lo que cambió la clínica en lo ya cargado.** En 562 glosas que ya estaban en
SIIFA, la clínica escribe ahora otro texto. En 104 de ellas, por $4.830.741,
dice «SE ACEPTA», pero en SIIFA quedó «NO SE ACEPTA» con RE9901. SIIFA no deja
cambiar una respuesta enviada. Cómo se manejan lo decide el auditor: en la
conciliación, con nota crédito o en la subsanación, si la EPS reitera. La
lista está en la hoja YA_CARGADAS_CAMBIO_TEXTO del archivo de cargue.

**Verificación independiente antes de entregarlo**, con dos revisores: uno
para la clasificación y la fidelidad con la clínica, otro para el bot y las
reglas de SIIFA. Las 3.557 glosas quedan cada una en un solo grupo, y las 661
coinciden letra por letra con la clínica. El bot lee las 661 igual que en el
cargue del 19-10. Si se cargan el 23-10, ninguna queda fuera de plazo: el
primer vencimiento es el 28-10, con 41 glosas formuladas el 06-10. Para el
piloto se escogió la 34248600 (SANITAS, DHMB1210404, $13.600), representativa.
Las 30 de EPS SURA vencen el 29-10 si se cuenta desde que la EPS las subió a
SIIFA. Además, la clínica cambió el texto de DHMB1034921. Avisos sobre los
textos, que se cargan tal cual: 21 glosas que no son de tarifa llevan el texto
de tarifas, y 226 de tarifa llevan el texto de «servicio efectivamente
prestado».

**Entregable** (no va al repositorio; queda en la carpeta de trabajo del
chat): `CARGAR_SOCORRO_23OCT.xlsx`, con las hojas RESPUESTAS,
DECIDE_EL_AUDITOR, FECHA_FUTURA_NO_CARGAR, YA_CARGADAS_CAMBIO_TEXTO y LEEME.

**Cargue y verificación (23-10, 10:40).** El auditor cargó las 661. La
verificación de SIIFA dio 639 registradas, 0 con diferencias, 22 sin
respuesta y 0 que no aparecen. Quedaron 223 constancias en PDF en
`D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\EVIDENCIAS_23OCT`. Se entregó
el Word `CARGUE_SIIFA_SOCORRO_23OCT.docx`.

**Reintento (23-10, 10:50).** Se volvieron a mandar las 22 con `--saltar-csv`
de los dos reportes. La segunda verificación dio las 661 registradas, 0 con
diferencias y 0 sin respuesta. Se actualizó el Word con eso. Las constancias
en PDF de `EVIDENCIAS_23OCT` se sacaron a las 10:40, antes del reintento: en
las facturas de esas 22 todavía no aparece la respuesta.

**Informe de las 3.557** (pedido del auditor: «acomodando esas 3.000 y algo
aunque solo se hubieran subido pocas»). Se entregó el Word
`SIIFA_SOCORRO_RESPUESTAS_22OCT_3557.docx`, con el destino de cada glosa del
archivo de la clínica. 3.305 están registradas en SIIFA, por $149.034.444:
860 se respondieron el 30-09, 1.784 el 19-10 y 661 el 23-10. Quedan 252, por
$34.132.701: 30 de EPS SURA esperan la decisión del auditor y 222 tienen fecha
09-11. El total del archivo es $183.167.145 en 1.212 facturas.

**Lo subido en octubre, sin el HUS** (pregunta del auditor del 23-10).
Socorro: 2.721 el 19-10 y 661 el 23-10. Guane: 93 el 06-10 (las 91 más las 2
corregidas). Girón: ninguna. En total son 3.475 glosas por $146.226.006.
Para cobrar hay que tener en cuenta que la cuenta de septiembre ya incluyó
dos grupos de esos: las 91 de Guane del 06-10 y las 748 de Socorro «por
radicar». De esas 748, 526 se subieron el 19-10. Lo nuevo de octubre queda en
2.858 ítems, que a $20 dan $57.160.

**Cuenta de cobro de octubre.** El auditor decidió el 23-10 cobrar todo lo
subido en octubre, incluidas las 91 de Guane y las 526 de Socorro que ya
estaban en la cuenta de septiembre: «vamos a meter todo eso y hasta la
cantidad que subimos hoy». Se entregó `CUENTA_DE_COBRO_OCTUBRE_2026.docx`,
con el mismo modelo de la de septiembre: 3.475 ítems de 1.218 facturas, a $20,
que dan $69.500. Socorro aporta 1.183 facturas y 3.382 ítems; Guane, 35
facturas y 93 ítems. El corte es el 23-10. Lo que se suba después en octubre
no va en esta cuenta.

#### PENDIENTE
- Si hacen falta constancias de las 22 reintentadas, volver a correr
  `siifa_verificar_cargue.py` con `--constancias` en una carpeta nueva.
- Las 30 de EPS SURA formuladas en marzo ($27.929.622), entre ellas
  DHMB1034921: decidido el 27-10, van como dijo la clínica, con RE9901
  (OT-08). Se cargan con el comando del 27-10 antes del 29-10 (ver
  `2026-10-27_1342_siifa-giron-cargue-27-10.md`).
- Las 104 que la clínica ahora acepta y que en SIIFA quedaron como no
  aceptadas.
- Las 222 de fecha 09-11-2026, desde el 09-11.

#### LO QUE SIGUE
- Después del cargue, confirmar en SIIFA lo registrado.
