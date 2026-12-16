### G-73 grupo R lote 5: el art. 57, el 168 a una ARL, las dosis, el banco, el soporte adicional, la glosa citada y el plan del Dispensario (09-12)

Quinto lote del grupo R del informe. Yesid escribió el 09-12-2026: «R: de acuerdo con las
54. Hágalas con su prueba y en PR en borrador». Este lote hace P-173, P-141, P-101, P-56,
P-54, P-66 y P-70, y cierra P-63 y P-67, que no piden obra. Rama
`opencode/g73-grupo-r-lote-5`, PR en borrador contra `motor-glosas`.

**P-173 · El plazo del art. 57 cuando la entidad lo cita mal.** Lo que quedó: «Corregir el
plazo (quince días hábiles), que es lo que dice el artículo». El módulo de soportes decía
«si la glosa está dentro de términos, NO menciones el Art. 57», y otra regla pide rebatir
por su nombre la norma que cite la entidad. En D24 la entidad le atribuía al art. 57
«cinco días calendario» para amenazar con la aceptación tácita. Ahora, si la glosa lo cita
con otro plazo, la IA corrige el plazo con la frase del artículo: el prestador responde
«dentro de los quince (15) días hábiles siguientes a su recepción». Es el texto del
artículo que tiene el motor, verificado contra el normograma de la Supersalud. Sin esa
cita de la entidad, sigue la regla de siempre.

**P-141 · El art. 168 en una urgencia de una ARL.** Lo que quedó: «No se cita en ARL: manda
MG-09, que es la regla de esas entidades». Antes, a una ARL con una urgencia el prompt le
decía «VIENE AL CASO… puedes citarlo», aunque su propio bloque de régimen se lo prohíbe
(caso B06, POSITIVA). Ahora, a la ARL, lo mismo que a los regímenes del art. 279:
- el prompt no le ofrece el art. 168;
- en una urgencia le da el art. 14 de la Ley 1751 de 2015, sin comillas (el motor no tiene
  su texto);
- la red del art. 168 no reescribe el escrito;
- si la IA lo cita igual, hay segundo intento y, si insiste, NO LISTO con su propio letrero:
  «CITA EL ART. 168 DE LA LEY 100 A UNA ARL».

**P-101 · La partición por dosis, solo si la glosa reclama el registro.** Lo que quedó:
«Solo cuando la glosa habla de falta de registro de la administración; las CL las
contestan las médicas (MG-26)». El párrafo fijo de la partición le atribuía a la entidad
«LA AUSENCIA TOTAL DE REGISTRO DE ADMINISTRACIÓN». En una glosa de pertinencia o clínica
que solo dice «POR 14 DOSIS», eso no es cierto. Ahora la partición, y el freno de la duda
que la acompaña, corren solo cuando la glosa habla de registro de administración, kardex,
hoja de administración o «no se evidencia la aplicación». Manda lo que dice la glosa, no
el código: una CL que sí lo reclama se parte. *Lo propuso Claude:* lo del freno de la
duda (sin partición posible, no hay duda que frenar).

**P-56 · El ejemplo de cobertura del banco con la «obligación contractual».** Lo que
quedó: «Apartarlo en ese caso, sin poner otro». La respuesta tipo de la BDUA dice «LA EPS
ESTÁ EN LA OBLIGACIÓN CONTRACTUAL Y LEGAL DE PAGAR». Cuando el BLOQUE 1 dice que el
contrato no aplica a la causal, ya no va, y no entra otra en su lugar. Con eso, una glosa
de cobertura de una EPS no recibe ejemplos del banco (como lo anticipó la pregunta).

**P-54 · El argumento del soporte adicional, solo cuando el motor sabe.** Lo que quedó:
«Darlo solo cuando el motor sabe que el documento no está: es la opción que no inventa».
La frase «LOS SOPORTES EXIGIBLES… NO SIENDO ADMISIBLE EXIGIR DOCUMENTACIÓN ADICIONAL» ahora
va solo si el motor reconoce el documento que pide la entidad y sabe que no figura en la
lista del Anexo 1 (la del servicio o, sin el servicio, ninguna). Sin el documento, sin
reconocerlo o sin saber el servicio (N21), no va. El recuadro del anexo, que le pone la
lista delante a la IA y le dice «si no figura arriba, es un soporte adicional», no cambió:
con él se sigue defendiendo la microguía de la factura de compra (glosa #2694).

**P-66 · Citar la glosa entre comillas.** Lo que quedó: «Que la glosa cuente como lo que
el motor le entrega a la IA (MG-08): citarla tal cual no es inventar». El revisor de citas
ahora recibe el texto de la glosa y lo acepta entre comillas. Pasa en el análisis, el
segundo intento, la autocrítica, «Corregir a mano» y la recalificación del escrito
guardado (con el texto de la glosa que guarda la ficha). Lo que no está en la glosa ni en
las normas sigue siendo cita falsa.

**P-70 · El plan de sanidad, también en el Dispensario.** Lo que quedó: «Aplicarlo también
al Dispensario: el plan es el mismo y el motor no tiene su texto». Como la Policía: la
orden «no tienes el texto de ese plan: no afirmes qué incluye» en el contexto del régimen,
el argumento central de cobertura con su nombre («Dispensario y Fuerzas Militares») y el
freno (segundo intento y NO LISTO). Con esto, los escritos B07-1 y B07-2 de la batería del
05-10 («…ESTÁ INCLUIDO EN EL PLAN DE SERVICIOS DE SANIDAD MILITAR…») ya no salen LISTOS.
La segunda parte de la pregunta (el escrito que se lo atribuye al Decreto 1795) no se
respondió: sigue como estaba.

**P-63 y P-67, sin obra.** P-63 se cierra con las dos cosas del 24-11 (la propuesta y su
aplicación, G-56: se quitó del prompt la orden del «informe de par académico»). P-67 se
queda como estaba: llamar «unilateral» el descuento del contrato sigue NO LISTO.

#### PENDIENTE
- **En el PC:** analizar una glosa de una ARL que hable de urgencias y mirar que el escrito
  use el art. 14 de la Ley 1751 y no el 168; una del Dispensario de cobertura, que no diga
  qué incluye el plan; y una de soportes que copie la glosa entre comillas, que no quede
  NO LISTO por eso. Lo comprobado aquí es lo que recibe la IA y lo que hacen los frenos, no
  lo que escribe.
- **Preguntar a Yesid (P-70, segunda parte):** ¿cuenta también cuando el escrito le
  atribuye al Decreto 1795 lo que incluye el plan?
- *Lo vio Claude de paso:* en una ARL que no es urgencia, la red del art. 168 reescribía la
  cita con «LAS REGLAS GENERALES DEL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD», que es
  justo el sistema que no es el de la ARL. Con P-141 ya no la reescribe: la marca el freno.

#### LO QUE SIGUE
- Los que quedan del grupo R: P-71 (sin la fecha, el párrafo dice que falta la fecha),
  P-121, P-211, P-189, P-55, P-86 y P-120.

#### CHANGELOG
- `app/services/glosa_ia_prompts.py`:
  - la regla del art. 57 del módulo SO (P-173);
  - `dato_del_art_168` con `es_arl` (P-141);
  - `_CLAVES_DEL_PLAN_SIN_SU_TEXTO` con el Dispensario y su argumento central (P-70);
  - el argumento del soporte adicional con `se_sabe_que_no_esta_en_la_lista` (P-54).
- `app/services/glosa_service.py`:
  - `_regimen_sin_el_168`, `_por_que_no_se_cita_el_168` y la ARL en
    `_el_168_a_un_regimen_del_279`, la red, el segundo intento, la autocrítica y el freno
    (P-141);
  - `_la_glosa_habla_del_registro_de_administracion` en la partición y la duda (P-101);
  - `texto_glosa` en las seis revisiones de citas, el segundo intento y la autocrítica
    (P-66).
- `app/services/marcas_de_bloqueo.py`: el letrero «CITA EL ART. 168 DE LA LEY 100 A UNA ARL»
  (P-141).
- `app/services/multi_agente.py`: el agente jurídico de una ARL en urgencia, con el art. 14
  (P-141).
- `app/services/banco_respuestas_hus.py`: «OBLIGACIÓN CONTRACTUAL» en el filtro del contrato
  (P-56).
- `app/services/anexos_soportes.py`: `se_sabe_que_no_esta_en_la_lista` y
  `_figura_en_alguna_lista` (P-54); `clausulas_anti_rebatimiento.py`, solo el docstring.
- `app/services/citation_verifier.py` (`texto_glosa`), `validador_dictamen.py`,
  `escrito_cambiado.py` y `veredicto_guardado.py` (P-66).
- `app/services/contexto_contractual_enriquecido.py`: la orden del plan para todo el
  régimen militar y policial (P-70).
- **Pruebas nuevas:** `test_el_plazo_del_art_57_que_cita_la_entidad.py` (4),
  `test_el_art_168_no_se_cita_a_una_arl.py` (15),
  `test_la_particion_solo_si_falta_el_registro.py` (15),
  `test_el_banco_sin_la_obligacion_contractual.py` (4),
  `test_el_soporte_adicional_solo_si_se_sabe.py` (13) y
  `test_citar_la_glosa_no_es_inventar.py` (5).
- **Pruebas ajustadas a las decisiones** (fijaban lo de antes «mientras Yesid decide»):
  - P-141: `test_la_urgencia_en_los_regimenes_del_279.py`, `..._279_revision.py` y
    `test_bateria_b5dd_citas.py` (la ARL salía de los controles);
  - P-56: `test_bateria_9c39ebc3_prompt_datos.py`,
    `test_los_regimenes_propios_sin_el_plan_de_las_eps.py` y
    `test_la_arl_sin_el_regimen_de_salud.py`;
  - P-54: `test_bateria_9c39ebc3_exigible.py`;
  - P-70: `test_el_plan_de_sanidad_sin_su_texto.py` (los de PP-4);
  - P-66: `test_la_autocritica_no_mete_citas.py`. La primera batería completa salió
    ROJA con una sola falla, de este lote: el espía de la guarda de citas tenía la firma
    vieja y no recibía `texto_glosa`. La autocrítica fallaba con `TypeError`, y la guarda
    se quedaba sin el pedido. Ahora el espía pasa lo que le llegue de más, y la prueba
    mira también que la guarda reciba el texto de la glosa.
