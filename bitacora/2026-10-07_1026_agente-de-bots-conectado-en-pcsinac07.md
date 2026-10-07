### El agente de bots corrió su primer trabajo de verdad en PCSINAC07, y la hora corrida 5 horas (07-10)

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

**La llave vieja del Agente de Lotes (`agente_lotes.json`), corregida.**
Por la pantalla Lotes, ese agente iba a ser rechazado igual. Se le
entregó a Yesid un comando de PowerShell (sesión normal), probado aquí
antes con archivos de prueba:
- copia la llave del `.env` del motor a `agente_lotes.json`;
- deja una copia de respaldo (`agente_lotes.json.bak`);
- escribe sin BOM, que es como lo leen los dos agentes.

Yesid lo corrió y respondió «Listo».

**Dos cosas que no cuadraban en la pantalla, arregladas el mismo día:**

- **La hora salía corrida 5 horas.** La tarjeta de COOSALUD decía «Última
  corrida: 03:26 p. m.», pero el bot corrió a las 10:25 a. m. El servidor
  mandaba las fechas sin zona horaria (así las guarda la base del motor) y
  el navegador las tomaba como hora de Colombia, cuando son hora universal.
  Ahora las fechas de los bots y del libro de radicación salen con su zona
  (`+00:00`).
- **«Radicar en portales» decía «todo lo RESPONDIDA ya pasó por el libro»
  sin saberlo.** La lista estaba vacía, y puede ser simplemente porque
  ninguna glosa está hoy en estado RESPONDIDA. Ahora el servidor manda el
  conteo y la pantalla dice exactamente qué hay: cuántas RESPONDIDA, cuántas
  ya están en el libro y cuántas no tienen dictamen.

#### PENDIENTE

- **La misma hora corrida 5 horas puede estar en otras pantallas.** 36
  módulos del servidor arman las fechas igual, sin zona. Solo se arreglaron
  los de bots y radicación, que son los que se vieron mal. Revisar los
  demás uno por uno, con una prueba que muestre el defecto antes de
  tocarlos, no a ciegas.
- Para radicar de verdad: coordinación tiene que mandar respuestas al libro
  en «Radicar en portales» y luego darle a «▶ Radicar 1 de piloto». El bot
  de COOSALUD necesita en ese PC las credenciales del portal (variables
  `COOSALUD_USER` / `COOSALUD_PASSWORD`) y playwright.

#### LO QUE SIGUE

- Primer piloto de radicación real en COOSALUD (1 factura) y revisión en el
  portal antes del masivo.

#### CHANGELOG

- `app/api/routers/bots.py` y `app/api/routers/radicacion.py`: fechas con
  `a_utc(...).isoformat()` (llevan `+00:00`).
- `app/services/radicacion_eps.py`: `listas_para_radicar()` devuelve
  `resumen` (respondidas, sin dictamen, ya en el libro), con una consulta
  de conteo más (siguen siendo tres, fijas).
- `static/index.html`: la lista vacía de «Radicar en portales» dice por qué.
- Pruebas: zona horaria en los trabajos de bots y en el libro, el resumen de
  la lista vacía, y el número de consultas fijo con 3 o con 30 glosas.
