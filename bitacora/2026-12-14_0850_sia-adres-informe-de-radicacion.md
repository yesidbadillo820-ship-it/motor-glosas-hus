### SIA ADRES: informe de radicación (14-12)

**Qué pidió Yesid (14-12):** «necesito descargar el informe de radicacion de SIA - ADRES», y
después «VE MAS RAPIDO».

**Lo que se averiguó**, en la página pública del SIA (sia.adres.gov.co), sin entrar con su
usuario. Es la página tal como estaba el 14-12; si la ADRES la cambia, puede variar:
- El único botón llamado «Descargar informe» está en «Consulte el estado de su reclamación».
  Solo se activa si se busca con Estado = «Aprobada parcial» o «No aprobada» y hay
  resultados: es el informe de lo glosado, no el de lo radicado.
- La constancia de radicación sale de dos partes:
  - por factura, en esa misma consulta, con el ícono «Descargar Documento» de la columna
    «Acción»;
  - por solicitud, al terminar de radicar, con «Descargar constancia» en «Proceso de
    radicación exitoso».
- No hay un botón que baje todo lo radicado.

**Lo que se entregó (por el chat, no está en el repositorio):**
`INFORME_RADICACION_SIA_ADRES.js`. Se pega en la consola de Chrome con la sesión del SIA
abierta. Pide las fechas (Enter = todo) y baja un CSV con todas las facturas:
- solicitud, radicado, factura, fecha de radicación y estado;
- qué documento baja el SIA para esa factura.

Lee lo mismo que la consulta y con la misma sesión, de una sola vez. Solo consulta.
- Probado contra un SIA simulado: 237 de 237, con una página que falla y se reintenta.
- No se ha corrido contra el SIA real.

- **Después pidió «dame los comandos que siempre me da»:** se le dieron otra vez los del bot del estado (AD-20): `ABRIR_CHROME_ADRES.cmd`, piloto de 2 páginas y la corrida entera, con salida en `D:\USUARIO CARTERA\Documents\ESTADO_RECLAMACIONES_ADRES`, y el plan B con `Set-Clipboard`. **Lo vio Claude en la página del 14-12:** la consulta ya no muestra la tabla sola; hay que oprimir «Buscar» (con fechas o sin ellas) antes de correr el bot.

#### PENDIENTE
- Yesid: correrlo en el SIA y decir si el total del CSV cuadra con el que dice el SIA.

#### LO QUE SIGUE
- Si sirve, guardarlo en `tools/` junto al bot del estado (AD-20), que hace lo mismo
  pasando las páginas.
