### La Fase 4.1 de la auditoría: la estructura de la base la lleva Alembic (08-12)

**08-12-2026.** Es del frente del Motor de Glosas: el plan de la auditoría de Yesid (P-311,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3d). Sigue la orden del 07-12 en la noche:
«Sigue implementaciones hasta corregir todo lo solicitado…». La rama sale de la de la Fase 3.

**Lo que se hizo.**

- **Una migración reproduce la base desde cero.** La auditoría encontró que la estructura de
  la base se armaba a mano en cada arranque, y que la única migración de Alembic reventaba en
  una base vacía. Ahora `alembic/versions/base_08122026_…py` es la foto del modelo del
  08-12-2026: 65 tablas y 271 índices. La generó Alembic; a mano solo van dos índices que
  Alembic no sabe generar en SQLite (el de la factura sin espacios y el del orden de la
  Bandeja). La prueba los encontró faltando.
- **Una prueba compara las dos bases.** La que arman las migraciones y la que arma el modelo
  salen iguales: 336 objetos, tabla por tabla, columna por columna e índice por índice.
- **El arranque sella la base del PC sin tocarla.** Después de los arreglos de siempre, el
  motor anota en la tabla `alembic_version` que la base está en la migración base. No cambia
  ninguna tabla ni ningún dato. De ahí en adelante, un cambio de estructura va en una
  migración y llega solo al arrancar. Si algo falla, el motor arranca igual y la tarjeta
  «Estructura de la base (Alembic)» de «Diagnóstico» se pone en rojo.
- **Los arreglos del arranque quedan congelados.** Son 155 columnas que el arranque sabe
  agregar a una base vieja. La prueba falla si aparece uno nuevo.
- **De paso:**
  - el arranque le volvía a poner a `usuarios` dos columnas que el modelo ya había quitado
    (`workload` y `nota_workflow`); se quitaron esos dos arreglos, y nada las usa;
  - `alembic.ini` apuntaba a una base relativa a la carpeta desde la que se corriera el
    comando (el error de las dos bases del 20-08-2026); ahora Alembic usa la base del motor;
  - el «deshacer» de la migración base borraba las 65 tablas; ahora se niega.
  - una base que se quedó en la migración de mayo (si alguien corrió Alembic a mano)
    tiene todas las tablas: se sella igual, en vez de intentar crearlas otra vez.
- **Los N+1 de los listados (4.3), lo que se mide sin el PC.** Un N+1 es un listado que
  le pregunta a la base una vez por cada fila. Se contaron las consultas de los diez
  listados que más llama la página, con 10 glosas inventadas y con 40: ninguno crece.
  Una prueba lo deja así, y nombra el listado y cuántas consultas de más hace si alguno
  empieza a crecer.
- **Una herramienta para el PC, solo de lectura:** `tools\COMPARAR_LA_BASE.cmd` compara la
  base de verdad con el modelo y dice lo que falta, lo que sobra y si ya está sellada.

**Lo que salió mal en el camino, y cómo se arregló.**

- La migración base, tal como la generó Alembic, no traía los dos índices armados sobre una
  expresión. La comparación de Alembic no los ve en SQLite. Se agregó una segunda comparación,
  sentencia por sentencia, y ahí aparecieron.
- Se iba a avisar de una falla en «Alertas críticas», pero esa ruta no la muestra ninguna
  pantalla. El aviso quedó en «Diagnóstico», que sí se ve.

**Cómo se probó.**

- `tests/test_models/test_el_esquema_lo_lleva_alembic.py` (18 pruebas),
  `tests/test_tools/test_comparar_la_base_con_el_modelo.py` (7) y
  `tests/test_api/test_los_listados_no_preguntan_por_cada_glosa.py` (11).
- Se dañó el código a propósito de 12 maneras, y la prueba lo notó las 12.
- Batería completa: **VERDE** en `c64518b0b` (la punta, con la regla de `CLAUDE.md`):
  38.327 pruebas y los 347 casos del juego dorado; la cobertura de `glosa_service.py`
  quedó en 87,70 % (el piso es 87,30 %). Tardó 34 minutos.
- La primera corrida, en `bf36899ae`, salió ROJO por dos pruebas que miden tiempo, no
  por el código. La de los botones se pasó de su tope de 20 s (26,7 s). La del lote no
  alcanzó a hacer la tercera llamada en las 20 milésimas que espera. Las dos fallaron
  porque al lado corrían otras pruebas pesadas. Solas pasan (20 de 20), y la segunda
  corrida, sin nada al lado, salió VERDE. Desde ahí, mientras corre la batería no se
  corre nada más.

#### PENDIENTE
- El caso real: correr `tools\COMPARAR_LA_BASE.cmd` en el PC, antes y después de que el motor
  selle la base. Se espera «IGUAL AL MODELO», con `usuarios.workload` y
  `usuarios.nota_workflow` entre lo que sobra.
- Fase 4.2 y 4.4 (medir con datos reales, SQLite o PostgreSQL): necesitan el PC, y la
  última la decide Yesid (P-311, punto 4). De la 4.3 faltan los listados de otros módulos
  (mesas de conciliación, radicación).

#### LO QUE SIGUE
- Fase 5 (contratos en las rutas de glosas más usadas) y Fase 2 (partir `analizar`), en sus
  ramas.

#### CHANGELOG
- `alembic/versions/base_08122026_esquema_base_08_12_2026.py` (nueva), la de mayo
  (`ca03329c3e5b`) mira antes de quitar, `alembic/env.py` (la conexión del motor, sin
  `fileConfig` desde el arranque), `alembic.ini` (sin la base relativa) y `alembic/README`.
- `app/arranque/esquema_alembic.py` (nuevo): sellar y poner al día, y la tarjeta de
  «Diagnóstico».
- `app/arranque/ciclo.py`: llama a Alembic después de los arreglos de siempre; sin los dos
  ALTER de `usuarios`.
- `app/api/routers/diagnostico.py` y `static/index.html`: la tarjeta «Estructura de la base
  (Alembic)».
- `tools/comparar_la_base_con_el_modelo.py` y `tools/COMPARAR_LA_BASE.cmd` (nuevos).
- `tests/golden/alter_del_arranque.json` (las 155 columnas congeladas).
- `tests/test_api/test_los_listados_no_preguntan_por_cada_glosa.py` (nueva, 4.3).
- `CLAUDE.md`, «Notas técnicas útiles»: la estructura de la base la lleva Alembic; no se
  agrega un `ALTER TABLE` al arranque.
