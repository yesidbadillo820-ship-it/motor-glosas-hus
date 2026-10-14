### Batería 1775d4c6: por qué subieron los NO LISTO y lo que el propio motor le decía mal a la IA (09-10)

**La batería con el código del #941** (`BATERIA_IA_20261009_b2_1775d4c6.xlsx`, 78 escritos):

| | 09-10 tarde (#938) | 09-10 noche (#941) |
|---|---|---|
| NO LISTO | 4 | **9** |
| De diseño (N26, sin entidad) | 3 | 3 |
| NO LISTO reales | 1 | **6** |
| «menciona» (N01, N02 nombran el producto) | 4 fallas | **0** |
| «no defiende todo» | — | **0** (N19 recomienda REVISAR) |

**Por qué subió:** no empeoró la IA. El freno nuevo de soportes (decisión de Yesid: «NO LISTO») empezó a ver lo que antes salía LISTO. Los 6 reales:
- **Soportes afirmados sin soportes:** N08-1, N13-2 y N24-1.
- **Diferencia de cantidades negada sin registro:** N19-2 y N19-3.
- **Cita de contrato marcada como falsa:** N24-2.

**Lo que se encontró al armar los prompts de verdad** (con el código del motor, sin llamar a la IA). La mayor parte era del motor, no de la IA:
1. **«RESOLUCIÓN 3047 DE 2008:» se volvía otra causal, «DE2008».** El papel decía «CÓDIGOS GLOSA: SO0101, DE2008 — responder manualmente», y la objeción que venía después del año quedaba como «concepto sin responder». Pasaba desde el 30-09 con cualquier «… DE 2023:» o «DE 2024 -» (también B13 y B15 de la primera batería).
2. **N24: el bloque 1 le decía a la IA «CUPS: 871121 ← USA ESTE CÓDIGO» para la internación del SO0101.** Era el CUPS de la radiografía de la otra causal. El lector de CUPS no reconoce «129A02» (letra en medio) y tomaba el primer número de la glosa entera. Los tres escritos de N24 dijeron «INTERNACIÓN GENERAL FACTURADO CON CUPS 871121».
3. **Con el aviso «ESTA FACTURA NO TIENE SOPORTES A LA VISTA» puesto, el mismo prompt le mandaba afirmarlos:**
   - la regla 3 del aviso de expediente: «La historia clínica reposa en el archivo institucional»;
   - la regla 8.septdecies(b): lo mismo;
   - el ejemplo SO del banco: «EN EL EXPEDIENTE… SE ENCUENTRA LA TOTALIDAD DEL REGISTRO CLÍNICO».

   N13-2 lo escribió dos veces seguidas, con el segundo intento pidiéndole que no.
4. **El freno no veía** «SE ENCUENTRAN EN EL EXPEDIENTE» a secas (N08-3, N24-2), ni «CUENTA CON LA EPICRISIS… EN EL EXPEDIENTE» (N24-1, que por eso no tuvo segundo intento).
5. **El encabezado de Groq obliga a abrir con «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE… NO SE AJUSTA».** Así se negó la diferencia de cantidades en N19. A la IA nadie le decía que en cantidades y cobro doble no se niega, y el segundo intento tampoco se lo pedía.
6. **Las causales adicionales de un multicódigo no tenían segundo intento** (N24: «Segundo intento: no se pidió»).

**Lo que cambió en el motor** (todo con pruebas que fallan con el código de antes, 21 de 34):
- «DE» seguido de un año ya no se junta como código. «TA 08 01 -» (B26) y «DE 50 01 -» se siguen juntando.
- Con varias causales, el CUPS del código principal sale de su propio pedazo de la glosa. Si el reparto no es seguro, sale de la glosa entera, como antes.
- El freno de soportes ve las formas nuevas. Sobre los 156 escritos reales de las dos baterías marca 3 más, las tres ciertas: N08-3, N24-2 y N18-3 («EVIDENCIA DOCUMENTAL, LA CUAL SE ENCUENTRA EN EL EXPEDIENTE»). De las plantillas del banco entra una más, la CO-G08 («EL TRASLADO FACTURADO CUENTA CON LA ORDEN MÉDICA…»).
- **Sin ningún soporte leído, el prompt ya no manda afirmarlos:**
  - se corrigieron la regla 2.ter, el argumento central del SO, la 8.septdecies(b), el texto de respaldo sin soportes y la regla 3 del aviso;
  - se quitaron los ejemplos del banco que los afirman, las réplicas que los dan por aportados y el cierre «SE ANEXAN: …».

  En su lugar va la salida que aprobó Yesid el 30-09: ofrecer el documento y exigir a la entidad que precise cuál echa de menos. A la IA no se le dice «no hay soportes»: eso solo lo dice el aviso, cuando se sabe.
- **Cobro doble y cantidades: la IA recibe una «REGLA DE ESTE CASO»** con las cifras de la propia entidad y la fórmula aprobada el 30-09: el hospital verificará el registro y, si se confirma, reconoce ese valor. El encabezado de Groq dice que esa regla manda sobre su molde.
- **El segundo intento también pide no negar el cobro doble ni la diferencia.** No aplica cuando el auditor escribió «Valor aceptado».
- **Las causales adicionales tienen su segundo intento si afirman soportes sin ninguno leído.** Es una llamada más a la IA, solo cuando pasa, y se cambia solo si la nueva ya no lo afirma.

**La revisión en contra** (un revisor buscando romper el cambio) encontró 8 cosas reales, todas corregidas con su prueba (14 pruebas más, que fallan con la primera versión):
- **CUPS:** en una tabla con el CUPS antes del código, el pedazo de la causal terminaba con el CUPS del renglón siguiente. Ahora el pedazo solo manda si trae su propio renglón «CUPS x - servicio - Valor objetado»; si no, se lee la glosa entera, como antes.
- **Regla del caso en la causal equivocada:** con SO0101 y FA0201 juntas, la regla del cobro doble le llegaba al SO0101, donde «reconoce ese valor» serían sus $200.000. Ahora va en la sección de la causal que lo precisa. Con «Valor aceptado» parcial, en ninguna.
- **«Sin soportes» es uno solo en todo el motor:** ni un soporte leído, ni ninguno conocido en el servidor para la factura.
  - En el cargue masivo y la respuesta automática el texto no se lee, pero el servidor conoce el archivo, y el motor le pide a la IA que lo nombre. Ese escrito ya no queda «AFIRMA SIN PROBAR».
  - Con el índice reconstruyéndose (todavía no se sabe), tampoco van los ejemplos del gestor que afirman soportes.
- **El freno se peleaba con la fórmula aprobada:** «EL HOSPITAL VERIFICARÁ SI EL REGISTRO ESTÁ EN EL EXPEDIENTE…» es una condición, no una afirmación. Ya no la marca, ni tampoco «CUENTA CON EL REGISTRO SANITARIO INVIMA» o «EL SOPORTE CONTRACTUAL».
- **Segundo intento de la sección:** mira el texto ya limpio. Un «SE ANEXAN» que la limpieza corta no vale otra llamada a la IA.
- **La regla del caso con el registro leído:** si el registro está a la vista, la IA puede nombrarlo con su folio.

**Control local:** el primero salió ROJO, 1 de 17.518. Era la prueba del 30-09 que armaba «con soportes» con el texto de soportes vacío, y en el motor real ese caso trae el inventario del servidor; se ajustó la prueba. El segundo salió ROJO por 2 pruebas del GL-4639 y el GL-4641 («CUPS 2230» tenía que quedar rotulado «código»). La causa fue un error del propio arreglo: un `import` dentro de la función volvía local un nombre que la red de CUPS del final usa del módulo. Con un solo código esa red fallaba en silencio. Se corrigió. El tercero: VERDE, 17.533 pruebas.

#### PENDIENTE

- **Yesid:** correr la batería cuando baje este cambio (sesión normal, desde `C:\motor-glosas\repo`: `.\tools\PROBAR_IA_NUEVA.cmd`) y mandar el Excel. Lo que solo dirá la IA de verdad:
  - si N13, N08 y N24 dejan de afirmar soportes;
  - si N19 deja de negar la diferencia;
  - si N24 nombra el CUPS 129A02.
- **N08-2 (pregunta para Yesid):** el escrito salió LISTO con solo el primer párrafo, sin normas y sin pedir el levantamiento. La batería no guarda la respuesta cruda de la IA, así que no se sabe si la IA la mandó corta o si algo del motor la recortó. Propuesta: que un escrito sin petición de levantamiento quede NO LISTO. Es un freno nuevo, y lo decide Yesid.
- **N24-2:** el revisor marcó como cita falsa la cláusula sexta del contrato FAMISANAR (S-13-1-03-1-04958). El texto de esa cláusula está en la base del PC, no en el repositorio: hay que compararlo allá.
- Las decisiones que seguían abiertas siguen igual (ver la nota de la batería 71cab92a).

#### LO QUE SIGUE

- Con el Excel nuevo: medir NO LISTO y revisar si la regla del caso cambió los escritos de N18 y N19.

#### CHANGELOG

- `app/services/reglas_casos_fno.py`: `_RE_CODIGO_CON_ESPACIOS` no junta «DE/SE/IN/ME/EX» + año.
- `app/services/glosa_service.py`:
  - `_texto_del_cups` (el tramo del principal) en las tres extracciones del CUPS y en la del texto del Dispensario;
  - `regla_del_caso_que_decide_el_auditor` y su inyección al system prompt;
  - el defecto `niega_lo_que_decide_el_auditor` en `_defectos_que_bloquean` y `_bloquea`;
  - el encabezado de Groq cede ante la «REGLA DE ESTE CASO».
- `app/services/few_shot_gold.py`: `afirma_soportes` con «SE ENCUENTRA EN EL EXPEDIENTE», «EN EL EXPEDIENTE… SE ENCUENTRA LA TOTALIDAD», «DOCUMENTAL APORTADO» y «CUENTA CON LA EPICRISIS».
- `app/services/glosa_ia_prompts.py`:
  - `sin_soportes` también sin texto de soportes;
  - la regla 3 del aviso de expediente;
  - 2.ter, ARGUMENTO CENTRAL del SO, 8.septdecies(b) y `FALLBACK_SIN_SOPORTES`.
- `app/services/banco_respuestas_hus.py`: `bloque_banco_respuestas(…, sin_soportes)`.
- `app/services/multi_codigo.py`:
  - segundo intento de la sección adicional que afirma soportes, revisado sobre el texto limpio;
  - la regla del caso con `con_regla_del_auditor`.
- `app/services/anexos_soportes.py`: `el_servidor_tiene_soportes`.
- `app/services/glosa_service.py` (revisión):
  - `_sin_soporte_alguno` en el freno, el segundo intento, los ejemplos y la regla ④;
  - `_texto_del_cups` solo con un renglón propio;
  - la regla del caso con `texto_ia`.
- `app/services/glosa_ia_prompts.py`: `build_user_prompt(…, soportes_en_el_servidor)`.
- Pruebas:
  - nueva `test_lo_que_mostro_la_bateria_1775d4c6.py` (48);
  - `test_las_plantillas_que_afirman_soportes.py` (entra la CO-G08);
  - `test_lo_que_aprobo_yesid_el_30_09.py` («con soportes» trae el inventario).
