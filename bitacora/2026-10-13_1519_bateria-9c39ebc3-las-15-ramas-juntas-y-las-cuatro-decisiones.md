### Batería 9c39ebc3: las 15 ramas juntas, las cuatro decisiones de Yesid y la revisión en contra (13-10)

**De dónde sale.** Yesid corrió la batería de prueba de la IA con el código
9c39ebc3 (`BATERIA_IA_20261013_b2.xlsx`, 78 escritos). Quedaron 5 NO LISTO de
verdad:
- N01-3, N02-2 y N02-3 no nombraban lo que objeta la entidad;
- N08-1 afirmaba soportes que la IA no recibió;
- N19-1 traía una cita que no se podía comprobar.

Además salían LISTO escritos que no se podían radicar. Se revisó cada escrito
contra el prompt con que se escribió. Casi siempre la causa estaba en lo que el
motor le decía a la IA, no en la IA.

**Cómo se trabajó.**
1. Los arreglos que no necesitaban decisión los hicieron 15 grupos a la vez,
   cada uno en su rama, con pruebas que fallaban con el código de antes.
2. Las cuatro preguntas que sí la necesitaban se le hicieron a Yesid, y sus
   respuestas quedaron aplicadas.
3. Al juntar las ramas quedaron seis cabos sueltos, y se arreglaron aparte.
4. **Revisión en contra:** cinco revisores trataron de romper el conjunto:
   - el prompt completo que recibe la IA;
   - los NO LISTO, antes y después;
   - los errores de programación;
   - el texto que sale en el papel y en DGH;
   - las decisiones de Yesid.

   Encontraron unos 40 puntos. Los que no necesitaban decisión se arreglaron en
   cuatro grupos más (la red del art. 168, los frenos, los datos del prompt, el
   molde y la plantilla) y en un commit de textos. Lo que sí la necesita quedó
   como pregunta.

**Las cuatro respuestas de Yesid (13-10), textuales:**
1. Cobro doble: «Sí, NO LISTO».
2. RIPS no leído: «Sí, también el RIPS».
3. Documento que la norma sí exige: «Quitar el empuje y frenar».
4. Art. 168: «Una sola regla».

Quedaron en el registro de decisiones (`docs/DECISIONES_DEL_AUDITOR.md`, sección
5.6 nueva, MG-01 a MG-08), junto con las decisiones del motor del 30-09, 05-10,
07-10, 08-10 y 09-10, que tampoco estaban ahí.

**Lo que cambia en los escritos:**
- **Cobro doble (MG-01).** Decir que la EPS no probó la duplicidad, o que la
  carga de la prueba es de ella, ya cuenta como negar el cobro doble: hay un
  segundo intento con la fórmula del 30-09 y, si la IA insiste, NO LISTO. Lo
  mismo en cantidades. El freno solo cuenta esas frases cuando hablan de la
  duplicidad o de la diferencia; «la EPS no presentó la objeción a tiempo» ya no
  lo dispara.
- **RIPS (MG-03).** Lo que el escrito afirma del RIPS sin haberlo leído queda NO
  LISTO, también con la frase que proponía el propio prompt («LOS RIPS
  RADICADOS… CONSIGNAN…»). En la SO61 el motor le pasa el RIPS a la IA.
- **Documento que el Anexo 1 sí exige (MG-04).** El motor ya no le da a la IA el
  argumento de «no exigible» para ese documento; si lo escribe, NO LISTO.
- **Art. 168 (MG-05).** El prompt y la red deciden con una sola regla. La red ya
  no se lleva la oración principal: en un caso armado borraba «ESE HUS NO ACEPTA
  LA GLOSA…» y salía LISTO. Tampoco deja frases que empiezan con «Y» o con «,
  POR LO QUE…». Se reconoce el nombre de la causal también con tabulador o
  salto de renglón, y la urgencia que escribe la entidad después de una coma sí
  cuenta.
- **Contrato y tarifa (MG-06).** Donde el BLOQUE 1 dice que no regía contrato,
  ya no le llega por otro lado: ni en las cláusulas, ni en el banco de
  respuestas, ni en las causales adicionales, ni en el aviso de vigencia. La
  tarifa institucional va rotulada «de referencia, no pactada», también en el
  bloque del excedente. La nota dice las dos decisiones: la institucional como
  referencia (09-10) y el Manual SOAT supletorio (07-10).
- **Dispensario (DS-09).** Desde el 31-07-2026, el párrafo de tarifa que pega
  el motor ya no nombra el contrato 440 ni su vencimiento. Usa la frase que ya
  había aprobado el área: «SI LA PAGADORA AFIRMA QUE NO HAY TARIFA CONVENIDA,
  NO EXISTE ENTONCES TÍTULO QUE LA HABILITE PARA FIJAR UNILATERALMENTE EL VALOR
  DEL SERVICIO…». **Yesid: mírela, es texto que va al papel.** Antes del
  30-12-2025 ya no se aplica DS-09; sigue la pregunta P-44.
- **Segundo intento.** Dice lo mismo que el prompt: si la entidad ya nombró el
  documento, se ofrece por su nombre; con la regla del caso, la fórmula. Antes
  pedía «que precise» y, en el punto siguiente, «no le pidas precisarlo».
- **La carga de la prueba** se queda en las glosas de soportes que ya nombran el
  documento: un cambio del mismo día la había quitado sin preguntar (P-53). Lo
  que sí se quitó es el art. 57 de la Ley 1438 como fuente de la carga: el
  revisor de citas lo marca como atribución falsa, porque ese artículo no trata
  la carga.
- **Norma derogada.** Con la atención posterior a la derogatoria, el escrito
  queda NO LISTO. Ojo: con el RIPS en el servidor van a subir los NO LISTO por
  esta causa.
- **Formato DGH (es plata).** En una glosa con varios códigos, el archivo perdía
  las respuestas de los códigos secundarios. Ya no las pierde, y cada una
  empieza con «CÓDIGO SO0801:», sin el rótulo «═══» de la pantalla.
- **Silencio de la entidad (MG-07).** El chat del gestor ya no dice que el
  silencio levanta la glosa, y la ratificación de Salud Total ya no dice «OPERA
  EL LEVANTAMIENTO TÁCITO».
- **Plantillas.**
  - Cada plantilla TA va solo a la glosa que habla de lo suyo.
  - La que cita el art. 168 no va cuando el artículo no viene al caso.
  - La plantilla anula también el molde del BLOQUE 1, que le pedía a la IA otro
    cierre.
- **Prompt.**
  - El encabezado de Groq ya no pide «SOBRE EL CÓDIGO» ni «FACTURADO POR» un
    valor que no hay.
  - El aviso multi-concepto ya no toma como segunda objeción el documento que
    la entidad usa como prueba.
  - «Plena prueba» pasa a «prueba documental idónea».
- **Frenos que marcaban de más.**
  - La tarifa «facturada con CUPS…» sin afirmar conformidad.
  - «Debe estar respaldada por la epicrisis», que es lo que exige la norma.
  - La cita conjunta de los arts. 56 y 57.

  Y uno que no marcaba: «FUNDAMENTADO EN LOS SOPORTES… LA HISTORIA CLÍNICA» sin
  soportes.

**Lo que se midió.**
- Con la IA simulada sobre los 156 escritos reales de las dos últimas baterías
  (la del 13-10 y la del 09-10), los NO LISTO pasaron de 20 a 43.
  - Los 23 escritos que cambiaron de LISTO a NO LISTO se revisaron uno por uno, y
    todos son aciertos: 12 por las decisiones del 13-10 y 11 por reglas
    anteriores o por un defecto real.
  - Ninguno pasó de NO LISTO a LISTO.
- Los cuatro grupos de la revisión en contra no cambiaron ningún veredicto en
  esos 156; solo los casos armados a propósito.
- El juego dorado sale igual.

**Control.** `bash scripts/verificar.sh` sobre 332b2d2d: **VERDE**, con 18.587 pruebas aprobadas y 51 omitidas (13-10, 7 minutos). El primer control del día salió ROJO en una prueba vieja del banco que contaba tres ejemplos de autorización, y se ajustó.

#### PENDIENTE

- **Preguntas para Yesid:** P-42 a P-56 del registro de decisiones (sección 7,
  «Motor de Glosas»), cada una con lo que se hace mientras tanto. Las de plata:
  - P-43, el excedente sobre la tarifa de referencia;
  - P-44, contratos en fechas de borde;
  - P-50, el Formato DGH con varios conceptos.
- **Lo que solo dirá la IA de verdad:** si nombra el producto en N01 y N02, si
  usa la fórmula en N18 y N19, si deja de afirmar soportes y el RIPS, y si
  obedece la plantilla sin el molde del BLOQUE 1.
- **Arreglos sin decisión que quedaron para después** (son de texto, sin plata
  ni norma):
  - voseo en el system prompt («usás», «citá», «tenés», «podés», «redactá»), en
    `glosa_ia_prompts.py`;
  - el encabezado del banco pide «cierre exigiendo… pago inmediato», y varios
    ejemplos dicen «SE EXIGE», contra la regla «NUNCA "SE EXIGE"»;
  - las plantillas que citan el art. 168 y vienen de GOLD, del histórico o de
    las propias de la entidad todavía no se filtran (las del banco sí);
  - tres bloques del prompt se llaman «REGLA DE ESTE CASO»;
  - la red del art. 168 en casos raros: sujeto coordinado («EL ARTÍCULO 168… Y
    EL ARTÍCULO 67… ESTABLECEN»), «NO. 780» sin comillas, la petición en la
    misma oración sin comillas.
- **Fallas silenciosas que ya existían antes de este cambio** (las encontró la
  revisión R3; no se tocaron, porque arreglarlas cambia lo que hace el motor y
  hay que medirlo):
  - en el modo «aceptar total», `_clausulas_contrato` da un error que se traga
    y la red de valores inventados no corre;
  - `ConceptoRecord` no existe: `_cups_desde_dgh` falla siempre;
  - `track_event` no existe en `posthog_service`: las estadísticas del control
    de calidad no se registran;
  - en la ratificación de tarifa sin cuenta, un error se traga;
  - `detectar_subconceptos` tarda unos 32 s con una glosa de 20.000 tabuladores.

#### LO QUE SIGUE

- **Yesid**, cuando fusione el PR:
  1. Bajar el código al PC, en PowerShell con la sesión normal:
     `cd C:\motor-glosas\repo` y luego `.\tools\autodeploy_motor_local.cmd YA`.
  2. Correr la batería, también con la sesión normal y desde
     `C:\motor-glosas\repo`: `.\tools\PROBAR_IA_NUEVA.cmd`.
  3. Mandar el Excel.
- Con el Excel: contar los NO LISTO y separar los aciertos de los que frenan un
  escrito bueno.
- Contestar las preguntas P-42 a P-56 a medida que las vea; cada respuesta pasa
  a la sección 5.6.

#### CHANGELOG

- **Ramas juntadas** sobre 256d7781 (15 de la batería, más el cierre 4669cbf8).
  - **Primera tanda:** plantilla (dd94d1aa), soportes (2213fdae), regla
    (83798811), normas (fd1e384c), bloque1 (96bd4f73, 39a3055b), citas
    (c7b25916), derogadas (9d4ca78b), avisos (6a4f244f) y bancota (59cdec09).
  - **Segunda tanda, con las decisiones del 13-10:** cobrodoble (dcf49b23),
    silencio (92abd7c6), rips (51ec1fa2), art168 (4ec3f7dc), exigible
    (ee33d2e1) y contrato (38e2d321).
- **Cierre 4669cbf8:**
  - `SOPORTE_QUE_PIDE_LA_CAUSAL["SO61"]`;
  - `_LA_CARGA_RECAE_EN_QUIEN_GLOSA`, compartida por el cobro doble y las
    cantidades;
  - `probar_ia._niega_la_duplicidad`;
  - los textos `_SO_*` de `_ya_lo_preciso_la_entidad`;
  - el banco: `sin_el_contrato` y `_RE_SILENCIO_QUE_AUTORIZA`;
  - las respuestas rápidas del chat.
- **ff4a82c4:** registro de decisiones (5.6 y P-42…) y
  `test_ronda8_banco_hus` (el límite de 3 con la CL).
- **Revisión en contra:**
  - **0e521606, textos:**
    - `glosa_ia_prompts.como_ofrecer_el_soporte`, usada en `glosa_service`,
      `multi_codigo` y `validador_dictamen` (`detectar_defectos_criticos` y
      `defectos_de_la_revision_de_citas` reciben `documento_que_precisa` y
      `regla_del_caso`);
    - la carga se queda en `fallback_sin_soportes`, en el aviso y en
      `anexos_soportes`;
    - `analizador_motivo_eps` ofrece por su nombre;
    - el rótulo del excedente;
    - la nota de la supletoria;
    - DS-09 solo con `termino`;
    - `malla_contractual.premisa_contractual` del Dispensario después del plazo;
    - `salud_total_service.OBS_RATIFICADA`;
    - `exportar_dgh._ROTULO_DE_OTRA_SECCION`;
    - `glosa_service._cambio_el_texto` (R3-03);
    - `extractor_folios._frases_sin_respaldo` con `lru_cache` (R3-04).
  - **e05202ac, frenos:**
    - el participio de la tarifa, pegado a TARIFA;
    - en `donde_afirma_soportes`, lo que exige la norma y lo que dice la
      entidad, más `FUNDAMENTAD`;
    - en el cobro doble y las cantidades, el tema en la misma oración, con
      `donde_niega_la_duplicidad`;
    - la cita conjunta en ATRIBUCION_FALSA.
  - **0eead283, red del art. 168:**
    - `_la_oracion_que_queda_sin_verbo` solo borra con la cita al comienzo o con
      un introductor;
    - el punto dentro de la comilla ya no cierra la oración si sigue;
    - `_RE_CODIGO_Y_SU_TRAMO` acepta tabulador, salto y espacio;
    - `nombre_del_concepto`;
    - `la_definicion_al_comienzo`.
  - **435a18ba, molde y plantilla:**
    - la plantilla anula el molde del BLOQUE 1;
    - `_cita_el_168_sin_venir_al_caso`;
    - `glosa_ia_prompts.dato_del_art_168`;
    - `_RE_EL_DOCUMENTO_COMO_PRUEBA` en la capa 3;
    - los párrafos P1 y P2 del encabezado de Groq.
  - **332b2d2d, datos del prompt:**
    - el anclaje del RIPS y su detector;
    - sin el art. 57 en la carga;
    - la alerta de vigencia, con las condiciones del BLOQUE 1;
    - las cláusulas «SOLO DE CONSULTA» con NO APLICA;
    - el banco: más filtros y `sin_valor_facturado`;
    - «prueba documental idónea»;
    - `detector_requiere_soportes.evaluar(regla_del_caso, documento_que_precisa)`;
    - `documento_que_ya_preciso` con el campo del RIPS y sin el «NI».
- **Pruebas:** 21 archivos `tests/test_services/test_bateria_9c39ebc3_*.py`, con
  923 pruebas. Se ajustaron pruebas viejas que fijaban lo contrario de DS-09 o
  un texto que contradecía al prompt, cada una con la razón escrita.
