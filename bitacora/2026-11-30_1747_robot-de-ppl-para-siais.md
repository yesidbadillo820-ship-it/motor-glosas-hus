### El robot de PPL para SIAIS: contesta renglón por renglón con lo que tiene el motor (30-11)

**De dónde sale.** Yesid, 30-11: «vamos a cuadrar el motor para que radique de PPL». Ese
día escogió cómo trabaja el robot (OT-13, en `docs/DECISIONES_DEL_AUDITOR.md`):
- solo por «Individual», porque el usuario del HUS no tiene permiso para la masiva;
- lo que pase de 2.000 caracteres no se sube, y queda para revisar;
- el adjunto es el PDF del motor;
- el valor sustentado es la glosa menos lo aceptado.

Para armarlo mandó la página de SIAIS guardada con «Responder glosa» abierto
(`siais_responder.html`). Se le dio una línea para la consola que la descarga, porque
copiar al portapapeles no le funcionó.

**Lo que se vio en esa página.**
- El código de respuesta es una lista (select2). RE9901 es la opción 8.
- Al escoger el código, SIAIS pone solo lo aceptado y lo sustentado. Con RE9901, RE9502,
  RE9501, RE9601 o RE9602 pone $0 aceptado y la glosa como sustentado. Con RE9701 o
  RE9702 acepta todo. Con RE9801 deja escribir lo aceptado.
- La observación pide entre 10 y 2.000 caracteres.
- El adjunto se sube apenas se escoge, en PDF o imagen, hasta 2 por renglón. Va a
  `/disan/respuesta/adjunto`.
- «Responder» va a `/disan/respuesta/create` y contesta si quedó. En el último renglón
  de la factura, la ventana dice «Factura Respondida».

**Lo que se hizo.** `tools/radicar_ppl_siais.py` y `tools/ABRIR_CHROME_SIAIS.cmd`.
- **El Chrome:** el robot se engancha al Chrome que abre el .cmd, donde el auditor
  entró a SIAIS y escogió la IPS, el radicado y la factura.
- **De dónde saca cada respuesta:** del motor, el escrito de cada renglón (en las CL, el
  de la médica que se pegó), su código y lo aceptado. También arma el PDF radicable de
  la factura.
- **Cómo empareja:** cada renglón de SIAIS va con el del motor por código y valor. Si
  dos renglones del motor tienen el mismo código y valor y respuestas distintas, no
  adivina.
- **Lo que comprueba en cada renglón:**
  - que la ventana sea de esa factura y ese valor;
  - lo que SIAIS puso de aceptado y sustentado;
  - que la observación quedó completa;
  - que el PDF se subió;
  - lo que respondió SIAIS.
- **El freno contra contestar dos veces:** si el renglón sigue en la tabla después de
  contestarlo, se detiene.
- **Cómo se corre:** sin `--aplicar` solo ensaya. Con `--max-renglones 1` es el piloto.
  Deja un informe CSV y el PDF en `--salida`.

**Prueba.** Hay 27 pruebas en `tests/test_tools/test_radicar_ppl_siais.py`:
- cómo se leen los renglones y los valores;
- qué se sube y qué se deja para revisar;
- cómo se emparejan, con renglones iguales y distintos;
- la lectura del motor y el PDF, con la factura inventada de las pruebas de pegar
  escritos.

La parte del navegador no se ha corrido contra SIAIS de verdad: eso es el piloto.

**El primer ensayo (01-12, 8:02 a. m.).** Se fusionó el #1335 y Yesid corrió el
ensayo justo después de abrir `ABRIR_CHROME_SIAIS.cmd`. El robot sí encontró el Chrome
del puerto 9222, pero paró de una: «No encontré SIAIS con "Respuesta Glosa →
Individual" abierto en el Chrome del robot». No dijo qué veía. Lo más probable es que
SIAIS no estuviera abierto todavía en esa ventana, que es un Chrome aparte, con otro
perfil y sin la sesión del Chrome de siempre.
- Ahora el robot espera hasta 5 minutos (`--espera-minutos`) a que el auditor entre a
  SIAIS y escoja la factura, y cada medio minuto dice qué ve: ninguna pestaña de SIAIS,
  la pantalla de entrada, otra página de SIAIS u otra factura escogida.
- 5 pruebas nuevas, 32 en total.

**El ensayo de verdad (01-12, 8:05 a. m.).** Con SIAIS abierto en la ventana del robot
y la factura escogida, el ensayo leyó los 6 renglones y dijo «contesta con RE9901» en
los 6. Los caracteres de cada uno (746, 1.377, 968, 964, 964 y 894) son los de los
textos de la médica del trámite 197774, sin el `_x000d_`: lo que el robot va a subir es
lo que se pegó en el motor. No tocó nada en SIAIS.
- El primer renglón que contestaría el piloto es el CL0101 de $1.315.200 (habitación),
  cuyo texto dice «INICIO EL 29/11/2026». Se le avisó a Yesid antes del piloto: decide
  él si va así o lo corrige primero con la médica.

**El piloto (01-12, 8:31 a. m.).** Yesid corrió `--aplicar --max-renglones 1`. El
robot armó el PDF de la factura (`HUS0000577048.pdf`) y fue al CL0101 de $1.315.200,
pero paró antes de llenar nada: «No se abrió "Responder glosa" al hacer clic en el
renglón». **No se envió nada a SIAIS.**
- La causa está en la página que mandó Yesid: en SIAIS el clic en el renglón solo lo
  selecciona, y «Responder glosa» se abre con el botón del libro (📖), el primero de
  los cuatro de arriba de la tabla (`buttons-prestador-create`), que se habilita
  cuando hay un renglón seleccionado.
- Ahora el robot selecciona el renglón (sin tocarlo si ya estaba seleccionado,
  porque el clic alterna la selección), espera a que el libro se habilite y lo usa.
- Con este arreglo también entraron dos rojos de la revisión del 01-12: el `except`
  de la pestaña que carga sin su nota `# adorno`, y la prueba del tablero de las
  fechas al revés, que fallaba todos los días 1 del mes (ese día pide hasta mañana).

**La primera respuesta en SIAIS (01-12, 8:36 a. m.).** Yesid volvió a correr el piloto
con el robot de antes (el arreglo del libro no estaba fusionado). Mientras el robot
esperaba la ventana, él la abrió con el libro (📖), y el robot siguió solo: código,
valores, observación, PDF y «Responder». SIAIS contestó «La Glosa fue Respondida
Exitosamente!» y el CL0101 de $1.315.200 salió de la tabla; quedan 5 renglones.
- Yesid: «eso lo debe hacer ella el bot». Es el arreglo del libro, en el PR.
- El robot escribió «(factura respondida)» porque SIAIS devolvió un segundo dato
  mayor que cero. No es cierto: quedan 5 renglones. Se corrige ese letrero.

#### PENDIENTE
- **El piloto con la HUS0000577048**, primero el ensayo y después un renglón, con la
  orden de Yesid. Hay que mirar en SIAIS y en «Reporte Glosas IPS» cómo quedó. Puede que
  el renglón contestado siga en la tabla: entonces el robot para, y hay que ver cómo lo
  marca SIAIS.
- **Marcar en el motor como radicado** lo que se contestó en SIAIS. El robot todavía no
  lo hace.
- **Escoger la factura en SIAIS** (IPS, radicado y factura) todavía lo hace el auditor.
- **El nombre y el cargo del funcionario** van en blanco hasta que Yesid diga otra cosa.

#### LO QUE SIGUE
- La salida del ensayo de Yesid con la HUS0000577048.

#### CHANGELOG
- `tools/radicar_ppl_siais.py` (nuevo): `respuestas_del_motor()`, `guardar_el_pdf()`
  (con `pdf_radicable`), `emparejar()`, `pendientes()`, `Respuesta.por_que_no()` y la
  parte de SIAIS (`pagina_de_siais`, `leer_la_tabla`, `contestar`). Los pesos se leen
  con `tools/_dinero.py`.
- `tools/ABRIR_CHROME_SIAIS.cmd` (nuevo): el Chrome con el puerto 9222 en SIAIS, igual
  que el del SIA de la ADRES.
- `tests/test_tools/test_radicar_ppl_siais.py` (nuevo): 27 pruebas.
