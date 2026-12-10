### objeciones dgh: el archivo se baja aunque traiga renglones en cero (09-12)

**09-12-2026.** Yesid mandó la captura de la pantalla «Objeciones DGH» con el lote
de SALUD TOTAL del 01-12: 138 objeciones, 3 facturas y $19.617.784. La pantalla
listaba 5 renglones en $0 de la HUS0000581273 (glosa TA0601), y el botón del
archivo de OBJECIONES y el del ZIP estaban apagados. Escribió: «quitale la
prohibicion y que si se pueda descargar ese archivo».

Lo que se hizo:

- **El archivo se baja siempre.** El archivo de OBJECIONES y el ZIP ya no salen
  apagados, y el motor ya no contesta «no se entrega todavía». Una pantalla vieja,
  abierta desde antes, que todavía mande la casilla marcada, también lo baja.
- **La lista se queda, como aviso.** «Por aclarar con la entidad» sigue mostrando
  factura, glosa, servicio y valor de cada renglón negativo o en cero. Ahora dice:
  «El archivo los lleva tal cual, con su valor, y se baja igual. Si la entidad los
  corrige, arme el archivo otra vez con el corregido». Se quitó la casilla «Ya los
  aclaré con la entidad: van así». En la captura, además, salía descuadrada: la
  cajita en el centro y el texto a la derecha.
- **Ya no se anota en «Auditoría»** quién bajó el archivo, porque ya nadie declara
  nada. Las notas que quedaron del 19-11 al 09-12 se siguen leyendo en claro.
- **No cambió:** el aviso del lote («aclárelos con la entidad antes de subir el
  archivo a DGH»), el respaldo CRUCE y el archivo mismo, que lleva todos sus
  renglones con sus valores (regla 5).
- Quedó anotado como **DGH-20** en `docs/DECISIONES_DEL_AUDITOR.md`, con la frase
  de Yesid. PN-59 lleva la nota «Cambió el 09-12-2026» y lo de antes pasó a «Ya no
  se hace» de la sección 3. La guía de uso (paso 8 de Objeciones DGH) dice lo nuevo.

#### PENDIENTE

- Ese mismo archivo de SALUD TOTAL tiene **10 renglones sin el código del servicio
  (SLNSERPRO)**, en las facturas HUS0000580343, HUS0000581273 y HUS0000582177. La
  pantalla lo dice en rojo, y DGH devuelve el archivo con la celda vacía. El bot de
  SALUD TOTAL todavía no los completa solo (regla 3 de CLAUDE.md: se le pone con su
  próximo lote real). Para hacerlo hacen falta «SALUD TOTAL 1 DIC.xlsx» y el export
  del DGH de ese lote, que están en el PC.

#### LO QUE SIGUE

- Que el autodespliegue del PC traiga el cambio, o correr
  `tools\autodeploy_motor_local.cmd YA`, y bajar el archivo de SALUD TOTAL.
- Completar los 10 SLNSERPRO de SALUD TOTAL con los dos archivos del lote.

#### CHANGELOG

- `app/api/routers/objeciones_dgh.py`: fuera `_solo_si_esta_aclarado`, el 409 y el
  parámetro `aclarado` de `objeciones.xlsx` y `paquete.zip`; fuera las
  importaciones que solo usaba eso (`Query`, `get_db`, `AuditLogRecord`).
- `app/services/objeciones_dgh_service.py`: fuera `sin_aclarar` (el texto del 409);
  `renglones_por_aclarar` y el campo `por_aclarar` siguen, con la nota del 09-12.
- `app/services/registro_actividad.py`: la etiqueta `OBJECIONES_ACLARADAS` se queda
  para las notas viejas, con el comentario de hasta cuándo se escribió.
- `static/index.html`: fuera la casilla, `objMarcarAclarado`, `OBJ.aclarado`,
  `data-necesita-aclarar`, el `?aclarado=1` de la descarga y el estilo
  `.obj-aclarado`; nuevo texto de `objPorAclarar` (singular y plural).
- Pruebas: `tests/test_api/test_objeciones_negativas_se_aclaran_antes.py` pasó a
  `test_objeciones_negativas_no_frenan_la_descarga.py` (se baja sin marcar nada, el
  ZIP lleva los dos archivos con los valores intactos, la pantalla vieja con
  `?aclarado=1`, sin nota en «Auditoría»), y
  `tests/test_frontend/test_objeciones_negativas_pantalla.py` (los tres botones
  encendidos, sin casilla, el texto en singular y en plural, y que no queda rastro
  de la casilla en la página).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (paso 8) y `docs/DECISIONES_DEL_AUDITOR.md`
  (DGH-20, nota en PN-59 y en P-111, «Ya no se hace» de la sección 3).
