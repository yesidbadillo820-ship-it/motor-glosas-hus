### AXA: el quinto archivo cuadra por $23.595.888; el tope es todo lo que AXA paga por el código (19-10)

**Lo que pasó.** Yesid importó en DGH el cuarto archivo de AXA. La pantalla
dio TOTALES $22.905.576, y él preguntó: «si son 23.595.888 porque me salieron».
Mandó la captura de la pantalla de importación, todavía sin Grabar
(Consecutivo 0).

**Lo que mostró la captura.** En el archivo, la tomografía 21722 iba en un
solo renglón de $2.217.000. DGH lo partió solo en dos líneas de $1.108.500,
con su Id RIPS (1-2-4 y 1-2-13) y hasta con su centro de costo. Lo mismo hizo
con las radiografías 21106 (tres de $45.200), las interconsultas 39140 (dos de
$87.400) y el Coombs 19261 (dos de $17.000). O sea: DGH reparte lo objetado
entre todas las líneas del servicio en la cuenta de AXA. El tope es todo lo
que AXA paga por el código (VR ENT), no una sola línea, como se había supuesto
en el cuarto archivo.

**Se comprobó contra el tercer cargue, con seis revisores independientes.**

- Con esa regla salen exactamente los 54 mensajes del tercer cargue, en su
  orden:
  - 24 son de códigos que no son de AXA;
  - 30 son de grupos que pasaban lo que AXA paga.
  Ningún grupo que cabía recibió error.
- La regla de una sola línea queda descartada. Nueve grupos pasaban una sola
  línea y DGH no les puso error. Entre ellos están la CEFAZOLINA ($20.400, en
  líneas de $13.600 y $6.800) y la tomografía.
- El valor del mensaje es la última línea, donde cayó lo que sobraba. La
  ENOXAPARINA dijo $9.672, que es su última línea cortada por el tope del
  SOAT. La PIPERACILINA dijo $77.000 y AXA paga $231.000 por ella.

**El quinto archivo** (110 renglones, $23.595.888, cuadra):

- Cada medicamento y material que AXA nombró lleva su objeción completa en su
  propio código. La PIPERACILINA lleva $156.000, que es $231.000 menos 15
  unidades a $5.000. Ninguno pasa lo que AXA paga por él.
- Los procedimientos quedaron idénticos al cuarto archivo.
- No hay ningún código fuera de la factura de AXA. CTNCENCOS va vacía,
  CROTIPOBJ es 2 y las fechas son del 08-10-2026.
- $4.657.821 se completaron en servicios que AXA no nombró, en BAJA y en
  REVISAR (OT-06), como en los archivos anteriores.
- Se le entregó a Yesid fuera del repositorio, con su CRUCE, porque los datos
  del paciente no se commitean.

**Cómo se sube** (se le dijo a Yesid):

1. El cuarto archivo no se graba: hay que salir de esa importación sin Grabar.
2. Se importa el quinto y se revisa que TOTALES diga $23.595.888.
3. Antes de Grabar, se mira la ENOXAPARINA (19950452-109). Debe salir partida
   en varias líneas que suman $65.584. Si sale en un solo renglón, no se graba
   y se manda la pantalla.

#### PENDIENTE

- **Que el quinto cargue lo confirme (P-82).** Ningún medicamento partido
  entre AXA y el ADRES se ha grabado todavía con un valor entre el del mensaje
  y su VR ENT. Si DGH rechaza alguno al grabar, se corre el bot con
  `--errores-al-grabar` (los errores y el quinto archivo). Ese código queda
  topado en lo que diga DGH, y lo demás se completa en otros suministros con
  cupo.

#### LO QUE SIGUE

- Esperar el resultado del quinto cargue de AXA y, si hay errores, correr el
  bot con todos los archivos:
  - `--errores` (los dos primeros cargues);
  - `--factura-dgh HUS0000554411.xlsx`;
  - `--errores-al-grabar` dos veces: el par del tercer cargue con su archivo,
    y el par del quinto con el suyo.

#### CHANGELOG

- **`tools/organizar_objeciones_axa.py`:**
  - `tope_en_la_cuenta()`: el tope es el VR ENT del código. Ya no topa en la
    línea más chica que cubre lo que pasó, y no tiene el parámetro `paso`.
  - `topes_al_grabar()`:
    - devuelve `(topes, avisos)`, sin «lo que pasó»;
    - un mensaje sobre un grupo que pasaba el VR ENT no deja tope;
    - sólo deja tope cuando DGH rechazó algo que cabía, y entonces lo avisa.
      «Cabía» cuenta todos los grupos del código: con dos códigos de glosa,
      el segundo puede caer en lo que sobró del primero, y eso no es un tope;
    - los errores que no son de valor se avisan aparte.
  - `ajustar_a_la_cuenta()` sin `paso`, y `cuentas` sin «pasaron».
  - Avisos:
    - se quitó el de «varias unidades sin que DGH haya dicho su tope»;
    - el de la factura cuenta sólo los topes de verdad;
    - «Lo que no cupo es lo que dice NO CUADRA» sale sólo si no cuadra.
  - El docstring, el comentario de la lectura de la factura y la ayuda de
    `--errores-al-grabar` explican la regla nueva.
- **Pruebas** en `tests/test_tools/test_organizar_objeciones_axa.py`:
  - el valor del mensaje no es el tope (la PIPERACILINA del tercer cargue);
  - lo que cabía y DGH rechazó queda topado y se avisa;
  - dos grupos que entre los dos pasan el VR ENT no dejan tope;
  - con dos cargues vale el tope menor;
  - sin rechazos, el TORNILLO va hasta lo que AXA paga.
- **`docs/DECISIONES_DEL_AUDITOR.md`:** P-82 queda con lo que se comprobó y lo
  que falta, y hay una entrada nueva en «Ya no se hace».
- **El lote real** se corrió de nuevo con todos los archivos, incluidos los
  errores del tercer cargue: el OBJECIONES y el CRUCE salen idénticos a los
  entregados.
