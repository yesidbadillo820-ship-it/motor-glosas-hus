### Séptima corrida de la batería «al límite»: la red del artículo 177 dañaba los escritos de tarifa (13-11)

**Qué pasó.** Yesid corrió en el PC los mismos 16 casos, ya con el PR #1159 (código
4f7fa249, `BATERIA_IA_limite_b5_4f7fa249.xlsx`, 15:03). Todo lo escribió Groq; la IA
de pago estuvo apagada.

**Cómo salió** (los 15 casos de cobro doble y de cantidades):
- recomendación REVISAR en los 15, y los 15 traen la fórmula;
- NO LISTO 3: L003, L009 y L010;
- LISTO y mal por lo que escribió la IA 5: L002, L005, L011, L086 y L087;
- LISTO con un daño que le hizo el motor, y nada más 2: L088 y L089;
- LISTO y dudoso 2: L001 y L007;
- LISTO y bien 3: L004, L006 y L008.
- El L099, que no es de este grupo, salió LISTO y mal: «EL PRESTADOR DISPONE DE LA
  LECTURA DEL ESTUDIO FIRMANDA POR EL RADIOLOGO».

«La entidad no probó» bajó: de 15, lo dijeron tres (L002, L003 y L005), y el freno
vio el del L003.

**La falla más grande fue del motor.** En 5 de los 16 escritos, todos en la sección
de tarifa, la regla que cambia el artículo 177 de la Ley 100 dejó el papel dañado:
«…ESA DIFERENCIA., Y DE ACUERDO CON EL CÓDIGO CIVIL…», «EN VIRTUD DE LA EL RÉGIMEN
TARIFARIO…», la cita de la Ley 100 sola, como si fuera del régimen tarifario. En los
825 escritos guardados hay 23 así. La causa: a la glosa de tarifa el motor le
entregaba el texto del artículo 177 (la definición de qué es una EPS); la IA lo
citaba y el propio motor, que en una glosa de tarifa lo quita, lo cambiaba a medias.

**Lo que se arregló (es del motor):**
- **La glosa de tarifa ya no recibe el artículo 177**, como la de facturación desde
  el 14-10. El aviso de aseguradora sin contrato tampoco le ordena citarlo cuando el
  motor lo va a quitar (así salió el M071 de la masiva, del Dispensario).
- **La regla cambia la referencia junto con su cita**, con el artículo que pide lo de
  delante, y la oración sigue entera. Se probó con las cinco formas del Excel, y
  con la de la masiva entre paréntesis.
- **Tres frenos más:** «NO HA SIDO DEMOSTRADO COMO DUPLICADO» (L002), «DISPONE DE LA
  LECTURA» (L099) y «HA CUMPLIDO CON LA OBLIGACIÓN DE PRESENTAR LOS DOCUMENTOS»
  (L086). En los 825 escritos solo marcan esos tres.
- **El contrato sin la fecha del servicio:** «EL CONTRATO ESTABLECE LA APLICACIÓN DE LA
  TARIFA INSTITUCIONAL PARA EL CUPS 883210» (L011). En los 825 solo cambia ese.
- **Una errata:** «GLÓSAS» (L001; antes M142).

#### PENDIENTE

- **Correr otra vez los 16 casos en el PC** cuando el PR esté fusionado (sesión
  normal, sin administrador; de 8 a 15 minutos; no gasta en IA de pago). Lo primero
  que hay que mirar es que las secciones de tarifa ya no traigan el artículo 177.
- **P-212 (Yesid):** la carga en boca de una norma (L005: «…REAFIRMANDO QUE LA ENTIDAD
  DEBE FUNDAR SU RECLAMO EN PRUEBAS CONCRETAS») la sigue escribiendo la IA. Si el
  motor arma entero el escrito del cobro doble y de las cantidades, eso desaparece.
- **El soporte exigible llamado de más en una sección que no es la principal** (L087:
  «…EXCEDE LOS REQUISITOS LEGALMENTE ESTABLECIDOS»): ese freno solo mira la causal
  principal. Es de arreglar en el motor (la sección de soportes de una glosa de
  varias causales).
- Sin freno, a propósito: «EL INFORME DEL RADÓLOGO PUEDE SER ENTREGADO A SOLICITUD»
  (L088), que se parece a ofrecerlo.
- Siguen sin respuesta P-186, P-202, P-206 y P-212.

#### LO QUE SIGUE

Leer el Excel de la octava corrida. Si las secciones de tarifa salen limpias, la red
del artículo 177 quedó resuelta; lo que siga mal en el cobro doble y las cantidades
va a P-212.

#### CHANGELOG

- `app/services/normativa_completa.py`: la lista de normas de la causal TA ya no trae
  la Ley 100.
- `app/services/glosa_service.py`:
  - `_neutralizar_art_177_relleno`: la referencia al art. 177 con su cita (antes o
    después, entre paréntesis o no) o con «, QUE <verbo> … ENTIDADES PROMOTORAS…» se
    cambia junta por el régimen, con «DEL/AL/EL» según lo de delante;
  - la oración se quita entera solo si la cita es la del 177;
  - la referencia sola, con su artículo («CONFORME AL RÉGIMEN…»);
  - el aviso de aseguradora sin contrato ordena el art. 177 solo si la red no lo
    quita (`_el_177_se_queda`, como el aviso con contrato desde R-08);
  - `_RE_NIEGA_DUPLICIDAD` con «NO HA SIDO DEMOSTRADO COMO DUPLICADO / REPETIDO / DOBLE
    COBRO».
- `app/services/few_shot_gold.py`: `_DOC_ENTERO_DEL_CASO` con la lectura y la
  interpretación; «CUMPLIDO CON LA OBLIGACIÓN / EL DEBER DE PRESENTAR LOS DOCUMENTOS».
- `app/services/contrato_sin_fecha.py`: «EL CONTRATO ESTABLECE LA APLICACIÓN DE LA
  TARIFA».
- `app/services/palabras_mal_escritas.py`: «GLÓSAS».
- Pruebas: `tests/test_services/test_la_septima_corrida_de_la_bateria_al_limite.py`
  (53; con el código de antes fallan 27) y los escritos tal cual,
  `escritos_de_la_bateria_al_limite_7.py` (casos inventados, sin pacientes). Se
  ajustaron dos pruebas viejas: la de control de la lista TA
  (`test_bateria_b5dd_citas.py`) y la ventana de `test_arl_no_es_eps.py`.
- Docs: `docs/BATERIA_PRUEBA_IA_LIMITE.md` (la séptima corrida),
  `docs/DECISIONES_DEL_AUDITOR.md` (notas en MG-01, MG-02, MG-12 y P-68).
