### Horus: el GUARDAR del cuadro del detalle quedó fuera de la pantalla (27-11) (Claude Code)

Yesid repitió el ensayo de la HUS0000580849 (FOMAG) desde «Marcar radicada», con el PR
#1303 ya en el PC (corrida #48, 13:13).

**Lo que ya funciona:** el robot pasó el código de respuesta (RE9901 leído del cuadro
del escrito, arreglo del #1303), abrió el lápiz de «Detalle rta1 prestador» y escribió
el escrito entero.

**Por qué se cayó:**
- El cuadro del detalle está fijo en la pantalla, y con un escrito largo crece. Su
  GUARDAR (un botón de Vuetify) quedó por debajo del borde.
- Playwright lo encontraba, pero no podía llevarlo a la vista («element is outside of
  the viewport»). El clic esperó 30 segundos y el robot se cayó.
- La ventana mostró «El bot terminó con código 1: - waiting 500ms», que no dice nada: el
  agente toma el último renglón de la salida, y el ensayo se cayó con el traceback.
- No se guardó nada en Horus: el ensayo nunca oprime el ✓ ni GUARDAR RESPUESTA.

**Arreglo:**
- Los botones del cuadro del detalle (GUARDAR y CANCELAR) se oprimen primero con el clic
  de siempre, con una espera corta. Si no se puede, se le pide al botón mismo que se
  oprima (su evento «click»), y eso no depende de la pantalla (`_oprimir`). Después se
  comprueba igual que el cuadro se cerró.
  - Solo esos dos: oprimirlos dos veces no hace daño. El ✓ y GUARDAR RESPUESTA guardan en
    Horus y siguen con el clic de siempre.
- Si el ensayo falla, toma un pantallazo y su último renglón dice qué pasó y que Horus no
  guardó nada (`lo_que_fallo_en_el_ensayo`). Eso es lo que muestra la ventana.

**Cómo se probó:** en el Horus de mentira, el cuadro ahora puede quedar más alto que la
pantalla, como el de verdad con un escrito largo.
- Con el clic de antes, la prueba falla igual que en el PC: «element is outside of the
  viewport».
- Con el arreglo, el robot radica y el ensayo termina sin guardar.
- 51 pruebas del robot.

#### PENDIENTE
- El ensayo otra vez en el PC, con este arreglo. Después, «✔ Marcar respondida» y
  «🤖 Radicar en Horus».

#### LO QUE SIGUE
- Fusionar el PR. El PC se pone al día solo; si se necesita ya, en sesión normal:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- Repetir el ensayo y revisar el pantallazo y `ENSAYO_FOMAG_HUS580849_lo_que_va.txt`.

#### CHANGELOG
- `tools/radicar_glosas_fomag.py`: `ESPERA_DEL_CLIC_MS`, `_oprimir` (en
  `_escribir_detalle` y `_cerrar_cuadro`), `lo_que_fallo_en_el_ensayo` y el `except` del
  ensayo con pantallazo.
- `tests/test_tools/test_radicar_glosas_fomag.py`: la opción `cuadroAlto` del Horus de
  mentira y tres pruebas nuevas.
