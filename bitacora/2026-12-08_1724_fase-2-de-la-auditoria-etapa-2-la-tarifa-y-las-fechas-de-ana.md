### La Fase 2 de la auditoría, etapa 2: la tarifa y las fechas de `analizar` en su función (08-12)

**08-12-2026.** Es del frente del Motor de Glosas: el plan de la auditoría de Yesid (P-311,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3g). La rama sale de la de la etapa 1: una
etapa por PR, como pide el plan.

**Lo que se hizo.**

- Los 116 renglones que siguen a la etapa 1 quedaron tal cual en
  `GlosaService._preparar_tarifa_y_fechas`: la tarifa del contrato que no regía, la base SOAT,
  la fecha del anexo, el año del plan de beneficios y las páginas de los PDF radicados.
- `analizar` recibe de vuelta nueve valores con los mismos nombres, entre ellos los dos que
  lee por su nombre con `locals()` más abajo.

**Cómo se probó.**

- Los 116 renglones, comparados con el original renglón por renglón: idénticos.
- La red de la etapa (los 112 archivos que llaman a `analizar`, los que leen su texto y los
  de sus temas): 10.038 pruebas, pasan.
- Se dañó a propósito cada uno de los nueve valores que devuelve la etapa. La red notó seis; con dos
  pruebas nuevas, ocho de nueve. El noveno (la primera fecha SOAT) no cambia nada: más abajo
  se lee junto con el primer día del RIPS, que ya trae la misma fecha.
- **Lo que se aprendió:** la primera vez se dañó con la red de la etapa 1, armada con las
  palabras de esa etapa, y no notó la fecha del anexo: las pruebas de la factura de compra
  no estaban en ella. Cada etapa lleva su propia red.
- Batería completa: **VERDE** en `2600e9850` (la punta, encima del #1449): 38.341 pruebas y
  los 347 casos del juego dorado. La cobertura de `glosa_service.py` subió de 87,73 % a
  87,82 %, y el piso de la Fase 1.3 subió de 87,40 % a 87,50 %. Tardó 34 minutos.
- La primera corrida salió ROJO por una prueba que depende del reloj (la del robot de
  Mutual Ser: el portal falso rechaza el PDF subido «sin pausa», y con la máquina cargada
  la primera subida tardó lo suficiente para quedar). Al lado corrían, con la prioridad más
  baja, pruebas de la etapa 3. Sola pasa (55 de 55), y la segunda corrida, sin nada al
  lado, salió VERDE.

#### PENDIENTE
- Las siguientes etapas: lo que sigue antes de escribir en `self` (la entidad efectiva), el
  final de `analizar` (el armado del escrito) y el bloque gigante del medio, por partes.

#### LO QUE SIGUE
- La etapa 3 de la Fase 2.

#### CHANGELOG
- `app/services/glosa_service.py`: `_TarifaYFechas` y
  `GlosaService._preparar_tarifa_y_fechas` (116 renglones de `analizar`, tal cual).
- `tests/test_services/test_la_etapa_2_de_analizar_entrega_sus_fechas.py` (nueva): la fecha
  límite del anexo y el RIPS del plan leído una sola vez.
