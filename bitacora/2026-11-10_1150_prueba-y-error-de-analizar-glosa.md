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

#### PENDIENTE

- **Para Yesid:**
  - si se arreglan la nota del pie y el «DEFENSA TÉCNICA: N/A»;
  - si en el PC se analizan y graban 3 glosas reales de entidades distintas, para
    probar la IA de verdad. Son 3 análisis, con su costo.

#### LO QUE SIGUE

- El siguiente botón del menú: **Objeciones DGH** (3 · Enviar).

#### CHANGELOG

- Sin cambios de código: es una evaluación.
- Lo que se usó para probar está en el scratchpad de la sesión, no en el repositorio:
  `subir/probar_analizar.js`, `analizar_sin_ia.js` y el resultado `sin_ia.json`.
