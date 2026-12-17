### La objeción del SIMED que no dijo su servicio (HUS0000582761, 17-12)

**Qué pasó.** A las 13:10, con el PR #1555 ya en el PC, el ensayo de la HUS0000582761
(GI-33-5881-2026) llegó mucho más lejos que en la mañana:
- la grilla del SIMED no muestra el servicio, así que el robot abrió las 96 ventanas para
  leerlo, sin escribir nada («leídas 96 de 96»);
- 95 dijeron su servicio, y la plata de cada servicio cuadró al peso con la del motor;
- la **#1** ($ 1.369.390) no dijo su servicio, y el robot se detuvo sin escribir nada.

La plata de la #1 era justo lo que le faltaba a un servicio: la CL0101 de la UCI (110A01),
de $ 1.369.390.

**Lo que mostró el SIMED**, según el registro del robot. Son 96 objeciones por
$ 8.832.193, la misma plata del motor. Cada servicio, partido en unidades:

| Servicio | Objeciones del SIMED |
|---|---|
| UCI 110A01 (CL0101), intermedio, UCI (TA0101), vía aérea | #1 a #4, una cada uno |
| Terapia respiratoria | #5 a #51: 47 de $ 8.549 |
| Terapia ocupacional ($ 9.590) | #52 a #56: 5 de $ 1.918 |
| Terapias fonoaudiológica y física | #57 a #63: 7 de $ 8.549 |
| Radiografía de tórax ($ 11.658) | #64 a #66: 3 de $ 3.886 |
| Eco doppler ($ 83.900) | #69 y #70: 2 de $ 41.950 |
| Interconsulta de endocrinología ($ 20.394) | #71 y #72: 2 de $ 10.197 |
| Hemocultivos ($ 32.816) | #76 y #77: 2 de $ 16.408 |
| Hemogramas ($ 32.304) | #78 a #85: 8 de $ 4.038 |
| Ionograma ($ 72.394) | #88 y #89: 2 de $ 36.197 |
| Tiroxina ($ 26.502) | #91 a #96: 6 de $ 4.417 |

Los demás servicios van en una sola objeción.

**El arreglo** (lo propuso Claude, G-75; `tools/radicar_glosas_simed.py`):
1. Si hasta 6 objeciones no dicen su servicio, cada una va con el servicio al que le
   falta justo su plata (`_por_lo_que_falta`).
   - Solo si hay una sola manera de repartirlas y todos los servicios quedan al peso.
   - Si dos se pueden cambiar entre sí, no se adivina. Por ejemplo, una de la terapia
     respiratoria y otra de la física, las dos de $ 8.549.
2. Si la ventana todavía estaba cargando, se lee otra vez, hasta cuatro veces, hasta que
   deja de crecer (`lo_que_dice_la_ventana`). La primera ventana fue la que salió sin
   servicio.

**Comprobado.**
- Hay 7 pruebas nuevas en `tests/test_tools/test_simed_empareja_por_servicio.py`. Una usa
  los **96 valores reales del SIMED**, en su orden, con la #1 sin servicio: va con la
  CL0101.
- Con ellas pasan 765 de las cercanas: SIMED, calidad y radicar en portales.

#### PENDIENTE
- Fusionar, actualizar el motor en el PC (`autodeploy_motor_local.cmd YA`) y repetir el
  ensayo de la HUS0000582761. Si sale bien, «🤖 Radicar en SIMED» con el
  GI-33-5881-2026.

#### LO QUE SIGUE
- Ver en `SIMED_582761_lo_que_dice_cada_objecion.txt` qué decía la ventana de la #1. Si
  no estaba cargando, la CL0101 se muestra distinto en el SIMED y conviene saber cómo.

#### CHANGELOG
- `tools/radicar_glosas_simed.py`: `_por_lo_que_falta` y `MAXIMO_SIN_SERVICIO`, que usa
  `_por_servicio`; `lo_que_dice_la_ventana` lee hasta que la ventana deja de crecer
  (`_leer_la_ventana`, `LECTURAS_DE_LA_VENTANA`, `PAUSA_ENTRE_LECTURAS`).
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: la regla nueva.
- `tests/test_tools/test_simed_empareja_por_servicio.py`: 7 pruebas.
