### El motor no acepta nada, la tarifa de quemados y lo que el motor le dictaba mal a la IA (24-11) (Claude Code)

**La decisión.** Claude propuso aceptar $ 465.300 de PROTEGER (lo que pasaba la
tarifa del Acuerdo 03 de 2018) y las dos VDRL de SURA ($ 53.400). Yesid: «desde el
motor no vamos aceptar nada ni parcial ni nada». Quedó como **MG-25**: Claude no
propone aceptar, los escritos defienden toda la glosa y, si falta con qué, Claude
busca el dato (G-56).

**PROTEGER (HUS0000574344): con qué se defiende el 100 %.** El segundo comando
sobre las resoluciones del HUS en `\\Prime` trajo completos los correos de Costos
y de Contratación del HUS de enero de 2020. Citan dos actos:
- el Acuerdo de Junta Directiva No. 03 del 14-02-2018, art. 1, parágrafo primero:
  «Los servicios de la Unidad de Quemados serán facturados a la tarifa establecida
  en el Decreto 2423 de 1996 (SOAT) (Compilado en el Decreto 780 de 2016…, Anexo
  técnico 1.) vigente, más el 15%.»;
- la Resolución 159 del 14-03-2018: las tarifas institucionales «serán ajustadas
  anualmente de acuerdo al incremento del SMLMV…, con base en lo establecido en el
  Decreto 2423 de 1996».

En el Decreto 2423, el 38625 (cuidado intermedio, Unidad de Quemados) son 26,64
salarios mínimos diarios.
- Con el salario mínimo de 2026 ($ 1.750.905, Decreto 1469 de 2025, mantenido por
  el Decreto 159 de 2026) dan **$ 1.554.800 por día**. El HUS cobró $ 1.553.800, y
  además sin el 15 % que el acuerdo permite.
- La hoja del HUS de 2025 lo confirma: 26,64 → $ 1.264.100, con el código 106M02.
  La cadena del HUS (de 2020 a 2025, con el aumento del mínimo de cada año) es la
  que tiene el DGH.
- La propuesta de 2026 a la Policía (mallas de 2026) pone el 106M02 en «UVB +
  15%», $ 1.399.090. Es otra lectura del mismo acuerdo, que no cuadra con lo que
  cobra el DGH: si PROTEGER la conoce, la puede usar en la conciliación.
- **Mismo día, en la mañana, Claude escribió que 23,37 eran salarios mínimos.**
  Estaba mal: son UVT (Decreto 2644 de 2022). Ya se corrigió en
  `bitacora/2026-11-24_1025_…`.

**Lo que se arregló en el motor** (rama `claude/fix-import-audit-issues-xRJw7`):
1. **La tarifa de la Unidad de Quemados.** Con un 106M02, 107M02, 111A01 o 125A01
   (o «paciente quemado» en el servicio), la regla que recibe la IA cuando la
   entidad paga el SOAT pleno trae el acuerdo, la resolución, los salarios
   diarios y la tarifa de 2025 y 2026. Le pide defender toda la diferencia. El
   escrito ya no queda NO LISTO por falta de la tarifa.
2. **El recuadro ya no empuja a aceptar.** Decía «use «✓ Aceptar 100%»… El motor no
   recomienda defender el 100 %». Además decía «Sin contrato, ese es el manual que
   rige» (el SOAT), al revés de MG-06.
3. **El «par académico» (P-63).** El motor le decía a la IA, en toda glosa CL o
   PE, que la Res. 2284 exige el concepto de un par de la misma especialidad y le
   exigía nombrar al menos un vicio. El motor no tiene ese texto y la Res. 2284
   que se pudo leer no lo dice. Se quitó.
4. **La Ley 23 de 1981.** El prompt decía «Art. 11 (decisión independiente)» y
   «PREVALENCIA DEL CRITERIO MÉDICO (Ley 23/1981 Art. 11…)». El art. 11 es la
   actitud de apoyo ante el paciente, y la IA terminó citando el art. 17, que es
   el de la enfermedad crónica. Ahora el prompt pone el art. 10 (los exámenes
   indispensables para el diagnóstico) y la autonomía con la Ley 1751, art. 17.

**Comprobado:**
- `test_la_entidad_ya_paga_el_soat_pleno.py`: pasan sus 49 pruebas.
  - Con la detección de quemados apagada, fallan las 8 que la cuidan.
  - PROTEGER, con la IA de mentira, recibe la tarifa y queda solo en REVISAR.
  - Una estancia que no es de quemados y no tiene tarifa sigue NO LISTO.
- `test_el_prompt_no_le_atribuye_a_la_norma_lo_que_no_dice.py`: pasan sus 6
  pruebas; con el prompt de antes fallan las 6.

**Lo que hizo otra sesión el mismo día (UISALUD).** Tomó MG-22 (no inventar un
contrato) y MG-23 (el aviso «DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN UVB», con
la norma: el SOAT es obligatorio sin acuerdo «en la atención inicial de urgencias»,
Decreto 780 de 2016, art. 2.5.3.6.1). Por eso las de esta nota son MG-24 y MG-25.
Su segundo intento le dice a la IA «Esa diferencia la decide el gestor»: choca con
MG-25 y lo decide Yesid (P-251). Para que no le quite la defensa a PROTEGER, la
regla de quemados le pide a la IA nombrar el Decreto 2423 por su número, sin «manual
tarifario SOAT», «SOAT pleno» ni «Circular 047», que es lo que dispara ese segundo
intento. Una estancia de varios días en la Unidad de Quemados no es la atención
inicial de urgencias; si la glosa dice que lo fue, la regla le pide no escribirlo.

**Otra cosa del mismo día:** el número P-248 lo usaron dos sesiones. La pregunta
del XML de la factura (de esta sesión) pasó a **P-250**; P-248 y P-249 son las de
NUEVA EPS.

#### PENDIENTE
- **P-251:** lo que queda de cuando el motor proponía aceptar.
  - Cinco recuadros más siguen diciendo «El motor no recomienda defender el 100
    %».
  - El texto fijo del cobro doble dice «RECONOCE ESE VALOR».
  - Los botones de aceptar siguen en «Analizar».
- El acuerdo escaneado y la Resolución 159 no los leyó Claude. El texto es el de
  los correos del HUS que los citan. Si Yesid sube
  `TARIFA_106M02_ESCANEADOS.pdf`, se confirma.
- El análisis agrupado (MG-24) va en el mismo PR: `bitacora/2026-11-24_1233_…`.

#### LO QUE SIGUE
- Que Yesid fusione el PR, corra `tools\autodeploy_motor_local.cmd YA` y analice
  SURA y PROTEGER con «⚡ Analizar todos», todo en «⚖ Defender».
- Con el mismo PR, «⚡ Analizar todos» en las facturas grandes (FAMISANAR vence el 27-11).

#### CHANGELOG
- `app/services/soat_pleno_reconocido.py`:
  - `SOAT_DE_QUEMADOS`, `SMLMV`, `servicio_de_quemados()`, `tarifa_de_quemados()`;
  - `regla_para_la_ia(texto_glosa)` con el punto 4 de quemados;
  - los textos del recuadro.
- `app/services/glosa_service.py`: la regla recibe el texto de la glosa; con
  quemados, `con_tarifa_propia`.
- `app/services/glosa_ia_prompts.py`: fuera el vicio del par académico; la Ley 23
  corregida.
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py` (clase
  `TestLaUnidadDeQuemados` y dos pruebas cambiadas) y
  `tests/test_services/test_el_prompt_no_le_atribuye_a_la_norma_lo_que_no_dice.py`
  (nueva).
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-24, MG-25, P-247 decidida, P-63, P-250
  (antes P-248) y P-251.
