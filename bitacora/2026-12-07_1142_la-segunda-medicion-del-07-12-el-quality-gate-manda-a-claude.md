### La segunda medición del 07-12: el quality gate manda a Claude, por dónde llegan los análisis sin factura y la fila del DGH trae su factura (07-12)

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

**Qué se hizo primero** (rama `opencode/medicion-gate-y-sin-factura`; en esta parte, solo
la medición, que solo lee, y las guías; el cambio del motor va más abajo, en «La fila del
DGH trae su factura»):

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
  factura hechas así (PN-61). El motor sabía la factura por el número del concepto, pero
  solo la usaba al guardar el escrito (`concepto_que_nombra_el_texto`, en
  `_persistir_y_responder`), no antes de buscar los soportes y el RIPS. Eso se arregló el
  mismo día (más abajo), y la prueba que fijaba lo de antes ahora fija lo nuevo, para que
  la frase del informe no quede vieja.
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

**Yesid decidió, con esos números:** «dejelo hasta el 09-12, siga con lo pendiente». El
gate sigue encendido hasta el 09-12, y queda anotado en P-295.

**La fila del DGH trae su factura** (lo hizo Claude, con ese «siga con lo pendiente»).
Cuando se pega la fila del DGH (el código de glosa y el número del concepto) o se escoge
el concepto en la lista, el motor sí sabe la factura: la del concepto guardado (PN-61).
Pero solo la usaba al guardar el escrito en su glosa del libro (PN-82), cuando ya estaba
escrito sin los soportes y sin la fecha del RIPS. Ahora la ruta la averigua antes de
calentar el índice y la usa si el campo llegó vacío y el texto no da otra.

- Si el número es de dos facturas, de otro código o de un concepto que no está, no se
  adivina: se analiza como antes.
- La factura del texto y la del campo siguen mandando.
- Con esa factura los frenos del motor actúan igual que cuando el gestor la escribe a
  mano.
- Pruebas en `tests/test_api/test_la_fila_del_dgh_trae_su_factura.py`: 10, estables en
  paralelo. Se deshizo cada parte y lo notaron (5 de 5).
- Pasaron también las 149 pruebas vecinas de la ruta de «Analizar».

La medición de tiempos lo dice: hasta la versión del 07-12 el motor miraba el número del
concepto solo al guardar; desde esa versión, también antes de los soportes. **Sin
comprobar:** que esa sea la causa de los 34 y los 148. Lo dirá la medición en el PC.

#### PENDIENTE
- Al cerrar la semana del gate (09-12): correr otra vez `MEDIR_QUALITY_GATE.cmd`, ya con
  las citas inválidas, para que Yesid decida P-295.
- Que Yesid corra la medición nueva (07-12 y 01-12) para saber por dónde llegaron sin
  factura los 34 de FAMISANAR y los 148 del Dispensario, y después de desplegar, un día de
  análisis para ver si dejan de llegar sin factura.
- Lo de antes sigue: el RIPS de la HUS0000573099 (la fecha de 2024) y lo vencido de
  POR_VENCER.

#### LO QUE SIGUE
- Si la medición dice que llegaron por otro camino (una glosa guardada sin factura, la
  importación masiva), arreglar ese camino. *Lo propone Claude*; no se hace sin los
  números.

#### CHANGELOG
- `tools/medir_tiempos_de_analizar.py`: `LoQueEntro` (lo que se mira de lo que entró),
  `Grabado.con_gate` y `Grabado.por_donde`, `por_donde_llego` y sus caminos,
  `es_una_fila_del_dgh`, `DE_DONDE_SALE_LA_FACTURA`, `facturas_que_nombra` con la primera
  celda (sin CUPS ni plata), `_los_sin_numero` (frases y caminos), `_con_el_gate` y el
  bloque D sin factura que buscar.
- `tests/test_tools/test_medir_tiempos_de_analizar.py`: `_grabar(..., banderas=)`,
  `_sin_numero(..., etapa=)`, `TestPorDondeLlego` (con la fila del DGH comparada con la
  del motor, y que el motor mira el concepto al guardar y antes de los soportes),
  `TestConElGate`, la comparación con `_facturas_candidatas` y las frases nuevas.
- `app/api/routers/analizar.py`: `_factura_del_concepto_del_libro`, y `_analizar_impl` la
  averigua antes de calentar el índice y la usa si el texto no da otra.
- `tests/test_api/test_la_fila_del_dgh_trae_su_factura.py` (nueva).
- La primera batería salió ROJA por una prueba que lee el código
  (`test_el_lote_entrego_17_de_22.py`): busca la primera pregunta por el renglón
  escogido y encontraba la de la función nueva. La función la escribe distinto; la
  prueba no se tocó.
- `tests/test_api/test_revision_d_factura.py`: una ayuda borraba filas antes de que el
  proceso creara las tablas («no such table: historial») cuando le tocaba ser la primera
  prueba de su proceso. Ya pasaba sin este cambio (1 de cada 6 corridas del grupo en
  paralelo). Ahora pide el `client`: 10 de 10.
- `tools/medir_quality_gate.py`: «Llamadas a Claude (la IA de pago)» y «Dólares de
  Claude», la nota de Groq, `citas_del_motivo` y `Medicion.citas_invalidas`.
- `tests/test_tools/test_medir_quality_gate.py`: las citas del motivo, el renglón de las
  citas sin datos personales, los rótulos de Claude y que la tabla de costos solo la
  llena Claude.
- `docs/QUALITY_GATE_F6.md`, `docs/TIEMPOS_DE_ANALIZAR.md`, `docs/DECISIONES_DEL_AUDITOR.md`
  (P-295) y `PROYECTO.md`.
