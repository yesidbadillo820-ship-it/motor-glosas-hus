### Batería b5dd0fd1: los arreglos de los cuatro grupos y las cuatro decisiones de Yesid del 14-10 (14-10)

**De dónde salió.** La batería de prueba de la IA con el código b5dd0fd1
(`BATERIA_IA_20261013_b2_b5dd0fd1.xlsx`, 44 escritos, corrida después del
PR #948) se cortó en N15-2, muy probablemente por el autodespliegue del #949.
Dejó 3 NO LISTO, y además varios escritos LISTO que no se podían radicar. Se
revisaron uno por uno: 59 hallazgos, cada uno con su causa y su arreglo.

**Lo que se arregló sin decisión de Yesid** (cuatro grupos, cada uno con una
revisión en contra y su corrección):

- **Citas.** A la IA ya no le llega como norma lo que no viene al caso (N09
  sin artículos del Decreto 4747, N02 sin la Res. 5269, N15 sin el art. 177 ni
  la Res. 2275). El revisor de citas marca el artículo que no existe usado
  como fundamento. Las normas del régimen de las Fuerzas Militares y la
  Policía van como marco, sin atribuirles contenido.
- **Contrato.** N12-3 ya no queda NO LISTO por la cita del art. 168 («sin
  contrato ni orden previa»). El −5 % que pacta el contrato de FAMISANAR ya no
  se le sugiere a la IA como «descuento unilateral» (N06). El Dispensario,
  después del plazo del 440, recibe la premisa de DS-09 sin nombrar el 440.
- **Soportes.** Lo que dice un documento que la IA no leyó (el RIPS, «el
  registro de atención indica…») deja el escrito NO LISTO, con segundo
  intento. «Ofrecida por su nombre», copiado del prompt, también. La frase
  modelo para ofrecer un soporte: «EL HOSPITAL PONE A DISPOSICIÓN DE LA
  ENTIDAD…».
- **La herramienta de la batería.** El Excel dice «Corrida a medias» cuando
  la corrida se cortó. El autodespliegue no reinicia el motor mientras corre
  la batería (cuenta como «gente trabajando»). Hay chequeos nuevos para lo que
  la batería no veía («OTRO SISTEMA», la 5269, «por su nombre», «el registro
  de atención indica»).

**Las cuatro decisiones de Yesid del 14-10** (registro MG-09 a MG-12, con el
texto de lo que quedó aplicado):

- **MG-09.** En FOMAG, el Dispensario y la Policía la urgencia se defiende con
  el art. 14 de la Ley 1751, no con el art. 168 de la Ley 100. Si la IA cita
  el 168, segundo intento y, si insiste, NO LISTO.
- **MG-10.** El hecho que solo prueba la historia clínica (la relación con el
  accidente, o la autorización de otro estudio) no se niega: se ofrece la
  historia y se discute la consecuencia. Si la IA lo niega, segundo intento y
  NO LISTO. En la relación con el accidente el motor recomienda REVISAR.
- **MG-11.** El escrito no dice qué incluye el plan de sanidad de la Policía.
  Se quitó «(cobertura integral)». **Solo la Policía**: Claude le dijo a Yesid
  que lo había aplicado también al Dispensario, pero la revisión en contra lo
  quitó (el Dispensario tiene contrato y dos escritos reales suyos quedaban NO
  LISTO). Queda como pregunta (P-70).
- **MG-12.** Sin la fecha del servicio, el recuadro dice «no determinado» y
  el escrito no puede afirmar el contrato ni su tarifa; si lo hace, segundo
  intento y NO LISTO.

**Medición** (motor completo con la IA simulada, que repite el mismo escrito):
los frenos nuevos dejan NO LISTO lo que debían (N06-2/3, N08, N09, N10, N11,
N12, N13-2, N14-1/3, N15-2), N12-3 pasa a LISTO, nada pasa de NO LISTO a LISTO
sin razón y ningún escrito cambia su texto. Con la IA de verdad, el segundo
intento debería corregir buena parte: eso solo lo dice la próxima batería.

#### PENDIENTE

- Preguntas para Yesid en el registro, P-59 a P-71 (cada una con lo que se
  hace mientras tanto). Las de más peso:
  - P-70: ¿el freno del plan de sanidad también para el Dispensario?
  - P-68: el art. 168 en una glosa de FOMAG/Dispensario/Policía que no es
    de urgencia, ¿NO LISTO o se cambia sin avisar como antes?
  - P-71: sin la fecha, el texto fijo de tarifa del Dispensario dice que el
    440 estaba vigente y sale LISTO.
  - P-67 (antes P-65): ¿«descuento unilateral» del contrato es NO LISTO o
    aviso?
- Fallas silenciosas viejas que vio la revisión y no se tocaron:
  `_clausulas_contrato` sin definir en la aceptación total
  (UnboundLocalError tragado), `ConceptoRecord` y `track_event` que no existen,
  un AttributeError tragado en la ratificación, y `detectar_subconceptos` lento
  con textos de muchos tabuladores (~32 s).

#### LO QUE SIGUE

- Después de fusionar: `.\tools\autodeploy_motor_local.cmd YA` y luego
  `.\tools\PROBAR_IA_NUEVA.cmd` (PowerShell, sesión normal, desde
  `C:\motor-glosas\repo`). Los NO LISTO pueden subir: son los frenos nuevos
  haciendo su trabajo; mirar cuáles se corrigen con el segundo intento.

#### CHANGELOG

- Grupo citas: `glosa_ia_prompts`, `citation_verifier`
  (`ARTICULO_INEXISTENTE_COMO_SUSTENTO`, ALTA), `multi_agente`.
- Grupo contrato: `analizador_motivo_eps` (`porcentaje_pactado`,
  `es_el_descuento_del_contrato`), `malla_contractual.premisa_contractual`,
  `glosa_service`.
- Grupo soportes: `glosa_ia_prompts.como_ofrecer_el_soporte`,
  `glosa_service.donde_afirma_hechos_clinicos`, `extractor_folios`.
- Herramienta: `tools/probar_ia.py`, `tools/bateria_ia_casos_2.json`,
  `tools/autodeploy_motor_local.cmd` (candado de la batería, CRLF).
- Decisiones: `regimen_del_art_279` y el freno del art. 168
  (`glosa_ia_prompts`, `glosa_service`, `multi_agente`, `few_shot_gold`,
  `dictamen_postprocesor`, `marcas_de_bloqueo`); `hecho_sin_hc` (MG-10);
  `frase_que_afirma_lo_que_incluye_el_plan` y
  `contexto_contractual_enriquecido` (MG-11); `contrato_sin_fecha` (MG-12).
- Registro: MG-09 a MG-12 y P-59 a P-71 en `docs/DECISIONES_DEL_AUDITOR.md`.
