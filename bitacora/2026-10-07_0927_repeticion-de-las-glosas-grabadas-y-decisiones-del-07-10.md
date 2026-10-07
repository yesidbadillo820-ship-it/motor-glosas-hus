### La repetición de las glosas grabadas y las tres decisiones del 07-10 (07-10)

**La repetición.** Yesid corrió en el PC `tools\REPETIR_GLOSAS_GRABADAS.cmd`.
Repasó, sin IA, las 205 glosas reales grabadas desde el 01-10. Se corrió con
el código `90cd8ebc`, el de ayer: el PC todavía no tenía el #909.
- 41 salieron iguales, 11 cambiaron sin bloqueos nuevos, 152 «peores» y 1 no
  se pudo repetir.
- «Peor» quiere decir que el motor de hoy le pone al escrito un bloqueo o un
  aviso que antes no tenía. Leídos uno por uno, casi todos son los arreglos de
  estos días haciendo su trabajo:
  - el valor que antes no se leía ($0) ahora sí se lee (GL-4961 a GL-4966);
  - la fila de otra factura queda marcada;
  - la cifra del escrito que no es la de la glosa queda marcada;
  - la Res. 2641 derogada sube a hallazgo grave;
  - las citas inventadas con la referencia delante quedan marcadas;
  - el concepto sin glosa de la HUS468334 ya no se contesta (el «no se pudo»).
- 44 avisos «nuevos» son el mismo aviso del tope tarifario con otra redacción:
  la repetición los cuenta como nuevos.

**Lo que mostró de malo, y se arregló.**
1. **146 de los 150 bloqueos nuevos eran «falta la fecha del servicio», y 143
   eran del Dispensario, sin número de factura.**
   - La regla es la aprobada el 05-10 (GL-4895): el contrato 440-DIGSA venció
     el 30-07-2026 y, sin la fecha, el motor no sabe cuál rige.
   - Pero al revisar por dónde entran esas glosas apareció la causa: la
     **importación masiva** recibe las fechas que el auditor escribe para el
     lote y no se las pasaba al motor. Cada fila se analizaba sin fecha, y la
     glosa se guardaba sin la de recepción.
   - Ahora las fechas del lote van con cada fila: al análisis, a la glosa
     guardada y al reintento de una fila que falló.
   - *Supuesto, sin comprobar:* que esas 143 entraron por la importación
     masiva y con las fechas escritas. Lo confirma Yesid.
2. **El párrafo del «acuerdo de voluntades» se comía una comilla** (glosa #226,
   Dispensario). Es una regresión de lo que se cambió el 06-10 en el #902.
   - El párrafo entra en el lugar de la petición, y el corte se hacía en el
     punto de «…SOAT VIGENTE.”», dejando la comilla de cierre con la petición
     vieja.
   - La cita quedaba abierta, una red la borraba, y el revisor de citas dejaba
     de ver una cláusula del contrato inventada: el hallazgo grave
     desaparecía.
   - Ahora la comilla (o el paréntesis) de cierre se queda con su oración, como
     ya lo hacía el párrafo de tarifa del motor.

**Las tres decisiones de Yesid de hoy.**
1. **La cita falsa queda NO LISTO.** Desde junio, una cita entre comillas que
   no coincidía con la norma o el contrato perdía las comillas y quedaba como
   paráfrasis («EN LOS TÉRMINOS DE…»). En las baterías eso dejó escritos
   «LISTO» con frases rotas y con lo inventado todavía adentro (B05-2, B08-2,
   B27-3). Desde el 08-09 un hallazgo grave ya deja el escrito NO LISTO, así
   que esa red se retiró: la cita se queda como está y el aviso dice qué parte
   no está en la norma.
2. **La ratificación de tarifa trae la cuenta del motor.** El texto fijo de
   ratificación salía siempre NO LISTO, porque no trae cifras (N20 de la
   batería).
   - Ahora, en una glosa de tarifa, lleva el mismo párrafo de tarifa que la
     primera respuesta: el contrato que rige y la cuenta con cifras
     comprobadas. Va antes de la solicitud de conciliación.
   - Sin cuenta comprobada (sin fecha del servicio, sin anexo, o cuando la
     cuenta le da la razón a la entidad), queda el texto del área tal cual.
3. **SOAT: dejar los dos.** El texto fijo de tarifa sigue diciendo «tarifas
   propias» y también «el manual SOAT rige supletoriamente». No se toca.

**Comprobado:**
- 13 pruebas nuevas
  (`tests/test_services/test_lo_que_mostro_la_repeticion_del_07_10.py`); 10
  fallan con el código de antes y las otras 3 cuidan lo que no debía cambiar;
- se actualizó la prueba de punta a punta que pedía la paráfrasis
  (`test_estres_ronda2_fixes.py`): ahora comprueba que la cita se queda y el
  escrito sale NO LISTO;
- el motor completo con una ratificación de tarifa de COOSALUD: sale con la
  cuenta del anexo ($ 17.000), sin llamar a la IA, y sin el freno de la cuenta.

#### PENDIENTE

- **Repetir otra vez las glosas grabadas** cuando el PC tenga este cambio y el
  #909 (sesión normal):
  `tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01`.
- **Confirmar con Yesid** por dónde entraron las 143 glosas del Dispensario
  sin fecha (¿importación masiva?) y si se escribieron las fechas del lote. Si
  no se escribieron, siguen NO LISTO hasta ponerlas.
- **«Re-analizar»** (`/glosas/{id}/reanalizar`) también manda la glosa sin sus
  fechas. Es a propósito («ya pasaron los chequeos al crear»), pero desde el
  05-10 la fecha también decide el contrato. No se tocó sin preguntar.
- **El hallazgo de la lista de soportes cita la tabla de respuesta**:
  «CÓDIGO GLOSA VALOR OBJETADO CÓDIGO RESPUESTA SO0601 $ … ARGUMENTACIÓN…»
  (5 glosas del Dispensario). El hallazgo es correcto; solo la frase que
  muestra arranca en la tabla.
- **La repetición cuenta como «nuevo» un aviso que solo cambió de redacción**
  (los 44 del tope tarifario).

#### LO QUE SIGUE

- La nueva repetición en el PC y, con ella, lo que salga.

#### CHANGELOG

- `app/services/acuerdo_de_voluntades.py`: `con_el_parrafo` salta las comillas
  y los paréntesis de cierre (`_CIERRES_DE_CITA`) al ubicar dónde empieza la
  petición.
- `app/api/routers/glosas.py`: `importar_glosas_masiva` pone las fechas del lote
  en cada fila; `_procesar_fila_en_background` las pasa al `GlosaInput` y guarda
  la de recepción.
- `app/services/glosa_service.py`:
  - se retira la red final de descomillado (`_descomillar_citas_falsas` queda
    sin usar, por si se decide volver);
  - `_ratificacion_con_la_cuenta` (nueva) y su uso en la rama de la
    ratificación.
- `tests/test_services/test_estres_ronda2_fixes.py`: la prueba de punta a punta
  ahora pide NO LISTO en vez de la paráfrasis.
- `tests/test_services/test_subobjeciones_en_todos_los_caminos.py`: el marcador
  del camino de texto fijo es ahora la línea de `_ratificacion_con_la_cuenta`.
