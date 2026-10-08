### Revisión de las respuestas reales del DGH, trámite de objeción N° 2 y N° 3 (07-10)

**Lo que llegó:** dos exportes del DGH que pasó Yesid con el pedido «revisar
estas respuestas reales que se le han dado a las diferentes entidades»:
- **N° 2:** 8.332 conceptos, 1.783 facturas y 8 entidades. Casi todo es de
  COOSALUD (7.623 conceptos).
- **N° 3:** 4.354 conceptos, 323 facturas y 21 entidades. Las que más pesan
  son MUTUAL SER, FAMISANAR, SALUD TOTAL, MUNDIAL, AXA y el Dispensario.

Valor objetado: $1.645 millones; aceptado: $143 millones. Las respuestas usan
**415 textos distintos**: el N° 2, solo 33 plantillas para todos sus conceptos.

**Cómo se revisó:**
1. **Por programa, renglón por renglón:**
   - el código de respuesta contra el valor aceptado;
   - el texto contra el código;
   - el código de glosa, la factura y la entidad que nombra el texto;
   - las fechas.
2. **El revisor de citas del motor, sin IA**, sobre cada texto distinto, con
   las cláusulas de la semilla.
3. **La lectura de cada texto por seis revisores:** si contesta la causal, si
   la norma dice eso y si cuadra con el código. Tres revisores más miraron en
   contra los hallazgos graves: se confirmaron 364 y se descartaron 8.

**Lo urgente (se le avisó a Yesid en el chat):**
- 1.671 conceptos del N° 3 están en «Registrado», sin código ni texto de
  respuesta: $200,6 millones.
- **La factura HUS0000548777 de MUTUAL SER:** 476 conceptos, $96.000.616,
  casi todos de tarifa (TA0201 y TA2901).
  - Fecha de objeción: 17-09. Contando 15 días hábiles desde esa fecha, vence
    el **08-10**; desde el registro en el DGH (01-10), el 22-10.
  - No se sabe si ya se respondió por el portal y solo falta el DGH.
- **Lo que vence después:**
  - MUTUAL SER, HUS0000553650: 287 conceptos, $29,1 millones, el 16-10;
  - FAMISANAR: 638 conceptos, el 19 y el 20-10;
  - SALUD TOTAL: 259 conceptos, $21 millones, el 20-10.

**Lo que salió de la revisión:**
- **La lectura no muestra cifras que choquen con el código de respuesta** en
  ningún renglón. Solo apareció 1 respuesta parcial sin valor parcial y 2 con
  el código viejo 997.
- **El texto contesta de frente la causal en solo 608 de los 11.015 conceptos
  respondidos (5,5 %).** La contesta en parte en 8.406 (76 %) y no la contesta
  en 2.001 (18 %).
  - La plantilla más usada (4.500 conceptos de COOSALUD, TA2901 y TA0701)
    defiende la tarifa en general, sin decir si hubo recargo ni dar la cuenta.
  - Además dice que el contrato subsidiado 68001S00060339-24 está vigente, y
    en la malla del motor terminó el 30-04-2026 (sin comprobar si hubo
    prórroga).
- **El CL0101 de COOSALUD (1.570 conceptos):** el mismo texto afirma para
  todos que «la permanencia del paciente estuvo plenamente justificada». Es
  una afirmación clínica genérica, sin folio.
- **Normas:**
  - Res. 2641 de 2024 presentada como el plan de beneficios: es la CUPS, y
    está derogada desde el 01-01-2026. El plan de 2026 es la Res. 2765 de
    2025.
  - Res. 3047 de 2008 y 4331 de 2012, derogadas.
  - «Art. 48 de la Ley 1751 de 2015»: esa ley tiene 26 artículos.
  - El art. 20 del Decreto 4747 citado para el trámite de glosas, que es el
    art. 23.
  - La NOTA de las plantillas le atribuye al art. 57 de la Ley 1438 la
    «aceptación tácita» o el «levantamiento» si la entidad no contesta, y el
    texto del art. 57 que tiene el motor no lo dice.
  - Con el revisor de citas: 6 textos con norma derogada, en 641 conceptos.
- **Lo que no son defectos:**
  - El «_x000d_» de los textos es como el exportador guardó el fin de línea:
    va seguido de un salto real y en el DGH es un cambio de renglón.
  - Los «folios inventados» y «afirma sin soporte» del revisor dependen del
    expediente, que no venía.
- **Los códigos de respuesta, para que decida Yesid:**
  - El área usa RE9901 para «no acepta», y su nombre oficial dice «la glosa
    siendo justificada ha podido ser subsanada totalmente».
  - El N° 3 usa también RE9602, «injustificada al 100 %», en 990 conceptos.
- **Las fechas de trámite del DGH parecen ser las del cargue**, no las del
  envío. En el N° 2 hay 16 fechas para 8.332 conceptos. Por eso «más de 15
  días hábiles» queda por confirmar contra el portal.

**Entregado (por el chat, sin subir al repositorio, porque son datos reales):**
- `REVISION_RESPUESTAS_DGH_v1_sin_lectura.xlsx`;
- `REVISION_RESPUESTAS_DGH_07-10.xlsx`, con estas hojas:
  - LÉEME;
  - URGENTE sin respuesta;
  - Resumen;
  - Por entidad;
  - Normas;
  - Textos;
  - Renglones.

#### PENDIENTE

- **Yesid:** confirmar hoy si la HUS0000548777 (MUTUAL SER) ya se respondió
  por el portal. Si no, vence el 08-10 contando desde el 17-09.
- **Decisiones de Yesid, sobre las plantillas del área en el DGH:**
  - la NOTA del art. 57;
  - la Res. 2641 como plan de beneficios;
  - el art. 20 del Decreto 4747;
  - el art. 48 de la Ley 1751;
  - la vigencia del contrato subsidiado de COOSALUD;
  - RE9901 o RE9602 para «no acepta».
- **Si Yesid quiere**, ofrecer al banco del motor las plantillas reales que sí
  contestan la causal, corregidas.

#### LO QUE SIGUE

- Usar estas plantillas reales como referencia para que el motor escriba con
  plantilla y datos (pedido de Yesid del 07-10, en curso).

#### CHANGELOG

- Sin cambios de código. Los guiones de la revisión quedaron en la carpeta de
  trabajo de la sesión, no en el repositorio:
  - `analizar.py`: chequeos por renglón, el revisor de citas con la semilla y
    el vencimiento con `festivos_colombia`;
  - `excel.py`.
