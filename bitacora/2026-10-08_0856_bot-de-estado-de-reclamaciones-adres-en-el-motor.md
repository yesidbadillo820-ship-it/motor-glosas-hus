### El bot del estado de las reclamaciones del SIA (ADRES), rehecho y ahora desde el motor (08-10)

Yesid mandó un pantallazo de la portada del SIA de la ADRES
(«Presentación de reclamación persona jurídica») y pidió «hacer lo que
hicimos con la página». Al principio se entendió que quería radicar desde
el motor; él aclaró: **es solo consultar el estado de las reclamaciones**.

**El bot de antes se había perdido.** El 05-10 se entregó por chat un bot
que recorría las 279 páginas de «Consulte el estado de su reclamación»
(`BOT_ESTADO_RECLAMACIONES_ADRES.zip`, ver BITACORA). No se subió al
repositorio y no quedó en ninguna rama: hubo que rehacerlo desde cero. Es
lo que el mandamiento 1 quiere evitar. Por eso este se guarda en el
repositorio: el código no lleva datos ni rutas de nadie. El Excel que
produce sí tiene datos, y queda solo en el PC.

**Lo que se hizo:**
- **`tools/estado_reclamaciones_adres.py`**: recorre todas las páginas y
  deja un Excel con tres hojas:
  - RECLAMACIONES, cada renglón con su página;
  - ULTIMO_ESTADO, un renglón por factura, el más reciente;
  - RESUMEN: páginas leídas y faltantes, el total que dice el portal,
    «¿Completo?» y el conteo por estado.
- **Solo lee:** no radica ni escribe nada en el portal.
- **La contraseña y el captcha los pone una persona.** El SIA tiene
  reCAPTCHA, que no deja entrar a un navegador manejado por un robot. El
  bot se engancha al Chrome donde el auditor ya entró (el mismo arreglo del
  robot de Mutual Ser).
- **`tools/ABRIR_CHROME_ADRES.cmd`** (sesión normal, sin administrador):
  abre ese Chrome en el SIA con un perfil aparte, porque Chrome ya no abre
  el puerto del robot con el perfil de todos los días. Si ya hay un Chrome
  de robots abierto, le agrega la pestaña.
- **Desde el motor:** Centro de Automatización → «Estado de las
  reclamaciones (SIA ADRES)», con piloto («cuántas páginas leer»). Lo corre
  el agente de bots que ya está abierto en PCSINAC07.
- **No se pierde lo hecho:** guarda lo leído página por página. Si se
  corta (sesión caída, Chrome cerrado, bot cancelado), al volver a
  correrlo sigue donde quedó. Si la sesión se cae a mitad, espera a que el
  auditor vuelva a entrar.
- **Nunca dice LISTO si falta algo:** termina en INCOMPLETO, con las
  páginas que faltan, y deja el Excel parcial.
- **Plan B sin instalar nada:** `tools/estado_reclamaciones_adres.js` se
  pega en la consola de Chrome (F12) y baja un CSV.
- Guía para el auditor: `tools/README_ESTADO_ADRES.md`.

**Cómo se comprobó:**
- 31 pruebas de la lógica:
  - fechas en varias formas;
  - renglones repetidos cuando la lista se corre;
  - último estado por factura;
  - páginas que faltan;
  - el avance guardado y el Excel.
- 6 pruebas contra una réplica del portal, con un Chrome de verdad, el bot
  como programa aparte y el Excel comparado renglón por renglón:
  - lectura completa;
  - piloto y después la corrida que sigue donde quedó;
  - un clic perdido;
  - un portal que marca siempre la página 1;
  - la sesión que se cae y vuelve;
  - una tabla de Angular con paginador «1 – 10 de 95».

  Estas se saltan en un equipo sin playwright.
- En paralelo, un equipo de agentes intenta romperlo con más fallas
  (páginas lentas, respuestas viejas, radicaciones nuevas a mitad, cortes,
  la tabla dentro de un marco…). Lo que encuentren entra como arreglo.
- **No se ha corrido contra el SIA real.** Nadie ha visto la consulta por
  dentro: el bot busca la tabla y el paginador por su forma, no por nombres
  fijos. La primera corrida real dirá si encaja.

#### PENDIENTE

- **El bot del 05-10 no se perdió (14-10).** Está en el PC de Cartera, en
  `D:\USUARIO CARTERA\Downloads\BOT_ESTADO_RECLAMACIONES_ADRES` (bat, py,
  plan B en js, perfil de navegador propio). Tiene Excel del 05-10 y del
  08-10 a las 09:05, así que sí corrió contra el SIA real. El 14-10, la
  ventana que abre ese bot quedó con la consulta en blanco, aunque había
  sesión iniciada (NI 900006037). En el Chrome normal de Yesid la misma
  dirección sí mostraba la tabla. Causa sin comprobar. Se le indicó el plan B
  en el Chrome normal. Conviene traer ese `.py` para compararlo con el del
  repositorio.

- **Piloto real de Yesid:**
  1. `ABRIR_CHROME_ADRES.cmd`;
  2. iniciar sesión;
  3. abrir la consulta;
  4. en el motor, el bot con «Piloto: 2»;
  5. revisar el Excel.

  Si sale mal, un pantallazo de la consulta y, mejor aún, la página
  guardada como HTML.
- Lo que encuentren los agentes que atacan el bot.

#### LO QUE SIGUE

- Con el piloto bueno, la corrida entera (279 páginas). En la réplica tarda
  unos 2 s por página; en el SIA real puede tardar más. La tarjeta va
  diciendo por qué página va.

#### CHANGELOG

- `tools/estado_reclamaciones_adres.py` y `tools/estado_reclamaciones_adres.js`
  (nuevos).
- `tools/ABRIR_CHROME_ADRES.cmd` (nuevo, CRLF) y `tools/README_ESTADO_ADRES.md`.
- `app/services/bots_hus.py`: ficha `adres-estado-sia` (grupo ADRES, 240 min).
- `tools/README_AGENTE_BOTS.md`: 32 bots.
- Pruebas:
  - `tests/test_tools/test_estado_reclamaciones_adres.py` (37);
  - la réplica `tests/test_tools/replica_sia_adres.py`;
  - el conteo de bots de cola pasa a 32 en `test_bots_corren_de_verdad.py`.
