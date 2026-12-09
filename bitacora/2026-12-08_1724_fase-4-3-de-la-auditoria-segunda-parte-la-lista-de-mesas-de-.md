### La Fase 4.3 de la auditoría, segunda parte: la lista de mesas de conciliación ya no pregunta por cada mesa (08-12)

**08-12-2026.** Es del frente del Motor de Glosas: el plan de la auditoría de Yesid (P-311,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3h). En la bitácora de la Fase 4.1 había
quedado pendiente contar los listados de los otros módulos (conciliación y radicación).

**Lo que se hizo.**

- Se contaron las consultas de 8 listados de conciliación, agenda y radicación, con 10 y con
  40 filas inventadas. Siete no crecen.
- **La lista de mesas de conciliación sí crecía:** hacía una consulta más por cada mesa, para
  sacar sus cifras (12 consultas con 10 mesas y 42 con 40). La pantalla pide 50 mesas, o
  sea 51 consultas, y el calendario pide 100. Ahora saca las cifras de todas las mesas con
  una sola consulta: 3 consultas, sean 10 o 40 mesas.
- Cada mesa sale con las mismas cifras de antes: la cuenta es la misma que usa la pantalla
  de una mesa.

**Cómo se probó.**

- La prueba nueva (12 pruebas) deja quietos los 8 listados, comprueba que traen filas y que
  las cifras de la lista son las de cada mesa, con los casos raros (mesa vacía, repartida de
  más, con aviso, sin cuenta contable, con nota crédito).
- La lista trae solo las columnas de las cifras, no los textos largos de cada renglón: con
  50 mesas juntas pesarían en memoria.
- Se dañó el arreglo a propósito de 6 maneras, y la prueba lo notó las 6.
- Las 852 pruebas de la mesa que ya existían: pasan.
- Batería completa: **VERDE** en `449d4401e` (la punta, encima del #1450): 38.353 pruebas y
  los 347 casos del juego dorado; la cobertura de `glosa_service.py` sigue en 87,82 % (el
  piso es 87,50 %). Tardó 25 minutos. La primera corrida se perdió a la mitad porque se
  reinició el contenedor; esta es la segunda.

#### PENDIENTE
- Cuánto tardan los listados con los datos de verdad: es la medición 4.2, en el PC.

#### LO QUE SIGUE
- La etapa 3 de la Fase 2, si Yesid quiere que siga (P-311, punto 7).

#### CHANGELOG
- `app/services/mesa_conciliacion.py`: `resumenes` (las cifras de varias mesas con una
  consulta, solo con las columnas de `_COLUMNAS_DE_LAS_CIFRAS`) y `_cifras_de` (la cuenta,
  que comparte con `resumen`).
- `app/api/routers/conciliacion.py`: `GET /conciliaciones/mesa` usa `resumenes`.
- `tests/test_api/test_los_listados_de_conciliacion_no_preguntan_por_cada_fila.py` (nueva).
