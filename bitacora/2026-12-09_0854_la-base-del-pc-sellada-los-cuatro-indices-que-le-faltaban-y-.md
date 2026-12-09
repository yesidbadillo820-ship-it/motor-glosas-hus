### La base del PC sellada, los cuatro índices que le faltaban y el informe de decisiones pendientes (09-12)

**Lo que corrió Yesid en el PC esta mañana, y lo que mostró.** Después de fusionar del #1444
al #1452, corrió el autodespliegue con «YA», COMPARAR_LA_BASE, MEDIR_TIEMPOS_DE_ANALIZAR (07-12
y 01-12, con `--rips`) y MEDIR_QUALITY_GATE (02-12 a 07-12).

- **La base.** La primera comparación salió «todavía NO está sellada», sin la columna
  `usuarios.version_de_sesion` y sin cuatro índices. El registro del autodespliegue
  (`data\autodeploy.log`) mostró que el «YA» sí aplicó el código y reinició el motor a las
  8:19-8:20. La comparación se corrió mientras el motor nuevo arrancaba: el autodespliegue lo
  da por arriba apenas ve el proceso, sin esperar a que termine de arrancar. La segunda
  comparación ya decía «sellada y al día (base_08122026)», con la columna puesta. Faltaban
  solo los cuatro índices.
- **Los cuatro índices** (`ix_glosas_adres_cuenta_valor`, `ix_glosas_adres_glosa_total`,
  `ix_glosas_adres_requiere_asignacion` e `ix_mesa_conciliacion_lineas_glosa_id`): la base
  del PC nunca los tuvo. `create_all` no le agrega un índice a una tabla que ya existe, ningún
  ALTER del arranque los creaba, y el sello de la Fase 4.1 los daba por hechos. Era un
  defecto de esa fase: después del sello habrían seguido faltando. Arreglado con la primera
  migración encima de la base, `indices_pc_09122026`, que los crea solo si no están. En una
  base nueva no hace nada, y no se deshace (los cuatro son parte de la base).
- **Lo que «sobra»** (las tablas `agentes` y `noticias_salud`, y `usuarios.workload` y
  `usuarios.nota_workflow`) y los diez «tipos distintos» no estorban: así lo dice la
  herramienta, y no se tocaron.
- **La fecha del RIPS (P-309, P-185).** De las 3 facturas del 01-12 sin la fecha del
  servicio, la HUS0000573099 y la HUS0000577180 sí tienen el RIPS en el servidor de
  facturación electrónica. Desde el 04-12 el análisis lo busca allá (#1426). Los 148 del
  Dispensario y los 52 de FAMISANAR sin número de factura son de antes del #1440 y el #1444.
- **No cuadra (lo vio Claude, sin comprobar):** el RIPS de la HUS0000573099 (POSITIVA) dice
  ingreso el 17/10/2024 y está en la carpeta de octubre de 2026. Si el año está mal, el motor
  le da el contrato de 2024.
- **El quality gate (P-295).** 346 análisis (277 con la bandera); NO LISTO 41,0 % (antes
  37,2 %), 104 por el gate; Claude 73 llamadas y US$ 7,00; 28,1 s por análisis (antes 16,3).
  De las 47 citas frenadas, 34 son normas que el registro del motor tiene derogadas (Res.
  3047 de 2008 y 4331 de 2012 por la 2335 de 2023; Res. 2275 de 2023 por la 948 de 2026):
  ahí el gate tuvo razón. Las 7 de la Res. 2284 y las 5 del art. 105 de la Ley 1438 se
  frenaron por lo que el escrito les atribuye; la medición no dice en qué glosas, así que no
  se pudieron revisar. La decisión va en el informe (grupo A).

**Arreglos de este cambio:**

- `alembic/versions/indices_pc_09122026_…py`: la migración de los cuatro índices.
- `tools/comparar_la_base_con_el_modelo.py`: con la base sin sellar, dice qué hacer: esperar
  a que la página vuelva a abrir y correrlo otra vez; si el motor ya se reinició y sigue
  igual, mirar «Diagnóstico»; si no se reinició (el «YA» no reinicia cuando el disco ya
  estaba al día), `tools\ACTUALIZAR_PAGINA.cmd`.
- `tools/medir_tiempos_de_analizar.py`: decía que el arreglo de la factura de la fila del DGH
  regía «desde el 07-12»; se fusionó el 09-12 (#1444). Ahora lo dice así, y que lo analizado
  antes de que el motor se reiniciara con esa versión va sin el arreglo.

**El informe de decisiones pendientes.** Yesid: «sacame un informe detallado y por decidir de
todas las desiciones pendientes al momento». Se entregó en Word con el membrete de SINAC
(INFORME_DECISIONES_PENDIENTES_09122026.docx), sin destinatario ni firma, porque es un
informe de trabajo.

- Se leyeron uno por uno los 287 puntos de la sección 7 del registro. 97 ya estaban
  respondidos: 56 con su marca y 41 sin ella, aunque su respuesta está escrita con otra forma,
  en una decisión posterior o en la malla del 18-11. Quedan 190, y 6 del tablero: 196.
- Van en siete grupos para contestar por grupo:
  - A, para decidir hoy (8): P-295, P-309, P-264, P-262, P-44, P-199, P-74 y P-284;
  - B, para confirmar lo que ya se aplica (57);
  - C, para pasar a otra persona (14);
  - D, viejas para cerrar (11);
  - R, las que resuelve Claude por PU-35 y G-56 (54);
  - E, las demás de él (40);
  - F, las que esperan un caso o una medición (12).
- Con la malla del 18-11, que ya está en el motor, quedaron respondidas dos preguntas que
  seguían abiertas:
  - P-06: el subsidiado de COOSALUD va hasta el 30-04-2027;
  - P-31: no hay contrato nuevo con el Dispensario después del 30-07-2026, así que sigue
    DS-09.
- La P-44 quedó reducida a FOMAG (la malla dice −15 % y el Acta 012, −20 %) y dos bordes
  viejos.
- *Lo propuso Claude* en cada punto del informe; ninguna propuesta es una decisión.

#### PENDIENTE

- Fusionar el PR de este cambio y, en el PC, `autodeploy_motor_local.cmd YA`, esperar a que
  la página abra y `COMPARAR_LA_BASE.cmd`. Tiene que decir «sellada y al día
  (indices_pc_09122026)» e «IGUAL AL MODELO».
- Las respuestas de Yesid al informe, empezando por el grupo A. La P-295 tenía fecha: hoy.
- Marcar en el registro los 41 puntos de la sección 7 que ya tienen respuesta, y pasar a su
  frente los que él confirme (la lista está en el anexo del informe).
- Mirar el RIPS de la HUS0000573099 (el año 2024).

#### LO QUE SIGUE

- Con lo que conteste: aplicar los grupos B y R, en PR en borrador, cada uno con su prueba.
- Si escoge la c) de P-295: que el gate siga revisando y que solo mande a Claude el caso de
  verdad complicado (PN-44). De paso, que la medición diga en qué glosas salió cada cita
  frenada.
- Volver a medir la velocidad (P-309) con lo desplegado hoy, cuando haya un día de análisis:
  `MEDIR_TIEMPOS_DE_ANALIZAR.cmd --desde <día> --hasta <día> --rips`.

#### CHANGELOG

- `alembic/versions/indices_pc_09122026_indices_que_le_faltaban_a_la_base_del_pc.py`
  (nueva): `upgrade()` crea con `op.create_index` los cuatro índices que el inspector no
  encuentra; `downgrade()` no hace nada.
- `alembic/README`: la migración nueva en «QUÉ HAY AQUÍ», y la salvedad de los cuatro
  índices en el paso 1 del sellado.
- `tests/test_models/test_el_esquema_lo_lleva_alembic.py`:
  - `test_la_base_del_pc_recibe_al_arrancar_los_indices_que_nunca_tuvo` corre el arranque de
    verdad sobre una base como la del PC (sin los cuatro y sin Alembic) y la mira con la
    herramienta del PC; sin la migración, falla;
  - `test_los_indices_del_pc_no_se_duplican_en_una_base_que_ya_los_tiene`;
  - la de la base que se quedó en la migración de mayo ahora espera la última migración, no
    la base.
- `tools/comparar_la_base_con_el_modelo.py` y su prueba: el renglón de qué hacer con la base
  sin sellar.
- `tools/medir_tiempos_de_analizar.py` y su prueba: la fecha del arreglo de la factura de la
  fila del DGH.
