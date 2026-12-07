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

#### PENDIENTE

- Confirmar cuál nombre exige ADRES, con o sin tilde, y dejar el robot igual. La
  plantilla de Yesid es la única prueba que hay: el diccionario oficial no está en el
  repositorio. Se le dijo a Yesid; no está pedido.

#### LO QUE SIGUE

- Si Yesid necesita el JSON en otra forma para cargarlo, se ajusta a esa forma. Por
  ejemplo, el FUR con sus servicios adentro, o "" en lugar de null.

#### CHANGELOG

- Sin cambios de código. Solo esta nota de bitácora.
