### nueva eps: lo que salió de la corrida de las 205 (17-12)

Yesid corrió la opción 6 (versión «17-12-2026 (3)») con las 205 facturas de su Excel
NUEVA EPS GLOSAS y subió los tres archivos: el índice de \\Prime, su copia con las 8
columnas y el detalle. Las 205 se hallaron. Se revisaron las 8 columnas, caso por caso,
sin sacar nombres ni documentos al chat.

**Lo que el robot marcaba mal (arreglado en la versión «17-12-2026 (9)»; opción 6:
«(4)»):**

1. **La fecha de nacimiento.** 11 facturas decían en la columna 3 «EL PDE TRAE OTRA
   FECHA DE NACIMIENTO». En casi todas, el PDE difería del RIPS en 1 a 4 días, con el
   mismo año y el mismo mes. La factura, la epicrisis y la historia decían la del RIPS:
   es digitación del PDE. Tres decían NO solo por eso: HUS574625, HUS582937 y
   HUS590556. Ahora la fecha sola va siempre por mirar, no retiene y dice cuánto difiere
   («1 día», «20 años»). Lo propuso Claude (P-338, cambia lo de la (8)).
2. **La lista de chequeo del HUS.** 15 de los 16 «otro tipo de documento» los escribía
   la lista de chequeo del HUS (GFI-FAC-FO-04) que va dentro del PDF del PDE; la
   autorización traía el tipo del RIPS. La columna 3 decía «EL PDE TRAE OTRO TIPO». Ahora
   dice «LA LISTA DE CHEQUEO DEL HUS (DENTRO DEL PDE) TRAE OTRO TIPO DE DOCUMENTO», por
   mirar (NE-20, P-339).
3. **El documento con una cifra distinta.** En HUS587009 la columna 3 decía «EL PDE ES
   DE OTRO PACIENTE». Pero el PDE es escaneado, y el número que leyó el OCR difiere del
   RIPS en una cifra. La CRC y la FEV traen el del paciente. En HUS587170 pasó con la
   historia, y retenía la factura para radicar. Ahora, si el número difiere en una o dos
   cifras y solo lo escriben hojas leídas con OCR, va por mirar: «EL DOCUMENTO SE PARECE
   AL DEL RIPS». En la letra del PDF sigue en rojo, con la nota (puede ser un gemelo).
   Lo propuso Claude (P-339).

**Lo que está bien leído y hay que mirar (no se cambió):**

- 39 «LA AUTORIZACIÓN ES DE OTRO SERVICIO» (NE-14). Por ejemplo, en HUS478543 hay
  laboratorios y consultas con la autorización de la estancia. En HUS591077, la estancia
  129A01 se facturó por 32 días sin autorización en el PDE, y el Anexo 3 pidió 7.
- HUS506492 y HUS511999: el PDE trae otro número, de 14 cifras, y todos los papeles del
  HUS traen el del paciente. Puede ser un recién nacido con otro documento. En HUS575017,
  ningún archivo trae el número del RIPS.
- HUS512705 y HUS533861: la HAM marca «otro paciente» por un número de 6 cifras que no
  parece un documento (fuera de las 8 columnas). Se dejó como está; falta ver la HAM.
- 4 «NO SE PUDO VERIFICAR» (HUS504467, HUS537765, HUS587017 y HUS586843): no se leyó
  ningún número de autorización en el PDE.
- Columna 1: 11 «OJO, el régimen no cuadra». En 7 de ellas el PDE dice a la vez
  «COTIZANTE» y «SUBSIDIADO». Puede ser una lectura mala del robot; para saberlo hace
  falta ver un PDE (por ejemplo el de HUS537765).
- Columnas 6 y 8: sus «por mirar» son casi todos de forma. En la 6, insumos (FMQ) sin
  número de autorización en el RIPS (P-337). En la 8, papeles escaneados que no se
  puede saber qué son.

**La verificación completa de la (9): VERDE.** 41.308 pruebas pasaron, 95 se saltaron y
ninguna falló (17-12-2026, de 17:20 a 17:49 UTC, sobre main 1379dfae más el #1553 y el
#1554 en su versión 9). La cobertura de `glosa_service.py` quedó en 88,61 %, sobre su
piso de 88,30 %. Las 2 pruebas del aviso de versión que dejaron ROJA la de la (8)
pasaron esta vez.

**Fusionado.** Yesid fusionó el #1553 y el #1554 el 17-12-2026 a la 1:00 p. m. (hora de
Colombia). Los 14 archivos del ZIP de la (9) que él tiene son iguales a los que quedaron
en main: se compararon uno por uno, sin contar los finales de línea.

**El Excel corregido, sin volver a correr el robot (17-12-2026, en la tarde).** Yesid
reclamó su Excel: «donde esta mi excel con el informe que pedi hace como 5 horas» (P-340).
Se le entregó en el chat `NUEVA EPS GLOSAS_VERIFICADO_17122026_CORREGIDO.xlsx`. Es su
Excel de la corrida de las 11:46, con la columna 3 puesta al día con las reglas de la (9).
Los cambios salen de lo que ya decía el DETALLE de esa misma corrida (hojas HALLAZGOS y
SOPORTES), sin volver a leer los PDF.

- Cambiaron 26 celdas, todas de la columna 3: 11 por la fecha de nacimiento, 15 por la
  lista de chequeo y la de HUS587009.
- Salieron del rojo HUS574625, HUS582937, HUS590556 y HUS587009.
- La columna 3 quedó en 51 no cuadra, 74 por mirar y 80 bien. Antes era 55, 70 y 80.
- Se comparó celda por celda con el de las 11:46. Las otras columnas, los 205 renglones
  y la Hoja2 quedaron iguales.
- La hoja nueva CAMBIOS trae cada celda con lo que decía, lo que dice ahora y el renglón
  del DETALLE de donde sale. La hoja LEEME lo explica arriba y dice que P-338 y P-339 los
  decide Yesid.
- **Yesid las dejó fijas.** Al entregarle el Excel se le preguntó «¿Deja fijas esas dos
  reglas, P-338 y P-339?», y contestó «Dejar las reglas» (17-12-2026). Quedó en
  DECISIONES como NE-23. El LEEME del Excel que ya tiene dice «decide Yesid», porque se
  armó antes; no se le mandó otra versión por eso.
- El script se usó una sola vez y no se guardó en el repositorio: trabaja sobre su Excel,
  y la (9) ya aplica esas reglas al correr. Que una corrida de verdad de la (9) dé lo
  mismo en esas celdas no se ha comprobado.

#### PENDIENTE

- Para tener el informe ya no hace falta volver a correr la opción 6: está el Excel
  corregido. Correrla con el ZIP de la (9) sirve para comprobar que da lo mismo, y va
  rápido porque lo leído queda guardado.
- Si Yesid quiere mandar un PDE de los del régimen (HUS537765). P-338 y P-339 ya las
  decidió (NE-23).
- P-340, que propuso Claude con su reclamo: el informe que pide va primero y, si se
  puede, se arma aquí. Lo decide Yesid.
- El arreglo de fondo de la prueba del aviso de versión (14-12) ya se subió, en el #1556
  (bitácora `2026-12-14_1806_aviso-de-version-nueva-la-prueba-que-fallaba-a-veces.md`).
  Fusionarlo le corresponde a Yesid. Mientras no se fusione, la batería puede volver a
  salir ROJA por esa prueba.

#### LO QUE SIGUE

- Con la corrida de la (9), comprobar que las tres facturas pasaron de NO a lo que les
  toca y que HUS587009 ya no dice «otro paciente».
- Si sube el PDE de HUS537765, mirar cómo escribe el régimen y ajustar la columna 1 si
  el robot lo lee mal.

#### CHANGELOG

- `tools/revision_previa_nueva_eps.py` (versión «17-12-2026 (9)»):
  - `revisar_nacimiento` anota siempre en amarillo y agrega «Diferencia con el RIPS: …»
    con `_cuanto_difiere`;
  - `revisar_tipo_documento` usa `TIPO_DOC_LISTA_CHEQUEO` cuando todas las hojas con el
    otro tipo son la lista de chequeo;
  - `_otro_documento` y `_documento_parecido` (con `cae.cifras_distintas`) separan el
    número parecido leído con OCR (`DOC_PARECIDO`, amarillo) del de otro paciente.
- `tools/verificar_glosas_nueva_eps.py` (versión «17-12-2026 (4)»): `DATOS_DEL_PACIENTE`
  con los dos hallazgos nuevos. `_dato_del_paciente` dice cuánto difiere la fecha y en
  cuántas cifras el documento. La columna 3 no repite «NO SE LEYÓ EL DOCUMENTO» si ya
  dice que se parece.
- `tools/radicar_nueva_eps.py`: versión (9). `tools/LEEME_radicar_nueva_eps.txt`.
- Pruebas con números y fechas inventados en `tests/test_tools/test_revision_previa_nueva_eps.py`
  y `tests/test_tools/test_verificar_glosas_nueva_eps.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-338 al día y P-339.
- Después de la entrega del Excel corregido:
  - `docs/DECISIONES_DEL_AUDITOR.md`: NE-23 (Yesid dejó fijas P-338 y P-339, que quedan
    como resueltas), P-340 y, en la sección 6, el comentario de
    `revision_previa_nueva_eps.py` que todavía dice «mientras Yesid decide»;
  - `tools/LEEME_radicar_nueva_eps.txt`: dice NE-23. El LEEME del ZIP de la (9) que
    tiene Yesid dice «mientras Yesid decide»; el robot es el mismo.
