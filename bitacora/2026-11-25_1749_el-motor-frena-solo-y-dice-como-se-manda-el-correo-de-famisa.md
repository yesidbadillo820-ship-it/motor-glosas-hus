### El motor frena solo y dice cómo se manda el correo de FAMISANAR (25-11) (Claude Code)

Sale del lote de la HUS0000577566 (FAMISANAR contributivo, glosa #9456, 44 renglones)
y de la pregunta de Yesid del 25-11: «como se supone que yo no se nada si estuviera en
estos mismos momentos trabajando en el motor hubiera enviado eso que salio a la
entidad, entonces como saber que si efectivamente estaba mal sin tener que copiar 43
conceptos». La respuesta: el motor tiene que encontrar solo esos errores, en todos los
conceptos, y decir cuáles mirar y por qué. Todo va en un solo PR (Yesid: «haz un solo
PR unificando todo»).

**Lo que quedó hecho (rama `claude/fix-import-audit-issues-xRJw7`):**

1. **La tarifa por debajo de lo pactado la escribe el motor** (MG-28, Yesid: «Lo escribe
   el motor (Recomendado)»). Con la tarifa del anexo que regía, lo facturado leído y la
   fecha del RIPS: la cuenta, «no existe mayor valor cobrado», el desglose que se le
   pide a la entidad y el pago. Era el TA0201 que salió NO LISTO.
2. **El bicarbonato en ampolla lo escribe el motor con la fila 974** (G-60). La fila
   financia las formas «no efervescentes», y una ampolla no lo es. La tableta sigue
   para la IA con el dato.
3. **La IA ya no recibe para copiar la cláusula SEXTA de FAMISANAR** (MG-29), ni ninguna
   cláusula que nombre una norma que no regía el día del servicio. La SEXTA venía de
   las cláusulas semilla marcada «general», y por eso le llegaba en todas las glosas.
   Quedan sin texto 4 de 29 cláusulas semilla (FAMISANAR Sexta y Quinta, Dispensario
   Tercera parágrafo 8, SALUD MIA Novena parágrafo sexto). Van con su número y su tema.
4. **Frenos sin IA** (MG-29). El escrito queda NO LISTO, con el motivo, cuando:
   - le atribuye a la entidad un código que su glosa no trae;
   - nombra un código que no sale de ninguna parte;
   - habla de un «documento solicitado» en una glosa que no pide documentos;
   - no nombra la fila del plan que el motor le dio a la IA.
   Ninguno salió en los 22 papeles reales ni en los 11 dictámenes con defectos del
   juego dorado.
5. **La Bandeja pregunta antes de bajar el PDF de un escrito NO LISTO** (P-210), con
   las mismas palabras de «Analizar glosa».
6. **«Marcar radicada» saca la glosa del reloj de plazos.** El botón ponía `RADICADA`,
   que es el estado con que nace toda glosa. Por eso la #9449 (PROTEGER) salía
   «crítica». Ahora pone `RADICADA_EN_EPS`, como el robot. Las que ya se habían
   marcado se corrigen al arrancar el motor, cada una con su renglón en la auditoría.
   El botón «Carpeta del GI» ya no sale en las recién recibidas.
7. **«Analizar todos»: «Lo que el motor leyó» es del concepto que se analiza.** Mostraba
   el anterior: el recuadro se ponía al día 450 ms después, y el lote arrancaba a los
   300.
8. **FAMISANAR por correo: el motor dice cómo se manda** (P-160). En «Radicar
   respuestas por entidad», al abrir FAMISANAR:
   - desde dónde y a quién;
   - el asunto con el GI;
   - el texto con las facturas LISTO y sus valores;
   - los adjuntos.
   Cada uno tiene su botón de copiar. Antes decía «Por correo» y nada más.
9. **El paquete de esa pantalla bajaba el escrito viejo.** Armaba el PDF con el dictamen
   de la glosa del libro (el del 17-11), y no con las respuestas de los conceptos que sí
   baja la Bandeja. Ahora los dos bajan el mismo, y con el número de la factura por
   nombre (`HUS0000577566.pdf`), como lo recibe FAMISANAR.

**Lo que se corrigió de lo dicho antes** (la nota de las 15:50 decía «hay que comprobar
el 39130»). El 39130 no lo inventó la IA. El motor se lo dio en la homologación CUPS →
SOAT del prompt: es el SOAT del mismo servicio que el CUPS 890602. Lo comprobé con el
motor completo. Lo falso del escrito era decir que «la EPS aplicó un código SOAT
diferente».

**26-11-2026: la prueba con el motor nuevo** (PR #1287 fusionado y desplegado). Yesid
volvió a correr «⚡ Analizar todos (44)» en la HUS0000577566: **44 de 44 LISTO**.
- El TA0201 lo escribió el motor, sin IA («TARIFA POR DEBAJO DE LO PACTADO», MG-28): la
  cuenta cuadra ($ 609.600 pactado, $ 522.000 facturado, $ 87.000 reconocido, $ 435.000
  objetado). Ya no trae la SEXTA, el «documento solicitado» ni el 39130.
- El bicarbonato lo escribió el motor con la fila 974 y «LO FACTURADO ES UNA
  PRESENTACIÓN INYECTABLE».
- **Lo que no cuadra:**
  - el TA0201 dice «CON VIGENCIA DEL 15-04-2026 AL **15-04-2027**». El contrato firmado
    (cláusula SEGUNDA) y la malla dicen **14-04-2027**. El 15 sale del renglón del anexo
    cargado en la base del PC («Vigencia hasta: 2027-04-15»); el Excel PROPUESTA no trae
    esa fecha. Para hoy, Yesid lo corrige con «Refinar»;
  - el CO0801 (ionograma, $ 51.300) lo escribió la IA: dice que el 903605 está
    «EXPRESAMENTE REGULADO POR LA RESOLUCIÓN 2765 DE 2025» y el motor no tiene el
    Anexo 2 para comprobarlo (tarea 54). Lo decide Yesid;
  - en los dos TA0801, el recuadro «Lo que usted va a auditar» dice «Facturado: no se
    pudo leer» y «NO se puede afirmar…», pero el escrito está bien: lo facturado lo dice
    la propia glosa («VALOR UNITARIO FACTURADO POR IPS $ 204,300») y es igual a lo
    pactado. El recuadro no lee la cifra de la glosa.

#### PENDIENTE
- **En el motor:** que el texto de MG-28 tome las fechas del contrato de la malla («Manda
  la malla», Yesid, 26-10), y que el recuadro de los TA0801 lea lo facturado que dice la
  glosa. Corregir en la base del PC la vigencia del anexo de FAMISANAR (14-04-2027).
- **FAMISANAR, hoy, por Yesid** (vence el 27-11):
  - los dos «Refinar» que le dejé, el del TA0201 y el del bicarbonato;
  - el PDF de cada factura desde la Bandeja, no desde el paquete de «Radicar
    respuestas por entidad» hasta que se fusione el PR;
  - el correo, con el texto que le dejé en el chat. Falta el GI, que lo pone él;
  - «Marcar radicada» y «Carpeta del GI».
- La subsidiado HUS0000576192 (66 renglones) todavía no se ha analizado.
- El PR unificado en borrador, con la batería VERDE. Lo fusiona Yesid.
- **Sin decidir:**
  - si la ficha de entidades se completa con el correo de FAMISANAR (P-160). Hoy va
    aparte, en `app/data/correo_de_respuesta_de_glosas.json`;
  - el anexo de procedimientos y de laboratorio para las CO de servicios (tarea 54),
    con aviso del costo antes.
- **Visto de paso, sin tocar:**
  - el revisor de citas no reconoce «Resolución 3047 **del** 2008» (con «del»), ni el
    plural «las Resoluciones 4331 de 2012…». El filtro de cláusulas hereda ese hueco;
  - «Mis glosas» (página vieja) cuenta `RADICADA_EN_EPS` entre las pendientes, igual
    que antes con las del robot.

#### LO QUE SIGUE
- Radicar FAMISANAR hoy, las dos facturas en un correo si alcanza la subsidiado.
- Después, FOMAG HUS0000580849 (vence el 27-11).

#### CHANGELOG
- `app/services/glosa_service.py`: `generar_texto_tarifa_por_debajo` (MG-28), el primer
  día del RIPS para el prompt y `_con_los_frenos_del_escrito`.
- `app/services/cobertura_pbs.py`: `presentacion_inyectable`, `Fila.solo_no_efervescentes`,
  `filas_que_se_le_dieron`.
- `app/services/citation_verifier.py`: `normas_que_ya_no_regian`.
- `app/services/glosa_ia_prompts.py`: `clausulas_que_se_pueden_citar` y el bloque de las
  que no se citan; `build_user_prompt(primer_dia_del_servicio=…)`.
- `app/services/multi_codigo.py`: pasa el primer día a las secciones.
- `app/services/frenos_del_escrito.py` (nuevo) y sus marcas en `marcas_de_bloqueo.py`.
- `app/services/radicacion_eps.py`: `esta_radicada_ante_la_entidad`,
  `corregir_las_marcadas_a_mano` (se llama al arrancar, en `app/main.py`).
- `app/api/routers/glosas.py`: «Marcar radicada» → `RADICADA_EN_EPS`; `carpeta-gi` lo
  exige; `_pdf_radicable` para la Bandeja y el paquete.
- `app/services/dictamen_pdf.py`: el PDF de la factura se llama `HUS….pdf`.
- `app/services/radicacion_entidades.py` y `app/data/correo_de_respuesta_de_glosas.json`:
  el correo de FAMISANAR en el canal.
- `static/v2/v2-bandeja.js`: la pregunta del PDF NO LISTO, «Carpeta del GI» solo en
  `RADICADA_EN_EPS`. `static/v2/v2-radicacion.js` y `v2.css`: el recuadro del correo.
  `static/index.html`: el recuadro del lote.
- Pruebas nuevas: `test_la_tarifa_por_debajo_la_escribe_el_motor.py`,
  `test_la_clausula_con_norma_derogada_no_se_cita.py`, `test_los_frenos_del_escrito.py`,
  `test_marcar_radicada_saca_la_glosa_del_reloj.py`,
  `test_la_bandeja_pregunta_antes_del_pdf_no_listo.py`,
  `test_el_lote_muestra_lo_que_leyo_de_cada_concepto.py`,
  `test_el_correo_de_famisanar_y_su_paquete.py`, y los casos nuevos de cobertura.
