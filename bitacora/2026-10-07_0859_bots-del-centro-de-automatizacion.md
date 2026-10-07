### Bots del Centro de Automatización: por qué no hacían nada y el arreglo (07-10)

Yesid reportó que los 38 bots del Centro de Automatización «a la fecha no
hacen absolutamente nada»: todas las tarjetas decían «nunca ha corrido desde
la plataforma». Pidió además un apartado para radicar desde el motor, las
herramientas tipo ILOVEPDF, un visor de JSON y sugerencias.

**La causa, comprobada.** Yesid abrió `AGENTE_BOTS.cmd` en PCSINAC07 y la
ventana mostró `el servidor respondió 403` en cada consulta. El motor nunca
contesta 403 en esa ruta: con una llave mala contesta 401 y si no hay llave,
503. El 403 lo pone **Cloudflare**, que está delante del dominio y corta a
cualquier programa que se presente como «Python» (error 1010). Al agente de
lotes le pasó lo mismo el 17-07-2026 y se arregló haciéndolo presentarse como
navegador (`tools/agente_lotes.py`, `UA_AGENTE`). Al agente de bots nunca se
le puso ese arreglo, así que **nunca llegó a la plataforma**.

Revisando el resto aparecieron otras tres fallas que igual habrían impedido
que funcionara:
- Lo que se escribía en la pantalla («Configurar», un solo cuadro de texto
  libre) viajaba en unas variables que **ningún bot lee**. 26 de los 31
  necesitan al menos un dato (una carpeta, un archivo, una factura): sin él
  se caían en el primer renglón, o —los de carpetas: unir PDF, comprimir,
  partir ZIP— trabajaban sobre la carpeta del motor en vez de la del
  auditor.
- Un bot que pedía algo por teclado se quedaba **esperando para siempre**.
  Dos de DGH, a falta de dato, tomaban solos «el archivo más reciente» que
  encontraran: una decisión que le toca al auditor.
- La pantalla **no sabía si había un PC escuchando**, y si el motor no
  contestaba, el agente se cerraba con un error técnico.

**Lo que se hizo:**
- El agente se presenta como navegador (pasa Cloudflare), igual que el de
  lotes. Lo mismo para los radicadores de COOSALUD, SIMED y Mutual Ser,
  porque también le hablan al motor. Si en el PC corre el motor, el agente le
  habla directo (`127.0.0.1:8080`), sin pasar por internet, y toma la llave
  del `.env`.
- **Cada uno de los 31 bots tiene su formulario** con los datos que de verdad
  pide su línea de órdenes: carpetas, archivos, fechas, casillas y opciones,
  con su explicación. La plataforma revisa los datos al encolar y dice **todo
  lo que falta de una vez**; el agente se los pasa al bot tal cual. Una
  prueba compara cada dato del formulario con el bot.
- El bot ya no tiene teclado: si pide algo, termina de una vez y el error
  dice qué faltaba (con la última línea que dijo el bot).
- **Letrero del agente** arriba de las tarjetas: verde «Agente conectado en
  PCSINAC07 (hace 5 s)», naranja «Ningún PC está escuchando», rojo si al
  servidor le falta la llave, y aviso si la llave es la de ejemplo o si el
  agente es de una versión vieja.
- La ventana del agente muestra lo que el bot va diciendo. La tarjeta se pone
  al día sola cada 5 s mientras algo corre, con el avance. Cancelar desde la
  pantalla detiene el bot de verdad, y lo escrito en un formulario abierto no
  se pierde con el refresco.
- «Buscar factura en el share» acepta las facturas escritas (antes solo un
  TXT). El botón Cancelar ya se lee (era texto rojo sobre azul).
- Guía para el auditor: `tools/README_AGENTE_BOTS.md`.

**Cómo se comprobó:** 132 pruebas nuevas. Entre ellas, cada dato de los 31
formularios contra la línea de órdenes de su bot, Cloudflare simulado, el
bot que pide teclado, cancelar y el tope de tiempo. Hay además una cadena
completa: pantalla → agente → `buscar_facturas.py` de verdad sobre carpetas
con espacios → tarjeta en verde. También se corrió aquí el motor de verdad
(uvicorn) y el agente como programa aparte, por HTTP: reclamó el trabajo,
corrió el bot, copió los archivos y el trabajo quedó TERMINADO con su latido.
Se tomaron pantallazos del letrero y los formularios en un navegador real.

#### PENDIENTE

- **Lo que no se pudo comprobar aquí: Cloudflare de verdad y Windows de
  verdad.** El arreglo del 403 es el mismo que funciona desde julio en el
  agente de lotes. Se confirma cuando Yesid abra el agente nuevo en PCSINAC07
  y el letrero se ponga verde.
- Al fusionar: **cerrar la ventana vieja del agente y abrir de nuevo
  `AGENTE_BOTS.cmd`** (sesión normal). La vieja sigue con el código anterior
  y seguiría rebotando con 403.
- Primer bot a probar desde la pantalla: «Buscar factura en el share», con
  una o dos facturas. No toca portales y se ve el resultado en la carpeta.
- Los bots que llenan portales (FOMAG, Mutual Ser, DGH) corren con el piloto
  por defecto. El masivo sigue siendo decisión del auditor, con las casillas
  «Grabar de verdad» / «Ya revisé la factura piloto».
- Los archivos que produce un bot quedan en el PC donde corre el agente. La
  tarjeta muestra lo que dijo el bot, incluida la ruta, pero todavía no se
  descargan desde la plataforma.

#### LO QUE SIGUE

- **Herramientas tipo ILOVEPDF en la nube** (unir, dividir, comprimir, rotar,
  sacar o quitar páginas, imágenes ↔ PDF, numerar, sello de RADICADO) y
  **visor de JSON** (RIPS) / XML (DIAN) en el Centro de Automatización.
- **Apartado de radicación desde el motor**: ya existe la cola de radicación
  (COOSALUD, SIMED, Mutual Ser); falta la pantalla por entidad con lo listo,
  lo radicado y el piloto de 1 factura.
- Sugerencias que quedaron dichas: que el agente arranque solo al prender el
  PC (acceso directo en Inicio, sin administrador), descargar desde la
  plataforma lo que produjo el bot, y aviso en la campana cuando un bot
  termine o falle.

#### CHANGELOG

- `app/services/bots_hus.py`: `CampoBot`, `campos`/`al_menos_uno`/
  `excluyentes`/`limite_minutos` por bot, `armar_argumentos()` (valida y arma
  la lista de argumentos; rechaza valores que empiezan con «-» o traen
  caracteres de control), `ParametrosInvalidos`, `VERSION_AGENTE`. Los 31
  bots de cola con formulario; riesgos sin jerga de banderas.
- `app/models/db.py`: tabla nueva `agentes_pc` (`AgentePCRecord`), creada sola
  por `create_all`.
- `app/api/routers/bots.py`: latido en `reclamar` y `progreso`; `reclamar`
  entrega `argumentos` y `limite_segundos` y cierra con explicación el
  trabajo cuyos datos ya no sirven; `ejecutar` valida (422 con todo lo que
  falta) y ya no corta el JSON a 4000 caracteres a medias; `GET /bots` trae
  `agente` (habilitado, llave de ejemplo, equipos conectados y versión).
- `tools/agente_bots_hus.py`: `VERSION`, User-Agent de navegador, `_llamar`
  que no revienta sin red, `explicar()` de 401/403/404/503, motor local y
  llave del `.env`, `_correr_bot` con argumentos, sin teclado
  (`stdin=DEVNULL`), UTF-8, avance cada 15 s, cancelar y tope por bot, matar
  el árbol de procesos, error con la última línea del bot.
- `tools/radicador_comun.py`: `ColaMotor` con User-Agent de navegador.
- `tools/buscar_facturas.py` (+ `BUSCAR_FACTURA.cmd` regenerado): `--facturas`
  escritas, excluyente con `--lista`.
- `static/index.html`: letrero del agente, formulario por bot, refresco solo
  (5 s con trabajo abierto, 60 s si no), lo escrito sobrevive al refresco,
  casilla bien alineada, Cancelar legible.
- `tools/AGENTE_BOTS.cmd`: dice sesión normal y dónde está la ayuda.
- Pruebas: `tests/test_api/test_bots_corren_de_verdad.py` (132),
  `tests/test_api/test_bots_administrados.py` ajustada a los formularios,
  `tests/test_tools/test_kit_auditoria.py` (+2 de buscar factura).
