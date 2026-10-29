### Página nueva (/v2): las cuatro etapas en borrador y la etapa 1 con el diseño de Stitch (29-10)

**Qué pidió Yesid.** Primero: «arranca la etapa 1 del plan Y TODAS LAS DEMAS»
(el plan es `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md`). Después, ese mismo día:
«Ya está fusionado el PR #1036: el diseño de Stitch quedó en
docs/diseno_stitch_2026-10-29/ […] Trae lo último de motor-glosas y sigue ese
diseño. Al terminar cada etapa, para y muéstrame las fotos antes de seguir con
la siguiente». Las dos órdenes quedaron como PN-01, PN-02 y PN-03 en
`docs/DECISIONES_DEL_AUDITOR.md` (sección 5.10); P-144 quedó resuelta.

**Lo que se hizo.**
- La página nueva vive en `/v2`, al lado de la de siempre, que no se tocó.
  También quedó lista la dirección `/clasica` (la página de siempre con otro
  nombre), para el día en que Yesid ordene el cambio (etapa 5, P-152). Hoy `/`
  sigue siendo la de siempre.
- Las cuatro etapas quedaron armadas en un primer borrador, con el aspecto de
  antes de las maquetas: Inicio, el calendario de conciliaciones (con la carga
  del cronograma de Excel), la bandeja con la ficha completa y los PDF de Y:, y
  las pantallas de plazos, pre-auditoría, validador e informes.
- **La etapa 1 se rehízo con el diseño de Stitch** (maqueta
  `inicio_motor_de_glosas_ia`):
  - el menú blanco de arriba abajo, con la «H», la etiqueta «Res. 2284/2023 ·
    vigente», las insignias («3 por vencer», «3 esta semana») y el botón para
    plegarlo;
  - la barra de arriba con el buscador, el selector de entidad («E.S.E. HUS ·
    Todas las entidades» o una sola), el modo oscuro y la cuenta con su rol;
  - Inicio con las cuatro tarjetas de la maqueta, «Lo que vence primero» (con
    filtro y CSV para Excel), las mesas de la semana, las «Validaciones
    pendientes» (lo que el motor dejó «No listo», con el primer motivo) y las
    barras de lo glosado por entidad.
- **Cada cifra sale del motor y dice de dónde** al pasar el ratón. Las cuatro
  tarjetas usan la misma regla de la bandeja: lo abierto es lo de «Mi día», el
  gestor ve lo suyo y coordinación todo. Los días son hábiles y se cuentan hoy,
  como en Vencimientos.
- **Lo que no se copió de la maqueta, porque el motor no lo sabe o no es
  cierto:** el régimen de la entidad, el «% recuperado», el «Informe del día en
  PDF», la «base legal» del pie, la campana de avisos y los textos de ejemplo.
  En su lugar: el NIT (al pasar el ratón), lo recuperado en pesos, el botón de
  «Radicación y plazos» y el corte con la hora.
- Los menús que todavía no están en `/v2` (Analizar glosa, Objeciones DGH,
  Contratos y tarifas, Normatividad, Configuración) llevan ↗ y abren la página
  de siempre. «Configuración» solo le sale a coordinación.
- Fotos de la etapa 1 tomadas con el motor de prueba (base vacía, IA de
  mentiras y 12 glosas inventadas): coordinación, gestor, una sola entidad,
  menú plegado, oscuro, Halloween, Navidad, portátil y celular. Ningún error en
  la consola y ninguna pantalla con desplazamiento de lado.

**La revisión antes de subir, y la orden de no usar agentes.** Para revisar
lo hecho, Claude lanzó un flujo de varios revisores automáticos. Yesid lo
detuvo: «Detén el flujo de agentes. De aquí en adelante trabaja solo, sin
agentes ni flujos de trabajo, para no gastar tanto cupo» (quedó como G-38).
Antes de pararse, dos revisores dejaron 17 hallazgos, que nadie verificó.
Claude revisó él mismo los de la etapa 1 y arregló dos:
- **Buscar por el nombre del paciente.** Un gestor podía encontrar, por el
  nombre, una glosa de su equipo cuyo paciente la pantalla le muestra en
  iniciales, y así confirmar quién es. Ahora la búsqueda por nombre solo mira
  donde el nombre se ve (la regla de `_puede_ver_paciente`). Buscar por
  factura o radicado sigue igual. Prueba:
  `test_el_gestor_no_busca_por_el_nombre_de_un_paciente_que_no_ve`; sin el
  arreglo falla.
- **El CSV de Inicio y las fórmulas de Excel.** Un texto que empieza con
  `=`, `+`, `-` o `@` (por ejemplo, el nombre de una entidad mal escrito)
  Excel lo tomaba como fórmula. Ahora se le antepone un apóstrofo.

**Lo que no cuadra (visto de paso).**
- `SDS_FMT.fechaCorta` (sinac-ux.js) corre un día hacia atrás las fechas
  «AAAA-MM-DD» en Bogotá: `new Date('2026-11-03')` es la medianoche de
  Greenwich. `/v2` usa su propio `V2.fechaDia`. La página de siempre puede
  tener el mismo defecto donde use esa función con fechas sin hora.
- `GET /glosas/{id}` devuelve el nombre del paciente sin pasar por la regla de
  `_paciente_visible`. La bandeja de `/v2` no usa esa ruta.
- La lista de mesas de conciliación de la página de siempre pide el resumen de
  cada mesa una por una (consultas dentro de un bucle).
- `GlosaRecord.dias_restantes` vale 0 por defecto: una glosa sin fechas
  aparece «vencida» en Vencimientos y ahora en Inicio. Es la regla de hoy; no
  se cambió.

#### PENDIENTE
- **Que Yesid mire las fotos de la etapa 1 y diga si sigue** (PN-03). Sin su
  visto bueno no se empieza la etapa 2 con el diseño.
- Las etapas 2, 3 y 4 ya funcionan en `/v2`, pero con el aspecto viejo
  adentro del armazón nuevo: cada una se pasa a su maqueta (conciliaciones,
  bandeja, pre-auditoría, informes, ingreso), y se le muestran las fotos.
- «Radicación y plazos» y el «Validador RIPS» no están en el menú de la
  maqueta. Hoy se llega a plazos desde Inicio; el validador queda para la
  pantalla de pre-auditoría (etapa 4). Que Yesid diga si los quiere en el menú.
- El caso real en el PC de cartera (mandamiento 12), después del
  autodespliegue (`C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`,
  sesión normal):
  1. abrir `http://<servidor>/v2` y comparar Inicio con la maqueta;
  2. cargar el cronograma real de Excel en el calendario y comparar las 145
     mesas y los conteos de la nota del 29-10;
  3. abrir tres glosas en la bandeja y ver que el PDF de Y: abre en la página
     citada;
  4. medir cuánto tarda en abrir un PDF desde `\\Prime`.

- **Los hallazgos sin verificar de las etapas 2 y 3.** Los dejó la revisión
  automática detenida. Se revisan, uno por uno y sin agentes, cuando
  arranque cada etapa:
  - **calendario** (`app/services/agenda_conciliaciones.py`,
    `static/v2/v2-calendario.js`):
    - un Excel muy chico pero armado a propósito podría dejar al motor
      ocupado al cargarlo;
    - el Excel que se baja convierte en fórmula un texto que empiece con «=»;
    - las mesas repetidas entre hojas no se quitarían, porque la clave
      lleva un contador global;
    - al editar una mesa se perdería el acta unida;
    - una fecha con hora o con un espacio daría error 500;
    - un valor infinito quedaría guardado y rompería el mes;
    - una hoja con semanas incompletas cambiaría fechas sin avisar;
  - **bandeja** (`app/services/bandeja_glosas.py`,
    `app/api/routers/bandeja_glosas.py`, `static/v2/v2-bandeja.js`):
    - la lista de soportes de Y: y el PDF del escrito se le entregarían a
      quien no ve al paciente de esa glosa;
    - la búsqueda por nombre de paciente quedaría en el historial del
      navegador;
    - un enlace armado podría hacer que la página llame otras rutas;
    - la ficha muestra «En disputa» el valor completo aunque la glosa ya
      esté cerrada.
- **«Lo que vence primero» con glosas sin fecha.** Una glosa sin fecha de
  recepción ni de radicación no tiene desde dónde contar el plazo. La lista
  la pone al final, aunque su plazo guardado diga 0 o 2 días (también lo
  señaló la revisión). Ordenarla bien pide decidir qué plazo vale para una
  glosa sin fechas: es de Yesid.

#### LO QUE SIGUE
- Con el visto bueno de Yesid: la etapa 2 (el calendario de conciliaciones)
  con la maqueta `conciliaciones_motor_de_glosas_ia`, y otra vez fotos.

#### CHANGELOG
- `app/api/routers/pwa.py`: rutas `/v2` y `/clasica`, sin caché.
- `app/models/db.py` y `app/main.py`: tablas `agenda_conciliaciones` y
  `agenda_notas_mes`; seis columnas `veredicto_*` en `historial` (el veredicto
  LISTO / NO LISTO se guarda con la huella del escrito:
  `app/services/veredicto_guardado.py`, enganchado en `/analizar`, el
  re-análisis y el lote).
- `app/services/agenda_conciliaciones.py` y su router: el calendario (anotar,
  cambiar, quitar sin borrar, recuperar, notas del mes, importar el cronograma
  de Excel con vista previa, bajar en Excel).
- `app/services/bandeja_glosas.py` y su router (`/bandeja-glosas`): la lista
  (ahora con `valor_total`, `nombre_codigo` y `veredicto_motivo`, ordenada por
  la fecha desde la que corre el plazo), la ficha, los soportes de Y:, el
  documento del RIPS y lo ya enviado; y `GET /bandeja-glosas/resumen` (las
  cifras de Inicio y las barras por entidad, tres consultas).
- `static/v2.html` y `static/v2/` (`v2.css`, `v2-base.js`, `v2-inicio.js`,
  `v2-calendario.js`, `v2-bandeja.js`, `v2-pantallas.js`). Los dibujos del
  menú van dentro de la página (nada de internet salvo la letra, como la de
  siempre). Los temas de temporada y la recarga sola funcionan igual.
- La búsqueda por nombre de paciente de `/bandeja-glosas` solo mira donde
  el nombre se ve (`_ve_al_paciente`). El CSV de Inicio neutraliza las
  fórmulas de Excel.
- Pruebas nuevas: `test_calendario_de_conciliaciones.py` (43),
  `test_agenda_conciliaciones.py` (8), `test_bandeja_de_glosas.py` (23),
  `test_el_veredicto_se_guarda.py` (5) y la de `/v2` y `/clasica` en
  `test_pwa_endpoints.py`; `/v2` entró en las listas de páginas de las pruebas
  de pantalla.
