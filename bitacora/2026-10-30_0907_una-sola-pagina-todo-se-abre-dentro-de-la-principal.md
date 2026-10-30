### Una sola página: todo se abre dentro de la principal (30-10)

**Qué pidió Yesid.** Con la página nueva ya fusionada (PR #1043), mandó la
foto de Inicio y dijo: «no quiero que si le doy analizar glosa se salga y me
lleve a otro lado quiero una fusion, union todo en una sola pagina la unica
que van a otras paginas son PREAUDITORIA Y IMPORTAR RECEPCION ESTA ULTIMA ME
GUSTARIA FUSIONARLA, UNIFICARLA Y QUE SE VEA MEJOR TODO EN UNA SOLA PAGINA».
Quedó como PN-18 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que se hizo.**
- **Nada se sale de `iaglosassinac.help`.** Estas pantallas se abren dentro de
  la página principal, con su menú y su barra de arriba:
  - Analizar glosa, Conciliaciones, Objeciones DGH, Contratos y tarifas,
    Normatividad y Configuración;
  - todo lo de «Más herramientas».

  La dirección cambia (`#/analizar`, `#/conciliacion`…), pero la página no se
  recarga.
- **Cómo se unen.** Esas pantallas todavía no están rehechas en la página
  nueva. Se muestran dentro de ella, en un marco, con su mismo código. Así no
  se pierde ningún botón ni ningún aviso de los que Yesid fue pidiendo (PN-04).
  Se van rehaciendo una por una. Lo propuso Claude.
  - **Adentro se esconde lo repetido:** la marca, el usuario, el modo oscuro,
    «Salir» y el menú de la de siempre.
  - **Las herramientas de su barra se quedan,** en una barra delgada y clara:
    notificaciones, lo urgente, «Pregúntele al motor», tareas, sugerencias, la
    nota privada, el progreso, el buscador de acciones, los atajos y el modo
    enfocado.
  - **El marco se carga una sola vez.** Pasar de Analizar a Conciliaciones no
    recarga nada.
  - **Lo que se hace adentro, afuera lo sabe.** Si se pasa de pantalla por
    dentro (por ejemplo, «Responder» en Mis glosas), la dirección y el menú de
    afuera la siguen.
  - **El modo oscuro de afuera llega adentro.**
  - **El tema de Navidad lo pone la de afuera;** adentro no se pone ni se
    guarda.
  - **Si la sesión se cae adentro,** la clave se pide afuera.
- **Importar recepción quedó dentro de la principal** (`#/importar-recepcion`,
  en «Más herramientas»), con el aspecto de la página nueva:
  - el archivo a la izquierda y, al lado, lo que el motor hace con él;
  - tarjetas claras para las cifras y un semáforo con su franja de color;
  - la misma letra y los mismos colores de la página nueva, también en oscuro.

  Todo lo que hacía sigue igual: los avisos, el plan de trabajo, el correo,
  «Retomar la IA» y los dos Excel. Las once pruebas que la cuidan pasan.
- **Los enlaces viejos se abren adentro:**
  - `/#analizar`, `/?tab=…` y `/?responder=…`;
  - «Responder en Analizar» de la bandeja;
  - «Nueva respuesta a glosa» de Inicio;
  - «Ver en el motor» de la pre-auditoría;
  - `/importar-masiva`.
- **La pre-auditoría sigue en su página (PN-13):** es la única del menú con ↗.
- **Seguridad.** Solo `/clasica` y `/importar-recepcion` se dejan meter en un
  marco, y solo del mismo motor (`SAMEORIGIN`). Todo lo demás sigue con `DENY`.
  Las dos páginas solo se hablan con mensajes del mismo origen.
- **Se conserva lo de antes:** `/clasica` («Página de siempre») y
  `/importar-recepcion` abiertas solas siguen funcionando.

**El menú, más corto (PN-19).** Mientras se probaba esto, Yesid mandó la foto
del menú: «DEJAR ACA LAS MAS IMPORTANTES». Se le preguntó cuáles y escogió las
del día a día.
- **Arriba quedan:** Inicio, Bandeja de glosas, Radicación y plazos, Analizar
  glosa, Conciliaciones, Objeciones DGH, Pre-auditoría, Importar recepción
  (solo coordinación) e Informes.
- **Bajaron a «Más herramientas», a un clic:** Validador RIPS, Contratos y
  tarifas, Normatividad y Configuración. No se borró ninguna, y cada quien las
  ve como antes.

**Cómo se probó.**
- Prueba nueva, `test_una_sola_pagina.py`, con 23 pruebas (una es la del
  menú corto). En un navegador de
  verdad comprueba:
  - que el menú nunca saca de `/`;
  - que cambiar de pantalla no recarga;
  - que lo de adentro se ve afuera, y que el oscuro llega;
  - que la recepción tiene su marco;
  - que un marcador viejo se abre adentro;
  - que la sesión caída se pide afuera.

  Por el texto revisa las cabeceras, el puente y que adentro no se pierda
  ninguna herramienta.
- Al probar apareció un defecto, ya arreglado: el modo oscuro no llegaba
  adentro, porque el botón cambia su dibujo al hacer clic. Ahora se vigila el
  modo de la página y no el clic.
- Fotos con el motor de prueba y glosas inventadas, sin errores en la consola:
  - Analizar, Conciliaciones, Mis glosas e Importar recepción adentro;
  - el modo oscuro, la Navidad y el celular;
  - la barra de herramientas de cerca.

#### PENDIENTE
- **Que Yesid vea las fotos** (PN-03).
- **El caso real en el PC**, después del autodespliegue:
  1. Analizar una glosa desde el menú, sin que la página se salga;
  2. «Responder en Analizar» desde la bandeja;
  3. importar un Excel de recepción desde «Más herramientas» y bajar su
     Excel-respuesta;
  4. abrir un marcador viejo, como `/#vencimientos`.
- Rehacer propias, una por una, las pantallas que hoy van en el marco.
  Empezando por Analizar glosa, que es la que más se usa.

#### LO QUE SIGUE
- Lo que diga Yesid de las fotos, y las preguntas que siguen abiertas (P-153
  a P-159).

#### CHANGELOG
- `static/embebida.js` (nuevo): el puente de adentro. Lo usan
  `static/index.html` y `static/importar-recepcion.html`.
  - Pone la clase «embebida».
  - Manda y recibe mensajes: «lista», «pantalla», «sin-sesion», «abrir»;
    «ir», «responder», «tema».
  - Los enlaces a otras páginas los abre la de afuera.
- `static/v2/v2-embebidas.js` (nuevo): los marcos de la página nueva, uno para
  la de siempre y otro para la recepción, y las rutas de cada pantalla.
- `static/v2/v2-base.js`:
  - el cambio de pantalla con `enMarco`;
  - los enlaces viejos a `#/<pantalla>`;
  - «Más herramientas» sin ↗;
  - `V2.veLaHerramienta`;
  - al salir se cierran los marcos.
- `static/v2.html`: el menú sin ↗ (salvo la pre-auditoría), el lugar
  `#v2-marcos` y el script nuevo.
- `static/v2.html` y `v2-base.js`: el menú corto (PN-19). Importar recepción
  sube (`#sn-recepcion`, coordinación); las otras cuatro bajan a
  `MAS_HERRAMIENTAS` (el Validador RIPS con `propia`).
- `static/v2/v2.css`: el marco.
- `v2-bandeja.js`, `v2-inicio.js`, `v2-pantallas.js` y `preauditoria.html`:
  los enlaces van a `#/…`.
- `static/index.html`:
  - el puente, primero que todo;
  - los estilos de «embebida»;
  - los ganchos (pantalla, ir, responder, sin sesión, sin recorrido de
    bienvenida);
  - `?responder` sin perder `?embebida=1`.
- `static/temas-festivos.js`: adentro no pone ni guarda el tema.
- `static/importar-recepcion.html`: el aspecto nuevo, el puente e
  `irAlIngreso()`.
- `app/api/routers/pwa.py`:
  - `SAMEORIGIN` y `frame-ancestors 'self'` para `/clasica` e
    `/importar-recepcion`;
  - `/importar-masiva` lleva a `/#/importacion-masiva`.
- Pruebas:
  - nueva, `test_una_sola_pagina.py`;
  - ajustadas `test_la_pagina_principal_es_la_nueva.py`,
    `test_el_calendario_vive_en_conciliacion.py` y
    `test_la_bandeja_nueva_no_quita_botones.py`.
