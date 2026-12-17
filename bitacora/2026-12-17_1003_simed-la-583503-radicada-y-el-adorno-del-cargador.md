### SIMED: la HUS0000583503 quedó radicada, y el «adorno» que faltaba en el robot (17-12)

**La HUS0000583503 (Dispensario) quedó radicada en el SIMED.** Fue en el trabajo #78
(9:56-9:59), con el robot del #1549 y el GI-33-5881-2026.
- **La #1 ya estaba completa:** tenía el escrito del motor y el PDF «Activo». El robot no la
  volvió a guardar.
- **Las otras 15 quedaron contestadas,** cada una con su PDF subido y comprobado en la lista
  del cargador.
- **La #7 y la #8 quedaron en su orden.**
- **El SIMED dijo:** «Registro de respuesta a glosa completado».
- **En el motor:** radicada como SIMED-583503, con el pantallazo
  `HUS583503_20261217_095857.png`.

**Lo que corrige esto de la nota de las 9:40.** Esa nota daba como causa probable del
trabajo #76 que el cargador todavía no escuchaba y el PDF no entraba a la lista. El #78
mostró otra cosa: **en el #76 el PDF de la #1 sí subió**, porque quedó «Activo» con el
«Confirmar». El robot de antes decía que «Iniciar subida» no se dejaba oprimir y lo tomaba
como falla, pero el PDF estaba subido.
- Por qué el botón no respondió ese día no se sabe.
- Lo comprobado es esto:
  - el robot nuevo mira la lista del cargador y no el botón;
  - subió y comprobó el PDF en 16 de 16 objeciones;
  - la objeción que ya lo tenía la encontró «Activo» y no lo subió dos veces.

**Lo que se arregló.** La batería del #1549 sobre su punta (84ad1af1a) tuvo 1 falla:
`tests/test_calidad/test_sin_errores_tragados.py::test_no_hay_except_mudos_nuevos`.
- En `_el_cargador` había un `except` que sigue con el marco siguiente. Su comentario no decía
  «# adorno: <razón>», que es lo que pide la regla de los errores tragados (A1 del plan del
  28-11).
- No cambia lo que hace el robot. Ahora el comentario lo dice.
- Yesid ya había fusionado el #1549. Mientras no se fusione este arreglo, esa prueba sale
  ROJO en la batería de `motor-glosas` y en la de cualquier rama que salga de ahí.

#### PENDIENTE

- Fusionar este PR, para que la batería de `motor-glosas` vuelva a VERDE.
- La salida del `--aplicar` de `corregir_el_gi.py` para la HUS0000585876. Si todavía no se ha
  corrido, se corre ahora: la carpeta del GI-33-5881-2026 tiene también los archivos de la
  HUS0000583503.
- Confirmar en el SIMED que la HUS0000583503 quedó enviada. Era el piloto.

#### LO QUE SIGUE

- HUS0000582761: volver a analizar el CL0101 con la entidad DISPENSARIO MEDICO
  BUCARAMANGA, pegar los escritos, el ensayo y radicar en SIMED con su GI.
- Ver con un ensayo de FOMAG que Horus deja trabajar sin ventana con la sesión guardada.
- #241: por qué el análisis de la HUS0000583503 no tuvo la fecha del servicio (la tarifa del
  contrato 440 salió como «pactada»).

#### CHANGELOG

- `tools/radicar_glosas_simed.py`: en `_el_cargador`, el comentario del `except` dice
  «# adorno: …».
