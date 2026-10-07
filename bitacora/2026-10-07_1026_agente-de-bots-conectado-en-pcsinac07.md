### El agente de bots corrió su primer trabajo de verdad en PCSINAC07 (07-10)

Con el #915 en el motor, Yesid abrió de nuevo `AGENTE_BOTS.cmd` y la
ventana mostró la cadena completa funcionando, por primera vez desde que
existe el Centro de Automatización:

- **la llave:** «El motor no reconoce la llave de: agente_lotes.json» y
  «✓ Llave tomada de: el .env del motor». La llave vieja era la del agente
  de lotes;
- **el trabajo:** «→ Trabajo #1: coosalud-radicar», con los datos del
  formulario (`--limite 1 --con-cabeza`);
- **el bot habló con el motor a través de Cloudflare sin bloqueo**
  (`POST https://iaglosassinac.help/radicacion/reclamar` → 204) y terminó
  bien: «No hay nada pendiente de radicar en COOSALUD», porque todavía no se
  ha mandado ninguna respuesta al libro;
- «✓ terminado» y «✓ Conectado. Esperando trabajos…».

Esta vez el agente usó la URL pública (la de la configuración del agente de
lotes) y no la del motor local. Lo más probable es que el motor estuviera
reiniciándose por el autodespliegue cuando el agente lo buscó; no se
comprobó. Así también funciona.

Con esto quedan comprobadas con un caso real las tres causas del «los bots
no hacen nada»: Cloudflare, los datos del formulario y la llave.

#### PENDIENTE

- **La llave del Agente de Lotes (`agente_lotes.json`) está vieja.** Si se
  usa «Responder glosas en COOSALUD» por la pantalla Lotes, ese agente va a
  ser rechazado igual. Se le entregó a Yesid un comando de PowerShell (sesión
  normal) que copia la llave del `.env` del motor a `agente_lotes.json`. El
  comando guarda una copia de respaldo y escribe sin BOM, que es como lo
  leen los dos agentes. Se probó aquí con archivos de prueba.
- Para radicar de verdad: coordinación tiene que mandar respuestas al libro
  en «Radicar en portales» y luego darle a «▶ Radicar 1 de piloto». El bot
  de COOSALUD necesita en ese PC las credenciales del portal (variables
  `COOSALUD_USER` / `COOSALUD_PASSWORD`) y playwright.

#### LO QUE SIGUE

- Primer piloto de radicación real en COOSALUD (1 factura) y revisión en el
  portal antes del masivo.

#### CHANGELOG

- Solo bitácora: no hubo cambios de código.
