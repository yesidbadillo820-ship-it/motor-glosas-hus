### El letrero del importador ya no se radica como respuesta del hospital (14-10)

**El defecto (comprobado ejecutándolo):** al importar un Excel de recepción,
cada glosa INICIAL queda con un aviso en el campo del dictamen mientras llega
la respuesta: «Glosa importada desde recepción. Pendiente de análisis y
respuesta por el gestor asignado». El «📄 Excel radicable» de la importación
tomaba ese aviso como si fuera la respuesta: lo escribía en RESPUESTA ESE HUS
con la decisión **«NO ACEPTA»**. En las dos importaciones que Yesid subió hoy
había **41 + 153** glosas así, todas en estado RADICADA. Lo mismo pasaba con el
aviso del detector de soportes («GLOSA REQUIERE SOPORTES — pendiente de
análisis con IA… abrí esta glosa, adjuntá…»): salía como «NO ACEPTA (VALIDAR
SOPORTE HC ANTES DE RADICAR)», con instrucciones para el gestor dentro del
papel de la entidad.

**Lo que se hizo:** un solo criterio para «esta glosa sigue sin respuesta»
(`sin_dictamen_real`): dictamen vacío **o** con uno de esos avisos. Lo usan
todos los documentos que se radican:

- **Excel radicable** (el de la importación y el «Exportar Excel» del
  historial): la glosa sin respuesta **no va en el archivo**. Al descargar, la
  pantalla dice debajo de la importación «N glosas siguen sin respuesta y no
  van en este archivo: contéstelas antes de radicar». Si ninguna tiene
  respuesta, no baja un archivo vacío: sale el mensaje con el porqué. Si el
  lote trae varias entidades, la que no tiene nada contestado no recibe
  archivo dentro del .zip.
- **PDF de una glosa, .zip de PDF y PDF consolidado de la factura**: el aviso
  cuenta igual que el dictamen vacío (el consolidado lo nombra en la portada
  como concepto sin responder, con su valor).
- **El bot de radicación en portales**: no radica una glosa con el aviso.

**Ojo, cambio que se nota:** hasta hoy, una glosa con el dictamen **vacío**
salía en el Excel radicable como renglón gris «PENDIENTE / PENDIENTE DE
ANÁLISIS». Ahora queda por fuera, igual que la del aviso, y se avisa cuántas.

**Caso real (los dos Excel que subió Yesid, reimportados en una base de
prueba):** archivo 2 → 153 glosas por fuera (las 153 del aviso) y ningún
aviso dentro de los radicables; archivo 1 → 42 por fuera (el Excel-respuesta
muestra 41 renglones con el aviso; la diferencia de 1 no se averiguó). Cinco
entidades del archivo 1 y cinco del 2 se quedan sin radicable porque todas sus
glosas siguen sin contestar (por ejemplo, las 17 y las 56 del Dispensario).

#### PENDIENTE

- **Pregunta para Yesid:** si la entidad exige que el radicable lleve TODAS
  las glosas del lote, ¿qué debe decir el renglón de una glosa que todavía no
  se ha contestado? Mientras tanto: por fuera, con el aviso.
- El «Formato DGH» (`/exportar/dgh`) no se tocó: con el filtro de estado del
  historial puesto en RADICADA, también lleva el aviso en OBSERVACION y el
  código RE9901. Allí la regla de Cartera es «el archivo lleva el 100 % de los
  renglones», así que sacarlas es decisión de Yesid.

#### LO QUE SIGUE

- **Medido en el caso real:** el radicable de COOSALUD del archivo 1 tiene
  37.536 renglones y tardó 62 segundos en armarse en el contenedor (4,7 MB).
  La importación arma todas las entidades en una sola petición, y el túnel
  corta a los ~100 s: puede ser la causa de «se cayó la página» al descargar.
  Es del frente de la descarga (#187), no de este.

#### CHANGELOG

- `app/services/detector_requiere_soportes.py`: `sin_dictamen_real()`, el
  criterio compartido (vacío o `es_placeholder`).
- `app/services/excel_radicable.py`: `_filas_del_lote` deja por fuera el
  renglón sin respuesta y devuelve qué glosas quedaron así;
  `generar_excel_radicable_detallado()` + `RadicableGenerado` +
  `SinRespuestasParaRadicar` + `ENCABEZADO_SIN_RESPUESTA`
  (`X-Glosas-Sin-Respuesta`). El encabezado y el fundamento se arman con las
  glosas que sí van.
- `app/api/routers/glosas.py`: `/exportar-xlsx` y
  `/importar-recepcion/{id}/excel-radicable` mandan el encabezado y responden
  409 con el porqué si no queda nada; ZIP de PDF, PDF de una glosa y PDF
  consolidado usan el mismo criterio.
- `app/services/dictamen_pdf.py`, `app/services/radicacion_eps.py`: el mismo
  criterio.
- `static/importar-recepcion.html`, `static/index.html` (`exportXLSX`):
  muestran cuántas quedaron por fuera y el porqué de un 409.
- Pruebas: `tests/test_api/test_el_letrero_no_se_radica.py` (28, las 28
  fallaban antes del arreglo). Se ajustaron 3 pruebas viejas que fijaban el
  renglón «PENDIENTE» o sembraban glosas sin dictamen.
