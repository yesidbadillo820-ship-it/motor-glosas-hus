### El robot del SIMED empareja cada objeción por su servicio (HUS0000582761, 17-12)

**Qué pasó.** Al radicar la HUS0000582761 del Dispensario con el GI-33-5881-2026, el
robot del SIMED se detuvo antes de escribir nada:

> El SIMED muestra 96 objeción(es) y el motor tiene 36 renglón(es) para esta factura: no
> se sabe qué va en cada una.

En el SIMED no quedó nada a medias.

**Por qué.** La plata cuadra por servicio y no por renglón:

| Servicio | En el SIMED | En el motor (renglones del DGH) |
|---|---|---|
| Terapia respiratoria (939403) | 47 objeciones de $ 8.549 = $ 401.803 | 11 de $ 35.951 y 1 de $ 6.342 = $ 401.803 |
| Terapia física (931001) | $ 42.745 = 5 × $ 8.549 | $ 35.951 y $ 6.794 |
| Terapia fonoaudiológica (937001) | $ 17.098 = 2 × $ 8.549 | 1 de $ 17.098 |

- Ninguna suma de objeciones de $ 8.549 da $ 35.951, así que por la plata no se podía
  repartir.
- Las tres terapias tienen objeciones de $ 8.549, así que el valor tampoco dice de cuál es
  cada una.
- Lo único que lo dice es el servicio.
- El 11-11 ya había pasado lo mismo con dos hemocultivos (HUS0000568589). Ese día cada
  objeción del SIMED se contestó con el escrito de su servicio.

Las cuatro primeras objeciones del SIMED sí las mostró el robot:
- $ 1.369.390, la UCI de la CL0101;
- $ 890.700 y $ 5.519.460, las dos TA0101;
- $ 34.377, la vía aérea.

La ventana de «Marcar radicada» cortó el resto de la lista a las 600 letras.

**El arreglo** (lo propuso Claude, G-75; `tools/radicar_glosas_simed.py`):
1. El robot lee el texto de cada renglón de la grilla del SIMED, todas las columnas.
2. Antes de mirar la plata, empareja cada objeción por el servicio que el SIMED muestra:
   - por el código, y el 890444H del HUS es el 890444 del SIMED;
   - si no se ve el código, por el nombre completo.
   - Cada objeción lleva el escrito de su servicio.
   - Solo lo hace si cada objeción nombra un solo servicio del motor y si la plata de cada
     servicio cuadra al peso.
   - Si el mismo servicio tiene dos glosas con escritos distintos, desempata el código de
     la glosa (CL0101 o TA0101). Si no se ve, desempata el renglón que vale lo mismo. Es el
     caso de la UCI 110A01 de esta factura.
3. Si la grilla no deja ver el servicio, el robot abre la ventana de cada objeción, lee lo
   que dice y la cierra sin «Confirmar».
   - No escribe nada: es lo mismo que ya hace con las objeciones contestadas.
   - Con 96 objeciones son unos minutos más.
4. Si aun así no se puede, no adivina. El motivo dice por qué no se pudo por el servicio,
   por ejemplo «en el servicio 939403 el SIMED suma $ X y el motor $ Y». Lo leído de cada
   objeción queda en `SIMED_<factura>_lo_que_dice_cada_objecion.txt`, en la carpeta de
   evidencias.
5. La ventana de «Marcar radicada» muestra hasta 2.000 letras del motivo, antes 600
   (`app/services/robot_desde_la_ventana.py`).
6. El robot del SIMED tiene 180 minutos por corrida, antes 60
   (`app/services/bots_hus.py`). Con 96 objeciones, cada una con su PDF, no cabía.

**Comprobado.**
- Hay 19 pruebas nuevas (`tests/test_tools/test_simed_empareja_por_servicio.py`) con los
  36 renglones reales del DGH de la 582761: código, servicio, nombre y valor, sin datos del
  paciente. El reparto del SIMED está armado a propósito.
- Con esas pruebas pasan 770 de las cercanas: SIMED, ventana, FOMAG, DUSAKAWI, GENESIS y
  la calidad.
- **No está comprobado con el SIMED de verdad**, porque no se ha visto qué columnas tiene
  su grilla. Lo dirá el ensayo en el PC (Mandamiento 12).

#### PENDIENTE
- En el PC, después de fusionar:
  1. `autodeploy_motor_local.cmd YA`;
  2. abrir de nuevo el agente de bots;
  3. «🧪 Ensayo sin guardar» de la HUS0000582761.
- Si el ensayo sale bien: «🤖 Radicar en SIMED» con el GI-33-5881-2026.
- Si el ensayo dice que no: mandar a Claude el archivo
  `SIMED_582761_lo_que_dice_cada_objecion.txt` que queda en la carpeta de evidencias.

#### LO QUE SIGUE
- Los escritos de las terapias dicen «en doce renglones (once de $ 35.951 y uno de
  $ 6.342)», que son los renglones del DGH. En el SIMED son 47 objeciones de $ 8.549. La
  plata del servicio es la misma ($ 401.803). Si Yesid quiere que el escrito no nombre los
  renglones del DGH, se cambia el texto del servicio.

#### CHANGELOG
- `tools/radicar_glosas_simed.py`:
  - nuevos `ObjecionDelSimed.texto`, `_texto_de`, `_codigo_base`, `_codigos_en`,
    `_glosas_en`, `_Servicio`, `_servicios`, `_de_que_servicio` y `_por_servicio`, que van
    primero en `emparejar`;
  - nuevos `lo_que_dice_la_ventana`, `con_lo_que_dice_cada_ventana`, `guardar_lo_leido` y
    `emparejar_en_el_simed`, que usan `radicar` y `ensayar`;
  - el ensayo dice el servicio de cada objeción.
- `app/services/robot_desde_la_ventana.py`: `LARGO_DEL_MOTIVO = 2000`.
- `app/services/bots_hus.py`: `simed-radicar` con `limite_minutos=180`.
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: cómo empareja y qué queda cuando no puede.
- `tests/test_tools/test_simed_empareja_por_servicio.py`: 19 pruebas.
