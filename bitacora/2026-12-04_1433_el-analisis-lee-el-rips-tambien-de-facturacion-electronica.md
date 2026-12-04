### El análisis lee el RIPS también de facturación electrónica (04-12)

**04-12-2026.** Es del frente del Motor de Glosas, de la lentitud de «⚡ Analizar todos»
(P-309). Sigue la nota `2026-12-04_1357_la-fecha-del-rips-por-que-la-ia-escribe-dos-veces.md`,
y va en el mismo PR.

**Qué pasaba.** El 01-12, en 154 de 239 análisis la IA escribió dos veces porque a la
factura le faltaba la fecha del servicio. Esa fecha sale solo del RIPS (P-45). El análisis
de la glosa buscaba el RIPS en un solo sitio: la carpeta de radicación.

**Lo que ya estaba decidido.** Yesid lo dijo el 03-11-2026 (G-10 del registro): «serian
que escaneara los rips de esta ruta», la del servidor de facturación electrónica
(`\\172.16.32.83\factura_electronica_net22`), donde cada factura tiene su carpeta con el
RIPS. Desde ese día la ficha de la Bandeja lo lee de allá. El análisis de la glosa se
había quedado sin ese cambio. No hubo nada que preguntar: se aplicó.

**Qué se hizo:**

- **El análisis busca el RIPS en los dos servidores.** Primero en la carpeta de
  radicación, como siempre. Si ahí no hay uno que dé la fecha, en el servidor de
  facturación electrónica.
- **En la carpeta de radicación prueba todos los `.json`.** Antes abría solo el primero
  por nombre: si ese no era el RIPS, la factura quedaba sin fecha con el RIPS al lado.
- **En el otro servidor va directo a la carpeta de la factura.** La busca en los meses que
  dicen las fechas del formulario: el de la radicación, los dos de antes y el siguiente; y
  desde la recepción de la glosa, hasta cuatro meses atrás. Es la misma regla de la ficha
  de la Bandeja, que ahora está en un solo sitio.
- **Un servidor que no responde no deja el análisis esperando.** Son 3 segundos como
  mucho por servidor, y durante dos minutos no se le vuelve a preguntar. Cada servidor
  tiene su corte: si uno se cae, las facturas del otro siguen teniendo su fecha.
- **El gestor ve de dónde salió la fecha.** En «Revisado»: «La fecha del servicio la tomé
  del RIPS de la factura, en el servidor de facturación electrónica: …».
- **La medición (`--rips`) dice si con esta versión la factura ya tendría su fecha.** Si
  el RIPS está en un mes donde el análisis no busca, lo dice, para ampliar esos meses.

**Lo que no cambia:**

- La fecha del servicio sigue siendo solo la del RIPS. La de radicación no vale (P-45).
- Si la factura no tiene RIPS en ninguno de los dos servidores, todo sigue como antes. Qué
  hace el motor en ese caso es la pregunta P-185, que decide Yesid.
- No se tocó lo que se le pide a la IA ni ninguna regla del dictamen. Es un dato que
  faltaba, no una regla nueva.

**Cómo se probó:**

- 44 pruebas nuevas del motor y 10 más de la medición, con servidores de juguete y datos
  inventados.
- Se deshizo cada regla del arreglo, de 43 maneras, y las pruebas lo notaron las 43. La
  primera pasada dejó ver 6 que no se notaban. Cuatro eran pruebas mal hechas: fallaban
  dentro de otro hilo y el fallo no llegaba. Se corrigieron.
- **Sin comprobar:** en el PC. Falta ver que el PC tenga configurado ese servidor
  (`config\facturacion_electronica_root.txt`) y que las facturas del 01-12 tengan allá su
  RIPS. Lo dice el bloque D de la medición.

**Los temas animados.** Yesid preguntó «en que va lo de los temas animados?». Se le
contestó que no habían empezado, porque él los dejó para la semana 4 (PU-08). Dijo: «no
haz todo de una vez todo el trabajo todos los pendientes irlos desarrollando de una vez
sin necesidad de parar». Quedó como decisión G-71:

- los temas arrancan ya, en el orden del plan (F11, F12, F13);
- los pendientes se desarrollan uno tras otro, sin esperar su visto bueno entre uno y
  otro;
- en los dos límites que estaban sin decidir (P-292) se aplica lo más estricto: títulos
  con contraste 7 a 1, y solo mover y transparentar. Es propuesta de Claude.

#### PENDIENTE
- Correr en el PC, después de fusionar:
  `.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde 2026-12-01 --hasta 2026-12-01 --rips`
- Analizar una glosa de una de las facturas que salgan ahí, y mirar en «Revisado» de
  dónde tomó la fecha.
- Medir un lote de «⚡ Analizar todos» con esta versión: cuánto baja el segundo escrito.
- **Decide Yesid (P-185):** qué hace el motor con la factura que no tiene RIPS en ninguno
  de los dos servidores.

#### LO QUE SIGUE
- F11: el motor de los temas animados, el control «Quieto / Suave / Festivo» y el piloto
  Azul noche.
- Si el bloque D muestra un RIPS en un mes donde el análisis no busca, ampliar los meses.

#### CHANGELOG
- `app/services/rips_fechas_atencion.py`: `fechas_del_expediente(factura, periodos)`
  prueba todos los RIPS de radicación (`_el_que_da_la_fecha`) y, si ninguno da la fecha,
  busca en el servidor de facturación electrónica (`_de_facturacion_electronica`), con
  tope y corte propios. `FechasAtencion.origen` dice de cuál servidor salió.
- `app/services/rips_localizador.py`: `periodos_donde_buscar` (la regla de los meses, que
  estaba en `bandeja_glosas`) y `localizar_en` (busca en una lista de meses).
- `app/services/bandeja_glosas.py`: `periodos_de_la_glosa` usa esa misma regla.
- `app/services/glosa_service.py`: `_fechas_del_rips` pasa los meses del formulario, y la
  nota de «Revisado» dice de cuál servidor salió la fecha.
- `tools/medir_tiempos_de_analizar.py`: el bloque D dice si con esta versión la factura ya
  tendría su fecha. Lee de la grabación las dos fechas del formulario.
- `docs/TIEMPOS_DE_ANALIZAR.md`, `docs/DECISIONES_DEL_AUDITOR.md` (G-10, G-71, PU-08,
  P-292, P-309, P-185) y `PROYECTO.md`.
- Pruebas: `tests/test_services/test_el_analisis_lee_el_rips_de_facturacion_electronica.py`
  y `tests/test_tools/test_medir_tiempos_de_analizar.py`.
