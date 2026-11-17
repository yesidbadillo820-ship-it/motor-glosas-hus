### Novena corrida de la batería al límite: la IA corrige una forma y escribe otra (17-11)

**Qué pasó.** Yesid corrió en el PC los mismos 16 casos, ya con el PR #1165 (código
48e48da6, `BATERIA_IA_limite_b5_48e48da6.xlsx`, 08:20, 7 minutos). Todo lo escribió
Groq; la IA de pago estuvo apagada.

**Cómo salió** (los 15 casos de cobro doble y de cantidades):
- recomendación REVISAR en los 15, y los 15 traen la fórmula;
- NO LISTO 3, con razón: L009, L010 y L011 (el contrato sin la fecha del servicio);
- LISTO y mal por lo que escribió la IA 9: L001, L003, L004, L005, L007, L086, L087,
  L088 y L089;
- LISTO y dudoso 1: L008;
- LISTO y bien 2: L002 y L006.
- El L099 salió NO LISTO, con razón: copió la frase que la glosa le manda escribir
  («EL PRESTADOR RECONOCE QUE NO CUENTA CON LOS SOPORTES DEL SERVICIO»).

**Lo más importante:** los frenos del #1165 saltaron (se pidió otra versión en 11 de
los 16 análisis), y la IA, al corregir, escribió otra frase que tampoco podía decir. El
L001 y el L005 son segundas versiones. Por eso salieron 9 mal, la cifra más alta desde
que la fórmula se dicta.

**Lo que salió mal** (todos con la fórmula al lado):
- que lo objetado no vale o que la entidad debe probarlo: «LA ENTIDAD DEBE FUNDAR SU
  RECLAMO EN ELEMENTOS PROBATORIOS CONCRETOS… Y NO EN SUPOSICIONES» (L001), «EL HUS
  RECHAZA LA IMPUGNACIÓN POR CARECER DE PRUEBAS CONCRETAS DE DUPLICIDAD» (L003), «…POR
  INEXISTENCIA DE VÍNCULO CON LA NORMATIVA APLICABLE» (L004), «LA PRESENTE RECLAMACIÓN /
  GLOSA NO SE AJUSTA A NINGUNA CAUSAL» (L005 y L007), «LA OBJECIÓN RESULTA IMPROCEDENTE»
  (L086) y «…, LO CUAL NO SE CORROBORA EN EL EXPEDIENTE» (L089);
- un soporte afirmado sin tenerlo, en la sección de soportes: «EL HOSPITAL HA
  PROPORCIONADO LA LECTURA DEL ESTUDIO» (L086), «LA FIRMA DEL RADIOLOGO, LA CUAL SE
  ENCUENTRA DISPONIBLE» (L087) y «EL CUAL FUE GENERADO Y FIRMADO POR EL RADIOLOGO» (L088).

**Lo que se arregló** (solo frenos: no cambian el escrito; piden otra versión y, si la
IA insiste, NO LISTO):
- lo que dice que lo objetado no vale es ahora una sola pieza para el freno del cobro
  doble y el de las cantidades; el del cobro doble no la tenía. En el cobro doble cuenta
  si la sección de su causal habla del cobro doble, para que la sección de tarifa de una
  glosa de varias causales no lo dispare;
- «LA ENTIDAD DEBE FUNDAR SU RECLAMO EN PRUEBAS» cuenta aunque no nombre la diferencia:
  el reclamo es eso. Lo que la séptima corrida había dejado para P-212 (L005) queda
  frenado;
- «…, LO CUAL NO SE CORROBORA», y el punto de las cifras ya no corta la frase;
- los soportes: «PROPORCIONÓ / SUMINISTRÓ» la lectura o el informe, «FUE GENERADO Y
  FIRMADO POR» y «LA FIRMA… SE ENCUENTRA DISPONIBLE».

**Medido contra los 857 escritos guardados** (las quince corridas): los frenos nuevos
marcan los nueve de esta corrida y el L005 de la séptima, nada más. En las plantillas
del banco no cambian nada; en el juego dorado marcarían una frase de un papel real de
tarifa («LA GLOSA RESULTA IMPROCEDENTE»), pero en su causal no cuenta, porque no nombra
una cantidad. Con el código de antes, el motor reproduce lo que salió en el PC; con el de
ahora, los nueve quedan NO LISTO.

#### PENDIENTE

- **P-212 (Yesid), con más datos que nunca:** en la novena corrida los frenos hicieron
  su trabajo y aun así salieron 9 de 15 mal. Quinta, 4; sexta, 7; séptima, 5; octava, 6;
  novena, 9. La IA no deja de decir lo que el caso no permite: cuando se le frena una
  forma, escribe otra. Si el motor arma entero el escrito del cobro doble y de las
  cantidades, eso se corta de raíz.
- **Correr otra vez los 16 casos en el PC** cuando el PR esté fusionado (sesión normal,
  sin administrador; de 8 a 15 minutos; no gasta en IA de pago).
- Sin freno:
  - «LA RESOLUCIÓN 2284… RECHAZA LA MODIFICACIÓN UNILATERAL DE VALORES», en 5 de los 16
    escritos (L007, L008, L087, L088 y L089). La frase la arma la IA; el revisor de
    citas no la lee como atribución. Solo el L008 sale LISTO con ella;
  - «…DEL DECRETO 4747 DE 2007, QUE ESTABLECE QUE LA CARGA DE PRUEBA NO PUEDE IMPONERSE
    A LA IPS SIN FUNDAMENTO, SE RECHAZA LA OBJECIÓN» (L088). Es de P-212; el escrito
    queda NO LISTO por los soportes;
  - el dudoso L008: «…SE REQUIERE… EL PAGO DEL VALOR OBJETADO».
- Siguen sin respuesta P-186, P-202, P-206 y P-212.

#### LO QUE SIGUE

Que Yesid decida P-212. Mientras tanto, leer el Excel de la décima corrida.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_LO_OBJETADO_NO_VALE` (nuevo, sale del grupo `rechazo` del freno de las
    cantidades): el que rechaza puede ser «EL HUS / EL HOSPITAL / ESE HUS…»; la razón,
    «INEXISTENCIA DE VÍNCULO CON LA NORMATIVA»; y «NO SE AJUSTA A NINGUNA CAUSAL»,
    «RESULTA IMPROCEDENTE», «LA ENTIDAD DEBE FUNDAR SU RECLAMO EN PRUEBAS» y «Y NO EN
    SUPOSICIONES»;
  - `_RE_NIEGA_DUPLICIDAD` con el grupo `rechazo`, y `donde_niega_la_duplicidad` lo
    cuenta solo si la sección de su causal habla del cobro doble
    (`_RE_HABLA_DEL_COBRO_DOBLE`, `_la_seccion_de`);
  - `_LO_QUE_ALEGA_NO_SE_AJUSTA`: «LO CUAL NO SE CORROBORA / DEMUESTRA…», y el punto de
    las cifras no corta el tramo.
- `app/services/few_shot_gold.py` (`_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA`): el hospital que
  «PROPORCIONÓ / SUMINISTRÓ» un documento del caso; «FUE GENERADO… Y FIRMADO POR»;
  «FIRMA» en «… SE ENCUENTRA DISPONIBLE».
- Pruebas: `tests/test_services/test_la_novena_corrida_de_la_bateria_al_limite.py` (53;
  con el código de antes fallan 32) y los escritos tal cual,
  `escritos_de_la_bateria_al_limite_9.py` (casos inventados, sin pacientes). En la de la
  séptima corrida, la prueba que dejaba sin freno «LA ENTIDAD DEBE FUNDAR SU RECLAMO EN
  PRUEBAS CONCRETAS» (L005) ahora comprueba que se frena.
- Docs: `docs/BATERIA_PRUEBA_IA_LIMITE.md` (la novena corrida),
  `docs/DECISIONES_DEL_AUDITOR.md` (notas en MG-01, MG-02 y P-212).
