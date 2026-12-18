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

**Corrida real (18-12, misma tarde).** Primero Yesid pegó el código en PowerShell; en lo que
mostró solo hubo errores, porque PowerShell no entiende JavaScript. Después lo pegó en Apps
Script. El piloto corrió a las 12:05 (9 segundos) y pasó el control de la cuenta. «buscarTodas»
revisó las 10.535 facturas de 12:06 a 12:35, sin ningún error. Fueron varias vueltas: la
primera, en el editor, hizo 1.728 y dejó 8.797 para las siguientes.
- **817 con correo y 9.718 sin correo.** Los remitentes del correo más reciente:
  coosalud.com (644), auditoriaeps.com (149), hus.gov.co (20, reenvíos internos),
  aplisalud.com (3) y uno sin dato.
- **Qué dice el correo:** 697 DEVOLUCIÓN, 111 GLOSA, 5 «RECIBIDO» (no dice ninguna de las dos),
  3 con correos que no dicen lo mismo y 1 que Gmail no dejó abrir (403).
- En los «Reporte Glosas y Devoluciones» de Coosalud el tipo salió del nombre del adjunto:
  «DEVOLUCION HUS…» en 538 y «GLOSAS HUS…» en 105.
- **89 de los 91 «no dice cuál» tenían un asunto con una sola de las dos** (87 «NOTIFICACION
  DEVOLUCIONES» o parecidos, 2 de glosa/objeción): el texto junto a la factura nombraba las dos.
  En el Excel se resolvieron con el asunto (columna TIPO FINAL, marcada «el asunto del correo»).
  Lo propuso Claude. La causa se arregló en el robot: ahora manda lo más cercano a la factura
  que diga una sola de las dos (adjunto, texto, asunto, cuerpo).
- 28 quedaron en la hoja REVISAR, con el porqué:
  - los 20 reenvíos del HUS;
  - asuntos que no parecen una notificación: 5 «RECIBIDO», 3 de pacientes con incapacidad de
    pago, 2 de Supersalud y 1 de respuesta de glosa;
  - los de correos que no dicen lo mismo y el 403;
  - dos correos viejos. El de la HUS505469 es de 2022. El de la HUS574577 es de 2024, y en
    ese mismo correo las otras facturas son HUS275295, HUS276617 y HUS276945.

Se le entregó `CORREO_GLOSAS_DEVOLUCIONES_10535_FACTURAS_18122026.xlsx`, con estas hojas:
RESUMEN, CON CORREO, REVISAR, SIN CORREO, CÓMO LEER y DEL ROBOT (ORIGINAL), que es la copia sin
tocar. Se comprobó que CON + SIN suman las 10.535 facturas distintas, iguales a las del original.

#### PENDIENTE
- Que Yesid revise a mano las 28 de la hoja REVISAR. Un NO solo quiere decir que ningún correo
  de este buzón nombra la factura: pudo llegar por un portal, a otro correo, en un PDF escaneado o
  en un ZIP.

#### LO QUE SIGUE
- Si se vuelve a usar el robot, pegar la versión nueva de `tools/robot_correo_glosas/Codigo.gs`,
  que es la que decide con el asunto.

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
- `Codigo.gs`, después de la corrida real: el tipo lo da la primera de estas fuentes que nombre
  una sola de las dos, en este orden: el nombre del adjunto, el texto junto a la factura, el
  asunto y el cuerpo. Antes, si el texto junto a la factura nombraba las dos, quedaba «no dice
  cuál» aunque el asunto dijera «NOTIFICACION DEVOLUCIONES». Lleva la prueba de la HUS400012,
  que falla con la versión anterior.
