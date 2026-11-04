### La plantilla SO-G05 no se sirve en la consulta de control (MG-19, glosa #5119) (04-11)

Yesid volvió a analizar la glosa #5119 (COMPAÑIA MUNDIAL SOAT, SO0201) con
«🧠 Re-analizar con IA» después de fusionar los PR #1056, #1058 y #1059. El
dictamen sí se rehizo: cambiaron el servicio objetado, la relación de soportes,
que ya trae la historia clínica `HUS555686.pdf`, y las normas.

Pero la argumentación salió **palabra por palabra igual** a la del 14-10: «LA
ORDEN MÉDICA SE ENCUENTRA INCORPORADA EN LA HISTORIA CLÍNICA APORTADA, FUE
SUSCRITA POR EL MÉDICO TRATANTE…».

**Por qué.** Ese texto no lo escribe la IA: es la plantilla **SO-G05** del banco
del hospital, «ÓRDENES MÉDICAS Y PRESCRIPCIÓN FACULTATIVA — LEY 23/1981». El
motor se la sirve a toda glosa que hable de la orden médica, y la regla del
banco le dice a la IA que la copie sin cambiarla. La regla nueva de MG-19 decía
lo contrario («no digas que existe una orden aparte») y ganó la plantilla. Era
la única plantilla de soportes que le aplicaba a esta glosa.

**Lo que cambió.** Cuando la entidad objeta la orden o fórmula médica de una
consulta de control o de seguimiento, la SO-G05 ya no se sirve. Es la regla del
30-09: no se sirve la plantilla que el motor corregiría. Sin plantilla, la IA
escribe con las reglas de soportes y con la de MG-19: el plan de manejo de la
consulta anterior. En los procedimientos y en las consultas de primera vez, la
SO-G05 se sigue sirviendo como antes.

#### PENDIENTE

- **Volver a probar la #5119** cuando el motor se actualice («Abrir en
  Analizar» → «🧠 Re-analizar con IA»). La argumentación debe salir nueva:
  contestar la orden médica con el plan de manejo de la consulta anterior, y no
  con «la orden médica se encuentra incorporada… fue suscrita…».
- **Para que Yesid lo decida (no se tocó):** la SO-G05 afirma lo que contiene la
  orden médica («FUE SUSCRITA POR EL MÉDICO TRATANTE… Y CONTIENE LA
  IDENTIFICACIÓN DEL PACIENTE…») en todas las glosas, también cuando la orden no
  se leyó. Eso choca con MG-02 («un soporte que la IA no recibió no se afirma»).
  Es un texto del banco del hospital; reescribirlo o servirlo solo cuando la
  orden esté leída es decisión suya.
- La glosa #7416 de la misma factura (por $ 0, sin código, marcada «Listo»)
  parece un registro duplicado o vacío. No se revisó de dónde salió.

#### LO QUE SIGUE

- La R2 de la radicación (correo), cuando Yesid decida el buzón, la primera
  entidad y si cada envío se confirma.

#### CHANGELOG

- `app/services/lo_que_pide_la_entidad.py`: nuevo
  `es_la_orden_de_una_consulta_de_control(texto_glosa)`, con la misma
  condición de `regla_de_la_consulta_de_control`.
- `app/services/few_shot_gold.py`: `por_que_la_plantilla_no_aplica` aparta la
  SO-G05 en ese caso. El motivo queda en el registro del motor.
- `tests/test_services/test_la_consulta_de_control_no_lleva_orden.py`: 3 pruebas
  más, para el lote, el renglón de una línea del re-análisis y el procedimiento.
  Las 2 que fallaban ahora pasan.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo de la SO-G05, dentro de MG-19.
