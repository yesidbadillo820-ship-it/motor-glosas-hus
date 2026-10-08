### Las citas inventadas vuelven a la IA con la lista (08-10, tarde)

**La batería de verdad con el D7** (`BATERIA_IA_20261008_d7_b2.xlsx`, que mandó
Yesid; 78 escritos con Groq, de 11:28 a 11:56):

| | A las 9:01 | Con el D7 |
|---|---|---|
| NO LISTO | 73 | **42** |
| Listos, con un dato por completar | — | 30 |
| Listos, sin pendientes | 5 | 6 |
| Escritos con citas inventadas | 26 | **32** |

- **Que lo que falta completar ya no sea NO LISTO funcionó con la IA de
  verdad.** Hay 69 escritos con algún dato pendiente, cuente o no como NO
  LISTO:
  - el soporte de la causal, 63;
  - la fecha del servicio, 18;
  - la cuenta de tarifa, 11.
- **El D7 no bajó las citas inventadas.**
  - Los escritos con alguna cita entre comillas bajaron de 48 a 38 (de 63
    escritos de la IA).
  - Las citas entre comillas en total bajaron de 100 a 82.
  - Pero las inventadas subieron de 49 a 61: la IA dejó de citar cosas
    legítimas, como las palabras de la glosa, y siguió inventando el texto de
    las normas.
  - Ejemplo: «LA HISTORIA CLÍNICA CONSTITUYE DOCUMENTO DE PLENA PRUEBA
    MÉDICO-LEGAL» (N08-1, N24-1) no es de ninguna norma.
  - El revisor de citas acierta. Con este modelo, una orden en el prompt no
    alcanza.
- **De los 42 NO LISTO, 32 son por esas citas** (algunos, además, por otra
  cosa). Los otros 10:
  - 3 sin entidad (N26, a propósito);
  - 2 que dicen lo que contiene un documento que no se adjuntó;
  - 2 que no contestan lo objetado;
  - 1 de tarifa sin la cuenta;
  - 1 de régimen propio;
  - 1 que contradice el contrato cargado.
- **4 escritos con un defecto que el motor no frenó:**
  - N23-3 dice que la historia clínica y la epicrisis «obran en el
    expediente», y el expediente está vacío. Además deja en el escrito
    «CONTRATO … (VENCIDO) Y CON TARIFA NO DETERMINADA», que es la ficha del
    motor.
  - N10-2 pide «revisión y conciliación» y no el levantamiento.
  - N01-1 no nombra la cánula.
  - N15-2 no dice que la norma no contempla el límite de 30.

**Por qué no se corregía solo:**
- El motor ya tenía un reintento (R-CEREBRO #1). Cuando la primera respuesta
  trae un defecto grave, le devuelve el escrito a la IA una vez, con la lista
  de qué corregir, y se queda con el que tenga menos defectos.
- Pero ese reintento no miraba la revisión de citas.
- El Quality Gate sí vuelve a pedir el escrito por citas, pero:
  - está apagado;
  - repite el mismo prompt sin decir qué estuvo mal;
  - puede pasar a Anthropic, que es de pago.

**Decisión de Yesid, 08-10: «segundo intento con la lista».**
- Lo grave que encuentra el revisor de citas en lo que escribió la IA va ahora
  al mismo reintento:
  - las citas inventadas, con su texto;
  - las afirmaciones sobre un documento que la IA no recibió;
  - las atribuciones falsas.
- **A la IA se le dice qué hacer:**
  - que quite esa cita y no repita ese texto, ni entre comillas ni sin ellas;
  - que, si necesita la norma, la nombre y diga con sus palabras solo lo que
    de verdad dispone;
  - que entre comillas va solo lo del bloque de normativa literal o el de
    cláusulas literales.
- Si vuelve a inventar, el escrito queda NO LISTO como antes. El motor no
  vuelve paráfrasis la cita falsa (decisión del 07-10).
- Se le pide una sola vez. Un escrito sin nada grave no gasta reintento.
- Usa lo mismo que la revisión final: la evidencia que la IA tuvo a la vista,
  los soportes que de verdad recibió y las cláusulas cargadas de la entidad.
  Sin la fecha del servicio, la norma derogada queda como aviso y no gasta un
  reintento.
- No es una red nueva: no reescribe texto. Es un defecto más en el reintento
  que ya existía.

**Comprobado:**
- 9 pruebas nuevas en
  `tests/test_services/test_el_reintento_quita_las_citas_inventadas.py`, con
  la glosa N03 de la batería:
  - 7 fallan con el código de antes;
  - las otras 2 son de control: un escrito sin citas no gasta reintento, y una
    cláusula que sí está en la base tampoco.
- Con los 63 escritos de la IA de la batería del D7:
  - los 32 que tuvieron hallazgo grave habrían disparado el segundo intento;
  - otros 4 citan cláusulas del contrato que en este equipo no están cargadas
    (N11 y N12). En el PC, con la base de contratos, no lo dispararían, igual
    que no los marcó la revisión final.
- **Lo que no se puede comprobar sin la IA de verdad:**
  - si la IA, con la lista, de verdad quita las citas;
  - cuántos NO LISTO quedan.

  Hay que repetir la batería en el PC.

**Costo:** una llamada más en los escritos con algo grave. En la batería del
D7 fueron 32 de 63. Con Groq es gratis; la batería tarda unos 10 a 15
minutos más.

#### PENDIENTE

- **Yesid:** correr la batería en el PC cuando el autodespliegue baje este
  cambio, en sesión normal: `cd C:\motor-glosas\repo` y luego
  `.\tools\PROBAR_IA_NUEVA.cmd`.
  - No hace falta `--corrida`: el código cambió y la corrida va aparte sola.
  - Mandar el Excel.
- **Los 4 escritos con un defecto que el motor no frenó (N23-3 primero):**
  - el freno de «obra en el expediente» con el expediente vacío;
  - la ficha del contrato que se cuela en el escrito («(VENCIDO)», «TARIFA NO
    DETERMINADA»).

#### LO QUE SIGUE

- Con el Excel nuevo:
  - contar cuántas citas inventadas sobreviven al segundo intento;
  - contar cuántos NO LISTO quedan (hoy son 42; la meta es unos 10).
- Si el segundo intento no alcanza, el incremento 2: el motor escribe las
  normas desde su base y la IA no pone comillas.

#### CHANGELOG

- `app/services/validador_dictamen.py`: `defectos_de_la_revision_de_citas`
  (nuevo). Convierte los hallazgos graves del revisor de citas en defectos del
  reintento, con instrucciones para la IA.
- `app/services/glosa_service.py` (R-CEREBRO #1):
  - la primera respuesta suma los defectos de la revisión de citas;
  - la del reintento también, para comparar con lo mismo;
  - los soportes recibidos salen de `documentos_a_la_vista(user_prompt)`.
- `tests/test_services/test_el_reintento_quita_las_citas_inventadas.py`
  (nuevo, 9 pruebas).
