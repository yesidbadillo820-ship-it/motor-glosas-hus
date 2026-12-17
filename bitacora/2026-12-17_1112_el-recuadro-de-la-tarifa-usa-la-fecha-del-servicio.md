### El recuadro de la tarifa y el panel usan la fecha del servicio (17-12)

**Qué pasaba (#241, HUS0000583503 del Dispensario, analizada el 16-12).** El análisis no
le da a la IA la tarifa de un contrato que no regía el día del servicio. Es la regla del
11-11 (MG-06, DS-09): el 440 terminó el 30-07-2026. Pero en la pantalla había dos lugares
que no la aplicaban:
- el recuadro «📋 Tarifa pactada encontrada en el contrato»;
- el panel «Lo que usted va a auditar».

Los dos salen de una segunda consulta, y esa no miraba la fecha. Por eso en los servicios
de octubre mostraban la tarifa del 440 como «pactada». Además, el panel se rearmaba con
esa consulta y tapaba el que había armado el análisis.

Había otro defecto, que venía de antes. Cuando la tarifa salía del catálogo oficial (HUS o
SOAT), el recuadro y el panel la llamaban igual «Tarifa pactada» y «Pactado en el
contrato». Eso pasa cuando el anexo no tiene el código, o cuando el contrato no regía.

**El arreglo.**
- **La fecha.** La segunda consulta aplica las mismas dos reglas del análisis, con la
  misma fecha: la del RIPS o, sin ella, la del formulario. Las dos reglas son el precio
  del año del servicio (P-211) y apartar la fila del contrato que no regía. Sin ninguna
  fecha no se aparta nada (P-71).
- **El recuadro.** Con la tarifa del catálogo oficial dice «Tarifa pactada encontrada en
  el contrato: ninguna. Se muestra la de referencia del catálogo oficial», y en la tabla,
  «Tarifa de referencia (catálogo oficial, no pactada)». También nombra el contrato que se
  apartó y por qué.
- **El título no cambia de comienzo.** El PDF radicable, el Formato DGH y la pantalla
  reconocen el recuadro por ese comienzo para dejarlo fuera del papel, y hay una prueba
  para cada uno de los tres.
- **El panel.** Dice «Tarifa de referencia (no pactada)» y «De referencia (no pactado)».
  Nombra el contrato apartado. Con la de referencia, la diferencia se dice sin
  conclusión: «No es una tarifa pactada: qué se defiende lo decide usted».

**Pruebas.** Van en `tests/test_api/test_el_recuadro_de_la_tarifa_con_la_fecha_del_servicio.py`,
con la fila del 440 de la tanda 3 de la batería masiva:
- la fecha;
- las dos reglas;
- el recuadro en octubre, mientras regía y sin fecha;
- que el papel lo sigue quitando;
- el panel en la pantalla, corrido en Node.

#### PENDIENTE
- La batería completa de este cambio, y su PR en borrador.
- Lo comprobé solo con la fila de la tanda 3. Falta verlo en el PC con la próxima glosa de
  tarifa del Dispensario de servicios desde el 31-07-2026 (mandamiento 12).
- Sigue abierto otro pendiente del #241: por qué en el PC el análisis de la 583503 no
  apartó la fila del 440, si en el repositorio sí la aparta para el 08-10-2026. Hace
  falta el registro del motor de ese análisis, o
  `venv\Scripts\python.exe tools\medir_tiempos_de_analizar.py --rips --desde 2026-12-15`,
  que dice a qué facturas les faltó la fecha del RIPS y por qué.
- Sigue abierto, de la misma bitácora del 16-12: el freno de las cifras del quality gate
  (`check_valores_no_fabricados`) solo acepta las cifras del texto de la glosa. Frenó
  también lo facturado que el motor leyó de la factura. Falta decidir qué fuentes cuentan.

#### LO QUE SIGUE
- Batería, push y PR en borrador.

#### CHANGELOG
- `app/api/routers/analizar.py`:
  - `_la_fecha_del_dictamen`;
  - `_la_tarifa_del_dia_del_servicio`;
  - `_agregar_banner_tarifa_post` recibe la fecha y, cuando cae al catálogo oficial,
    conserva la fila apartada;
  - `_evidencia_de_la_tarifa` trae `es_referencia` y `contrato_apartado`.
- `app/utils/parsers_glosa.py`:
  - `TITULO_DEL_RECUADRO`, `_de_referencia` y `_el_contrato_apartado`;
  - el recuadro dice cuándo la tarifa es de referencia.
- `static/index.html`: `renderEvidenciaTarifa`, los rótulos de referencia, el contrato
  apartado y la diferencia sin conclusión.
- `tests/test_services/test_cada_causal_con_su_valor.py`: el doble de
  `_agregar_banner_tarifa_post` acepta la fecha.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila «Contrato y tarifa».
