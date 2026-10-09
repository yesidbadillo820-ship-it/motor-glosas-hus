### Batería 71cab92a: de 9 a 4 NO LISTO, los arreglos y las cuatro decisiones de Yesid (09-10)

**La batería con el código del #938** (`BATERIA_IA_20261009_b2_71cab92a.xlsx`, 78 escritos, 23 minutos):

| | 08-10 | 09-10 mañana (#936) | 09-10 tarde (#938) |
|---|---|---|---|
| NO LISTO | 16 | 9 | **4** |
| De diseño (N26, sin entidad) | 3 | 3 | 3 |
| NO LISTO reales | 13 | 6 | **1** (N10-1) |
| Citas graves | 5 | 1 | **0** |

- Los 5 NO LISTO de tarifa desaparecieron: sin la plantilla TA-G02, la IA ya no afirma «coincide» sin cifra.
- **El sello del código funcionó:** «71cab92a (leído de .git; git no respondió: [WinError 2]…)». En la sesión de `cartera` git tampoco está en la ruta; el sello ya no lo necesita.

**La revisión a fondo de los 78 escritos** (5 frentes, cada diagnóstico revisado en contra): 41 hallazgos, todos confirmados. Los que no se ven en el conteo de NO LISTO son los que más dolían:
- **N10-1 (Policía):** la autocrítica reescribió el escrito sin el bloque de régimen, sin el valor, sin el CUPS y sin las normas. Cambió el Decreto 1795 por la Ley 100, el Decreto 780 y la Res. 3100, y su guarda solo contaba citas graves.
- **N01 y N02:** la plantilla de cobertura copiada no nombra la cánula ni la dextrosa, y el freno se conformaba con la palabra «cobertura».
- **14 escritos LISTO** decían que los soportes «reposan» o «han sido integrados» en el expediente, con el expediente vacío.
- **N18 y N19:** cobro doble y diferencia de días defendidos al 100 %, negados sin prueba.
- **N17:** el motor le pasaba a la IA la tarifa institucional como «tarifa pactada» con «Contrato: Resolución 054 de 2026».
- **N20:** la ratificación cerraba con «SE DARÁ POR LEVANTADA LA RESPECTIVA OBJECIÓN» (silencio positivo).
- Y frases rotas que hacía el propio motor: «LOS EL PROCEDIMIENTO FACTURADO», «DEXTROSA.D.», «EN EL S-13-…», los $50.000 reclamados dos veces en N24.

**Las cuatro decisiones de Yesid (09-10):**
1. **Cantidades (N19, la D16 que quedó abierta el 01-10):** «REVISAR + NO LISTO».
2. **Soportes afirmados sin soportes:** «NO LISTO».
3. **Tarifa con el contrato vencido o sin el CUPS en el anexo:** «Institucional, como referencia».
4. **La nota del silencio positivo en la ratificación:** «Borrarla».

**Lo que cambió en el motor** (todo con pruebas que fallan con el código de antes):
- **Autocrítica:**
  - no puede cambiar el régimen, quitar normas, ni perder la cifra o el CUPS: si lo hace, se queda el escrito anterior;
  - califica con el CUPS verificado;
  - ya no pide conciliación ni «anticipar la réplica» en la respuesta inicial.
- **Segundo intento:** también pide arreglar el régimen propio con el plan de las EPS y los soportes afirmados sin soportes.
- **Cobertura:** el escrito tiene que nombrar el producto que objeta la entidad, solo en la causal de cobertura.
- **Tarifa:**
  - el freno ve «CORRESPONDE EXACTAMENTE A» y «AL» sin cifra;
  - el aviso de la cuenta no se apaga con el año ni con el CUPS.
- **Tarifa de referencia:**
  - la IA la recibe como «tarifa de referencia, NO pactada», sin contrato;
  - si lo objetado la supera, el motor recomienda REVISAR y le muestra las dos cifras al auditor.
- **Soportes:** sin ningún soporte leído, en cualquier causal, «AFIRMA SIN PROBAR» y NO LISTO.
- **Cantidades:**
  - REVISAR con las cifras copiadas de la glosa;
  - NO LISTO si el escrito niega la diferencia sin registro;
  - lo que escribe el auditor («Valor aceptado») manda, también en el cobro doble.
- **Cobro doble:** el freno del 30-09 ve la negación con el molde de Groq («LA AFIRMACIÓN DE LA AUDITORÍA DE QUE… NO SE AJUSTA»).
- **Ratificación:** sin la nota del silencio positivo.
- **Sin fecha del servicio:** la IA no recibe contrato ni tarifa para afirmarlos; la ficha sigue en el recuadro del papel.
- **Multicódigo:** el código principal lee solo su tramo de la glosa.
- **Frases:** «CUPS Y SU», «A.D.», «EN EL CONTRATO S-13…», el CUPS alternativo que era el mismo del renglón.
- **Batería:**
  - la etiqueta vacía ya no cuenta como «lo decide el auditor»;
  - nueva columna «Recomendación (accion_ia)»;
  - «menciona» sin tildes;
  - «no_afirma_soportes» ve las 14 formas.

**La revisión en contra** (un revisor por cada agente) encontró 6 cosas reales, todas corregidas con su prueba:
- La cobertura también actuaba en otras causales: ahora solo en la de cobertura.
- El freno de tarifa:
  - tomaba «…TARIFA PACTADA TAMPOCO SE AJUSTA…» del dictamen directo como afirmación;
  - cruzaba la coma («…EN TARIFA, DADO QUE EL ÍTEM FACTURADO CORRESPONDE A…»);
  - caía sobre el texto fijo del match perfecto cuando no se pudo leer lo objetado.
- La autocrítica, con el CUPS verificado, corría sobre más escritos: ahora solo si el escrito lo trae.
- La marca «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)» podía llegar al papel: ahora deja el escrito NO LISTO.
- Los perfiles del Dispensario y la Policía ya no piden un contrato sin fecha.

**Control local VERDE: 17.484 pruebas.** Para llegar ahí hubo que arreglar una prueba del #940 (otro chat, glosas aceptadas) que también salía ROJO en motor-glosas sin ningún cambio. La prueba buscaba la celda vacía como «<v />», y openpyxl 3.1.5 con lxml la escribe «<v></v>». Solo cambió el ayudante de la prueba; el bot quedó igual.

**Visto y no tocado (es de otros chats):** la misma nota del silencio positivo sigue en `tools/responder_glosas_fomag.py`, `tools/consolidar_coosalud.py`, `tools/plantillas/subsanacion_HUS.txt` y los textos de Salud Total.

#### PENDIENTE

- **Yesid:** correr la batería cuando baje este cambio (sesión normal, `.\tools\PROBAR_IA_NUEVA.cmd`) y mandar el Excel. Lo que solo dirá la IA de verdad:
  - si nombra el producto en N01 y N02;
  - si deja de afirmar soportes;
  - si N19 deja de negar la diferencia.
- **Decisiones que siguen abiertas (le corresponden a Yesid):**
  - la plantilla TA-G05: el art. 87 del Dec. 2423 aplicado a servicios con código SOAT;
  - marcar las TA-G03 y TA-G07, que afirman «corresponde exactamente»;
  - un hueco para el producto en la CO-G01;
  - los textos fijos que se contradicen (N26, N17, N21);
  - el art. 21 del Decreto 4747 para las glosas SO en vez del art. 5 de la Res. 2284;
  - si la Ley 100 y el Decreto 780 citados a la Policía dejan el escrito NO LISTO;
  - la fecha de radicación como fecha del servicio;
  - el cierre de una glosa parcial con plantilla;
  - la norma derogada sin fecha.
- La cifra de $55.516 de N25 no sale del repositorio: hay que mirar la tabla `tarifas_contratadas` del PC (DISPENSARIO, CUPS 871121).

#### LO QUE SIGUE

- Con el Excel nuevo: medir NO LISTO y las fallas que el motor no frenaba (N01, N02, N18, N19 y los soportes).

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_plan_de_las_eps_a_un_regimen_propio`, `_avisos_de_descarte_de_la_reescritura`, `_fallas_que_se_le_piden_a_la_autocritica`;
  - `_defectos_que_bloquean` (régimen y soportes);
  - `_el_escrito_afirma_soportes` y `_avisar_si_afirma_soportes_sin_probarlos(…, sin_soportes)`;
  - `diferencia_de_cantidades`, `_niega_la_diferencia` y el bloque REVISAR;
  - el aviso de la tarifa de referencia, el bloque del prompt para el catálogo oficial y `TEXTO_RATIFICADA`;
  - `_CASILLA_DE_LETRAS`, `_RE_PREPOSICION_COLGANDO`, `_RE_NIEGA_DUPLICIDAD` y `generar_texto_tarifa_match`;
  - el patrón de `_glosa_de_tarifa_sin_una_cifra` y `_cifras_de`.
- `app/services/few_shot_gold.py`: `afirma_soportes`, ampliada una vez y con la negación.
- `app/services/lo_que_pide_la_entidad.py`: `_palabras_del_producto` y `_por_observacion`.
- `app/services/analizador_motivo_eps.py`: el CUPS alternativo.
- `app/services/tarifas_oficiales.py`: el texto de la tarifa oficial.
- `app/services/marcas_de_bloqueo.py`: «NIEGA UNA DIFERENCIA DE CANTIDADES SIN PRUEBA».
- `app/services/glosa_ia_prompts.py` y `app/services/multi_codigo.py`: sin fecha no se afirma el contrato; `tramo_del_codigo`.
- `tools/probar_ia.py`: las mejoras de la batería.
- Pruebas nuevas:
  - `test_lo_que_mostro_la_bateria_71cab92a.py`;
  - `test_la_tarifa_institucional_como_referencia.py`;
  - `test_los_soportes_afirmados_sin_soportes.py`;
  - `test_la_diferencia_de_cantidades.py`;
  - `test_n10_el_regimen_en_la_autocritica.py`;
  - `test_la_cobertura_nombra_el_producto.py`;
  - `test_la_tarifa_sin_cifra_de_la_bateria_71cab92a.py`;
  - `test_sin_fecha_la_ia_no_recibe_contrato_ni_tarifa.py`;
  - `test_el_codigo_principal_contesta_solo_lo_suyo.py`.
