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
- Hoja RESPUESTAS: 2.722 glosas por $107.609.912, con código RE9901, como en
  el cargue de Socorro del 30-09. Van ordenadas de la formulación más vieja a
  la más nueva. Incluyen las 529 con fecha 09-10-2026, que ya pasó.
- Hoja FECHA_FUTURA_NO_CARGAR: 222 glosas de SANITAS por $6.203.079, con
  fecha 09-11-2026. Se cargan desde ese día.

**Se arregló la revisión previa al cargue** (`siifa_revisar_antes_de_cargar.py`).
Cuando la respuesta iba sin fecha, la revisión suponía que la fecha del día
siempre es posterior a la formulación, y dejaba pasar las 222 de noviembre.
SIIFA las habría rechazado. Ahora las separa con su motivo. Se comprobó con
el archivo real: separa justo esas 222.

#### PENDIENTE
- **Cargar las 2.722 en SIIFA:** primero el piloto de 1 y después el cargue
  completo.
- **Cargar las 222 de fecha 09-11-2026** desde el 09-11.
- **Las 8 devoluciones de Socorro** siguen sin respuesta de la clínica.
- **DHMB1034921** (EPS SURA, $423.000): la glosa se formuló el 13-03 y la EPS
  la subió a SIIFA el 07-10. Le toca al auditor decidir si se alega que la
  EPS la registró tarde. Va con la respuesta de la clínica.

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
