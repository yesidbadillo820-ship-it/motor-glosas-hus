### «Marcar radicada» envía la respuesta por el canal de cada entidad (27-11) (Claude Code)

Yesid, 27-11-2026, después del robot de FOMAG: «pero es que la idea es que todas queden
como hicimos proteger que desde hay mismo el boton de marcar radicada se envie la
respuesta sin entrar a otros lados», y enseguida: «no solo fomag quiere que todas las
entidades quden como proteger». Quedó como decisión G-63.

**Lo que hace ahora la ventana de «Marcar radicada» (Bandeja nueva):**
- **Por correo, a todas las entidades que se contestan así.** Antes solo FAMISANAR tenía
  el correo armado. Ahora también ASMET SALUD, COMPENSAR, CAPITAL SALUD, COMFACHOCO,
  PONAL, SANITAS, SOS y SSS, con las direcciones del bloque de glosas de su ficha de
  Cartera y el texto del correo de FAMISANAR del 06-11, sin «iniciales».
  - Ningún correo enviado ha confirmado esas direcciones, y algunas están raras (P-264).
    Por eso cada una va con su casilla, el motor solo les escribe a las marcadas (nunca
    a una que no esté en la ficha) y el envío de verdad pregunta si se revisaron. La
    prueba al buzón no pregunta.
  - Lo mismo en «Radicar respuestas por entidad», el correo de varias facturas.
- **FOMAG: el robot de Horus, desde la ventana.** Se escribe el GI y se oprime «🤖 Radicar
  en Horus» (o «🧪 Ensayo sin guardar»). El robot corre solo con esa glosa, aunque haya
  otras en el libro, y la ventana dice cómo va: en cola, en Horus, esperando que Horus
  confirme, radicada. Si ningún PC tiene abierto el agente de bots, lo dice.
  - Cuando Horus confirma, la glosa queda radicada con el GI, a nombre de quien la pidió,
    y la carpeta del GI lleva el pantallazo de Horus y el PDF que subió el robot. Era lo
    que faltaba del robot de FOMAG (P-261).
  - Si la carpeta no se arma (disco lleno, por ejemplo), la radicación queda igual y la
    Auditoría dice qué pasó, para armarla con «Carpeta del GI».
- **Donde el motor todavía no la envía solo**, la ventana dice por dónde se radica y por
  qué, y pide el número y la evidencia como siempre:
  - PROTEGER se contesta en GENESIS, aunque su ficha diga «por correo» (P-252). Su robot
    ya existe, pero corre desde la consola del PC (P-263);
  - SALUD TOTAL: su ficha dice FileZilla, y su instructivo, un envío con tres carpetas y
    un Excel (P-218). A esa no se le arma el correo;
  - COOSALUD, SIMED y Mutual Ser: su robot cierra lo que cargó el bot de respuestas, en
    paquete;
  - NUEVA EPS y DGH: las radica una persona (captcha o token);
  - los demás portales (BOLÍVAR, MUNDIAL, SALUD MIA, SEGUROS DEL ESTADO, POSITIVA…):
    todavía no tienen robot (G-59).

**El arreglo del «2026».** La recalificación que corrió Yesid en el PC dio «No pasan
hoy: 18». De esas, varias eran falsas: el freno del código que el escrito le atribuye a
la entidad (MG-29) leía el año de «MANUAL TARIFARIO SOAT 2026» como un código. Ya no:
cuatro cifras entre 1990 y 2099 son un año. El 39143 y el 20201 siguen frenando.

**Cómo se probó:**
- 29 pruebas del correo: las direcciones salen de la ficha y ninguna es inventada;
  FAMISANAR sigue con su plantilla; PROTEGER, SALUD TOTAL, FOMAG, COOSALUD, NUEVA EPS y
  SEGUROS DEL ESTADO no traen correo; envíos de verdad contra un servidor de correo
  falso, que salen solo a las direcciones marcadas, piden la confirmación y quedan
  radicados con el GI, también el de varias facturas.
- 35 pruebas del robot desde la ventana: pedirlo deja la corrida con la glosa y el GI; el
  robot toma solo esa glosa; al confirmar Horus queda radicada con el GI y la carpeta
  lleva el pantallazo y el PDF; sin el pantallazo en el PC del motor, la carpeta lo
  dice; si la carpeta falla, la radicación no se cae; el ensayo no toca el libro; no se
  pide dos veces, ni con un GI mal escrito, ni a medias, ni la dudosa. Y un comprobante
  que no sea un pantallazo (la ruta la manda el PC) no se copia a la carpeta del GI.
- 12 pruebas de la pantalla, en un navegador de verdad contra el motor de prueba: la
  ventana de FOMAG trae el robot y el pedido sale con el GI; la de SEGUROS DEL ESTADO y
  la de PROTEGER dicen por dónde se radican; la de SANITAS trae las casillas y «Copiar»
  lleva solo las marcadas.
- Las pruebas son con datos armados. Lo que dice si encaja con la realidad es el primer
  envío de verdad (mandamiento 12): primero el ensayo y el piloto de 1 factura en Horus,
  y la prueba al buzón antes del primer correo a cada entidad nueva.

#### PENDIENTE
- **P-264: que Cartera revise las direcciones de la ficha** de las ocho entidades nuevas
  por correo. Las raras: una de un contratista en ASMET SALUD, una de una persona y otra
  llamada `radicacionrtaglosajson@…` en COMPENSAR (puede que COMPENSAR espere el .json,
  no un PDF), `tool.com.co` en SSS y `masvidapluss.com` en COMFACHOCO. Las buenas se
  pasan a la plantilla, como las de FAMISANAR.
- **P-263: GENESIS desde la ventana.** Faltan el número de la NG, el CUV y el .json de la
  factura desde el índice de soportes, y el «GUARDAR» desde la pantalla.
- Los portales sin robot: cada uno pide su reconocimiento en el PC, con Yesid al lado,
  como se hizo con GENESIS y Horus (G-59).
- SALUD TOTAL: el envío por FileZilla con tres carpetas y un Excel (P-218).
- Lo de antes sigue: el ensayo y el piloto de la HUS0000580849 en Horus; la
  recalificación con `--aplicar`, que se corre después de fusionar este PR (para que el
  «2026» ya no cuente).

#### LO QUE SIGUE
- Fusionar el PR. El PC se pone al día solo; si se necesita ya, en sesión normal:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- Volver a correr la recalificación sin opciones y mirar que el «2026» ya no salga;
  después `--piloto` y `--aplicar`.
- La HUS0000580849 (FOMAG): Bandeja → «Marcar radicada» → GI → «🧪 Ensayo sin guardar».
  Con el pantallazo bueno, «🤖 Radicar en Horus». El agente de bots tiene que estar
  abierto en el PC (`tools\AGENTE_BOTS.cmd`, sesión normal) y alguien al lado para el
  captcha.
- La primera vez que se le envíe a una entidad nueva por correo: primero «Enviar una
  prueba al buzón», revisar a quién iría, y después el envío de verdad.

#### CHANGELOG
- `app/services/radicacion_entidades.py`: `correo_de_respuesta` arma el correo con la
  ficha cuando la entidad no está en la plantilla (`_correo_de_la_ficha`, `origen`
  «FICHA» y `por_confirmar`); `SE_CONTESTA_EN_EL_PORTAL` (PROTEGER → GENESIS, P-252) y
  `se_envia_por_ftp` (SALUD TOTAL); `canal_de` con `con_el_correo` y `aviso`.
- `app/services/envio_de_la_respuesta.py`: `a_quienes` (solo las marcadas, nunca una
  ajena) y el freno `DIRECCIONES_POR_CONFIRMAR`; `para` y `confirmo_direcciones` en
  `enviar_la_respuesta` y `enviar_el_paquete`, y en sus dos rutas.
- `app/services/robot_desde_la_ventana.py` (nuevo): `robot_de_la_glosa`,
  `pedir_al_robot`, `como_va`, `glosa_que_pidio_la_ventana`, `al_confirmar_el_portal`.
- `app/services/radicacion_eps.py`: `reclamar_una` toma solo la glosa de la corrida de
  la ventana; `confirmar_radicada` llama a `al_confirmar_el_portal`.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/radicar-con-el-robot` y
  `GET /glosas/{id}/robot`. Modelos en `app/models/schemas.py`.
- `app/services/bandeja_glosas.py`: `canal_para_la_ventana` y `canal` en la ficha.
- `static/v2/v2-bandeja.js`: `pasosDelRobot`, `comoVaElRobot`, `prenderElRobot`, las
  casillas de las direcciones y `canal.texto`. `static/v2/v2-radicacion.js`: las
  casillas. `static/v2/v2.css`: sus estilos.
- `tools/radicador_comun.py`: la ruta del pantallazo va completa.
- `app/services/frenos_del_escrito.py`: `_RE_UN_ANIO`.
- Pruebas: `tests/test_services/test_el_correo_de_todas_las_entidades.py`,
  `tests/test_services/test_el_robot_desde_la_ventana.py`,
  `tests/test_frontend/test_marcar_radicada_por_su_canal.py` (y su siembra en
  `tests/test_frontend/navegador/motor_de_la_bandeja.py`), el año en
  `tests/test_services/test_los_frenos_del_escrito.py`; ajustadas
  `test_la_ficha_sale_por_el_nit.py` (PROTEGER por GENESIS),
  `test_la_carpeta_del_gi_al_radicar.py` y `test_un_correo_por_gi.py`.
- Docs: `docs/DECISIONES_DEL_AUDITOR.md` (G-63, P-261, P-263, P-264 y el año en G-62),
  `docs/ARQUITECTURA_V3_PILAR1_RPA.md` §13, `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`,
  `docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`, `tools/README_radicar_glosas_fomag.md`.
