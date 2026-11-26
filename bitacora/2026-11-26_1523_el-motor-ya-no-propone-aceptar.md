### El motor ya no propone aceptar (26-11) (Claude Code)

Yesid, 26-11-2026, cuando Claude, al revisar la HUS0000576192 (FAMISANAR), volvió a
plantear aceptar la diferencia de la Rx de tórax: «el motor nunca va aceptar nada a menos
que sea como dije las de pertinencia que esas las contestan las doctoras y avances
aceptan». Ya lo decía MG-25 (24-11). Con esa frase quedó resuelta P-251: lo que todavía
proponía aceptar se cambió. Sobre la oración del cobro doble que él había aprobado el
30-09 («…Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR») contestó: «si quítelo
también, no se acepta nada».

**Lo que quedó hecho:**
- **Los avisos para el auditor.** Cinco recuadros terminaban en «El motor no recomienda
  defender el 100 %», y algunos decían «corresponde aceptar ese valor» o «si acepta una
  parte, escríbala en «Valor aceptado»». Son el cobro doble, la diferencia de
  cantidades, la cuenta de la tarifa que favorece a la entidad, la tarifa de referencia
  y la tarifa que depende de la fecha del servicio. Ahora dicen qué revisar antes de
  radicar y cierran con «El escrito defiende toda la glosa: desde el motor no se acepta
  nada (MG-25)».
- El aviso de la cuenta de la tarifa decía «Decida si se acepta esa parte». El de la
  tarifa SOAT del contrato decía «decida si se acepta». El del contrato que no regía
  decía «decida cuánto se defiende». Ya no.
- **La entidad sin contrato que reconoce el SOAT en UVB (MG-23).** El aviso se llamaba
  «DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN UVB». Ahora se llama «REVISE CON QUÉ SE
  SUSTENTA LO FACTURADO FRENTE AL SOAT EN UVB». La norma y la cuenta siguen igual. Al
  segundo intento, la IA ya no oye «esa diferencia la decide el gestor»: defiende toda la
  glosa y pide la mesa de conciliación.
- **La oración del cobro doble y de las cantidades.** Ahora dice: «EL HOSPITAL VERIFICARÁ
  EL REGISTRO DE CADA <SERVICIO> Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE
  CONCILIACIÓN» (y «…EL REGISTRO DEL SERVICIO…» para las cantidades). Las palabras las
  propuso Claude. El escrito sigue sin poder negar lo que la entidad precisa sin el
  registro, y sin esa oración sigue quedando NO LISTO. Si el escrito todavía ofrece
  reconocer el valor, también queda NO LISTO. Cuenta la oración de antes y las formas
  con que la IA la escribía en las corridas de la batería «al límite»: «RECONOCERÁ LO QUE
  CORRESPONDA», «RECONOCERÁ EL VALOR CORRECTO», «RECONOCIENDO EL VALOR SOLO SI SE
  CONFIRMA…», «HARÁ EL AJUSTE», «SE ACEPTARÁ». Los escritos guardados de esas diez corridas
  que la traían ahora reciben el segundo pedido para que la quiten («Quita la oración que
  ofrece reconocer, aceptar o pagar un valor») y, si la IA insiste, quedan NO LISTO.
- **La batería de la IA** que Yesid corre en el PC (`PROBAR_IA_*.cmd`) también pedía la
  oración de antes para dar un escrito por bueno. Ahora pide la nueva y marca la vieja
  como falla. Los casos los arman dos programas (`tools/generar_bateria_ia_masiva.py` y
  `tools/generar_bateria_ia_limite.py`); se cambiaron y se volvieron a armar los
  archivos, y solo cambió eso: las glosas son las mismas.
- **El reparto por dosis.** Cuando los soportes prueban menos dosis que las facturadas,
  el motor aceptaba las que faltaban, ponía RE9801 y dejaba el escrito NO LISTO hasta que
  el gestor confirmara la plata. Ahora el escrito dice cuántas prueban los soportes, que
  el hospital verificará las restantes en el registro de administración y que lo pondrá
  a disposición de la entidad en la mesa de conciliación. Va con RE9901, y la cuenta (lo
  que valen las dosis sin registro) la ve el auditor en un aviso que no frena. Cuando el
  motor no puede leer cuántas dosis prueba el escrito, el aviso ya no dice que se escriba
  lo aceptado en «Valor aceptado».
- **Los tres casos que el motor aceptaba solo, con RE9702:** un procedimiento que no
  corresponde al sexo registrado del paciente, la fecha de egreso anterior a la de
  ingreso y el tope SOAT que la entidad demuestra con números que no se agotó. Ahora el
  escrito dice qué verificará el hospital y lo lleva a la mesa de conciliación, con
  RE9901 y la recomendación REVISAR. Un aviso le cuenta al auditor lo que encontró el
  motor: la corrección de la factura (nota crédito, refacturación o cobrarle a la
  aseguradora) la decide él.
- **La IA.** El prompt ya no le enseña la «aceptación parcial estratégica» ni le dicta
  ACEPTAR_PARCIAL cuando lo facturado pasa lo pactado: solo puede recomendar defender o
  revisar. Si igual escribe que el hospital acepta una parte, y nadie escribió nada en
  «Valor aceptado», el escrito queda NO LISTO con el recuadro «EL ESCRITO ACEPTA, Y DESDE
  EL MOTOR NO SE ACEPTA NADA», y la recomendación pasa a REVISAR con $ 0 aceptados.
- **La recomendación de la tarifa** (lo facturado pasa lo pactado) decía «Aceptar parcial
  por la diferencia», o «ajuste interno con nota crédito» cuando la entidad decía que no
  había contrato. Ahora dice REVISAR, o defender íntegro, y el auditor mira la
  diferencia. Lo mismo el resumen de los agentes (`multi_agente`) y el auditor previo,
  que le decía a la IA «aceptar parcialmente el excedente real».
- **La glosa de la ARL sin historia clínica del hecho** ya no dice «corresponde aceptar»:
  el escrito dice que el hospital verificará la historia clínica y la pondrá a
  disposición de la entidad en la mesa de conciliación.
- Los escritos guardados antes traen los títulos viejos de los avisos. Siguen frenados
  donde frenaban, y esos recuadros tampoco llegan al PDF que se radica.
- **Lo que no cambió:** lo que acepta el auditor. Los botones «Aceptar 100 %» y «Aceptar
  parcial» y la casilla «Valor aceptado» se quedan, para lo que acepten las médicas en
  una glosa de pertinencia (CL) o se concilie después.
- Una prueba lee todos los textos que el motor puede mostrar o mandarle a la IA, y falla
  si alguno vuelve a proponer aceptar. Ya encontró uno que se había escapado: el aviso
  del contrato que no regía.

#### PENDIENTE
- **P-260:** la sugerencia de la mesa de conciliación, que Yesid pidió el 06-10 («que le
  sugiera al gestor si debe aceptar o no debe aceptar»), todavía puede decir «Aceptar
  solo $ …» cuando lo facturado pasa lo pactado. Es la conciliación, no la respuesta a la
  glosa, y no llena ningún valor. Se dejó como estaba: falta que Yesid diga si MG-25
  también vale allá.

#### LO QUE SIGUE
- HUS0000576192: el «Texto de la glosa» completo del concepto 23 (tramadol), para ver por
  qué seis renglones de cobertura se fueron a la IA y no al texto fijo de G-60.
- Las 15 facturas del 17-11: FOMAG HUS0000580849 y SURA ARL HUS0000574652.

#### CHANGELOG
- `app/services/glosa_service.py`:
  - los cinco recuadros «LO DECIDE EL AUDITOR»;
  - la oración del cobro doble (`oracion_de_la_formula`), lo que cuenta como esa oración
    (`trae_la_formula_del_auditor`) y lo que ofrece reconocer el valor
    (`ofrece_reconocer_el_valor`);
  - el freno del escrito que acepta (`escrito_que_acepta`, `recuadro_escrito_que_acepta`)
    y la acción ACEPTAR_* de la IA, que en «defender» pasa a REVISAR;
  - el reparto por dosis (`_particion_por_dosis`, `recuadro_dosis_por_verificar`,
    `recuadro_lo_decide_el_auditor`) y los avisos de las dosis en duda;
  - los casos forzados I, L y M (`_mapa_accion`, el aviso del forzado).
- `app/services/reglas_casos_fno.py`: los casos I, L y M (`TIPOS_POR_VERIFICAR`,
  `texto_error_factura_por_verificar`, `texto_fecha_invertida_por_verificar`,
  `texto_soat_remanente_por_verificar`, `aviso_soat_remanente`).
- `app/services/glosa_ia_prompts.py`: la regla 7, la 8.bis, la matriz de acciones, el
  bloque del excedente y la fórmula del caso.
- `app/services/marcas_de_bloqueo.py`: las marcas nuevas («EL ESCRITO NO DICE QUE EL
  HOSPITAL VERIFICARÁ EL REGISTRO», «EL ESCRITO ACEPTA, Y DESDE EL MOTOR NO SE ACEPTA
  NADA»), la del aviso de la entidad sin contrato y el motivo de las dosis en duda. Las
  viejas se quedan por los escritos guardados.
- `app/services/generador/tarifas.py`, `app/services/tarifa_lookup_service.py`,
  `app/services/multi_agente.py`, `app/services/auditor_glosa.py`: la recomendación de
  la tarifa y los avisos.
- `app/services/soat_sin_contrato.py`, `app/services/hecho_sin_historia_clinica.py`,
  `app/services/anexos_soportes.py`, `app/services/cobro_doble_y_cantidades.py`,
  `app/services/citation_verifier.py`: los textos y la oración del motor.
- `app/utils/html_a_texto.py`: el título viejo del aviso de la entidad sin contrato
  tampoco llega al papel.
- `tools/generar_bateria_ia_masiva.py` (`MENCIONA_SI_SE_CONFIRMA`, el nombre se queda, y
  `NO_DICE_OFRECE_RECONOCER`), `tools/generar_bateria_ia_limite.py`,
  `tools/bateria_ia_casos_3.json`, `_4.json` y `_5.json`, y
  `docs/BATERIA_PRUEBA_IA_DIFICILES.md` (se vuelve a sacar con `probar_ia.py --bateria 3
  --documento`). `docs/BATERIA_PRUEBA_IA_LIMITE.md` lleva una nota: sus corridas se
  midieron con la oración de antes.
- Pruebas: `tests/test_services/test_el_motor_no_propone_aceptar.py` (nueva: los textos de
  catorce módulos, el freno del escrito que acepta y la acción de la IA) y los ajustes de
  las que esperaban la aceptación (las diez corridas de la batería «al límite», las
  tandas de la masiva, el reparto por dosis, los casos I, L y M, la tarifa y el prompt).
