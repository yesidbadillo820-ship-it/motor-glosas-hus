### SIIFA Socorro — el cargue de las 2.944 respuestas del 13-10 (19-10)

**Lo que pidió el auditor:** subir a SIIFA lo que respondió la clínica Socorro
(`NUEVO_SOCORRO_13OCT_SIFA.xlsx`).

**Lo que se encontró:**
- La clínica respondió 2.944 glosas: 2.925 de SANITAS, 15 de COLSANITAS, 3 de
  Seguros de Vida SURA y 1 de EPS SURA. Todas dicen «NO SE ACEPTA».
- Se cruzaron una por una con el informe de SIIFA del 13-10. Todas estaban
  sin respuesta, y con la misma factura, valor, causal y fecha.
- No vienen las 8 devoluciones pendientes de Socorro: 7 de SANITAS y 1 de
  Seguros de Vida SURA.

**El archivo de cargue, `CARGAR_SOCORRO_19OCT.xlsx`** (no va al repositorio;
queda en la carpeta de trabajo del chat):
- Hoja RESPUESTAS: 2.721 glosas por $107.186.912, con código RE9901, como en
  el cargue de Socorro del 30-09. Van ordenadas de la formulación más vieja a
  la más nueva. Incluyen las 529 con fecha 09-10-2026, que ya pasó: 526 son
  el error de SANITAS y 3 son de verdad de ese día.
- Hoja DECIDE_EL_AUDITOR: la glosa de EPS SURA DHMB1034921 (ver abajo).
- Hoja FECHA_FUTURA_NO_CARGAR: 222 glosas de SANITAS por $6.203.079, con
  fecha 09-11-2026. Se cargan desde ese día.

**Verificación independiente antes de entregarlo** (tres revisores, cada uno
con un ángulo distinto: fidelidad con la clínica, lectura del bot y reglas de
SIIFA). Las 2.944 respuestas coinciden letra por letra con las de la clínica.
El bot las lee igual que el cargue del 30-09, que entró bien. Lo que salió y se
corrigió:
- **El piloto de 1 habría mandado la glosa de EPS SURA** que el auditor tiene
  que decidir: DHMB1034921, $423.000, formulada el 13-03 y subida a SIIFA el
  07-10. Salió a la hoja DECIDE_EL_AUDITOR, **sin código**, para que el bot la
  salte aunque se cargue esa hoja por error. El piloto se hace con
  `--solo-id 33277559` (SANITAS).
- **La fecha de respuesta.** La guía de SIIFA dice que va la del día en que se
  respondió de verdad, no la de hoy (`docs/CONTEXTO_SIIFA.md`, 5.ter). El
  archivo de la clínica quedó guardado el 15-10 por «HRMB Socorro - Ventanilla
  Unica». Contando 15 días hábiles desde la formulación, con la fecha del
  cargue (19-10) quedan fuera de plazo 625 glosas por $16.025.319. Con 15-10
  solo quedan 23. Se entregaron dos archivos, y cuál se sube lo decide el
  auditor: `CARGAR_SOCORRO_19OCT.xlsx`, sin fecha, y
  `CARGAR_SOCORRO_19OCT_FECHA_15OCT.xlsx`.
- **El menú de doble clic `CARGAR_SIIFA.cmd`** se saltaba la pregunta de con
  qué IPS trabajar cuando reportlab ya estaba instalado. Se arregló.
- **SIIFA no «pisa» una respuesta ya enviada:** la rechaza con «ya tiene un
  registro previo». Lo que se mande dos veces sale en ERROR y no cambia nada.
  La guía decía lo contrario; se corrigió.
- **Para que el auditor lo sepa:** 1.406 glosas de SANITAS formuladas del 22
  al 30-09 se subieron a SIIFA el 05-10, de 3 a 9 días hábiles después,
  cuando la EPS tiene 48 horas hábiles. Ningún texto de la clínica alega
  extemporaneidad. Además, el texto de tarifas de la clínica va también en
  126 glosas de copago y facturación, y en 15 de COLSANITAS nombra a «EPS
  SANITAS». Se cargó tal cual lo escribió la clínica.

**Se arregló la revisión previa al cargue** (`siifa_revisar_antes_de_cargar.py`).
Cuando la respuesta iba sin fecha, la revisión suponía que la fecha del día
siempre es posterior a la formulación, y dejaba pasar las 222 de noviembre.
SIIFA las habría rechazado. Ahora las separa con su motivo. Se comprobó con
el archivo real: separa justo esas 222.

**Cargue hecho.** El auditor corrió el piloto (1 glosa) y después el resto. El
bot terminó con «2720 OK, 0 con error» (`reporte_socorro_19oct.csv`, en
`D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO`). Con el piloto suman las
2.721 de la hoja RESPUESTAS.

**Verificado en SIIFA el 19-10 a las 10:01** con `siifa_verificar_cargue.py`
(OT-03): 2.721 registradas, 0 con diferencias, 0 sin respuesta y 0 que no
aparecen. Quedaron 964 constancias en PDF en
`D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO\EVIDENCIAS_19OCT`. Se entregó
el informe en Word, `CARGUE_SIIFA_SOCORRO_19OCT.docx`, con lo cargado, la
verificación, el plazo y lo pendiente. Contando 15 días hábiles desde la
formulación, 625 glosas por $16.025.319 se respondieron después del plazo.
Contando desde el día en que la EPS las subió a SIIFA, todas quedaron a tiempo.

#### PENDIENTE
- Confirmar con cuál de los dos archivos se cargó. Con los comandos que se
  dieron fue `CARGAR_SOCORRO_19OCT.xlsx`, sin fecha, así que en SIIFA queda la
  del 19-10. La verificación no compara fechas cuando el archivo va sin fecha:
  la que quedó en SIIFA está en la columna FECHA_EN_SIIFA de
  `verificacion_socorro_19oct.xlsx`.
- **Cargar las 222 de fecha 09-11-2026** desde el 09-11.
- **Las 8 devoluciones de Socorro** siguen sin respuesta de la clínica.
- **DHMB1034921** (EPS SURA, $423.000): la glosa se formuló el 13-03 y la EPS
  la subió a SIIFA el 07-10. Le toca al auditor decidir si se alega que la
  EPS la registró tarde (RE9502) o si va como las demás (RE9901). Está en la
  hoja DECIDE_EL_AUDITOR, sin código.

#### LO QUE SIGUE
- Después del cargue, bajar lo pendiente (`--sin-respuesta`) y confirmar que
  quedaron registradas.

#### CHANGELOG
- `tools/siifa_revisar_antes_de_cargar.py`: `revisar()` recibe `hoy`, el día
  del cargue. Si la respuesta va sin fecha y la formulación es posterior a
  ese día, la fila sale a REVISAR con el motivo «Formulada con fecha futura».
- `tests/test_tools/test_siifa_revisar_antes_de_cargar.py`: 2 pruebas nuevas.
  La de fecha futura falla con el código anterior.
- `tools/README_siifa.md`: la tabla de lo que revisa incluye la fecha futura.
- `tools/CARGAR_SIIFA.cmd`: con reportlab instalado ya no salta a
  `:credenciales`; va a `:elegirips`. Prueba nueva en
  `tests/test_tools/test_cargar_siifa_cmd.py`: ningún salto anterior a
  `:elegirips` cae en los pasos de después. Falla con la versión anterior.
- `tools/siifa_revisar_antes_de_cargar.py` y `tools/README_siifa.md`: lo ya
  respondido no se «pisa»; SIIFA lo rechaza («ya tiene un registro previo»).
