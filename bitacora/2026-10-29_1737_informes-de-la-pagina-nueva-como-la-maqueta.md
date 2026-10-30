### Informes de la página nueva, como su maqueta (29-10)

**Qué pidió Yesid.** «SIGUE CON TODO PRIMERO EMPIEZA CON LO QUE CREAS MAS
IMPORTANTE». Después del cambio de página (PN-17), lo que quedaba del plan
para la página nueva eran Informes y el Validador RIPS. El Validador no tiene
maqueta propia (la de pre-auditoría y RIPS espera P-156), así que se hizo
Informes con la suya (`docs/diseno_stitch_2026-10-29/informes_motor_de_glosas_ia/`).

**Lo que se hizo.** La pantalla Informes de la página nueva trae ahora:
- **Filtros en un renglón:**
  - el período: este mes, los últimos 3 meses, este año, todo o fechas a mano;
  - la entidad, que es la misma de la barra de arriba;
  - el gestor (solo coordinación);
  - la causal de la Res. 2284 (TA, SO, AU, FA, CO, CL, SA);
  - el estado: sin contestar, contestadas o ratificadas.
- **Cuatro cifras:**
  - lo glosado;
  - lo contestado, con cuántas se contestaron a tiempo, los días hábiles en
    promedio y las ratificadas;
  - lo que aceptó el hospital;
  - lo recuperado, con la efectividad.

  Con un período cerrado, cada cifra se compara con el período anterior del
  mismo largo.
- **Por entidad:** la barra de cada una, con lo recuperado, lo aceptado y lo
  que no es ni lo uno ni lo otro.
- **Causales:** qué parte de lo glosado es de cada familia.
- **Recibidas y contestadas, por semana** (por mes si el período es largo).
  - Al pasar el mouse dice las dos cifras de esa semana.
  - Con el teclado se recorre con las flechas.
  - Abajo está «Ver como tabla».
- **Por gestor**, solo para coordinación:
  - glosas y facturas;
  - contestadas, a tiempo y días hábiles en promedio;
  - escritos listos y no listos;
  - glosado, recuperado y efectividad.
- **Bajar en Excel**, con los mismos filtros. Trae una hoja por bloque y la
  hoja «Cómo se cuenta». La descarga queda en la auditoría.
- **Imprimir.**
- **Siguen todos los informes que ya se bajaban** (PN-04): el Excel
  radicable, el formato DGH, los de la pre-auditoría, lo radicado en Y:, el
  calendario y el informe ejecutivo del mes.

**De dónde sale cada cifra** (está en la pantalla, en «Cómo se cuenta cada
cifra», y en el Excel). Las reglas son las de la bandeja y de Inicio: el
gestor ve lo suyo, y coordinación y el de consulta ven todo; las duplicadas
ocultas no cuentan.
- **Período:** la fecha en que llegó la glosa. Si no la tiene, cuándo se cargó
  al motor.
- **Contestada:** la glosa con estado RESPONDIDA, LEVANTADA, ACEPTADA,
  RATIFICADA o CONCILIADA, o marcada radicada.
  - Las ANULADAS y las ARCHIVADAS no cuentan.
  - Lo propuso Claude.
- **A tiempo:** la misma cuenta de días hábiles de Vencimientos, desde que
  llegó la glosa hasta la fecha de radicado.
  - Solo se puede contar en las glosas que tienen fecha de radicado.
  - Cuántos días tiene el plazo lo decide Yesid (P-95).
- **Recuperado:** el valor recuperado que tiene anotado cada glosa.
- **Aceptado:** el valor aceptado que tiene anotado cada glosa.
- **Efectividad:** lo recuperado sobre lo recuperado más lo aceptado, en
  pesos. Lo propuso Claude.

**Ojo.** El informe ejecutivo del mes, que ya existía, cuenta lo recuperado
como glosado menos aceptado. Por eso sus cifras no son las mismas de arriba,
y la pantalla lo dice.

**De la maqueta no se copió lo que el motor no guarda:**
- los «escritos no listo corregidos»: el motor guarda el último veredicto, no
  la historia;
- la especialidad y el registro de cada auditor;
- los semáforos de días (5, 6 a 10 y más de 10): nadie los fijó.

**Cómo se probó.**
- Pruebas nuevas:
  - `test_informe_de_gestion.py`, 14. Prueban las sumas, «a tiempo» con
    festivos, quién ve qué, cada filtro, la fecha al revés, la glosa en cero,
    el Excel con su auditoría, y que cueste lo mismo con 3 glosas que con 30;
  - `test_informes_como_la_maqueta.py`, 7.
- Fotos con un motor de prueba y glosas inventadas (77, de tres meses):
  - coordinación, en claro y en oscuro;
  - la lectura de la línea al pasar el mouse;
  - este mes y solo tarifas;
  - el gestor;
  - el celular.

  Ningún error en la consola. Las fotos destaparon un defecto: la mira de la
  gráfica se veía suelta arriba a la izquierda. En un SVG el atributo `hidden`
  no esconde nada; quedó arreglado y con su prueba.

#### PENDIENTE
- **Que Yesid vea las fotos** (PN-03) y diga si las cifras y la forma le
  sirven.
- **El caso real en el PC**, después del autodespliegue:
  1. abrir Informes con los últimos 3 meses;
  2. cotejar lo glosado de una entidad con el Excel de cartera;
  3. bajar el Excel.
- **Saber cuántas glosas tienen fecha de radicado.** «A tiempo» y los días
  solo se cuentan en esas; si son pocas, hay que decirlo.
- El Validador RIPS espera P-156 (rehacer la pre-auditoría y los RIPS como su
  maqueta).

#### LO QUE SIGUE
- Lo que diga Yesid de las fotos de Informes.
- P-154: aprender de las ratificadas, cuando llegue lo que diga
  `tools\DIAGNOSTICO_RATIFICADAS.cmd`.

#### CHANGELOG
- `app/services/informe_gestion.py` (nuevo):
  - `informe()`: una consulta para el período y otra para el anterior; el
    resto se cuenta en Python, para que sirva igual en SQLite y PostgreSQL;
  - `a_excel()` y `COMO_SE_CUENTA`.
- `app/services/vencimiento_dinamico.py`: `dias_habiles_entre()`, con la
  misma cuenta del plazo.
- `app/api/routers/informes.py`:
  - `GET /informes/gestion`, con sus modelos Pydantic;
  - `GET /informes/gestion.xlsx`, que deja `INFORME_GESTION_EXCEL` en la
    auditoría.
- `static/v2/v2-pantallas.js`: la pantalla Informes nueva. Las cinco tarjetas
  de `/glosas/stats/mes-actual` las reemplaza el período «Este mes»; la ruta
  sigue existiendo.
- `static/v2/v2.css`: los estilos `inf-*`. Los colores de las dos líneas se
  validaron con la guía de gráficas, en claro y en oscuro.
- Pruebas: `tests/test_api/test_informe_de_gestion.py` y
  `tests/test_frontend/test_informes_como_la_maqueta.py`.
