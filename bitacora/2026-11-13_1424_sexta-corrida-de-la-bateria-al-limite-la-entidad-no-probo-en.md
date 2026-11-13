### Sexta corrida de la batería «al límite»: «la entidad no probó», ahora en boca de una norma (13-11)

**Qué pasó.** Yesid corrió en el PC los mismos 16 casos, ya con los PR #1152 y
#1154 (código ee341dc0, `BATERIA_IA_limite_b5_ee341dc0.xlsx`, 13:50). Fue la
primera corrida con el encabezado de Groq que, en el cobro doble y las
cantidades, ya no pide «2-3 razones técnicas». Todo lo escribió Groq; la IA de
pago estuvo apagada.

**Cómo salió** (los 15 casos de cobro doble y de cantidades):
- recomendación REVISAR en los 15;
- 13 traen la fórmula, los 13 con la oración dictada tal cual (L009 y L011 no, y
  los dos quedaron NO LISTO);
- NO LISTO 6: L003, L009, L010, L011, L087 y L089;
- LISTO y mal 7: L001, L002, L004, L006, L008, L086 y L088;
- LISTO y bien 2: L005 y L007.
- El L099, que no es de este grupo, también salió LISTO y mal.

**El encabezado nuevo no bastó.** La IA dejó de poner «la entidad no probó» en el
segundo párrafo, pero lo metió en el de las normas, puesto en boca de una
resolución: «…LA RESOLUCIÓN 2284/2023… REQUIERE QUE LA ENTIDAD DEMUESTRE LA
INEXISTENCIA DE SOPORTES…, SE RECHAZA LA IMPOSICIÓN DE LA DEDUCCIÓN PORFALTA DE
PRUEBA» (L006). Y el L002 copió el nombre de la instrucción: «…CONFORME A LA
REGLA DE ESTE CASO, EL HOSPITAL VERIFICARÁ…».

**Lo que se arregló (es del motor):**
- **Tres formas de negar que los frenos de MG-01 no veían:** «NO CONFIGURA
  AUTOMÁTICAMENTE DUPLICIDAD» (L001), «SE RECHAZA LA IMPOSICIÓN DE LA DEDUCCIÓN
  PORFALTA DE PRUEBA» (L006) y «LA DIFERENCIA RECLAMADA NO SE ENCUENTRA
  SUSTENTADA» (L008).
- **Cinco formas de afirmar soportes que nadie vio (MG-02):** «CUMPLIÓ CON LOS
  REQUISITOS DE DOCUMENTACIÓN» (L002), «CUENTA CON LA DOCUMENTACIÓN REQUERIDA»
  (L086), «FUE REALIZADO Y FIRMADO POR EL RADIOLOGO… SE ENCUENTRA DISPONIBLE»
  (L087), «…LOS CUALES HAN SIDO PRESENTADOS EN EL EXPEDIENTE» (L088) y «CUENTA
  CON INTERPRETACIÓN… HAN SIDO GENERADOS» (L099).
- **El nombre de la instrucción copiado al escrito** («REGLA DE ESTE CASO» y
  parecidos) pide un segundo intento. No deja el escrito NO LISTO.
- **El revisor de citas lee «LA LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE
  QUE…»** (L001: es lo que alegaba la entidad en la glosa, tomado como fundamento
  del hospital). Con el «EL» delante del artículo no lo revisaba.

**Medido contra los 809 escritos guardados** (las seis corridas de esta batería y
las tandas de la masiva):
- los frenos nuevos marcan 14 escritos, todos con el defecto: los 8 de esta
  corrida y 6 de corridas viejas;
- de esos 6, cinco habían salido LISTO: L026, L033, L073 y L098 de la primera
  corrida al límite, y M282 de la tanda 3 de la masiva. Todos dicen, sin ningún
  soporte a la vista, que la documentación «cumple los requisitos», «ha sido
  generada» o «se encuentra disponible»;
- el revisor de citas cambia en uno solo: el L001 de esta corrida;
- el nombre de la instrucción sale una sola vez: el L002 de esta corrida.

Con los arreglos, a siete de los ocho que salieron LISTO y mal el motor les
habría pedido un segundo intento, y si la IA insistía, NO LISTO. Queda el L004.

#### PENDIENTE

- **Correr otra vez los 16 casos en el PC**, cuando este PR esté fusionado
  (sesión normal, sin administrador; de 8 a 15 minutos; no gasta en IA de pago):
  `cd C:\motor-glosas\repo` y luego
  `.\tools\PROBAR_IA_LIMITE.cmd --casos L001-L011,L086-L089,L099 --vueltas 1 --corrida limite`.
- **P-212 (Yesid):** en el cobro doble y en las cantidades, ¿el escrito lo arma
  el motor entero, sin párrafo de normas de la IA? En seis corridas, cada forma
  de «la entidad no probó» que se frena vuelve con otras palabras y en otro
  párrafo. El ejemplo con el L006 está en el registro.
- **Sin freno, a propósito:** «SE REAFIRMA QUE EL CARGO ES LEGÍTIMO Y NO EXISTE
  MOTIVO DE GLOSA» (L004). En los 180 escritos guardados de estos casos sale
  cuatro veces, y una no niega («…PARA CONFIRMAR LA LEGITIMIDAD DEL CARGO»,
  M181). Lo resuelve P-212.
- **Un defecto del motor, sin arreglar:** cuando la IA cita el artículo 177 de
  la Ley 100 antes de nombrarlo, la red que lo cambia por «EL RÉGIMEN TARIFARIO Y
  CONTRACTUAL APLICABLE (PACTA SUNT SERVANDA…)» cambia el nombre y deja la cita
  sola. Sale en 7 de los 809 escritos, siempre en una sección de tarifa. Es de
  arreglar sin agregar una red (se corrige la que ya está).
- Siguen sin respuesta P-186, P-202 y P-206.

#### LO QUE SIGUE

Leer el Excel de la séptima corrida. Si la IA vuelve a decir «la entidad no
probó» con otras palabras, eso apoya P-212 más que otro freno.

#### CHANGELOG

- `app/services/glosa_service.py`: `_RE_NIEGA_DUPLICIDAD` admite un adverbio
  terminado en «-MENTE» detrás de «NO (SE) CONFIGURA / NO EXISTE / NO HAY…» (no
  detrás de «SIN»), y «NO SE ENCUENTRA PROBADA»; `_RE_NIEGA_LA_DIFERENCIA`, en
  `niega_al_final`, «NO SE ENCUENTRA(N) SUSTENTADA(S)…», y en `rechazo`, lo
  rechazado puede ser la imposición, la deducción, el descuento o el ajuste,
  con «EL» delante y con el «POR» pegado a la palabra siguiente.
- `app/services/few_shot_gold.py`: `_RE_AFIRMA_QUE_EL_DOCUMENTO_ESTA` con
  «CUENTA CON (LA) INTERPRETACIÓN», «CUENTA CON LA DOCUMENTACIÓN
  REQUERIDA/COMPLETA/…», «HA(N) SIDO PRESENTADO(S)… EN EL EXPEDIENTE»,
  «SOPORTES… HAN SIDO GENERADOS», «FUE REALIZADO Y FIRMADO POR», «…SE ENCUENTRA
  DISPONIBLE» (sin «NO», «SIN», «NI» ni «SI» en medio) y «CUMPLIÓ CON LOS
  REQUISITOS DE DOCUMENTACIÓN».
- `app/services/validador_dictamen.py`: `_FRASES_FUGA_DEL_PROMPT_DEL_CASO` y la
  regla `fuga_prompt_del_caso` (pide segundo intento; no bloquea).
- `app/services/citation_verifier.py`: `PAT_ATRIBUCION_NORMA_ART_PEGADO` admite
  «EL» delante del artículo, y no se le atribuye a la norma un artículo «DE(L)»
  otra norma.
- Pruebas: `tests/test_services/test_la_sexta_corrida_de_la_bateria_al_limite.py`
  (70) y los escritos tal cual, `escritos_de_la_bateria_al_limite_6.py` (casos
  inventados, sin pacientes).
- Docs: `docs/BATERIA_PRUEBA_IA_LIMITE.md` (la sexta corrida),
  `docs/DECISIONES_DEL_AUDITOR.md` (notas en MG-01, MG-02 y P-132; P-212 nueva).
