### Una sola página y no más; y el «Cargando…» del primer ingreso (30-10)

**Qué pasó.** Ya desplegada la página única (PR #1044), Yesid mandó dos
fotos y escribió: «SE QUEDA EN LA PAGINA QUE PASE DE LA PRIMERA FOTO A MENOS
QUE LE DE F5 NO SALEN TODAS LAS OPCIONES Y AUN SALEN LAS DOS PAGINAS Y LA IDEA
ES QUE SALGA SOLO UNA, UNA Y NO MAS QUE ESTE TODO MAS LO QUE HEMOS
IMPLEMENTADO». Mientras se trabajaba, mandó otras dos fotos: el botón «Glosas
ADRES», el de «Normatividad (Res. 2284)» y el menú, con «ME GUSTARIA QUE
ESTOS BOTONES ESTEN EN». Quedó como PN-20 en `docs/DECISIONES_DEL_AUDITOR.md`.

**1. Por qué se quedaba en «Cargando…» hasta F5.**
- El navegador juntó el HTML de una versión con el JavaScript de la otra. El
  JavaScript buscó un botón que en ese HTML no estaba, y se paró ahí: no
  pintó «Más herramientas» ni abrió Inicio. Con F5 llegaba todo de la misma
  versión, y abría.
- Se comprobó así:
  - con un ingreso limpio, en un navegador nuevo, la misma versión abre bien;
  - una prueba armó a propósito un HTML al que le falta ese botón. Con el
    código de antes, la página se queda en «Cargando…», igual que en la foto
    de Yesid. Con el de ahora, abre con todo el menú.
- **Comprobado en el motor de verdad** (15:31 UTC, después de abrir el PR).
  Yesid mandó otra foto: «NADA SE QUEDO HAY». Era la versión de antes: arriba
  todavía «Página de siempre», y el motor en vivo seguía en 6e05b16 (el
  #1044), sin este arreglo.
  - Medido con curl, el motor pide `no-cache`, pero Cloudflare le entrega al
    navegador `max-age=14400` en cada .js y .css de `/static/`.
  - Es decir: «guárdelo 4 horas sin preguntar».
  - Por eso el navegador seguía con el JavaScript de antes del despliegue de
    las 9:48 (hora del PC).
  - Con la huella eso deja de importar: un archivo que cambia tiene otra
    dirección.
  - Mientras se despliega este arreglo, en el PC sirve Ctrl+Shift+R, que trae
    todo de nuevo.
- **Los tres arreglos:**
  - **La huella.** Cada página sale con la huella de cada .css y .js en su
    dirección (`/static/v2/v2-base.js?v=3f9a01c2d4`). La huella sale del
    contenido: cambia solo si el archivo cambia. Una página nueva pide
    direcciones nuevas, que no están guardadas en ningún lado: o llega el
    archivo de su versión, o ninguno. Va en `/`, `/v2`, la de siempre, la
    recepción y la pre-auditoría.
  - **Al abrir, cada paso por su lado.** Si uno falla, los demás siguen.
  - **Si un archivo no llega** (el motor reiniciándose), la página no se queda
    muda. Dice «El motor se está actualizando. La página se recarga sola en 5
    segundos…» y se recarga, esperando cada vez más (5, 10, 20, 30 y 60
    segundos). Si después de cinco intentos no llega, pide F5.
- El service worker pasa a la v15. El nombre nuevo borra lo que guardó la v14,
  y no se acumulan copias viejas de un mismo archivo. La primera vez, cada
  navegador se recarga solo una vez (`static/version-nueva.js`).

**2. Una sola página, y no más.**
- **La de siempre ya no se abre sola.** `/clasica` lleva a la principal con lo
  que traiga: `/clasica#vencimientos` abre Vencimientos dentro de ella.
- **La recepción tampoco.** `/importar-recepcion` lleva a
  `/#/importar-recepcion`.
- **Se quitó «Página de siempre»** de la barra de arriba.
- **El acceso directo del celular** («Analizar nueva») ya abre `/#/analizar`.
- **Los botones de adentro que llevaban a otra página.** Son «Importar Excel
  masivo», «Importar recepción» (cuando la bandeja está vacía) y los del
  buscador de acciones. Antes cargaban esa página dentro del marco; ahora se
  la piden a la de afuera (`EMBEBIDA.ir`).
- Todo lo de siempre sigue completo, dentro de la principal (PN-18). La
  pre-auditoría sigue en su página (PN-13).
- Las dos solas siguen abriendo con `?embebida=1`, que es como las pide la
  principal para su marco. Lo usan las pruebas; nadie llega ahí con un enlace.

**3. Glosas ADRES y Normatividad, en el menú.**
- **Dónde quedaron:** Glosas ADRES debajo de Analizar glosa, y Normatividad
  (Res. 2284) encima de Informes. Salieron de «Más herramientas».
- **Quién los ve:** también el gestor, como antes.
- **Se abren adentro,** en el mismo marco y sin recargar.
- **Glosas ADRES lleva un escudo** y no el lápiz, para no quedar con el mismo
  dibujo de Analizar glosa, justo encima (lo propuso Claude).

**Cómo se probó.**
- Prueba nueva, `tests/test_api/test_la_pagina_no_mezcla_versiones.py`:
  - que la huella va en cada archivo y cambia solo si el archivo cambia;
  - que no sale de la carpeta `static/`;
  - que cada página sale con huellas y sin caché;
  - que al abrir cada paso va por su lado;
  - el aviso de cuando no llega un archivo, y el service worker v15.
- En `test_una_sola_pagina.py`, en un navegador de verdad:
  - los dos botones nuevos abren adentro;
  - `/clasica#vencimientos` e `/importar-recepcion` solas llevan a la
    principal;
  - cada .css y .js lleva su huella;
  - el HTML de otra versión abre igual;
  - el archivo que no llega avisa y se recarga sola.

  Las 7 pruebas del navegador pasan.
- Fotos con el motor de prueba y glosas inventadas, sin errores en la consola:
  - el menú de coordinación y el del gestor;
  - la barra de arriba sin «Página de siempre»;
  - Glosas ADRES y Normatividad adentro;
  - `/clasica` sola, que lleva a la principal;
  - el aviso de «se está actualizando»;
  - el celular.

#### PENDIENTE
- **Que Yesid vea las fotos** (PN-03).
- **El caso real en el PC**, después del autodespliegue:
  1. entrar con la clave y ver que abre de una, sin F5, con todo el menú;
  2. Glosas ADRES y Normatividad desde el menú;
  3. abrir un marcador viejo a `/clasica`, que debe quedar en la principal.
- Las 4 horas de Cloudflare siguen puestas para todo `/static/`. Las
  páginas principales ya no dependen de eso, por la huella. Si se quiere
  quitar del todo, la opción «Browser Cache TTL: Respect Existing Headers»
  está en el panel de Cloudflare, y la decide quien lo administre. No se
  tocó.

#### LO QUE SIGUE
- Lo que diga Yesid de las fotos, y las preguntas que siguen abiertas (P-153
  a P-159).
- Rehacer propias las pantallas que van en el marco, empezando por Analizar
  glosa.

#### CHANGELOG
- `app/core/estaticos.py`: `huella()`, `con_huellas()` y `pagina()`. La
  huella son 10 caracteres del SHA-256 del archivo; se guarda en memoria por
  fecha y tamaño.
- `app/api/routers/pwa.py`:
  - `/`, `/v2`, `/clasica`, `/importar-recepcion` y `/preauditoria` salen con
    `pagina()`;
  - `/clasica` sin `?embebida=1` → 302 a `/` (con su consulta);
  - `/importar-recepcion` sin `?embebida=1` → 302 a `/#/importar-recepcion`.
- `static/v2.html`:
  - sin «Página de siempre»;
  - Glosas ADRES y Normatividad en el menú;
  - `V2_NO_LLEGARON` y el arranque con reintentos.
- `static/v2/v2-base.js`:
  - `abrirLaAplicacion` con `paso()` y `ponerTexto()`;
  - los dos que subieron salen de `MAS_HERRAMIENTAS`.
- `static/v2/v2-embebidas.js`: `glosas-adres` en `DE_SIEMPRE`.
- `static/embebida.js`: `EMBEBIDA.ir(url)`.
- `static/index.html`: cinco botones con `EMBEBIDA.ir`.
- `static/sw.js`: v15, y borra las huellas viejas de un mismo archivo.
- `static/manifest.webmanifest`: el acceso directo a `/#/analizar`.
- Pruebas:
  - nueva, `test_la_pagina_no_mezcla_versiones.py`;
  - ajustadas `test_una_sola_pagina.py`, `test_pwa_endpoints.py`,
    `test_la_pagina_principal_es_la_nueva.py`,
    `test_la_pagina_se_recarga_sola.py` y `navegador/pantalla.js` (la de
    siempre sola, con `?embebida=1`).
- `docs/PLAN_NUEVO_ESQUEMA_PAGINA.md` y su Word: la nota de PN-20.
