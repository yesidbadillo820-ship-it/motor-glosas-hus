### Un concepto sin glosa ya no se contesta (HUS0000468334, 06-10)

Yesid analizó, desde el cuadro de conceptos de la factura HUS0000468334, el
único concepto que tenía: «N/A · $0 · CONSULTA DE URGENCIAS, POR
ESPECIALISTA · Glosa sin concepto específico asignado», con la entidad en
«OTRA / SIN DEFINIR». Salió la GL-4373.

**Lo que pasaba.**
- El concepto no trae la glosa: no tiene código, ni valor, ni lo que la
  entidad objeta. «Glosa sin concepto específico asignado» no lo escribe la
  entidad; lo pone el sistema cuando el concepto quedó sin código.
- Aun así, el motor le pidió a la IA una defensa y salió una de
  «facturación» completa: «…LA ATENCIÓN SE PRESTÓ EN MARCO DE URGENCIA
  INICIAL Y NO REQUIERE AUTORIZACIÓN PREVIA…», contra una objeción que nadie
  conoce.
- Solo quedó «NO LISTO» porque faltaba la entidad. Con la entidad puesta,
  habría salido para radicar.

**Ahora** el motor no llama a la IA ni guarda nada, y en pantalla dice:
«No se generó el dictamen: este concepto no trae la glosa de la entidad… Pegue
el texto de la glosa tal como lo mandó la entidad —con su código, su valor y
su observación— y vuelva a analizar». En «Analizar todos», ese concepto sale
como no analizado, con ese motivo.

La regla es estrecha a propósito. Solo frena cuando faltan las tres cosas y
el texto es el relleno del sistema. Una glosa sin código pero con su valor o
su motivo, como un correo de la entidad, se sigue analizando como siempre. No
es la abstención de siempre («la entidad no precisa su objeción»): aquí lo
que falta es la glosa misma.

**También:** la defensa decía «ESE HUS NO ACEPTA LA glosa aplicada», con la
frase del motor en minúscula dentro de un escrito en mayúsculas. Ahora esa
frase respeta las mayúsculas del párrafo («LA GLOSA APLICADA»), la regla que
ya regía para lo demás que inserta el motor.

**Comprobado:**
- con el corredor del motor sobre el texto real: con el código de antes salía
  la defensa y «LA glosa aplicada»; ahora sale el aviso, sin llamar a la IA;
- 9 pruebas nuevas
  (`tests/test_services/test_el_concepto_sin_glosa_hus468334.py`): los casos
  en que no se debe frenar, el motor sin IA, y la ruta completa con una base
  de prueba (aviso a la pantalla y nada guardado);
- control local completo: VERDE.

#### PENDIENTE

- **De dónde salió ese concepto vacío.** La factura HUS0000468334 tiene un
  concepto guardado sin código, sin valor y sin entidad. Hay que pegar la
  glosa real de la entidad para esa factura. Si el concepto vino de una
  importación, conviene revisar las demás filas de esa importación.
- **La ficha del contrato con la entidad sin identificar.** El mismo escrito
  decía «Contrato: SIN CONTRATO PACTADO · Tarifa aplicada: SOAT PLENO» y, más
  abajo, que sin saber la entidad no se puede afirmar qué contrato rige. No
  llega a radicarse porque queda «NO LISTO», pero se contradice. Queda
  anotado.

#### LO QUE SIGUE

- La glosa real de la HUS0000468334, si existe.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `GlosaSinDatosError` y `MENSAJE_CONCEPTO_SIN_GLOSA` (nuevos);
  - `concepto_sin_glosa` (nueva): sin código, sin valor, con el relleno del
    sistema y sin ninguna objeción reconocible;
  - en `analizar`, antes de cualquier llamada a la IA, se levanta el error;
  - `_neutralizar_alucinaciones_prompt`: «glosa aplicada» y «código de la
    glosa aplicada» con las mayúsculas del párrafo
    (`_REEMPLAZOS_CON_LA_CAJA_DEL_PARRAFO`).
- `app/api/routers/analizar.py`: el error sale como 422 con el aviso; el
  análisis asíncrono lo entrega a la pantalla igual que los demás.
- `tests/test_services/test_el_concepto_sin_glosa_hus468334.py` (nueva).
