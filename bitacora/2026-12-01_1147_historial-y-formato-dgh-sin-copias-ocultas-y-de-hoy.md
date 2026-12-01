### «Historial» y el Formato DGH: sin las copias ocultas, y lo de hoy (01-12)

**01-12-2026.** Yesid mandó tres fotos de «Historial», tomadas entre las 11:32 y las
11:35, y escribió: «RECUERDA LO QUE HEMOS ECHO CUANDO TENEMOS QUE ENVIAR EL MASIVO A EL
ING DE TRAMITE CON LA RESPUESTA AL DIA DE HOY LA IA ME SACA ESTO SE QUEDA HAY PENSANDO Y
NO SACA NADA NO SE PUEDE VER».

**Lo que se vio.**
- «Construyendo estrategia jurídica…» es el aviso de espera de la página vieja (la
  misma de «📥 Formato DGH» y «Exportar XLSX»). La descarga se quedaba corriendo y no
  sacaba nada.
- Cuando la lista cargó, salían de primeras glosas del Dispensario en
  `DUPLICADA_OCULTA` y con la factura en «—». Son las copias que «Analizar» deja ocultas
  cuando contesta un concepto (PN-82). La respuesta va en el concepto de la glosa del
  libro, y la que cuenta es esa.

**Las causas, comprobadas en el código y con pruebas.**
- **La consulta de «Historial»** (`GlosaRepository._query_con_filtros`) no dejaba por
  fuera las copias ocultas, como sí lo hace la Bandeja (`_NO_OCULTA_POR_DUPLICADA`). Esa
  misma consulta arma el Excel radicable («Exportar XLSX»), que también las habría
  llevado, sin factura.
- **El Formato DGH sin fechas bajaba todo lo respondido desde siempre**, y limpiaba el
  escrito de la glosa una vez por cada concepto sin escrito propio. En una factura de
  1.328 conceptos (como la HUS0000566818), limpiaba 1.328 veces el mismo texto: 2,9 s
  con un escrito de 12.000 letras. Sumado sobre todo lo respondido, pasa del límite de
  100 segundos del túnel, y por eso no salía nada. No se midió en el PC: allá no hay
  cómo, sin la base.
- **El Formato DGH no tiene el problema de las copias**: solo toma las glosas
  RESPONDIDA o LEVANTADA.

**Lo que se hizo.**
- **«Historial» y «Exportar XLSX» ya no traen las copias ocultas.** Solo salen si se
  piden por su estado.
- **El Formato DGH limpia cada escrito una vez por glosa**, y revisa las instrucciones
  del motor una vez por texto. El archivo sale igual. La factura de 1.328 conceptos
  pasó de 2,9 s a menos de una décima.
- **Sin fechas, el botón baja lo que se respondió hoy.** Cuenta el día en que se
  guardó el escrito (`dictamen_generado_en`) o en que un concepto recibió su respuesta
  (`respondido_en`, PN-82), en hora de Bogotá (`exportar_dgh.respondidas_entre`). Las
  fechas de «Filtros avanzados» siguen siendo las del día en que la glosa entró al
  motor. El aviso dice cuántas glosas trae el archivo, y si hoy no hay ninguna, lo dice
  sin bajar un archivo vacío. *Lo propuso Claude*, a partir de «con la respuesta al día
  de hoy».

**El masivo del Ing., como se ha hecho** (CO-26 a CO-30, DS-22 y DS-28):
- la hoja `CRRPSEGUIMIENTORECEPCIONOBJECIO`, con las 34 columnas del export de
  SEGUIMIENTO y el Oid, más FECHA DE CARGUE, CODIGO RESPUESTA, VALOR ACEPTADO y
  OBSERVACION;
- máximo 400 facturas por archivo;
- aceptado en 0, con RE9901 o RE9502;
- sin las facturas que las médicas ya trabajaron en el DGH;
- con el correo para el Ing. Nelson.

El Formato DGH del motor trae el Oid de cada concepto y esas 4 columnas, pero 21 de
las 34 columnas, no las 34. El 23-11 el masivo se armó con el export de SEGUIMIENTO y
las funciones de `masivo_tramites_dgh.py`.

**La batería local** (`bash scripts/verificar.sh`, Python 3.11.18, sobre la base
cdbe3e3f) salió **VERDE**: 35.010 pruebas pasan, 59 saltadas y 0 fallas, más las 297
del juego dorado. Tardó 18 minutos.

#### PENDIENTE
- **Yesid:** fusionar el PR y correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
  Después, «Historial» → «📥 Formato DGH» sin fechas debe bajar lo respondido hoy, en
  segundos.
- **Mientras llega el PR:** en «Filtros avanzados», poner Desde y Hasta con el día en
  que entraron las glosas (hoy, si el lote entró hoy) y la EPS, y bajar el Formato DGH.
- **Lo que falta saber:** si al Ing. le sirve el Formato DGH del motor (21 columnas más
  4) o si necesita las 34 del export de SEGUIMIENTO (CO-26). Si necesita las 34, se
  arma con el export de SEGUIMIENTO y las respuestas del Formato DGH, cruzando por Oid.
- **Que Yesid confirme lo propuesto:** que sin fechas el botón baje lo respondido hoy,
  y no todo.

#### LO QUE SIGUE
- La 3 del 01-12: radicar por entidad.
- El masivo de las 34 columnas sale del motor. El libro de «Subir Excel» trae el export
  de SEGUIMIENTO en su hoja I, y el motor ya lo guarda.

#### CHANGELOG
- `app/repositories/glosa_repository.py`: `_query_con_filtros` filtra
  `_NO_OCULTA_POR_DUPLICADA`, salvo con `estado=DUPLICADA_OCULTA`.
- `app/services/exportar_dgh.py`:
  - `generar_filas_dgh` limpia cada texto una vez por glosa (`_limpio`) y revisa cada
    texto distinto una vez (`dict.fromkeys`);
  - nuevo `respondidas_entre(desde, hasta)`.
- `app/api/routers/exportar.py`: `/exportar/dgh` recibe `respondidas_desde` y
  `respondidas_hasta` (400 si la fecha está mal escrita) y devuelve
  `X-Glosas-En-El-Archivo`.
- `static/index.html`: `exportarFormatoDGH` sin fechas pide lo de hoy, dice cuántas
  glosas trae, no baja un archivo vacío y lee el error del motor.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: las filas de los dos botones.
- Pruebas: `tests/test_services/test_formato_dgh_de_hoy_y_sin_copias.py` (11).
