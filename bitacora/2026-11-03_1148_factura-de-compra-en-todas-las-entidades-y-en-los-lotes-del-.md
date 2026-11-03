### Factura de compra en todas las entidades y en los lotes del Excel (03-11)

Yesid mostró glosas de factura de compra y de lista de precios (SO4201 del
COIL, SO0601 de tornillos) que el motor contestó con un texto de la IA flojo
y con normas mal citadas, cuando el motor ya tenía el texto bueno: el del 17-09
(la factura de compra no es un soporte exigible, la Res. 100 de 2026 con el
precio del Anexo 9). Pidió: «en las glosas de todas las entidades no solo de
una vamos a ser definidos en una ley muy clara».

**Por qué no salía.** El texto del 17-09 solo se usaba si se cumplían tres
cosas a la vez:
- la glosa era del Dispensario;
- tenía un solo código;
- venía armada desde la pantalla de Analizar.

Las glosas del Excel de recepción, que son la mayoría, traen el texto en otro
formato y **nunca** lo recibían. Además, el Dispensario copia el nombre de la
causal al comienzo de su observación, y el motor lo tomaba como otra objeción.

**Lo que quedó (Fase 1 del plan de mejora):**
- El texto del 17-09 vale para **todas las entidades** (decisión de Yesid,
  anotada en DS-10).
- Lee también las glosas del Excel de recepción.
- **Varios códigos en un solo escrito:** cada código con su precio del Anexo 9
  y el sustento jurídico una sola vez. Hasta 8 códigos; con más, escribe la IA
  como antes.
- Si un renglón de la glosa no es de factura de compra (por ejemplo una CL de
  pertinencia), el texto no se usa: no contesta toda la glosa.
- Cuando lo objetado son varias unidades, el escrito ya no dice «es
  exactamente el precio». Dice la cuenta: «el Anexo 9 fija $106.600 por
  unidad; lo objetado, $223.860, es el 30 % de $746.200, esto es, 7 unidades».
  El gestor confirma la cantidad.
- El nombre de la causal al comienzo de la observación y el valor pegado al
  final ya no cuentan como objeciones. La fórmula del Dispensario del 03-11
  («SE RECONOCERÁ VALOR FACTURA OBJETANDO EL 30 %… DE NO PRESENTARSE SERÁ
  OBJECIÓN TOTAL») queda contestada.

**Probado con casos reales del lote del 03-11.** Del Excel
GLOSAS_Y_DEVOLUCIONES_03_NOVIEMBRE, la HUS0000570417 (6 códigos) y la
HUS0000569605 (7 códigos) son del Dispensario, SO4201, «SIN SOPORTE DE FACTURA
DE COMPRA», y ninguna recibía el texto. Con tres de sus FMO, el motor completo
escribe el texto fijo sin llamar a la IA y sale LISTO, en el Dispensario y en
NUEVA EPS. Con un insumo FMQ sale NO LISTO, como antes, porque falta el acto de
Costos (P-24).

#### PENDIENTE

- **P-99 sigue abierta:** con contrato SOAT −X % (FAMISANAR, COOSALUD), el
  párrafo del precio del Anexo 9 sale NO LISTO. Decide Yesid.
- Las glosas del Excel ya respondidas por la IA antes de este cambio no se
  reescriben solas. Para rehacer una: «Volver a escribirlo en Analizar».
- Con un insumo FMQ que lleva el párrafo de Cartera de «sin contrato», el
  revisor de citas marca un hallazgo GRAVE. Ya pasaba con la GL-4675: se
  revisa en la Fase 2.
- El texto de **un solo** código todavía dice «EXACTAMENTE EL PRECIO» cuando
  son varias unidades. Sale NO LISTO con el aviso de la cantidad. El de varios
  códigos ya no lo dice.

#### LO QUE SIGUE

- **Fase 2:** citas inventadas que hoy pasan el revisor (3 de la SO0601) y
  afirmaciones sin prueba (SO0701, IOBITRIDOL).
- **Fase 3:** bandeja con glosas de muchos conceptos (#7174).
- **Fase 4:** resoluciones del HUS en la ficha. Yesid sacó el listado de la
  carpeta; falta que lo suba (`RESOLUCIONES_HUS_LISTADO.csv`).

#### CHANGELOG

- `app/services/factura_de_compra.py`: `renglones_del_lote`,
  `renglones_de_la_glosa`, `observacion_limpia`, `MAX_RENGLONES`,
  `redactar_varios`, `_una_sola_respuesta`, `_una_unidad_del_anexo` y
  `_las_unidades`. `le_toca` exige que todos los renglones sean SO y pidan la
  factura de compra. `respuesta_para_el_motor` sirve uno o varios renglones.
  Hay formas nuevas en `_LO_QUE_EL_TEXTO_EXPLICA`.
- `app/services/glosa_service.py`: el texto ya no exige Dispensario ni un solo
  código.
- `tests/test_services/test_la_factura_de_compra_en_el_lote.py`: 15 pruebas
  nuevas, con el caso real.
- `tests/test_services/test_la_factura_de_compra_del_17_09.py`: «otra entidad
  sigue con la IA» pasa a «otra entidad también lleva el texto» (decisión del
  03-11).
- `docs/DECISIONES_DEL_AUDITOR.md`: DS-10, todas las entidades.
