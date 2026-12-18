### Robot del correo: ¿cada factura tiene notificación de glosa o devolución? (18-12)

**18-12-2026.** Yesid mandó el pantallazo de Gmail del buzón glosasydevoluciones@hus.gov.co
(buscó «HUS321038» y salió un «Reporte Glosas y Devoluciones – Cartagena de Indias», con
adjuntos «DEVOLUCION H…» y «HUS328310.xlsx») y el Excel FACTURAS_PARA_BUSCAR_ROBOT.xlsx:
una hoja, 10.535 facturas distintas, todas «HUS» y 6 cifras, de la HUS317237 a la HUS586054.
Pidió: «necesito revisar si estas facturas tienen notificacion de glosa o devoluciones en el
correo deben aparecer asi como en la foto en el correo de glosasydevoluciones@hus.gov.co».

Desde la nube no se entra a ese buzón (y el Gmail que tiene conectado esta sesión es de otra
persona: no sirve ni se usa). Tampoco hay contraseña de aplicación para IMAP (PN-86: la cuenta
no tiene verificación en dos pasos). Por eso se armó un **robot de Google Apps Script** que corre
dentro de la misma cuenta, en una Hoja de Google: no instala nada, no maneja claves y **solo
lee** (permiso gmail.readonly; no borra, no mueve, no marca como leído, no envía).

- Busca cada factura igual que la caja de búsqueda de Gmail, en tres formas: HUS329323,
  HUS0000329323 y "HUS 329323", y deja por fuera lo que envió el mismo buzón (`-from:me`), que
  son las respuestas del hospital.
- Escribe al lado de cada factura: ¿TIENE CORREO? (SÍ/NO/ERROR/NO ES UNA FACTURA), cuántos,
  el TIPO según el correo (primero el nombre del adjunto que trae la factura, después el texto
  alrededor de la factura y por último el asunto; si el correo nombra las dos cosas dice «GLOSA Y
  DEVOLUCIÓN (el correo no dice cuál)»), fecha del más reciente, remitente, asunto, dónde aparece
  la factura, adjuntos, otros correos y un enlace que abre la misma búsqueda en Gmail.
- Trabaja por vueltas de unos 4 minutos (Google corta a los 6) y la siguiente arranca sola al
  minuto, sigue donde iba y se puede detener. El avance queda en la hoja AVANCE. Si Gmail está
  ocupado, espera y repite; si la API no está activa, usa el servicio de Gmail de Apps Script.
- Primero un piloto de 10 facturas, que no sigue solo; después «buscarTodas».
- Cálculo: entre 30 y 60 minutos para las 10.535. Sin costo de tokens.

Se entregó en el chat: el código, el manifiesto de permisos y el LEEME con los pasos. La copia
queda en `tools/robot_correo_glosas/` (Codigo.gs, appsscript.json, LEEME.txt y prueba.js).

**Lo que no cuadra (se le dijo):** la HUS321038 del pantallazo no está en la lista; una factura
que solo esté dentro de un PDF escaneado (imagen) Gmail no la ve y saldría NO; de cada factura se
abren los 3 correos más recientes y los demás solo se cuentan.

#### PENDIENTE
- La prueba real: que Yesid corra el piloto de 10 facturas en la cuenta del HUS y compare 1 o 2
  con la búsqueda a mano. Solo así se sabe si la cuenta deja usar Apps Script con el correo (si
  sale «Esta aplicación está bloqueada», hay que pedírselo a Sistemas).
- Cuando termine, si Yesid sube el Excel descargado: el informe (en Word con el membrete, si lo
  pide) y la revisión de los «GLOSA Y DEVOLUCIÓN (el correo no dice cuál)».

#### LO QUE SIGUE
- Leer el resultado del piloto y ajustar lo que la realidad muestre (por ejemplo, cómo escriben
  las EPS la factura en el asunto o en el nombre del adjunto).

#### CHANGELOG
- `tools/robot_correo_glosas/Codigo.gs`: robot de Apps Script (solo lectura) que busca cada
  factura de la columna A en el Gmail de la cuenta y escribe el resultado al lado. Vueltas de
  4,5 minutos con disparador de un minuto, candado para no correr dos a la vez, freno si la
  cuenta no es glosasydevoluciones@hus.gov.co, reintentos con espera creciente (429, 5xx,
  rateLimit), cambio al servicio avanzado de Gmail si la API REST no está activa o se agota el
  cupo de UrlFetch, como mucho 10 pedidos juntos y 30 por segundo (Gmail permite 50).
- `tools/robot_correo_glosas/appsscript.json`: permisos explícitos (gmail.readonly,
  spreadsheets.currentonly, script.external_request, script.scriptapp, script.container.ui) y el
  servicio avanzado de Gmail.
- `tools/robot_correo_glosas/prueba.js`: 10 pruebas sintéticas con Node que simulan Gmail, la
  hoja y los disparadores. VERDE: `node tools/robot_correo_glosas/prueba.js
  tools/robot_correo_glosas/Codigo.gs`. La batería de Python no la corre.
