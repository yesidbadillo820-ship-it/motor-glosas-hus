### Informe de Y: lo pendiente de radicar, el veredicto por factura y los porcentajes que salían mal (04-11)

Después del paso 1 (la ficha de entidades), Yesid abrió «Radicación ante
entidades» y «Radicación y plazos». Dijo: «no veo esos que dice que sale y además
la idea es que se lean las rutas para ver lo que están pendientes como se
tipificaron como esta y armar archivos paquetes para radicar a las entidades
[…] veo todo igual y necesito es un informe completo».

Tenía razón:
- El paso 1 cargó datos (la ficha y las causales); no cambió nada que se viera.
- «Radicación ante entidades» es la pantalla de **respuestas a glosas**, no la de
  radicar facturas.
- Claude le había dicho «falta probar» como si fuera a ver algo nuevo.

**Lo que tenía mal la pantalla (y ya se arregló):**
- **Los porcentajes salían con el número de facturas:**
  - «23212 % de las radicadas» (eran 23.212 glosadas de 102.414, el 22,7 %);
  - «glosado el 46428681199,3299 % del valor»;
  - en la tabla, COOSALUD con «15829 %».

  En `static/v2/v2-pantallas.js` había dos funciones llamadas `pct`: la de Informes
  tapaba a la del informe de Y:. Ahora la del informe de Y: es `pctDe`. Hay una
  prueba que no deja declarar dos veces la misma función en un archivo de `/v2`.
- **En la lista de devoluciones salían glosas** (TA2901, TA0201, TA0801). Ahora:
  - salen solo las causales de devolución de la Res. 2284 (DE16, DE44, DE50,
    DE56), contadas por código y con el texto oficial del Anexo Técnico No. 3. La
    notificación decía «pertenecla»;
  - las «devoluciones» con causal de glosa se cuentan aparte, con su aviso.

**Lo nuevo: lo pendiente de radicar.** Las carpetas son las de los listados de
Yesid del 08-10. «1. COMPARTIDA» es lo que deja Facturación. La carpeta de la
entidad, con la de quién radicó debajo, es lo radicado. Los envíos radicados
llevan «OK». Con eso, cada factura del informe tiene ahora:
- **su estado:**
  - RADICADA, si el DGH tiene la fecha de radicación, si está en la carpeta de
    una entidad o si el envío dice «OK»;
  - PENDIENTE, si solo está en la carpeta de Facturación;
  - FUERA DE LAS CARPETAS DE MES, por ejemplo «Con inconvenientes».

  Cada fila dice por qué quedó en ese estado.
- **su veredicto antes de radicar**, solo para las pendientes:
  - «LISTA PARA RADICAR»;
  - «PASARON N DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver por
    DE56»;
  - «LE FALTA: XML/RIPS/CUV»;
  - «N NOMBRE(S) QUE NO CUMPLEN EL ANEXO TÉCNICO 2».

  DE16, DE44 y DE50 no se pueden ver desde las carpetas, y no se afirman.
- **En la pantalla:** un bloque «Pendiente de radicar», con el total, las listas,
  las que pasaron los 22 días, las que no tienen XML, RIPS o CUV, y una tabla por
  entidad.
- **En el Excel:** una hoja nueva, **PENDIENTES**, con una fila por factura y su
  veredicto. La hoja NORMA_Y_FUENTES explica la regla.

La regla de «pendiente» la propuso Claude (P-169). Falta que Yesid confirme qué
quiere decir «OK». Mientras tanto, las cifras de arriba siguen contando todo lo que
hay en Y:.

**Se encontró y no se arregló aquí (va en otro PR):** «Vencidas» siempre marca 0 y
«3.903 críticas» incluye glosas ya vencidas. La cuenta de días que quedan
(`vencimiento_dinamico.dias_restantes_hoy`) nunca baja de 0. Toda glosa vencida
sale «0 días», como crítica, y suma al «por vencer» del menú. Esa cuenta la usan
ocho partes del motor; no se toca sin revisarlas.

#### PENDIENTE

- **Probar en el PC:** después de fusionar, «Radicación y plazos» → «Actualizar el
  informe» (tarda unos minutos) → ver el bloque «Pendiente de radicar» y los
  porcentajes → «Bajar el Excel» → hoja PENDIENTES. Es la primera vez que esto se
  corre con datos reales (mandamiento 12).
- **Yesid confirma qué quiere decir «OK»** en el nombre del envío (P-169).
- El arreglo de «Vencidas» (otro PR).

#### LO QUE SIGUE

- **Los paquetes por entidad** (fase 2): armar, con las PENDIENTES LISTAS de cada
  entidad, el paquete con los nombres del Anexo Técnico 2 en una carpeta del PC,
  con piloto antes del cargue.

#### CHANGELOG

- `app/services/informe_radicacion_y.py`:
  - `estado_de_radicacion`, `veredicto_antes_de_radicar`, `ESTADO_*` y
    `_RE_ENVIO_OK`;
  - `armar_informe(…, hoy=None)`, con los campos `estado_radicacion`,
    `por_que_estado`, `dias_desde_factura` y `veredicto`;
  - `para_la_pantalla` trae `pendientes` y `devoluciones_con_causal_de_glosa`, y
    las causales de devolución salen solo DE, con su texto oficial;
  - las hojas PENDIENTES y NORMA_Y_FUENTES («Pendiente», «Veredicto»).
- `static/v2/v2-pantallas.js`: `pctDe`, `pendienteDeRadicar` y
  `devolucionesDeGlosa`.
- `static/v2/v2.css`: `.rd-pendiente`.
- Pruebas:
  - `tests/test_services/test_informe_radicacion_y.py`: 15 más, de lo pendiente,
    del veredicto, de la pantalla, del Excel y de las devoluciones.
  - `tests/test_frontend/test_un_nombre_una_funcion_en_v2.py` (nuevo).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-169.
