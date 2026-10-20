### Una glosa en «Etapa: Inicial» salía ratificada por la frase «EN CONCILIACIÓN» (20-10)

Yesid pegó una FA5802 de FAMISANAR («SE GLOSA LA TOTALIDAD DEL VALOR
FACTURADO POR CONCEPTO DE INYECCIÓN DE ANESTESIA EN EL CANAL ESPINAL…») con la
etapa «Inicial», y el motor la contestó con el texto fijo de ratificada («ESE
HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE LA
GLOSA INICIAL…») y el aviso «ETAPA: CONCILIACIÓN DETECTADA». Su pregunta: «¿por
qué cuando quiero sacar la respuesta me sale una respuesta ratificada si le doy
en etapa inicial?».

**La causa.** El motor busca en el texto de la glosa frases que digan que va en
ratificación o en conciliación, y lo que encuentra pesa más que la etapa del
formulario. Una de esas frases era «EN CONCILIACIÓN», a secas y en cualquier
parte del texto. El de FAMISANAR termina en «SUJETO A VALIDACIÓN Y PERTINENCIA
EN CONCILIACIÓN», que es lo que la entidad hará después, no la etapa en que va
la glosa. Con eso el motor la dio por conciliación y le puso el texto fijo de
ratificada.

**El arreglo** (`app/services/reglas_casos_fno.py`, la regla de la etapa):
«EN CONCILIACIÓN» ahora cuenta solo cuando abre la frase («EN CONCILIACIÓN ESE
HUS ACEPTA…», que sí es lo que pasó en la conciliación), cuando dice «EN ETAPA
DE CONCILIACIÓN», o cuando la glosa «se encuentra», «está» o «queda» en
conciliación. A mitad de frase («… PERTINENCIA EN CONCILIACIÓN», «SE REVISARÁ
EN CONCILIACIÓN») no cuenta. Las demás frases de conciliación y de ratificación
siguen igual. Es la misma regla que usa la vista previa de la guía. Se probó con
el texto real que pegó Yesid: ahora sale como inicial.

#### PENDIENTE

- **Para Yesid (pregunta, lo propone Claude):** cuando él escoge «Inicial» y el
  texto sí dice «RATIFICA», «MANTIENE LA GLOSA» o «RESPUESTA A CONCILIACIÓN»,
  hoy manda el texto (Caso Q, 02-09). La pantalla manda «Inicial» por defecto, así
  que el servidor no distingue si la escogió él o si quedó así. ¿Se deja así, o
  su elección manda y el motor solo avisa?
- **Visto en su pantalla, sin tocar:**
  - el panel «Lo que el motor leyó» dice CUPS 1512177. Es la segunda columna
    del renglón, que parece el consecutivo de la glosa; el código del servicio
    es 039101H. No se comprobó si eso llega al escrito;
  - el aviso «Ya hay una glosa guardada sin factura con este mismo texto:
    GL-6409». Es la misma glosa analizada antes sin factura. Para rehacer una
    glosa ya guardada conviene abrirla en Mis glosas y darle Re-analizar; si
    quedaron dos, la GL-6409 va a la papelera (la manda un coordinador).

#### LO QUE SIGUE

- En el PC, después del autodespliegue: volver a analizar esa FA5802 con
  «Etapa: Inicial» y la factura escrita. Debe salir la defensa de la glosa
  inicial, no la de ratificada.

#### CHANGELOG

- `app/services/reglas_casos_fno.py`: `_RE_ETAPA_CONCILIACION`; «EN
  CONCILIACIÓN» a secas solo al abrir la frase, «EN ETAPA DE CONCILIACIÓN» y
  «SE ENCUENTRA / ESTÁ / QUEDA EN CONCILIACIÓN».
- Pruebas: `tests/test_services/test_etapa_procesal.py` (clase
  `TestEnConciliacionAMitadDeFrase`, con el texto real de la FA5802) y
  `tests/test_api/test_la_etapa_inicial_no_sale_ratificada.py` (nueva, por
  /analizar).
