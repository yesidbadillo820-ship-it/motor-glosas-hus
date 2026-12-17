### `corregir_el_gi.py` se puede correr dos veces sin daño (17-12)

**Qué pasó.** Yesid pegó a las 10:3x la salida del `--aplicar` de la HUS0000585876, que pasa
del GI-33-5881-2026 al GI-33-5883-2026:
- «En la carpeta del GI-33-5881-2026 no hay archivos de esta factura.»
- «Quedan 2 archivo(s) de otras facturas» (los de la HUS0000583503).

En la prueba sin cambios de las 9:10 los archivos de la 585876 sí estaban en esa carpeta.
Lo más probable es que el `--aplicar` ya se hubiera corrido antes: esa corrida los pasó al
GI-33-5883-2026 y esta fue la segunda. No está comprobado; lo dirá la prueba sin cambios con
el arreglo.

**El daño de la segunda corrida, con la herramienta de antes.**
- La herramienta tomaba la glosa también si su observación nombraba el GI equivocado. La
  nota de la primera corrida lo nombraba, porque Claude la propuso así: «GI corregido el
  17-12-2026: la ventana tenía el GI-33-5881-2026.»
- Entonces cambió el 5881 por el 5883 también dentro de esa nota («…tenía el
  GI-33-5883-2026», que no es cierto) y la volvió a agregar.
- Dejó otra fila en «Auditoría» y volvió a armar los dos PDF de los GI, cada uno con su
  «(anterior …)».
- El GI, los archivos y los PDF quedaron bien. Lo que quedó mal es esa frase de la
  observación.

**El arreglo (`tools/corregir_el_gi.py`).**
- Solo corrige la glosa que sigue con el GI equivocado, o la que no tiene número de
  radicación y lo nombra en su observación.
- La que ya está con el GI bueno no la vuelve a tocar: ni la observación, ni los archivos,
  ni los PDF. Dice «Ya estaba corregida: no hay nada que cambiar».
- Con la misma nota, si encuentra la copia dañada por una corrida repetida, la quita. La
  nota queda una sola vez, y el cambio queda en «Auditoría».
- Antes, una glosa de la misma factura radicada con otro GI que nombrara el equivocado en su
  observación también se tocaba. Ahora no.

**Cómo se probó.** 5 pruebas nuevas:
- la segunda corrida no cambia nada;
- la nota dañada por 2 y por 3 corridas se repara;
- la glosa con otro GI no se toca;
- la línea de comandos cuando ya estaba.

Con la herramienta que está en `motor-glosas` fallan las 5. Con el arreglo pasan las 14.

#### PENDIENTE

- Después de fusionar y del autodespliegue, en el PC, primero sin `--aplicar`:
  `venv\Scripts\python.exe tools\corregir_el_gi.py --factura HUS0000585876 --de GI-33-5881-2026 --a GI-33-5883-2026 --nota "GI corregido el 17-12-2026: la ventana tenía el GI-33-5881-2026."`
  - Si dice que la observación tiene la nota dañada, se corre lo mismo con `--aplicar`.
  - Si dice «Ya estaba corregida», no hay nada que hacer.
- Mientras tanto, no correr otra vez la herramienta de antes: cada corrida daña la nota otra
  vez.

#### LO QUE SIGUE

- HUS0000582761: el CL0101 con la entidad, los escritos, el ensayo y la radicación en el
  SIMED con el **GI-33-5881-2026**, el mismo de la HUS0000583503 (Yesid, 17-12-2026, a la
  pregunta de con qué GI: «Con el GI-33-5881-2026»).

#### CHANGELOG

- `tools/corregir_el_gi.py`:
  - nueva `sin_la_nota_danada`;
  - en `Correccion`, los campos nuevos `ya_estaban` y `nota_reparada` y la propiedad
    `nada_que_hacer`;
  - `corregir()` toma solo las glosas con el GI equivocado o sin número, repara la nota y no
    mueve ni arma nada cuando ya estaba corregida;
  - `_imprimir` dice todo eso.
- `tests/test_tools/test_corregir_el_gi.py`: 5 pruebas nuevas.
