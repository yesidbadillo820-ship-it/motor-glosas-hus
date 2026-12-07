### Las plantillas del FURIPS, pasadas a JSON (07-12)

**07-12-2026.** Yesid subió dos Excel y pidió: «convierteme cada uno de esos archivos en
formato json». Son del frente ADRES/FURIPS. Los dos son de la misma factura, HUS593343:

- `Plantilla_FUR_Primera_Vez.xlsx`: hoja «Prevalidador», 62 campos y una fila. Trae
  los datos de la víctima, del evento, del propietario y del conductor.
- `Plantilla_SER.xlsx`: hoja «Hoja», los 13 campos del FUR de servicios y 20 filas.

**Lo que se hizo.** Cada Excel quedó en su propio JSON. Cada fila es un objeto, con los
títulos de la fila 1 como nombres de campo y en el mismo orden:

- los valores van tal como están guardados en el Excel, todos como texto; así no se
  pierden los ceros a la izquierda, como en «01»;
- la celda vacía queda en null, y están todos los campos aunque estén vacíos.

Se comprobó celda por celda que cada JSON dice lo mismo que su Excel:

- FUR: 62 celdas, 19 vacías;
- SER: 260 celdas, 40 vacías.

Los JSON se le entregaron en el chat. **No se guardaron en el repositorio:** el FUR
trae los datos personales del paciente.

**Lo que no cuadra (mandamiento 8).** El robot del motor que arma el FUR de servicios
(`tools/adres/generar_fur_servicios.py`) escribe el campo
«Descripción_del_servicio_o_elemento_reclamado» con tilde. La plantilla de Yesid lo trae
sin tilde: «Descripcion_…». Los otros 12 campos son iguales, y en el mismo orden. Si
ADRES exige el nombre exacto, el archivo del robot no le serviría con ese campo. No está
comprobado cuál es el oficial.

**Lo decidió Yesid, y se arregló el robot (07-12).** Yesid: «si es el de la plantilla,
arregle el robot» (AD-28 de `docs/DECISIONES_DEL_AUDITOR.md`). El robot ya escribe
«Descripcion_del_servicio_o_elemento_reclamado» sin tilde, en el encabezado y en cada
fila. Una prueba compara los 13 encabezados con los de la plantilla, en su orden. Otra
mira que la descripción quede en su columna del Excel: si el nombre cambiara en un lado y
no en el otro, esa columna saldría vacía sin que nadie lo notara. Con el código de
antes, las 3 pruebas fallan.

**El Excel del robot, igual a la plantilla (07-12).** Además del nombre, el Excel del
robot se diferenciaba de la plantilla en tres cosas: la hoja se llamaba «FUR_SERVICIOS»;
la fila 2 era una leyenda («AUTO (RIPS)» / «← completar»), con los servicios desde la
fila 3; y traía una hoja «INFO». Subido tal cual, el prevalidador habría leído la fila 2
como un servicio. Se le preguntó a Yesid si se sube tal cual. Contestó: «se sube tal
cual, déjelo igual a la plantilla» (AD-29).

Ahora sale como la plantilla:

- una sola hoja, «Hoja»;
- los títulos en la fila 1 y un servicio por fila desde la 2;
- todo como texto, y la celda sin dato, vacía;
- la letra Century Gothic 11, el fondo azul claro de los títulos, el ancho 21,43 y el
  filtro.

Lo que decían los colores y la hoja INFO lo dice ahora el programa al terminar: qué
completar y qué revisar (lo propuso Claude).

**Probado contra la plantilla de verdad.** Con los mismos datos de la `Plantilla_SER.xlsx`
de Yesid, el robot armó un Excel. Se comparó con la plantilla celda por celda: 273
celdas, con sus valores, tipos, letra, fondo, anchos y filtro. Son iguales. Las pruebas
pasaron de 3 a 6; con el robot de antes fallan 4.

**Fusionado el 07-12 en el PR #1441.** La batería había quedado en VERDE: 38.041 pruebas,
en 17 minutos y 11 segundos. Las revisiones de GitHub no arrancaron por el cobro de la
cuenta; se dejó dicho en un solo comentario del PR.

#### PENDIENTE

- Correr el robot en el PC con una factura de verdad y subir ese único Excel al
  prevalidador, como piloto de 1 (mandamiento 12). Hasta ahora se probó con la plantilla
  y con datos de ensayo, no con un RIPS real.

#### LO QUE SIGUE

- Si Yesid necesita el JSON en otra forma para cargarlo, se ajusta a esa forma. Por
  ejemplo, el FUR con sus servicios adentro, o "" en lugar de null.

#### CHANGELOG

- `tools/adres/generar_fur_servicios.py`:
  - «Descripcion_del_servicio_o_elemento_reclamado» sin tilde, en `COLUMNAS` y en
    `fila_desde_linea` (AD-28);
  - `escribir_excel(filas, ruta)` arma el Excel igual a la plantilla, sin la leyenda,
    los colores de auto/manual ni la hoja INFO (AD-29); ya no recibe `meta`;
  - `HOJA`, `LETRA`, `TAMANO_LETRA`, `FONDO_TITULOS` y `ANCHO_COLUMNA`: la forma de la
    plantilla;
  - `QUE_COMPLETAR`: lo que el programa dice al terminar.
- `tests/test_tools/test_generar_fur_servicios.py` (nuevo, 6 pruebas).
- `tools/adres/README.md`: el Excel igual a la plantilla.
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-28 y AD-29.
