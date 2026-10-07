### El agente de bots ya entra al motor; faltaba la llave correcta (07-10)

Con el #910 y el #911 ya en el motor, Yesid abrió de nuevo `AGENTE_BOTS.cmd`
en PCSINAC07 y mandó lo que salió:

- el agente ya **no pasa por Cloudflare**: dijo «Motor: http://127.0.0.1:8080
  (el motor corre en este mismo PC)»;
- el motor lo rechazó con **401**: «El motor no reconoce la llave»;
- la pantalla seguía diciendo «Ningún PC ha conectado nunca el agente de
  bots». No dijo «falta la llave», así que el motor sí tiene una: la que
  traía el agente no era esa.

**La causa:** el agente tomaba la **primera** llave que encontraba en el PC,
en este orden: la variable de Windows `AGENTE_LOTES_TOKEN`, la que guardó el
agente de lotes (`agente_lotes.json`) y la del `.env` del motor. En PCSINAC07
una de las dos primeras tiene una llave que no es la del motor. No se sabe
cuál de las dos ni de cuándo es; eso lo va a decir el agente nuevo en su
ventana.

**Lo que se hizo:**
- **El agente prueba todas las llaves del PC y se queda con la que el motor
  reconoce.** La prueba no cambia nada: pide el avance de un trabajo que no
  existe (404 = la llave sirve; 401 = no). En su ventana dice de dónde tomó
  la buena y cuál está vieja («Si el agente de lotes usa esa,
  actualícela»). Si el motor cambia la llave después, el agente las vuelve
  a probar solo.
- **El `.env` se lee como lo lee el motor:** admite «export », comillas, un
  comentario al final, y si la llave aparece dos veces vale la última.
- **A los bots les llega la llave comprobada.** Antes, si el PC tenía una
  variable con una llave vieja, el radicador heredaba esa y el motor lo
  rechazaba.
- **El letrero distingue «no hay agente» de «hay un agente con la llave
  equivocada»** (🔑, con hace cuánto). El motor guarda en memoria solo
  cuándo y desde dónde llegó el intento, nunca la llave.
- Versión del agente: 2026-10-07.2.
- La guía `tools/README_AGENTE_BOTS.md` explica los avisos nuevos.

**Cómo se comprobó:**
- 6 pruebas nuevas y 1 reforzada (la del radicador que heredaba la llave
  vieja). Una reproduce lo de PCSINAC07: variable vieja,
  `agente_lotes.json` con otra y la buena en el `.env`. El agente elige sola
  la del `.env` y conecta.
- Corrida real por HTTP, con el motor de verdad y el agente como programa
  aparte, con una llave vieja en la variable de Windows:
  1. el agente probó la de la variable: 401;
  2. probó la de `agente_lotes.json`: 404, la llave sirve;
  3. reclamó trabajo: 204;
  4. el latido quedó con la versión nueva.

#### PENDIENTE

- Que Yesid cierre la ventana del agente y la abra de nuevo cuando llegue
  este cambio. La ventana tiene que decir «✓ Llave tomada de: …» y
  «✓ Conectado», y el letrero de la pantalla ponerse verde.
- Si la ventana dice «El motor no reconoce ninguna de las llaves de este
  PC», la del motor no está en este PC tal como el motor la lee. Puede estar
  en las variables de la cuenta de Windows con la que arranca el motor. Eso
  se revisa en el PC, con lo que diga la ventana.
- Actualizar la llave del agente de lotes, si se usa, a la que el agente de
  bots diga que sirve.

#### LO QUE SIGUE

- Con el agente conectado: primer bot de prueba desde la pantalla, «Buscar
  factura en el share», y después el piloto de radicación en COOSALUD.

#### CHANGELOG

- `tools/agente_bots_hus.py`:
  - `_llaves_candidatas()` y `_elegir_llave()`, con la prueba en
    `/bots/trabajos/0/progreso`;
  - `main()` vuelve a probar las llaves si el motor responde 401;
  - `_llave_del_env_del_motor()` lee como python-dotenv;
  - `_entorno()` pisa `AGENTE_LOTES_TOKEN`, `MOTOR_URL` y `MOTOR_GLOSAS_URL`
    con las comprobadas;
  - `VERSION = "2026-10-07.2"`.
- `app/services/bots_hus.py`: `VERSION_AGENTE = "2026-10-07.2"`.
- `app/api/routers/lotes.py`: `verificar_token_agente` anota en
  `ULTIMO_RECHAZO` cuándo y desde dónde llegó una llave equivocada (nunca la
  llave).
- `app/api/routers/bots.py`: `rechazo_reciente` en el estado del agente.
- `static/index.html`: caso 🔑 del letrero.
- `tools/README_AGENTE_BOTS.md`: los avisos nuevos.
- `tests/test_api/test_bots_corren_de_verdad.py`: 6 pruebas nuevas y 1 reforzada.
