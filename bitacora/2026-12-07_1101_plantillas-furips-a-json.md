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

**El piloto con la factura de verdad (07-12, tarde).** Se corrió el robot en el PC con
la HUS593343:

- No estaba en `\\Prime\radicacion_2026`: todavía no se ha radicado.
- Estaba en el servidor de facturación electrónica (G-10):
  `\\172.16.32.83\factura_electronica_net22\202611\FACTURAS_SALUD\HUS593343`, con
  `RIPS\Rips_HUS593343.json` y la factura `fv09000060370002600625120.xml`.

El robot no conocía esa carpeta. Se copiaron los dos archivos a
`D:\USUARIO CARTERA\Documents\FUR_SERVICIOS\HUS593343` con los nombres que él busca.

Leyó bien las 20 sesiones, pero **dejó vacías la descripción y el código del servicio
en las 20**. Un diagnóstico de la factura mostró la causa:

- la factura tiene una sola línea, «TERAPIA FÍSICA INTEGRAL», 20 × $35.100 = $702.000;
- el robot emparejaba línea por línea por valor ($35.100 contra $702.000), y no
  emparejó ninguna;
- el código de esa línea es 85000000, el propio del HUS, y no el 29112 de la plantilla.

**De dónde sale el 29112.** La tabla oficial CUPS→SOAT del motor, sacada del Excel
oficial del HUS, da para el CUPS 931001 un solo código: 29112, «TERAPIA FISICA -
SESION». Es el de la plantilla de Yesid.

**El arreglo (lo propuso Claude; G-68):**

- la línea de la factura que junta varias del RIPS les da su descripción a todas. Pasa
  solo si las del RIPS, del mismo CUPS y el mismo valor unitario, suman exactamente su
  cantidad (`agrupar_con_factura`);
- el código del servicio de consultas y procedimientos es el SOAT de la tabla oficial,
  solo si da uno (`codigo_soat`). El código de la factura ya no se usa;
- `--factura HUS593343` busca la carpeta en el servidor con el buscador del motor
  (`rips_localizador`), sin copiar nada. También sirve `--carpeta` con la carpeta del
  servidor, porque el robot ya mira la subcarpeta `RIPS` y la factura `fv…xml`.

Una prueba arma una carpeta igual a la del servidor, con la misma factura, y exige que
las 20 filas salgan iguales a la de la plantilla de Yesid. Con el robot de antes, 7 de
las 13 pruebas fallan.

**Fusionado el 09-12 en el PR #1443.** La batería había quedado en VERDE: 38.048 pruebas,
en 18 minutos. Las revisiones de GitHub no arrancaron por el cobro de la cuenta; se
dejó dicho en un solo comentario del PR.

**Lo confirmó Yesid (09-12).** El código del servicio de consultas y procedimientos sale
de la tabla oficial CUPS→SOAT: «sí, que salga de la tabla oficial» (AD-30). El robot ya
lo hacía así desde el #1443; no hubo que cambiar código.

**El piloto en el PC, con el robot del #1443 (09-12).** Yesid lo corrió con
`--factura HUS593343 --mes 202611`:

- el robot encontró la factura solo en el servidor
  (`…\202611\FACTURAS_SALUD\HUS593343`), con su RIPS y su factura;
- descripción: 20/20;
- código SOAT de la tabla oficial: 20/20;
- dejó el Excel en `D:\USUARIO CARTERA\Documents\FUR_SERVICIOS\HUS593343_FURSERVICIOS.xlsx`.

#### PENDIENTE

- Subir ese único Excel al prevalidador, como piloto de 1, y ver qué contesta. Si lo
  acepta, el robot queda probado con un caso real (mandamiento 12).
  - 09-12-2026: Yesid no encontró esa pantalla. Mientras tanto, el motor revisa el
    Excel antes de subirlo (AD-31,
    `bitacora/2026-12-09_0908_revisar-el-fur-en-el-validador-adres.md`).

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
- **El piloto (07-12, tarde):**
  - `tools/adres/generar_fur_servicios.py`:
    - `agrupar_con_factura`;
    - `codigo_soat` y `con_codigo_soat`, con `app/services/cups_soat_service.py`;
    - `enriquecer_con_factura` ya no copia el código de la factura;
    - `hallar_rips` mira la subcarpeta `RIPS` y deja el «Envio…» y el «Resultados…»;
    - `--factura`, `--mes` y `periodos_recientes` / `carpeta_en_net22`, con
      `app/services/rips_localizador.py`.
  - `tools/adres/factura_lectura.py`: `hallar_factura_xml` reconoce el `fv…xml` del
    servidor.
  - Pruebas: de 6 a 13.
  - `tools/adres/README.md` y una nota bajo AD-29, «lo propuso Claude».
- `docs/DECISIONES_DEL_AUDITOR.md` (09-12): esa nota pasa a ser AD-30, con la frase de
  Yesid.
