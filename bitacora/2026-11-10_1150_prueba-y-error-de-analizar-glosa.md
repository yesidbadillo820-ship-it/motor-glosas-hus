### Prueba y error de Analizar glosa (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, cuando salga VERDE haz el PR y sigue con
Analizar glosa». Es el quinto botón de la prueba y error del menú.

**Cómo se probó, y su límite.**
- En la copia de prueba, con glosas ficticias, como administración.
- **Sin IA:** aquí no hay claves, así que nada se cobró. Pero tampoco se pudo ver lo
  que escribe la IA de verdad. Eso solo se prueba en el PC, con una glosa real.

**Qué hace.** Es la pantalla que escribe la respuesta a una glosa.
- Se pega el texto de la glosa en una sola caja.
- Abajo salen en pastillas los datos que el motor reconoció: factura, etapa, valor
  aceptado y tono.
- Al enviar, pide **uno por uno** los datos que le faltan: la entidad, confirmar la
  factura, las dos fechas, la etapa y el valor aceptado. No supone nada a escondidas.
- Antes de analizar ya muestra:
  - lo que leyó: código, concepto, valor, contrato y tarifa;
  - si la factura ya estaba cargada como glosa;
  - sus otros conceptos;
  - si el servidor tiene o no sus soportes.
- El escrito sale con:
  - el código de respuesta;
  - la revisión de las citas de normas («28 normas contrastadas contra fuente
    oficial»);
  - la confianza y el riesgo de ratificación;
  - los avisos de lo que falta antes de radicar.

**Nota: 7 de 10. Se queda: es el corazón del motor.** No le doy más porque la calidad
de lo que escribe la IA no se pudo medir aquí, y la batería prueba muy pocos casos
reales.

**La prueba:**
- **Abre en 1 s** dentro de la página nueva. Con el arreglo del #1111, el saludo y lo
  que vence se preparan la primera vez que se abre.
- **Reconoció de un texto ficticio** la factura, el código TA0201 y el valor.
  - Pidió confirmar la factura con un clic: así está hecho, para no suponer nada.
  - Avisó «Esta factura ya fue cargada como glosa (1 coincidencia)» y «El servidor
    no tiene soportes de esta factura».
- **«Responder en Analizar» desde la Bandeja** abre la glosa con su texto en 0,16 s.
- **Sin IA, el motor no falla:** en 0,4 s escribe un **texto fijo del área** (TA sin
  contrato: defensa por SOAT pleno). El escrito lleva:
  - «⛔ NO RADICAR TODAVÍA: hace falta la factura electrónica»;
  - «⚠ Antes de radicar, léalo como el auditor de la entidad»;
  - la revisión de citas.
- **Sin errores** en la página.

**Lo que no cuadra:**
1. **El escrito dice «Generado con asistencia de IA» cuando no corrió la IA.**
   - El motor marca ese escrito como texto fijo (`modelo_ia = texto_fijo`), y la
     pantalla ya lo distingue desde el 09-09 («📋 Regla fija del área»).
   - Pero la nota del pie del escrito lo atribuye a la IA siempre
     (`glosa_service`, la plantilla del dictamen).
   - Es un defecto claro. Se arregla con el dato que ya existe, sin otra red de
     texto.
2. **El resumen de ese escrito dice «DEFENSA TÉCNICA: N/A».** Es menor, pero se ve
   feo donde se muestre el resumen.
3. **La batería prueba muy pocos casos reales.** El juego dorado tiene 22 papeles
   reales, pero son de solo 2 facturas: 21 de una de FAMISANAR y 1 de otra. Cada
   glosa real que se analiza en el PC y no se graba
   (`tools/grabar_caso_real.py --salida`, regla de `CLAUDE.md`) es un caso que la
   batería no vuelve a probar.

**Lo que parece raro pero está decidido:** el escrito dice «⛔ NO RADICAR TODAVÍA» y
el motor no lo bloquea. Desde el 07-10 (`marcas_de_bloqueo`), que falte el soporte de
la causal es un dato que falta, no un error del escrito: «LISTO — antes de radicar,
complete…».

#### Arreglado el mismo día: la nota del pie

Yesid: «dale, arregle la nota y siga con Objeciones DGH».

- **La nota del pie dice de dónde salió el escrito.**
  - Con IA sigue igual: «Generado con asistencia de IA. Verificar antes de radicar
    ante la EPS.».
  - Sin IA dice: «Texto fijo del área, sin IA. Verificar antes de radicar ante la
    EPS.». Son el texto fijo del área, la plantilla, la abstención y el dictamen
    directo del motor: los mismos cuatro que la pantalla distingue desde el 09-09.
    Una prueba comprueba que las dos listas no se separen.
  - Sale del dato que ya existía (`modelo_ia`), sin otra red de texto.
- **El sello del papel, igual.** Decía siempre «Generado con IA y revisado por el
  control de calidad». Sin IA dice ahora «Texto fijo del área, sin IA, y revisado por
  el control de calidad».
- **Lo que se le entrega a la EPS sigue sin la nota**, diga lo que diga:
  - el Excel de DGH, la observación, la de Salud Total, el aprendizaje y las
    plantillas gold;
  - lo que se copia de la pantalla y el texto que se manda a refinar.
  - Todos toman los comienzos de la nota de un solo sitio
    (`app/services/nota_del_pie.py`), para que una nota nueva no se cuele.
- **Comprobado con el motor de verdad, sin IA:** la TA sin contrato de la prueba en
  vivo y una ratificada salen con la nota nueva. Sin el arreglo, la prueba falla.

**El «DEFENSA TÉCNICA: N/A» quedó como estaba.**
- Ese «N/A» no es solo el resumen: es el mismo dato que se guarda como paciente de
  la glosa.
- Cambiarlo por «PACIENTE NO IDENTIFICADO EN LOS SOPORTES» diría algo que el motor
  no comprobó: en el texto fijo no lee los soportes.

**De paso, lo que no cuadra: Analizar le borra el paciente a la glosa guardada.**
- Cuando reutiliza una glosa que ya estaba (misma factura, código, etapa y CUPS), le
  pone el paciente que sacó el análisis (`app/api/routers/analizar.py`:
  `existente.paciente = resultado.paciente or existente.paciente`).
- **Comprobado** con datos ficticios, corriendo la ruta de verdad: una glosa guardada
  con «JUAN FICTICIO PRUEBA» quedó con «N/A» al analizarla por texto fijo, y con
  «PACIENTE NO IDENTIFICADO EN LOS SOPORTES» al analizarla con la IA (de prueba).
- «Re-analizar» no lo pisa.
- No lo he visto en el PC.
- **Arreglado el mismo día.** Yesid: «dale, arregle los cuatro y lo del paciente».
  - Si el análisis no sacó un nombre de verdad, se conserva el que traía la glosa
    (`paciente_a_guardar` en `app/services/glosa_service.py`).
  - Un nombre de verdad que saque la IA se sigue guardando, como antes. Si la glosa
    no traía nombre, queda el del análisis, también como antes.
  - Comprobado con la ruta de verdad y datos ficticios: «JUAN FICTICIO PRUEBA» se
    queda con la IA y con el texto fijo. Sin el arreglo, esas dos pruebas fallan.

#### PENDIENTE

- **Para Yesid:** si en el PC se analizan y graban 3 glosas reales de entidades
  distintas, para probar la IA de verdad. Son 3 análisis, con su costo.
- **En el PC, cuando se fusione:** un escrito de texto fijo (una ratificada, por
  ejemplo) debe decir «Texto fijo del área, sin IA» en la nota y en el sello.

#### LO QUE SIGUE

- El siguiente botón del menú: **Objeciones DGH** (3 · Enviar).

#### CHANGELOG

- **La evaluación** no cambió código. **El arreglo de la nota, el mismo día:**
  - `app/services/nota_del_pie.py`, nuevo: las dos notas (`CON_IA`, `SIN_IA`),
    los caminos sin IA (`MODELOS_SIN_IA`) y cómo empiezan (`INICIOS`,
    `PATRON_INICIO`).
  - `app/services/glosa_service.py`: `_generar_dictamen_html` recibe `modelo_ia`
    y pone su nota; el texto que se manda a refinar la corta.
  - Los que entregan el texto la cortan con `nota_del_pie`:
    `app/services/exportar_dgh.py` (`_FIN_ARGUMENTO`),
    `app/api/routers/glosas.py` (`_limpiar_observacion`),
    `app/services/aprendizaje_feedback.py` (que usa también Salud Total) y
    `app/api/routers/plantillas_gold.py`.
  - `static/index.html`: el sello del papel (`renderResult`) y lo que se copia
    (`_extraerArgumentoLimpio`).
  - **Prueba nueva:** `tests/test_services/test_nota_del_pie.py`.
- **El paciente, el mismo día:**
  - `app/services/glosa_service.py`: `es_paciente_de_relleno` y
    `paciente_a_guardar`, nuevas; «N/A (PLANTILLA)» cuenta como relleno.
  - `app/api/routers/analizar.py`: al reutilizar la glosa guardada usa
    `paciente_a_guardar`.
  - **Prueba nueva:** `tests/test_api/test_analizar_no_borra_el_paciente.py`.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  `subir/probar_analizar.js`, `analizar_sin_ia.js` y el resultado `sin_ia.json`;
  `nota/probar_texto_fijo.py`.
