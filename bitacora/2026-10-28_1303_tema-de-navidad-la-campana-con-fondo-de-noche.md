### Tema de Navidad: la campana con fondo de noche, y la revisión vuelve a VERDE (28-10)

**Lo que pasó.** `bash scripts/verificar.sh` salía ROJO en `motor-glosas`, también
sin ningún cambio encima, por una sola prueba:
`test_el_tema_de_navidad_se_nota.py::test_en_el_navegador_las_ramas_solo_pasan_detras_de_lo_que_se_lee`.
Mientras no se arreglara, cualquier cambio de cualquier chat iba a salir ROJO.
Yesid pidió arreglarla aquí.

**La causa, medida en el navegador.** Con la ventana de 1024 px y la cabecera
llena:
- la rama de pino de la izquierda va del píxel 0 al 120;
- la campana de notificaciones empieza en el píxel 119.

La punta de la rama pasa 1 píxel por detrás de la campana. La regla del tema es
que una rama solo pase detrás de «SINAC» o de un botón con fondo de noche,
porque si no la rama se ve a través. Los botones de la cabecera tienen ese
fondo, pero la campana (y el botón del Asistente, que es igual) traen escrito
en su propia etiqueta un fondo medio transparente, y la regla del tema no les
llegaba.

**El arreglo.** En la Navidad, la campana y el botón del Asistente llevan el
mismo fondo de noche que los demás botones (y el mismo al pasar el ratón). No
se achicó la rama: la vez pasada se achicó de 150 a 120 px por esta misma
campana, y con un píxel que se corra la cabecera el problema vuelve.

**Comprobado.** Las 179 pruebas del tema de Navidad pasan.

#### PENDIENTE

- Ninguno de este frente.

#### LO QUE SIGUE

- Si otro botón de la cabecera trae el fondo escrito en la etiqueta, le pasa lo
  mismo. Hoy son solo estos dos.

#### CHANGELOG

- **`static/tema-navidad.css`**: `#hdr-notif-btn` y `#hdr-asistente-btn`
  llevan `var(--nv-noche-honda)` (y `--nv-noche-encima` al pasar el ratón), con
  `!important`, porque su fondo está escrito en la etiqueta de `static/index.html`.
- La prueba que lo cuida ya existía y volvió a pasar.
