### La prueba del aviso del dictamen y sus carreras de tiempos (10-12)

**Qué pasó.** El 10-12, el verificador del arreglo de OBJECIONES salió ROJO
por una sola prueba, que no tenía que ver con OBJECIONES:
`test_en_el_navegador_el_aviso_no_tapa_botones[dictamen_escritorio]`, en
`tests/test_frontend/test_la_pagina_se_recarga_sola.py`. Esa prueba mide que
el aviso de «versión nueva» no tape los botones del dictamen y que, si nadie
toca nada, la página recargue sola. Falló con «Cannot read properties of null
(reading 'getBoundingClientRect')»: al ir a medir, el aviso ya no estaba.
Corrida sola, pasaba. Yesid pidió arreglarla en el mismo chat: «Haz esta
tarea aquí: "Quitar la carrera de tiempos de la prueba del aviso"».

Con el primer arreglo puesto, el verificador volvió a salir ROJO en la misma
prueba, pero un paso más adelante: «Timeout 40000ms exceeded while waiting for
event "load"», es decir, la recarga no llegó a tiempo. Eran dos carreras.

**Las dos carreras:**

1. **El tope se contaba desde el clic en «Analizar».** Con un dictamen en
   pantalla, la página recarga cuando pasa un tope sin que nadie la toque. En
   la vida real el tope es de 10 minutos; en esta prueba, de 15 segundos.
   Antes de recargar, quita el aviso; el único lugar que lo quita es
   `mostrarRecargando()`, en `static/version-nueva.js`. El tope se cuenta
   desde el último toque de la persona, y en la prueba ese toque era el clic
   en «Analizar». Si el análisis tardaba, el tope se vencía antes de medir.
2. **La recarga se esperaba tarde.** Después de minimizar el aviso, la prueba
   medía otra vez y solo entonces empezaba a esperar la recarga. Con la
   máquina muy cargada, esa medida tardó tanto que la recarga podía llegar
   antes y perderse. Además, «esperó» se comprobaba mirando en un instante, y
   eso también dependía de la velocidad.

**De dónde salía tanta lentitud.** Sin carga, cada medida tarda de 12 a 60
milésimas de segundo: la página tiene unos 3.600 elementos y solo 2 o 3 cajas
con desplazamiento. En el verificador, en cambio, la segunda medida tardó unos
19 segundos. El registro del sistema del contenedor muestra que en el
verificador el kernel mata procesos del navegador por falta de memoria
(«Memory cgroup out of memory: Killed process … (chrome-headless)»):

| Verificador del 10-12 | Muertes por memoria | Resultado |
|---|---|---|
| 1.º (21:06 a 21:30) | 2, a las 21:26 | VERDE: no dieron en una prueba activa |
| 2.º (21:33 a 21:57) | 1, a las 21:55 | ROJO por la carrera 1 |
| 3.º (22:01 a 22:27) | 2, a las 22:23 | VERDE: no dieron en una prueba activa |
| 4.º (22:44 a 23:09) | ninguna | ROJO por la carrera 2 |
| 5.º, con registro (23:17 a 23:51) | 3, de 23:37 a 23:39 | ROJO por «Target crashed» |
| 6.º, con los dos arreglos (00:04 a 00:30) | 3, a las 00:27 y 00:29 | VERDE: no dieron en una prueba activa |

Las horas son las del contenedor (UTC); las del 6.º ya son del 11-12. Una de las causas es que, en el
verificador, cada trabajador corre su propio navegador con todos los
escenarios, 4 a la vez: cada corrida dejó 4 `trabajo.js`, escritos con menos
de un minuto de diferencia.

**Cómo se comprobó**, en una copia aparte del repositorio:

- **Carrera 1.** Con la prueba de antes y la primera medida a los 15,5 s del
  clic sale exactamente el mismo error del verificador, y sale siempre. Con
  un análisis más largo que el tope, el aviso ni siquiera aparece. Con el
  arreglo y 16 s de lectura antes de tocar, pasan los dos escenarios.
- **Carrera 2.** Con la prueba 18 s más lenta a propósito después de
  minimizar, la versión anterior falla en los dos escenarios con el mismo
  error del verificador («Timeout 40000ms exceeded while waiting for event
  "load"»), y la nueva pasa en los dos.
- **Con la máquina cargada** (un bucle por núcleo y 4 trabajadores, como el
  verificador), el primer arreglo pasa 75 de 75. Con esa carga, la prueba de
  antes también pasó: las carreras necesitan la carga del verificador
  completo. Lo que las reproduce siempre son las pruebas controladas.

**El arreglo** (solo en la prueba; la página no se tocó):

- Cuando sale el dictamen, la prueba mueve la rueda del ratón, como una
  persona que lo lee. La rueda cuenta como toque; el desplazamiento que hace
  la página sola, no. El tope se cuenta desde ahí, tarde lo que tarde el
  análisis.
- En el escenario de escritorio, la persona lee 16 s antes de mover la rueda.
  Si alguien quita la rueda, esa corrida falla siempre, no solo cuando la
  máquina va cargada. Cuesta unos 16 s más en el verificador.
- La recarga se espera desde antes del clic en «minimizar», con 120 s de
  margen, los mismos que ya tienen las otras esperas de la página. «Esperó»
  se mide con el reloj: la recarga tiene que llegar después del tope, contado
  desde ese clic, que es el último toque.
- Si al medir el aviso ya no está, la prueba lo dice en claro en vez de
  reventar con «null».

El verificador completo (`bash scripts/verificar.sh`), con los dos arreglos:
VERDE, con 39.701 pruebas que pasaron y 250 que se saltaron, en 25 min 42 s.

#### PENDIENTE

- **La memoria del verificador.** Aunque esta prueba ya no tiene carreras, el
  verificador puede salir ROJO si el kernel mata un navegador en plena
  prueba, como en el 5.º del 10-12 y en la mañana de ese día (nota de las
  9:15, «Target crashed»). Quedó propuesto como tarea aparte: que el
  navegador de estas pruebas corra una sola vez por verificador, y no 4.

#### LO QUE SIGUE

- Los escenarios vecinos `analisis_rechazado` (tope de 8 s) y
  `oficio_rechazado` (6 s) también cuentan el tope desde el clic y esperan la
  recarga después de medir, igual que este. Pero la respuesta que esperan es
  inmediata (la prueba la inventa) y no hay medidas largas en medio, así que
  están mucho menos expuestos. No se tocaron.

#### CHANGELOG

- `tests/test_frontend/test_la_pagina_se_recarga_sola.py`:
  - escenario 6 (`ESC.dictamen_en_pantalla`):
    - la constante `INACTIVO_DICTAMEN` y el parámetro `leyendo`;
    - `page.mouse.wheel(0, 1)` antes de cambiar la versión;
    - `tapados()` devuelve `{ sin_aviso: true }` si el aviso ya no está;
    - la espera de la recarga (`recarga`) se arma antes del clic en
      «minimizar», con 120 s, y `s.espero` compara la hora de la recarga con
      la del clic;
  - `ESC.dictamen_escritorio` lee `INACTIVO_DICTAMEN + 1000` ms antes de la
    rueda;
  - `test_en_el_navegador_el_aviso_no_tapa_botones` dice en claro si el aviso
    ya no estaba al medir.
