### El control de calidad frena las citas que la norma no dice (23-11) (Claude Code)

**De dónde salió.** Es la primera factura en vivo, la HUS0000574652 (SURA ARL).
Ya analizada con «Analizar todos» y con el arreglo de los duplicados (PN-82), el
concepto CL0101 salió «✓ VALIDADO POR EL CONTROL DE CALIDAD», con «33 citas
contra corpus · 0 hallazgos». Traía tres citas que la norma no dice, y el propio
corpus del motor (`app/services/normativa_completa.py`) tenía con qué verlas.

Yesid: «sigue con el arreglo del control de calidad».

**Por qué pasaban las tres:**

| Lo que decía el escrito | Por qué pasaba |
|---|---|
| «EN VIRTUD DE LA LEY 1751/2015, ARTÍCULO 17, SE REAFIRMA QUE “LA AUTONOMÍA PROFESIONAL ES INALIENABLE…”» | «REAFIRMA» no estaba entre los verbos que hacen revisar una cita: ni se miraba |
| «LA RESOLUCIÓN 2284/2023 … RECUERDA QUE “LA AUDITORÍA ADMINISTRATIVA CARECE DE POTESTAD…”» | La frase sí está en el corpus, pero como de la Sentencia T-171 de 2018. Se buscaba en todo el corpus junto |
| «EL ARTÍCULO 105 DE LA LEY 1438/2011 PROHÍBE LA INTROMISIÓN EN EL ACTO MÉDICO» | El revisor compara con una lista de temas con nombre, y la intromisión no estaba en ella. El corpus dice desde el 25-08 que eso no se le atribuye al 105 |

**Qué se hizo** (rama `claude/fix-import-audit-issues-xRJw7`).
`app/services/citation_verifier.py` revisa más, sin reescribir nada:
- Una cita entre comillas detrás de «REAFIRMA» se revisa como las demás. Si no es
  el texto de la norma, es hallazgo GRAVE.
- Si la oración nombra UNA norma antes de la cita, la frase tiene que estar en esa
  norma. Si está en otra, el hallazgo dice de cuál es: «El escrito se la atribuye
  a la Resolución 2284 de 2023, y esa frase no está en ella: es de la Sentencia
  T-171 de 2018».
  - No acusa cuando la cita trae su referencia detrás, ni cuando la oración nombra
    dos normas o una que el corpus no tiene.
- La intromisión o interferencia en el acto médico queda en la lista de temas.
  Atribuírsela al art. 105 de la Ley 1438 es hallazgo GRAVE. Al art. 17 de la Ley
  1751 no, porque ese sí prohíbe «todo constreñimiento, presión o restricción».
- Un hallazgo GRAVE deja el escrito NO LISTO, como siempre.

**Comprobado:**
- Con el texto de la HUS0000574652 salen los tres hallazgos, y el escrito queda NO
  LISTO.
- El mismo escrito, corregido como se le indicó a Yesid, sale sin hallazgos.
- Sobre los 22 escritos reales del juego dorado, el revisor nuevo da lo mismo que
  el viejo: no marca nada de más.

#### PENDIENTE
- Los escritos de la VDRL (conceptos 2 y 3 de la misma factura) dicen que «el
  protocolo de riesgo biológico incluye el VDRL», sin nombrar el protocolo, y que
  eso lo cubren el Decreto-Ley 1295/1994, la Ley 1562/2012 y la Ley 776/2002.
  Este arreglo no lo ve:
  - una afirmación sobre lo que dice un protocolo sin nombre no tiene con qué
    compararse;
  - «CUBRIÉNDOSE CON» no es una forma de atribuir que el revisor reconozca.

  Qué cuenta como «fuente con nombre» lo debe decidir Yesid antes de frenarlo.
- **El «vicio de ausencia de concepto técnico especializado».** El motor lo alega
  en las glosas de pertinencia (CL y PE): dice que la entidad debía traer el
  concepto de un auditor de la misma especialidad, según la Res. 2284/2023, Anexo
  Técnico 3 (`glosa_ia_prompts.py`). El corpus no tiene ese texto para
  comprobarlo. Seguir alegándolo es una decisión jurídica de Yesid.
- Dos pruebas de `tests/test_services/test_seed_clausulas_al_arranque.py`
  (cláusulas de AURORA) fallan cuando se corren solas, también sin este cambio.
  Dependen del orden: en la batería completa pasan.

#### LO QUE SIGUE
- Que Yesid fusione el PR. Desde ahí, un escrito con estas citas sale NO LISTO en
  vez de VALIDADO.
- La HUS0000574652: Yesid corrige los escritos con «Refinar», decide lo de la VDRL
  y radica a más tardar el 27-11.

#### CHANGELOG
- `app/services/citation_verifier.py`:
  - `PAT_CITA_ATRIBUIDA` lleva el verbo REAFIRMA(N);
  - `DOCTRINAS_CON_NOMBRE` tiene una fila para la intromisión o interferencia en
    el acto médico;
  - funciones nuevas `_texto_de_la_entrada`, `_norma_que_nombra_antes`,
    `_cita_de_otra_norma` y `_con_articulo`, llamadas en la revisión de las citas
    literales. El hallazgo nuevo es `CITA_LITERAL_FALSA` con
    `forma="de_otra_norma"`: lleva forma para que ninguna red le quite las
    comillas.
- `tests/test_services/test_las_citas_que_la_norma_no_dice.py` (13 pruebas).
