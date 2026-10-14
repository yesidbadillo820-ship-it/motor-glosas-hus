### Acta de la mesa: encabezado legible, firmas parejas, sin «_X000D_» y el nombre de SINAC (14-10)

**Qué pidió Yesid.** Mandó el acta 899 de CLINICA CHICAMOCHA (68 renglones),
sacada de la mesa, y el documento GESTION_DOCUMENTAL_SINAC_2026.pdf:
- «El Excel, la parte del encabezado sale demasiado grande impidiendo que sea
  legible su lectura.»
- «Igual vea cómo sale la parte de abajo», la de las firmas.
- «El PDF de cómo tenemos en SINAC estructurado para colocar el nombre cuando
  descarguen tanto el PDF como el Excel.»

**Lo que se encontró en el acta 899** (se miró renderizada con LibreOffice,
que se instaló en el contenedor para eso):
- **El encabezado** venía con la escala del modelo, que se dibujó para
  renglones en letra 17: título en 34, rótulos en 16 y 17 y 470 puntos de
  alto hasta la tabla. Desde el 13-10 los renglones van en Arial 10, y ese
  encabezado, que queda fijo al bajar, ocupaba casi toda la pantalla. Además,
  al 75 % de zoom el Arial 10 se veía en 7,5 puntos.
- **El pie:** «Esta acta presta mérito…» en Bookman 24. En las firmas, el
  nombre iba en Bookman 16 y el cargo y el correo en Calibri 11.
- **La descripción de la glosa** decía «…DE LA UNIDAD DE_X000D_». Es el
  retorno de carro de Excel: Excel lo esconde, pero desde que los renglones
  van en MAYÚSCULAS (13-10) ya no lo reconoce y lo muestra. Lo causó ese
  cambio.
- **El nombre:** salía «ACTA_SINAC_899.xlsx». SINAC pide «ACTA Nº 859 ESE HUS
  - PREVISORA.pdf», y solo con «Nº».

**Lo que se hizo:**
- **El encabezado y el pie se achican en la proporción 10/17**, con la letra
  del modelo (Bookman):
  - título en 20, rótulos y títulos de la tabla en 10;
  - de 470 a unos 235 puntos hasta la tabla;
  - los logos, sin deformarse;
  - en el pie, el mérito ejecutivo en 14 y las firmas en 10, todas en la
    misma letra.
- **El acta se abre al 100 %**, para que el Arial 10 se vea en 10.
- **Sin «_X000D_»**: se quita al leer la hoja o el acta, al escribir el acta
  y en la pantalla de la mesa. Las actas que ya salieron con él se limpian
  al volver a subirlas.
- **El nombre de los archivos:** «ACTA Nº 899 ESE HUS - CHICAMOCHA.xlsx» y
  «.pdf», y el optimizado con «- OPTIMIZADA».
  - En «Datos del acta» hay una casilla nueva, «Entidad en el nombre del
    archivo», y debajo se ve cómo saldrá el nombre.
  - Si se deja en blanco, va la razón social sin «S.A.», «S.A.S.» ni «LTDA»
    («CLINICA CHICAMOCHA»).
  - Lo que se escriba antes del número («N°», «#») sobra y se quita.
  - El pie de cada hoja del PDF dice «Acta Nº 899».

**La revisión en contra (agentes que buscan fallas) encontró, y se arregló:**
- Algunas filas del pie quedaban más bajas que su letra: el alto bajaba
  ×10/17 y la letra no baja de 10. Ahora ninguna fila queda más baja que lo
  que pide su letra.
- Los logos quedaban corridos a la izquierda de su recuadro. Ahora siguen
  centrados donde estaban.
- El dato de la firma quedaba más abajo que su rótulo. Ahora va a la misma
  altura.
- «Armar y descargar acta», en el mismo panel, seguía bajando
  «ACTA_SINAC_899.xlsx». Ahora usa el mismo nombre de SINAC.
- Con «N° 899» escrito en la mesa, el PDF decía «Acta Nº N° 899». Ahora el
  número se guarda limpio («899»), y el Excel, el PDF y el nombre lo usan
  así.
- Con una razón social muy larga se cortaba «- OPTIMIZADA». Ahora se recorta
  la entidad.
- Otros códigos de Excel («_x000B_», el salto que se pega desde Word) se
  veían en mayúscula. Ahora se cambian por un salto o un espacio, y los que
  quedan conservan la «x» minúscula.
- En el panel del renglón («Gestionar») las mesas viejas seguían mostrando
  «_x000D_». Ya no.

**Comprobado con el acta 899 real**, que no se sube al repositorio. Se abrió
como acta empezada y se volvió a sacar:
- encabezado en Bookman 10, 16 y 20; altos de 17,65, 10,59, 67,5 … 34,5
  puntos;
- pie en Bookman 10 y 14;
- ninguna celda con «_X000D_», ni en el Excel ni en el PDF;
- nombre «ACTA Nº 899 ESE HUS - CLINICA CHICAMOCHA.xlsx» (sin escribir la
  entidad corta);
- renderizado antes y después: el encabezado ya va a la escala de los
  renglones.

**Pruebas:** 36 nuevas, en `tests/test_api/test_mesa_encabezado_y_nombre.py`.
Se ajustaron 6 viejas que esperaban «ACTA_SINAC_…», el zoom de 75 % o la
Bookman 17.

**El registro de decisiones, al día con la regla nueva (14-10-2026).** El
CLAUDE.md pide desde hoy que en `docs/DECISIONES_DEL_AUDITOR.md` solo vaya
como decisión lo que dijo Yesid, con su frase y su fecha, y que lo que
dedujo Claude se marque «lo propuso Claude». En MC-07 a MC-12 se separó así:
- **Lo que dijo Yesid:** la frase fija del ratificado, «Por conciliar» sin
  pasar de lo glosado, eliminar mesas, «Motivo de la glosa», el encabezado
  menos grande y el nombre de SINAC.
- **Lo que propuso Claude:**
  - la frase exacta del ratificado;
  - que lo que no entra a la mesa quede como aceptado en la glosa inicial;
  - que eliminar no borre;
  - la proporción 10/17 y el zoom al 100 %;
  - la casilla de la entidad corta.

#### PENDIENTE

- Que Yesid confirme lo que propuso Claude en MC-07, MC-08, MC-09, MC-11 y
  MC-12, o diga cómo lo quiere.

- Que Yesid despliegue, escriba «CHICAMOCHA» en «Entidad en el nombre del
  archivo» y vuelva a descargar el acta 899.
- Las actas ya descargadas con «_X000D_» se arreglan descargándolas otra vez
  desde la mesa.

#### LO QUE SIGUE

- Desplegar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin «Ejecutar como administrador»).

#### CHANGELOG

## Sesión 14-oct-2026 — Acta: encabezado legible, firmas y nombre SINAC

- **`acta_conciliacion_armar.py`:**
  - `_encabezado_y_pie_a_escala()`: letras ×10/17 (mínimo 10), altos de
    fila, logos de `TwoCellAnchor` a `OneCellAnchor` con su tamaño ×10/17, y
    el alto justo de la fila de títulos;
  - `_LETRA_DEL_MODELO = 17`;
  - `ZOOM_DEL_ACTA = 100`;
  - `_escribir_firmas.poner` copia la letra del rótulo sin negrilla;
  - `dato()` y `_letra_de_los_renglones` usan `sin_retornos_de_excel`.
- **`acta_conciliacion_excel.py`:**
  - `sin_retornos_de_excel()`, usada en `_texto`, con los códigos de control;
  - `en_mayuscula_para_excel()`;
  - `numero_de_acta_limpio()`.
- **`acta_conciliacion_pdf.py`:** «Acta Nº» en el pie y en el título.
- **`mesa_conciliacion.py`:**
  - `nombre_corto_sugerido()`, `nombre_de_archivo_del_acta()` y
    `nombre_del_archivo()`;
  - `guardar_encabezado` guarda `nombre_corto` y el número limpio, y
    devuelve el nombre;
  - `detalle_linea` devuelve la descripción limpia.
- **`/acta-excel/armar`:** el nombre de SINAC con `_descarga()`.
- **`models/db.py`:** la columna `nombre_corto` en `mesas_conciliacion`
  (`COLUMNAS_NUEVAS_MESA`).
- **Rutas:**
  - `_descarga()`: `filename` en ASCII y `filename*` en UTF-8 para acta.xlsx,
    acta.pdf y acta-optimizada.xlsx;
  - `EncabezadoMesaIn.nombre_corto`;
  - el JSON de la mesa trae `nombre_corto`, `nombre_corto_sugerido` y
    `nombre_del_archivo`, y la descripción sin «_x000D_».
- **`static/index.html`:**
  - la casilla `mesa-d-corto` y el aviso `mesa-d-archivo`;
  - `mesaPintarNombreDelArchivo` y `mesaNombreDescarga`, que usan las tres
    descargas.
- **Documentación:** `docs/CONCILIACION_MESA_Y_ACTA.md`; MC-11 y MC-12 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
