### «Re-analizar» con las fechas guardadas, y la causa confirmada del Dispensario (07-10)

Después del PR #912, Yesid contestó las dos preguntas que dejó la repetición
de las glosas grabadas.

**Las 143 glosas del Dispensario sin fecha.** Yesid confirmó que entraron por
la **Importación masiva** y que **sí escribió las fechas del lote**. Era
entonces el defecto que corrige el #912: las fechas del lote no le llegaban al
motor. Con el #912, una importación igual llega con fechas, y el motor busca el
contrato de ese día en vez de dejar cada glosa NO LISTO por «falta la fecha».
Las glosas ya guardadas de esos lotes quedaron sin la fecha de recepción
(el defecto no la guardaba); para corregirlas hay que volver a importarlas o
escribirles la fecha.

**«Re-analizar» ahora va con las fechas guardadas** (decisión de Yesid: «que use
las fechas guardadas»).
- Antes mandaba la glosa al motor sin sus fechas, a propósito: «ya pasaron los
  chequeos al crear».
- Desde el 05-10 la fecha también decide qué contrato rige y, sin ella, el
  escrito sale NO LISTO por «falta la fecha del servicio».
- Ahora usa la fecha de radicación de la factura y la de recepción de la glosa
  que tiene guardadas, como ya lo hacía el análisis de pendientes en lote.
- Si con esas fechas la glosa resulta extemporánea, sale el texto de
  extemporaneidad (Yesid lo aprobó así).
- Si las fechas guardadas no cuadran (la recepción antes de la radicación), se
  re-analiza como antes, sin ellas, en vez de negar el re-análisis.

**Comprobado:** 4 pruebas nuevas
(`tests/test_api/test_reanalizar_con_las_fechas_guardadas.py`); las 2 que prueban
el arreglo fallan con el código de antes, y las otras 2 cuidan que nada cambie
sin fechas o con fechas que no cuadran.

#### PENDIENTE

- Va en un PR nuevo: Yesid pidió agregarlo al #912, pero el #912 ya se había
  fusionado.
- Las glosas del Dispensario ya importadas sin la fecha de recepción: con
  «Re-analizar» siguen sin fecha, porque no la tienen guardada.

#### LO QUE SIGUE

- La repetición de las glosas grabadas en el PC con el #912 y este cambio.

#### CHANGELOG

- `app/api/routers/glosas.py`: `_solo_la_fecha` (nueva); `reanalizar_glosa`
  arma el `GlosaInput` con `fecha_radicacion_factura` y `fecha_recepcion`, y si
  no cuadran lo arma sin ellas, como antes.
- `tests/test_api/test_reanalizar_con_las_fechas_guardadas.py` (nueva).
