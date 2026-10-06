### Estética, etapa 6 (primera parte): el menú sin repetidos ni botones que contestan «sin permiso» (06-10)

Es la parte de la etapa 6 del plan de estética que no depende de ninguna
decisión pendiente. La otra parte, qué botones ve el gestor, está abajo en
PENDIENTE, porque choca con decisiones anteriores de Yesid.

**Lo que había.** Se midió en la pantalla de prueba abriendo, uno por uno,
todos los botones del menú de cada cargo:
- **El coordinador tenía 30 botones**, y dos le contestaban «No tiene permiso
  para esto»: «Diagnóstico» y «Sugerencias». El servidor los deja solo al
  administrador.
- **Botones repetidos:**
  - «Contratos» salía dos veces: una es la malla contractual (qué contrato
    rige con cada pagador) y la otra es la ficha de los contratos para el
    motor;
  - «Pre-auditoría» también: una es la pre-auditoría concurrente (lo que el
    sistema del hospital consulta antes de timbrar) y la otra, la página de
    pre-auditoría de facturas.
- **Los tres botones azules de abajo parecían seleccionados todo el tiempo:**
  Importar recepción, Importación masiva y Pre-auditoría.
- **«Dashboard» seguía en el menú del coordinador.** El plan lo ponía como jerga
  en la etapa 2, pero la prueba solo miraba la pantalla del gestor, que no ve
  ese botón.
- **El 🤖 de la barra decía «Asistente IA: qué hacer hoy» y «La IA detectó…»,
  pero no usa ninguna IA.** Lo mismo pasaba con la lista de pendientes de «Mi
  desempeño». Los dos cuentan con reglas fijas sobre las glosas del gestor: vencidas,
  por vencer en 3 días, de alta cuantía sin dictamen y campos sin llenar. Por
  eso parecía que hubiera dos asistentes (el 🤖 y el ✨).
- **Quedaban unos 25 textos con «vos» o «tú» que se le escaparon a la etapa
  2**, como «¿La cerrás igual?», «Pegalo en el dictamen», «No podrás usar el
  sistema», «Llevás 3 respondidas hoy — vas bien» o «Repite la nueva».

**Cómo queda:**
- **Cada botón lleva el nombre de su pantalla:** «Malla contractual» y
  «Contratos», «Pre-auditoría concurrente» y «Pre-auditoría de facturas».
- **«Diagnóstico» y «Sugerencias» solo los ve el administrador.**
- **Los tres botones de cargar archivos se ven como los demás.** Solo el icono
  conserva el azul.
- **«Dashboard» pasa a «Tablero»**, también en la barra de pestañas, en el
  buscador, en los atajos y en la zona de borrar datos.
- **El 🤖 se llama «Lo urgente de hoy»**, y dice de dónde sale: «glosas
  vencidas, por vencer y sin dictamen». La lista de «Mi desempeño» dice «El motor
  encontró…» en vez de «La IA detectó…». El ✨ se llama «Pregúntele al motor».
- **Los textos que quedaban pasan a «usted».**

**Medido después, en la pantalla de prueba:**
- el gestor ve 19 botones y el coordinador 28;
- ninguno repetido;
- ninguno contesta «sin permiso» al abrirlo.

#### PENDIENTE

- **Qué ve el gestor en el menú: hay que preguntárselo a Yesid.**
  - El plan proponía 6 tareas: Analizar glosa, Mis glosas, Vencimientos,
    Historial, Consulta normativa y Mi día. Yesid aprobó el plan entero el
    06-10.
  - Pero el código guarda tres decisiones suyas en sentido contrario:
    - el 21-08: «el AUDITOR ve TODO menos Inteligencia, Expediente, Usuarios,
      Mando ejecutivo e Importar recepción»;
    - el 01-09: «que los auditores puedan ver esos espacios»;
    - el 02-09: «yo no veo que se vean todos esos botones».
  - El 31-08, los 28 gestores se quedaron sin poder entrar a Glosas ADRES
    porque el menú les escondía el botón.
  - Y la mesa de conciliación que se hizo hoy (#877) es para el gestor.
  - Dejarlo en 6 le quitaría 13 botones que hoy usa. No se hace sin preguntar.
- **La función que esconde el título de un grupo del menú cuando queda vacío
  busca clases que no existen** (`.sn-section-title`, `.sn-group-title`). Hoy
  no se nota, porque ningún grupo queda vacío. Se arregla junto con el menú del
  gestor, que sí puede dejar grupos vacíos.
- **La mesa de conciliación (#877) usa letra verde y naranja de 3,3 y 3,79 a 1**
  en «no aceptar» y «aceptar». Lo mínimo es 4,5 a 1. Va en la etapa 8.

#### LO QUE SIGUE

- Con la respuesta de Yesid, el menú del gestor (segunda parte de la etapa 6).
- La etapa 7: el lote como tablero.

#### CHANGELOG

- `static/index.html`:
  - menú: «Malla contractual», «Pre-auditoría concurrente», «Pre-auditoría de
    facturas» y «Tablero» (el `data-tip` también, con sus dos selectores);
  - `data-solo-admin="1"` en Diagnóstico y Sugerencias, y
    `aplicarPermisosDelMenu` los muestra solo a SUPER_ADMIN;
  - `.sn-highlight` sin fondo ni letra blanca;
  - barra de arriba: «Lo urgente de hoy» y «Pregúntele al motor»;
  - «Asistente proactivo», «según la IA», «La IA detectó» y «Checklist
    personal» pasan a «Lo urgente de hoy», «El motor encontró…» y «Lista de
    pendientes»;
  - unos 25 textos de «vos» o «tú» a «usted».
- `tests/test_frontend/navegador/pantalla.js`: `recorrerMenu` abre cada botón
  del menú del cargo y anota los repetidos y las respuestas 401 o 403. También
  guarda el texto de la pantalla del coordinador al entrar.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`:
  - en el navegador, que ningún cargo tenga botones repetidos ni que contesten
    «sin permiso», y la jerga prohibida también para el coordinador;
  - en el código: el trato de «usted», que el menú no repita nombres, la marca
    de lo del administrador, los botones azules y que «Lo urgente de hoy» no
    diga que es IA. Las cinco fallan con la página de antes.
- `tests/test_frontend/test_el_menu_muestra_lo_que_corresponde.py`:
  `TestLoDelAdministradorSoloParaEl` corre la función real del menú con los
  tres cargos.
