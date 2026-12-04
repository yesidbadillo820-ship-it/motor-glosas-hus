### F3 la ficha del pagador (02-12)

**02-12-2026.** Yesid: «arranque F3, la ficha del pagador». F1 ya estaba desplegado y
visto en el PC (pantallazo de las 10:42 a. m.), como pide PU-16.

**Lo que se hizo.** En la ficha de cada glosa, en la Bandeja de la página nueva, debajo de
«El caso», sale la tarjeta **«Lo que exige la entidad»**. Dice cinco cosas de la entidad
de la glosa, y debajo de cada dato va el archivo de donde salió:
- **Formato:** cómo se entrega la respuesta (por correo, en lote o en el portal) y cómo se
  arma el paquete de la factura;
- **Soportes:** los obligatorios para radicar la factura, los que esa entidad pide
  además y los que se esperan según los servicios;
- **Canal:** por dónde se contesta, con la dirección web y los correos;
- **Plazo:** radicar la factura, 22 días hábiles, y responder la glosa, 15. Son los
  mismos del reloj de F1 y valen para todas las entidades;
- **Cláusula:** el contrato de la malla que regía en la fecha, con su tarifa, sus
  exclusiones y su observación; lo que confirmó coordinación en «Contratos y tarifas»; y
  las cláusulas cargadas en el motor, con su página.

La tarjeta solo lee. No trae datos propios: los toma de los registros que el motor ya
tenía (la ficha de entidades de Cartera, la plantilla de correos, los perfiles de lote y
de radicación, la malla y las cláusulas). Si un dato está mal, se corrige en su registro,
y se corrige en todas partes a la vez.

- **Sin ficha:** si ningún registro conoce a la entidad, la tarjeta dice «Sin ficha» y en
  qué registros buscó, como pide el plan.
- **Sin claves:** del canal solo salen el medio, la dirección web limpia y los correos.
  Se probó con una ficha inventada llena de usuarios y claves, y con las 146 fichas
  reales de Cartera.
- **El contrato:** se mira en la fecha de radicación de la factura, si no en la de
  recepción, si no hoy. Es la misma regla del expediente. La tarjeta dice que esa no es la
  fecha del servicio (P-45).
- **Guía para el auditor:** `docs/FICHA_DEL_PAGADOR.md`.

**Los cinco servicios de pagador (PU-04).** El plan dice que la auditoría encontró cinco y
que la ficha los usa, sin crear el sexto. La lista no quedó escrita en el repositorio.
Claude tomó los cinco cuya descripción habla del pagador:
- `perfil_pagador`;
- `perfil_eps`;
- `pagador_normalizer`;
- `perfiles_lote`;
- `catalogo_eps`.

La ficha vive en `perfil_pagador` (el perfil único que ya existía) y usa `perfiles_lote`.
No se creó ningún servicio nuevo. *Lo propuso Claude.*

**Probado, con datos reales del motor:** FAMISANAR, COOSALUD, el Dispensario, SALUD MIA,
PROTEGER, FOMAG, SALUD TOTAL y NUEVA EPS dan cada una lo suyo. Por ejemplo:
- **FAMISANAR:** se contesta por correo, a las cuatro direcciones de la plantilla.
- **SALUD TOTAL:** va por FTP, no por correo.
- **PROTEGER:** se contesta en GENESIS (P-252).

La tarjeta se miró en el navegador, en claro, en oscuro y en celular, sin errores. Se
armó con esos datos reales y la hoja de estilos de la página nueva, pero no dentro de la
página entera: eso se ve en el PC. Hay 35 pruebas nuevas. Tres de ellas se comprobaron dañando a propósito la regla que cuidan (la del FTP,
la de la plantilla y la de la fecha): cada una falló, y el código volvió igual.

**Lo que no cuadra (lo vio Claude):**
- **El Dispensario no tiene contrato vigente en la malla.** En la malla del 18-11-2026, el
  contrato 440-DIGSA/DMBUG-2025 va del 30/12/2025 al 30/07/2026, «o hasta agotar el
  recurso». Para una factura radicada en noviembre, la tarjeta dice que la malla no trae
  contrato vigente. Si ya hay uno nuevo, falta en la malla.
- **La plantilla de FAMISANAR habla de otra pantalla.** Sus adjuntos dicen «… o el paquete
  de esta pantalla», y se refieren a «Radicar respuestas por entidad». En la tarjeta se
  lee raro. No se cambió: es el texto de la plantilla.
- **Los perfiles de radicación de facturas son de junio** (`data/perfiles_radicacion.json`,
  «actualizado 2026-06»). La tarjeta muestra esa fecha debajo de cada dato que sale de
  ahí.
- **Las claves de la ficha de Cartera.** La ficha de entidades que va a GitHub todavía
  tiene usuarios y claves. Está pendiente desde el 19-11, con la respuesta de Yesid a la
  a) y la b). La tarjeta no las muestra.

#### PENDIENTE
- **Yesid:**
  - desplegar y abrir una glosa real en la Bandeja de la página nueva, para ver la
    tarjeta con una entidad de verdad (mandamiento 12);
  - si la lista de los cinco servicios de la auditoría es otra, decirlo: se cambia la
    guía, no la tarjeta;
  - el contrato del Dispensario en la malla.
- **Claude:** con el pantallazo de la tarjeta en el PC, marcar F3 en `PROYECTO.md`.

#### LO QUE SIGUE
- F2, la evidencia por ítem, cuando Yesid despliegue F3 y confirme que el motor arranca
  (PU-16).
- semana 4: temas con la regla de aceptación del 02-12 (PU-31); piloto Azul noche primero y
  con el visto bueno de Yesid.

#### CHANGELOG
- `app/services/perfil_pagador.py`:
  - `ficha()`: los cinco campos, cada renglón con su archivo, y «sin ficha»;
  - `_lotes_de` dice también la hoja que lee el robot.
- `app/services/bandeja_glosas.py`: `ficha_del_pagador()`. Busca con los nombres y el NIT
  de la glosa y mira el contrato con la fecha del expediente.
- `app/api/routers/bandeja_glosas.py`: `GET /bandeja-glosas/{id}/ficha-del-pagador`
  (`FichaDelPagadorOut`, `CampoDeLaFichaOut`, `RenglonDeLaFichaOut`).
- `static/v2/v2-bandeja.js` y `static/v2/v2.css`:
  - la tarjeta, con carga, error y «sin ficha»;
  - el CSS solo acomoda: no trae colores nuevos.
- `docs/FICHA_DEL_PAGADOR.md`: nuevo.
- `PROYECTO.md`: F3 en su PR.
- Pruebas nuevas:
  - `tests/test_services/test_la_ficha_del_pagador.py` (24);
  - `tests/test_api/test_la_ficha_del_pagador_en_la_bandeja.py` (4);
  - `tests/test_frontend/test_la_ficha_del_pagador_se_ve.py` (7).
- Viaja en esta rama la nota de `opencode/regla-de-los-temas`: P-293 contestada, PU-31
  corregida con el plan y P-292 como nota.
