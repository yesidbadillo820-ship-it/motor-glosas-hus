### SANITAS: en la «Glosa Calculada» lo que objeta es la «Validación» (16-12) (Claude Code)

Yesid, el 16-12-2026, con la HUS0000585496 de SANITAS (22 renglones, $ 18.992.698, vencía
ese día): «Analizar todos» dejó 1 LISTO y 21 NO LISTO, casi todos con «Responde a otra
cosa: no contesta lo que la entidad objeta».

**Lo que pasaba:**
- **El freno tomaba la ficha de SANITAS como la objeción.** El sistema de SANITAS escribe
  en la observación de cada renglón la misma ficha: «Glosa Calculada Afiliado – Tipo y
  Número de Identificación del Afiliado: (CC, documento, nombre del paciente), Fecha
  Atención: (…), Procedimiento: (…), Validación: (…)». El freno pedía que el escrito
  nombrara trece «palabras propias»: CALCULADA, AFILIADO, TIPO, NÚMERO, IDENTIFICACIÓN,
  FECHA… y el nombre del paciente. Ningún escrito debe llevarlas.
- **El nombre del paciente le llegaba a la IA** como «lo que la entidad objeta».
- **En las CO2301 el freno tenía razón en el fondo.** SANITAS no alegó que el servicio
  estuviera fuera del plan de beneficios. Su validación dice «PRESTACIÓN NO SE ENCUENTRA
  CONTRATADA» o «NO EXISTE CONVENIO PARA EL PRESTADOR INGRESADO», y el escrito defendía
  el plan de beneficios.

**Lo que se hizo** (lo propuso Claude):
- **Con SANITAS, la objeción es la frase de la «Validación».** El escrito tiene que nombrar
  dos de sus palabras, o todas si tiene menos. Las de enlace y los verbos de estar no
  cuentan («SE ENCUENTRA» sale en cualquier escrito). «CONTRATADA», que en los demás casos
  es relleno, aquí sí cuenta, porque es justo lo que SANITAS alega.
- **Sin «Validación», la ficha no exige nada.** Es el caso de la SO2103, que trae solo la
  ficha. Manda la causal, como con «SE GLOSA ESTANCIA».
- **El escrito que defiende el plan de beneficios sigue NO LISTO**, ahora por lo que de
  verdad le falta. El aviso dice «nombra 0 de 2 (faltan PRESTACION, CONTRATADA)», ya no
  los trece.
- **A la IA ya no le llega el nombre del paciente como la objeción.**
- Lo demás no cambia: las observaciones que no son una «Glosa Calculada» se leen como
  antes, y `observacion_de_la_entidad` sigue igual para quien la usa (factura de compra).

**El mismo día**, sin esperar este cambio, se le dieron a Yesid los 8 textos para
«Corregir a mano» de la HUS0000585496:
- 5 CO2301, que contestan la validación con la urgencia: Ley 100 de 1993, art. 168;
  Decreto 780 de 2016, arts. 2.5.3.2.2 y 2.5.3.6.1;
- 3 SO2103, sin la autorización que el escrito de la IA afirmaba y sin el «folio 52»
  inventado.

Los 8 se probaron contra los frenos del motor y salen LISTO. Antes de pegarlos, Yesid
tiene que confirmar en la epicrisis que el paciente ingresó por urgencias y que no fue un
accidente de tránsito.

#### PENDIENTE
- **Grabar el caso real en el juego dorado** cuando quede radicado, desde el PC y con
  `--salida`. El papel no se puede grabar desde la nube.
- **El nombre y la cédula del paciente siguen en el texto de la glosa que va a la IA.**
  Con este cambio ya no van en «lo que la entidad objeta», pero sí en el resto del texto.
  Quitarlos de todo el texto se puede hacer en otro cambio: lo decide Yesid.
- **Las validaciones de SANITAS que se conocen son tres:** «no se encuentra contratada»,
  «no existe convenio para el prestador ingresado» y «no está vigente en el modelo del
  prestador». Si llega otra, el freno la lee con la misma regla.

#### LO QUE SIGUE
- **Pedido de Yesid del 16-12 sobre las glosas de soportes:** «lea realmente los soportes
  que se tienen, identifique que efectivamente esté eso que están reclamando… cuando no
  se encuentre por ningún lado o archivo diga esta petición de soporte no se encuentra
  por ningún archivo».
  - En la SO2103: leer el número de autorización del RIPS y buscarlo en los PDF.
  - Hoy el motor dice que la SO2103 «exige historia clínica y epicrisis» y cita reportes
    de laboratorio que no prueban nada de la autorización.
- **La plantilla SO-G03 cita el art. 2.5.3.2.6 del Decreto 780** para decir que la urgencia
  no requiere autorización. El mapa de defensa del motor ya la marca sin sustento (P-285):
  ese artículo trata de informar el ingreso. Salió otra vez en las SO2103 de la
  HUS0000585496.

#### CHANGELOG
- `app/services/lo_que_pide_la_entidad.py`:
  - `validacion_de_la_glosa_calculada` (nueva): la frase de la «Validacion» de la ficha de
    SANITAS, "" sin ella, None si no es una Glosa Calculada; lee también la que llega
    cortada, sin el paréntesis que cierra;
  - `_por_validacion` (nueva): las claves sin las palabras de enlace ni las de la causal,
    con mínimo de dos;
  - `lo_que_echa_de_menos` la usa antes de la observación general.
- `tests/test_services/test_la_validacion_de_sanitas_es_la_objecion.py` (nueva, 15
  pruebas, con un paciente inventado): la validación, el reclamo, que el paciente no sea
  clave ni llegue a la IA, el escrito del plan que sigue frenado, el que contesta y pasa,
  y «Corregir a mano» con la misma regla.
