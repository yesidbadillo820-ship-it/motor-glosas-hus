### La segunda medición del 07-12: el quality gate manda a Claude, y por dónde llegan los análisis sin factura (07-12)

**07-12-2026.** Es del frente del Motor de Glosas (P-309, la medición de «Analizar», y
P-295, la semana del quality gate). Con el #1440 desplegado a las 11:15, Yesid corrió
`MEDIR_TIEMPOS_DE_ANALIZAR.cmd` con `--rips` para el 01-12 y para el 05-12 al 07-12, y
pegó lo que salió.

**Lo que mostró.**

- **El 01-12:** en ninguno de los 148 análisis del Dispensario que llegaron sin número de
  factura el texto de la glosa nombraba la factura. La medición lo decía mal escrito:
  «nombraba ninguna en 148».
- **El 07-12, de 7:56 a 11:20:** 50 análisis. A 35 les faltó la fecha del servicio, todos
  sin número de factura (FAMISANAR 34, el Dispensario 1), y en ninguno el texto nombraba
  la factura. El bloque D decía «en esos días no le faltó a ninguna factura», que no era
  cierto. Los 15 de SALUD TOTAL, con el texto fijo del motor, sí tuvieron la fecha.
- **Claude escribió 22 de los 35 escritos que hizo la IA**, con 35,5 s por llamada (Groq
  tardaba 8,8 s el 01-12), y ningún análisis tuvo «reintento por defectos». No se cambió la
  IA principal. Es la semana del quality gate: Yesid encendió la bandera el 02-12 (P-295).
  Con la bandera, el gate escoge la IA, y la glosa que él llama «compleja» va primero a
  Claude, que es la IA de pago:
  - toda la de FAMISANAR, POSITIVA, FOMAG, SUMIMEDICAL, la PPL, la Policía, el Dispensario
    y las demás de las Fuerzas Militares;
  - la de las demás entidades desde $ 1 millón, ratificada o extemporánea, con dos códigos
    o más, sin código o de más de 800 letras.

  El gate pide, revisa y vuelve a pedir él mismo: por eso no hubo reintentos del motor.
  **La guía de F6 no decía lo de las entidades cuando Yesid encendió la bandera.** Se le
  dijo a Yesid, y queda anotado en P-295: va contra G-24 si la semana gasta más de lo que
  él quiera pagar.

**Qué se hizo** (rama `opencode/medicion-gate-y-sin-factura`; solo la medición, que solo
lee, y las guías; el motor no se tocó):

- La medición dice, con la bandera del gate encendida, en cuántos análisis y cuántos
  escribió Claude, y qué glosas manda el gate a Claude. Una prueba comprueba que el motor
  lo siga haciendo así: si alguien lo cambia, avisa para cambiar la frase y la guía.
- De los que llegaron sin número de factura, dice **por dónde llegaron** y de dónde debía
  salir la factura en ese camino: la lista de conceptos de «Analizar glosa», una fila del
  DGH pegada, otra fila de Excel pegada, un texto pegado o escrito, una glosa guardada en
  el motor («Responder en Analizar», «Re-analizar» o «Rehacer»), la importación masiva o
  el robot de Salud Total. La grabación no guarda el camino: se deduce de la etapa y de la
  forma del texto, y el informe lo dice así.
- **La causa más probable, sin comprobar en el PC:** la fila del DGH pegada (el código de
  glosa y el número del concepto, sin la factura). El 19-11 había 2.896 glosas sin
  factura hechas así (PN-61). El motor sabe la factura por el número del concepto, pero
  solo la usa al guardar el escrito (`concepto_que_nombra_el_texto`, en
  `_persistir_y_responder`), no antes de buscar los soportes y el RIPS. Una prueba fija
  que hoy es así, para que la frase del informe no quede vieja.
- Cuenta como factura nombrada también el número que va solo en la primera celda de una
  fila pegada («576726<tab>CO0701…»), como lo hace el rescate de la ruta. Antes la medición
  podía decir «ninguna» donde el motor sí buscaba. Una prueba compara las dos.
- Las frases: «En ninguno de los 148 el texto de la glosa nombraba la factura», y el
  bloque D dice que a esos análisis no hay factura que buscar.
- Guías: `docs/QUALITY_GATE_F6.md` (qué manda el gate a Claude y lo del 07-12) y
  `docs/TIEMPOS_DE_ANALIZAR.md`. Registro: nota en P-295. Tablero: F6 y P-309.

**Cómo se probó:** 278 pruebas de la medición, con las nuevas (el gate, por dónde llegó,
la fila del DGH, la primera celda, la comparación con la ruta y con el motor, y lo que el
motor manda a Claude). Se deshizo cada parte a propósito, y las pruebas lo notaron (14 de
14). Se miró el informe con datos armados como los del 07-12. **Sin comprobar:** en el PC.

**Después, el mismo día: la medición de la semana del gate.** Yesid corrió
`MEDIR_QUALITY_GATE.cmd --desde 2026-12-02 --hasta 2026-12-07`:

- 336 análisis, 267 con la bandera. NO LISTO de 37,2 % a 40,8 %, y 99 los puso el gate.
- Claude: 59 llamadas y US$ 5,82, unos 10 centavos cada una. Antes, ninguna.
- De 16,3 a 25,9 segundos por análisis.
- El gate corrió 312 veces, aprobó 186. Lo que más falló: citas (169), citas truncadas
  (105), referencias colgantes (100), contratos inventados (59) y valores inventados (42).

Esa herramienta decía «Llamadas a la IA (todas)», y la tabla de costos solo anota a Claude
(Groq es gratis y no queda ahí). Se corrigió: dice «Llamadas a Claude» y lo explica.
Además nombra las citas que el gate dio por inválidas. Solo sale lo que tiene forma de
norma, nada del escrito ni del paciente. Con eso se puede ver si los 99 NO LISTO tenían
razón, que es lo primero que pide P-295. Pruebas en `tests/test_tools/test_medir_quality_gate.py`
(18; se deshizo cada parte y lo notaron, 6 de 6).

*Cuenta gruesa de Claude, no medida:* a unos US$ 0,22 por análisis que escribe Claude, un
día como el 01-12 del Dispensario (149 análisis) costaría unos US$ 30 con el gate.

#### PENDIENTE
- Que Yesid decida P-295 con los números: seguir la semana del gate hasta el 09-12, o
  apagarlo antes con el archivo de la reversa. Antes de decidir conviene correr otra vez
  `MEDIR_QUALITY_GATE.cmd`, ya con la versión que nombra las citas inválidas.
- Que Yesid corra la medición nueva (07-12 y 01-12) para saber por dónde llegaron sin
  factura los 34 de FAMISANAR y los 148 del Dispensario.
- Lo de antes sigue: el RIPS de la HUS0000573099 (la fecha de 2024) y lo vencido de
  POR_VENCER.

#### LO QUE SIGUE
- Con «por dónde llegaron», arreglar ese camino para que el análisis lleve la factura. Si
  sale «una fila del DGH pegada», que la ruta use la factura del concepto (las reglas de
  PN-61: concepto guardado, de una sola factura y con el mismo código) **antes** de buscar
  los soportes y el RIPS, y no solo al guardar. Si es una glosa guardada sin factura, el
  arreglo va en lo que la guardó. *Lo propone Claude*; no se hace sin los números.

#### CHANGELOG
- `tools/medir_tiempos_de_analizar.py`: `LoQueEntro` (lo que se mira de lo que entró),
  `Grabado.con_gate` y `Grabado.por_donde`, `por_donde_llego` y sus caminos,
  `es_una_fila_del_dgh`, `DE_DONDE_SALE_LA_FACTURA`, `facturas_que_nombra` con la primera
  celda (sin CUPS ni plata), `_los_sin_numero` (frases y caminos), `_con_el_gate` y el
  bloque D sin factura que buscar.
- `tests/test_tools/test_medir_tiempos_de_analizar.py`: `_grabar(..., banderas=)`,
  `_sin_numero(..., etapa=)`, `TestPorDondeLlego` (con la fila del DGH comparada con la
  del motor, y que el motor mira el concepto solo al guardar), `TestConElGate`, la
  comparación con `_facturas_candidatas` y las frases nuevas.
- `tools/medir_quality_gate.py`: «Llamadas a Claude (la IA de pago)» y «Dólares de
  Claude», la nota de Groq, `citas_del_motivo` y `Medicion.citas_invalidas`.
- `tests/test_tools/test_medir_quality_gate.py`: las citas del motivo, el renglón de las
  citas sin datos personales, los rótulos de Claude y que la tabla de costos solo la
  llena Claude.
- `docs/QUALITY_GATE_F6.md`, `docs/TIEMPOS_DE_ANALIZAR.md`, `docs/DECISIONES_DEL_AUDITOR.md`
  (P-295) y `PROYECTO.md`.
