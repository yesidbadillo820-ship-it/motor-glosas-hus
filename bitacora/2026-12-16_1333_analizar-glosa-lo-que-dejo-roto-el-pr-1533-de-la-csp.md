### analizar glosa: lo que dejó roto el PR 1533 de la CSP (16-12)

Frente: el motor, pantalla «Analizar glosa». Lo pidió Yesid el 16-12-2026: «Arreglar el 1533»,
con el botón que le ofreció Claude después de ver la batería en ROJO.

**De dónde salió.** El PR #1533 («Analizar glosa: quitar manejadores en línea para la CSP en
modo aviso») se fusionó el 16-12 a las 11:58. Pasó unos 150 `onclick`, `oninput` y `onkeydown`
de la pantalla a `data-pa-accion`, que atiende el archivo nuevo `static/csp-analizar.js`. Decía
«sin cambiar el comportamiento», pero la batería del contenedor salió ROJO en `motor-glosas`
limpia:
- 16 pruebas de la pantalla fallaban, en 7 archivos;
- 5 archivos de pruebas quedaron sin formato.

**Lo que estaba dañado de verdad en la pantalla:**
- **El menú del gestor dejó de plegarse.** Varias partes de la página buscaban el botón del menú
  por el texto de su `onclick`, y el de «Analizar glosa» ya no lo tenía. El gestor veía sus 19
  botones abiertos en vez de sus 6 tareas con «Más herramientas» plegado. Lo mismo dejaba sin
  abrir «Analizar glosa» desde:
  - el buscador rápido;
  - los atajos y enlaces;
  - el buscador de acciones.
- **«Detener» y «Seguir con los que faltan» del lote quedaron a medio cambiar.** En la página
  seguían con `onclick`, y la prueba de la pantalla de verdad ya los buscaba con
  `data-pa-accion`.
- **Al imprimir salían los botones.** La regla de impresión escondía `[onclick]`, y los botones
  que pasaron a `data-pa-accion` ya no lo tenían.

**Lo demás eran pruebas que quedaron viejas:** buscaban el botón por su `onclick` de antes, o
no le daban a la función la `escHtml` de la página.

**Lo que se hizo (con G-68):**
- `static/index.html`:
  - dos funciones nuevas, `snPantallaDe` y `snBotonDe`, encuentran el botón del menú de las
    dos formas, y por el nombre exacto de la pantalla;
  - las usan el menú del gestor, sus permisos, el buscador rápido, los comandos de voz, la
    papelera, la barra de reportes y el buscador de acciones;
  - «Detener» y «Seguir» pasaron a `data-pa-accion`;
  - la impresión esconde también `[data-pa-accion]`;
  - el atajo de teclado de «Mis glosas» reconoce el botón nuevo de «Abrir la glosa»;
  - se quitó un `.replace` de comillas que no hacía nada (`escHtml` ya las cambia) y que
    confundía a la prueba que lee la función.
- `static/csp-analizar.js`: las acciones `detener-lote` y `seguir-lote`.
- Las pruebas que esperaban el `onclick` viejo ahora piden el `data-pa-accion` nuevo. No se
  quitó ninguna comprobación: donde la prueba miraba que no estuviera el `onclick`, ahora mira
  que no estén ninguno de los dos.
- Prueba nueva, `tests/test_frontend/test_la_csp_no_cambia_lo_que_hace_cada_boton.py`, con 20
  casos. Comprueba que:
  - cada `data-pa-accion` de la página tenga quién lo atienda;
  - lo que busca la prueba de la pantalla de verdad exista en la página;
  - los botones de plata y de estado llamen a lo mismo de antes, con los mismos datos;
  - el lote marque igual que antes;
  - el menú se encuentre de las dos formas;
  - nadie vuelva a leer el `onclick` del menú;
  - al imprimir se esconda `[data-pa-accion]`.
- Los 5 archivos sin formato, con `ruff format`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md` dice, para las pantallas que siguen, cómo buscar el
  botón del menú y qué prueba lo vigila.

**Lo que faltó (16-12, por la tarde).** Yesid fusionó el PR #1538 a la 1:50 de la tarde,
cuando la batería completa iba en el 54 %, sin fallas. Antes de subirlo, Claude había corrido
las pruebas que fallaban y la de la pantalla de verdad, pero no toda la carpeta de pruebas de
la pantalla. Después se corrió la batería sobre la rama principal como quedó, que trae también
los PR #1536 (SANITAS) y #1539 (NUEVA EPS). Salió **ROJO, con 3 fallas en 40.672 pruebas**,
y las tres eran de este arreglo.

Ninguna de las tres era un daño en la pantalla: eran pruebas que quedaron viejas.
- `test_consultar_los_arreglos_en_la_pantalla.py` y `test_contratos_y_tarifas_una_pantalla.py`
  copian `irAPanel` y la corren con una pantalla de mentira, que no traía `snBotonDe`. Las dos
  las arregló el chat de OpenCode en el PR #1537, que Yesid fusionó a las 2:16 de la tarde.
- `test_una_sola_pagina.py` contaba 4 `location.href` hacia «Importar» y «Pre-auditoría». Ahora
  quedan 2, los del menú, porque los permisos ya no los reconocen por ese texto. Esa la arregló
  también OpenCode, en el PR #1540, que Yesid fusionó a las 2:55 de la tarde.

Este chat había arreglado las tres de la misma manera. Con ese arreglo, la batería completa dio
**VERDE: 40.800 pruebas pasan y ninguna falla** (`7178cc43`, sobre la principal `29bfbf0c`).
Como las tres ya estaban arregladas en la rama principal, se quedaron las versiones de OpenCode
y no se abrió PR.

Se probó con daños a propósito en la página, y las pruebas atraparon los 5. Estos fueron los
daños:
- buscar el botón de una sola forma;
- leer la pantalla de una sola forma;
- olvidar que «Tarifas» vive en «Contratos y tarifas»;
- un `location.href` suelto fuera del menú;
- no abrir «Normas», que no tiene botón.

Un número que no cuadra: la nota de OpenCode
(`bitacora/2026-12-16_1225_1534-el-menu-del-gestor-y-el-enter-de-la-clave.md`) llama «#1534» al
PR de la CSP. Ese es el #1533. El #1534 es el de Comparta (origen 5).

**La lección**, que quedó también en la auditoría del motor: después de tocar
`static/index.html`, antes de subir se corre toda la carpeta `tests/test_frontend`, no solo las
pruebas que fallaban.

#### PENDIENTE

- **Probarlo en el PC después de fusionar:** entrar como gestor y ver que salen sus 6 tareas
  con «Más herramientas» plegado, y correr «Analizar todos» con «Detener».
- Hay dos `escHtml` en `index.html`, y en el navegador vale la de más abajo, que no cambia la
  comilla sencilla. No hace daño en los `data-pa-dato` (van entre comillas dobles), pero sobra
  una de las dos.

#### LO QUE SIGUE

- Las demás pantallas de la CSP (Fase 3 de la auditoría del motor), con la misma regla: el
  botón del menú se busca con `snBotonDe`.

#### CHANGELOG

- `static/index.html`: `snPantallaDe`, `snBotonDe`; `_snPantallaDe`, `aplicarRestriccionesRol`,
  `navReporte`, `irAPanel`, `irALaPapelera`, el buscador rápido, los comandos de voz y el
  buscador de acciones las usan; `detener-lote` y `seguir-lote`; `[data-pa-accion]` en la
  impresión; el atajo de «Mis glosas».
- `static/csp-analizar.js`: `detener-lote`, `seguir-lote`.
- Pruebas nuevas: `tests/test_frontend/test_la_csp_no_cambia_lo_que_hace_cada_boton.py`.
- Pruebas puestas al día:
  - `test_no_se_regala_plata_de_un_clic.py`;
  - `test_un_concepto_no_contesta_la_glosa_de_otro.py`;
  - `test_la_tarjeta_no_ofrece_marcar_lo_ya_radicado.py`;
  - `test_el_cero_de_vencimientos_no_puede_mentir.py`;
  - `test_el_menu_lateral_se_ve_profesional.py`.
- Formato: `test_analizar_abre_el_escrito_de_la_bandeja.py`, `test_analizar_como_claude.py`,
  `test_corregir_a_mano_en_pantalla.py`, `test_respuesta_de_dgh_en_pantalla.py` y
  `test_medir_tiempos_de_analizar.py`.
- Las 3 pruebas que quedaron en ROJO después de fusionar el #1538 las arregló OpenCode:
  `test_consultar_los_arreglos_en_la_pantalla.py` y `test_contratos_y_tarifas_una_pantalla.py`
  en el #1537, y `test_una_sola_pagina.py` en el #1540.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: correr toda la carpeta `tests/test_frontend` antes
  de subir un cambio de `index.html`.
