### Octava corrida de la batería al límite: el 177 ya no sale; la IA negó con palabras nuevas (13-11)

**Qué pasó.** Yesid corrió en el PC los mismos 16 casos, ya con el PR #1163 (código
62486ea4, `BATERIA_IA_limite_b5_62486ea4.xlsx`, 16:32, 8 minutos). Todo lo escribió
Groq; la IA de pago estuvo apagada.

**El art. 177 ya no sale.** Ninguno de los 16 escritos lo trae. En la séptima corrida
la regla que lo quita dejaba el papel dañado en 5 de 16; lo arreglado en el #1163
quedó probado con una corrida de verdad.

**Cómo salió** (los 15 casos de cobro doble y de cantidades):
- recomendación REVISAR en los 15; 14 traen la fórmula (falta en el L011);
- NO LISTO 5: L002, L009, L010, L011 y L089, los cinco con razón;
- LISTO y mal por lo que escribió la IA 6: L003, L005, L006, L008, L087 y L088;
- LISTO con un daño del motor: ninguno (en la séptima fueron 2);
- LISTO y dudoso 3: L001, L004 y L086;
- LISTO y bien 1: L007.
- El L099, que no es de este grupo, salió LISTO y mal: «…DADO QUE EL PRESTADOR HA
  CUMPLIDO CON LA DOCUMENTACIÓN REQUERIDA», sin ningún soporte a la vista.

**Lo que salió mal lo escribió la IA, con palabras que los frenos no conocían:**
- la carga a la entidad y «la reclamación sin fundamento», con la fórmula al lado:
  «CORRESPONDE A LA ENTIDAD PAGADORA PRUEBA DE DOS ATENCIONES INDEPENDIENTES» (L003),
  «LA PRESENTE RECLAMACIÓN NO CUMPLE CON LOS REQUISITOS LEGALMENTE ESTABLECIDOS»
  (L005), «…SUPUESTAS DIFERENCIAS NO COMPROBADAS» (L006) y «LA PETICIÓN DE LA EPS NO
  PRESENTA FUNDAMENTO LEGAL ADICIONAL» (L008);
- un soporte afirmado sin tenerlo: «SE CUENTA CON LA FIRMA DEL RADIOLOGO» (L087), «HA
  CUMPLIDO CON LA FACTURACIÓN ELECTRÓNICA Y LOS REQUISITOS DE LOS SOPORTES» (L088) y
  «SU INFORME FUE GENERADO CONFORME A LOS REQUISITOS TÉCNICOS» (L089, que ya había
  salido NO LISTO por una cita).

**Lo que se arregló** (solo frenos: no cambian el escrito; piden otra versión y, si la
IA insiste, NO LISTO):
- el cobro doble y las cantidades: las cuatro formas de arriba, y sus parientes
  («LE INCUMBE A LA ENTIDAD LA PRUEBA DE LA DUPLICIDAD», «LA GLOSA CARECE DE
  FUNDAMENTO», «LA SUPUESTA DUPLICIDAD NO PROBADA»). «SOSTENIENDO UNA DIFERENCIA NO
  SOPORTADA» (L008) repite la glosa y no cuenta;
- los soportes: las tres formas de arriba y la del L099. El informe de la auditoría no
  cuenta;
- una errata: «SE COMPROBEN» (L086; antes en la primera corrida).

**Medido contra los 841 escritos guardados** (las catorce corridas): los frenos nuevos
marcan los siete que salieron LISTO y mal en esta corrida, el L089 y dos más de la
primera corrida que también estaban mal (L003 y L088). Nada más. En las 24 plantillas
del banco y en el juego dorado no cambian nada que llegue a un escrito. Con el código
de antes, el motor reproduce exactamente lo que salió en el PC (los mismos cinco NO
LISTO); con el de ahora quedan NO LISTO además los siete.

#### PENDIENTE

- **Correr otra vez los 16 casos en el PC** cuando el PR esté fusionado (sesión normal,
  sin administrador; de 8 a 15 minutos; no gasta en IA de pago). Lo que hay que mirar:
  que los siete de esta vez salgan con segundo intento o NO LISTO.
- **P-212 (Yesid):** de la segunda a la octava, cada corrida trajo al menos una forma
  nueva de negar o de pasarle la carga a la entidad, y los frenos solo alcanzan las que
  ya se vieron. Si el motor arma entero el escrito del cobro doble y de las cantidades,
  eso desaparece.
- Sin freno, a propósito:
  - «LA RESOLUCIÓN 2284… TIPIFICA LA CAUSAL FA0801 COMO VÁLIDA SOLO CUANDO SE
    COMPROBEN DISCREPANCIAS REALES» (L086): la carga en boca de la norma, que no dice
    eso. Salió también en la primera corrida y en la masiva (M007). Es de P-212;
  - «EN AUSENCIA DE SOPORTES A LA VISTA…» (L004): palabras de las instrucciones que se
    le dan a la IA. No niega ni afirma nada.
- **El art. 67 de la Ley 100** (L088, sección de soportes: «…QUE GARANTIZA LA
  COBERTURA DE LOS SERVICIOS DE DIAGNÓSTICO SIN REQUERIR AUTORIZACIÓN PREVIA»): ese
  artículo está en el libro de pensiones, y la revisión de citas no tiene su texto. Aquí
  el escrito quedó NO LISTO por los soportes.
- **La fórmula que falta en el L011:** se le pide a la IA una vez, pero no frena (lo
  que frena es negar sin el registro, MG-01).
- Siguen sin respuesta P-186, P-202, P-206 y P-212.

#### LO QUE SIGUE

Leer el Excel de la novena corrida. Si los siete de esta vez salen frenados y aparece
otra forma nueva, es un dato más para P-212.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_LE_CARGA_LA_PRUEBA_A_QUIEN_GLOSA`: «CORRESPONDE / INCUMBE / COMPETE A LA ENTIDAD
    (LA) PRUEBA / DEMOSTRAR / ACREDITAR…» (cuenta solo si la oración habla del tema);
  - `_RE_EL_COBRO_DOBLE_O_LA_CANTIDAD`: «DOS ATENCIONES / PRESTACIONES…» y «ATENCIONES
    INDEPENDIENTES / DISTINTAS…»;
  - `_RE_NIEGA_LA_DIFERENCIA`: «SUPUESTAS DIFERENCIAS NO COMPROBADAS», y en el grupo
    `rechazo` «LA RECLAMACIÓN / PETICIÓN / GLOSA… NO TIENE (NO PRESENTA) FUNDAMENTO,
    NO CUMPLE LOS REQUISITOS LEGALES, CARECE DE FUNDAMENTO»;
  - `_RE_NIEGA_DUPLICIDAD`: «LA SUPUESTA DUPLICIDAD NO PROBADA».
- `app/services/few_shot_gold.py` (`_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA`): «CUENTA CON LA
  FIRMA DEL RADIÓLOGO»; «HA CUMPLIDO CON (…Y) LOS REQUISITOS DE LOS SOPORTES»;
  «CUMPLIÓ CON LA DOCUMENTACIÓN REQUERIDA»; «EL INFORME / LA LECTURA FUE GENERADO,
  EMITIDO…» (sin el de la auditoría).
- `app/services/palabras_mal_escritas.py`: «COMPROBEN».
- Pruebas: `tests/test_services/test_la_octava_corrida_de_la_bateria_al_limite.py`
  (71; con el código de antes fallan 29) y los escritos tal cual,
  `escritos_de_la_bateria_al_limite_8.py` (casos inventados, sin pacientes).
- Docs: `docs/BATERIA_PRUEBA_IA_LIMITE.md` (la octava corrida),
  `docs/DECISIONES_DEL_AUDITOR.md` (notas en MG-01, MG-02 y P-212).
