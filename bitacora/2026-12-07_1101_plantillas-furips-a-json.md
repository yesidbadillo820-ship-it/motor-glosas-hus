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

#### PENDIENTE

- El Excel del robot se diferencia de la plantilla en otras tres cosas, que no se
  tocaron:
  - la hoja se llama «FUR_SERVICIOS»; en la plantilla, «Hoja»;
  - la fila 2 es una leyenda («AUTO (RIPS)» / «← completar») y los servicios empiezan en
    la fila 3;
  - trae una hoja «INFO».

  Si ese Excel se sube tal cual al prevalidador, la fila 2 saldría como un servicio. Falta
  saber si se sube tal cual o si sus datos se pasan a la plantilla. Se le preguntó a
  Yesid.

#### LO QUE SIGUE

- Si Yesid necesita el JSON en otra forma para cargarlo, se ajusta a esa forma. Por
  ejemplo, el FUR con sus servicios adentro, o "" en lugar de null.

#### CHANGELOG

- `tools/adres/generar_fur_servicios.py`: «Descripcion_del_servicio_o_elemento_reclamado»
  sin tilde, en `COLUMNAS` y en `fila_desde_linea`; el encabezado del archivo lo explica.
- `tests/test_tools/test_generar_fur_servicios.py` (nuevo, 3 pruebas): los encabezados
  son los de la plantilla, la fila trae los mismos campos y la descripción queda en su
  columna.
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-28.
