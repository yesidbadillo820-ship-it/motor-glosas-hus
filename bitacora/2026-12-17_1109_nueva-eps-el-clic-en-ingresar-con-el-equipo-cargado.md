### nueva eps: el clic en ingresar con el equipo cargado (17-12)

**17-12-2026.** Yesid fusionó el #1548, la verificación de glosas con las 8 columnas. La
verificación completa sobre lo mismo que se fusionó salió VERDE: 41.180 pruebas pasaron y
ninguna falló.

Al juntarse ese día con el #1547 y el #1549, la rama principal quedó ROJA. La causa es un
`except` sin su «# adorno:» en `tools/radicar_glosas_simed.py` (`_el_cargador`), que llegó
con el #1549. El #1550 de OpenCode lo arregla: se probó juntándolo con lo del día, no
choca, no toca NUEVA EPS, y esa prueba pasa.

Yesid pidió correr la batería completa con lo del día más el #1550: «Correr la batería».
- **Resultado:** 41.225 pruebas pasaron y una falló:
  `test_masivo_contesta_la_lista_y_sigue_donde_iba[ventana]`, del robot que contesta glosas
  en FACTRAMED.
- **Dónde falló:** al entrar al portal, con «Locator.click: Timeout 10000ms exceeded …
  performing click action» en «Ingresar».
- **Corrida sola:** pasó tres de tres veces.
- **La causa:** es lo mismo del 14-12 con «Buscar» (G-74). Con el equipo cargado, el
  navegador tarda más de 10 s en confirmar el clic, y el robot se caía antes de mirar si
  había entrado.

Se hizo lo que pide G-74, sin preguntar:
- **Se reprodujo.** La copia del portal de las pruebas ahora puede quedarse ocupada 12 s
  justo al oprimir «Ingresar». Con el robot de antes falla con el mismo mensaje de la
  verificación.
- **Se arregló en el robot.** Si el navegador no confirma el clic a tiempo:
  - el robot lo anota en el registro;
  - no vuelve a oprimir, porque sería un segundo intento con la misma clave y el robot no
    reintenta la entrada, para no bloquear la cuenta;
  - espera la sesión como siempre: el clic llega apenas el navegador se desocupa.

  Si aun así no entra, el aviso de «El portal no dejó entrar» dice además que el clic no se
  confirmó. Así nadie busca el problema solo en el usuario y la clave. El plazo del clic no
  se subió.
- **Pruebas nuevas:**
  - entra aunque la página tarde, con una sola entrada al portal;
  - el aviso dice lo del clic cuando no entra;
  - sin navegador: no se oprime otra vez, y lo mismo con Enter cuando no hay botón.

Una corrección de Claude en el chat de ese día: le dijo a Yesid que G-76 se equivocaba al
decir que COOSALUD y NUEVA EPS trabajaban sin ventana. No se equivoca. G-76 habla de los
robots que contestan glosas desde «Marcar radicada» (`app/services/bots_hus.py`), y
`radicar_glosas_coosalud.py` trabaja sin ventana si no se le pide `--con-cabeza`. Los
robots que radican facturas, en cambio, abren la ventana para que la persona entre:
`radicar_coosalud_portal.py` y `radicar_nueva_eps.py`. G-76 no se tocó.

**La verificación completa, todo junto** (main 1379dfae, que ya trae el #1550, este
arreglo y el #1554):
- Con el #1554 en su versión 8: ROJO por 2 de 41.286 pruebas (17-12-2026, de 16:41 a
  17:12 UTC). Las dos son del aviso de versión nueva de la página del dictamen
  (`tests/test_frontend/test_la_pagina_se_recarga_sola.py`, `dictamen_escritorio`):
  «Timeout 20000ms… #sds-version-aviso». Es la prueba inestable que se estudió el 14-12
  y quedó quieta por orden de Yesid. Corrido solo, ese archivo pasa entero (75 de 75), y
  las pruebas de NUEVA EPS pasaron todas. La prueba nueva del clic en «Ingresar» pasó.
- Con el #1554 en su versión 9: VERDE. 41.308 pruebas pasaron, 95 se saltaron y ninguna
  falló (17-12-2026, de 17:20 a 17:49 UTC). Esta vez las 2 del aviso pasaron.

#### PENDIENTE

- Fusionar el PR de este arreglo (#1553) le corresponde a Yesid. No toca los mismos
  archivos que el #1554: se pueden fusionar en cualquier orden.
- Otros clics del robot pueden mostrar lo mismo con el equipo cargado. Por G-74 se arreglan
  cuando aparezcan y se reproduzcan, no antes.

#### LO QUE SIGUE

- La corrida de las 205 facturas con el ZIP de la versión 9, cuando Yesid la suba (frente
  NE-21 y NE-22, en el PR #1554).

#### CHANGELOG

- `tools/responder_glosas_nueva_eps.py`:
  - `_oprimir_ingresar()` nuevo: si el clic en «Ingresar», o el Enter, no se confirma a
    tiempo (`PlaywrightTimeout`), avisa y devuelve False, sin volver a oprimir;
  - `iniciar_sesion()` lo usa, y si no entra, agrega al aviso que el clic no se confirmó.
- `tests/test_tools/test_responder_glosas_nueva_eps.py`:
  - `PortalDeMentiras(ingresar_ocupado_ms=…)` y `OCUPADO_AL_INGRESAR`;
  - tres pruebas nuevas.
- `tools/LEEME_robot_nueva_eps.txt`: en «SI ALGO FALLA», lo del clic en «Ingresar».
