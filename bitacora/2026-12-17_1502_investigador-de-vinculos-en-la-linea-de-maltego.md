### investigador de vinculos, en la linea de maltego (17-12)

Frente nuevo: una herramienta de investigación con información pública, como Maltego. No es
del Motor de Glosas ni de una auditoría puntual. Lo trabajó el chat de los GI de Yesid
(`claude/invoice-audit-bot-qa2koy`). Viene de
`2026-12-17_1437_auditoria-guane-comparta-mapa-de-vinculos-propio-como-malteg.md`.

**Lo que pidió Yesid (17-12-2026), con sus palabras:**
- Primero recibió el mapa de vínculos del caso Comparta. Luego escribió: «pero hacerlo para el
  mismo proposito que tiene maltego».
- Enseguida: «pero que siga la misma linea de maltego no se enfoque en salud».

**Lo que se hizo: `INVESTIGADOR_DE_VINCULOS.py`.** Es la versión 2026-12-17.1, y su huella
SHA-256 empieza por `19f9c40062b3`. Se entregó por el chat y no está en el repositorio.
- Es un solo archivo de Python sin dependencias nuevas. Sirve una página solo en el propio
  equipo (127.0.0.1) y abre el navegador. La librería del mapa va adentro (vis-network 9.1.9,
  licencia Apache 2.0 o MIT).
- Funciona como Maltego:
  - se agregan puntos de 13 tipos: organización, persona, alias, dominio, IP, red, sistema
    autónomo, página web, correo, teléfono, ubicación, frase y documento;
  - con un clic se corren consultas («transformaciones») que traen puntos nuevos unidos al de
    partida;
  - los puntos se pueden unir a mano;
  - la investigación se guarda y se vuelve a abrir, se exporta a Excel (puntos, vínculos y
    consultas) y se saca la imagen del mapa.
- Hay 22 consultas, con fuentes públicas y sin clave:
  - DNS (dns.google): IP, alias, MX, NS, SPF y DMARC;
  - registro del dominio por RDAP (rdap.org), y por WHOIS cuando el dominio no tiene RDAP,
    como los .co;
  - subdominios en certificados (crt.sh);
  - lo que dice la página (correos, teléfonos, enlaces, redes sociales y redirección);
  - IP: DNS inverso, dueño de la red (RDAP) y sistema autónomo (Team Cymru, por DNS);
  - nombre y dueño de un AS;
  - organizaciones colombianas: dígito de verificación del NIT, RUES, SECOP II (proveedor,
    contratos como proveedor y como entidad) y REPS. Todo esto en datos.gov.co.
- Lo que cuida, a propósito:
  - **No rastrea personas.** No busca perfiles en redes, dueños de teléfonos ni datos
    personales. Una persona se agrega a mano.
  - De la persona, lo único automático es su papel público de representante legal en el
    SECOP II. Del SECOP no trae documentos, correos ni teléfonos de personas naturales, ni
    cuentas bancarias. Las personas naturales contratistas de una entidad solo se cuentan.
  - **Nada sale a internet sin un clic.** Cada botón dice qué dato manda y a qué fuente. Cada
    consulta queda en el registro de la página y en `REGISTRO_DE_CONSULTAS.jsonl`.
  - **No consulta la red interna.** Rechaza nombres sin punto, `.local` e IP privadas, y
    revisa a qué IP apunta un dominio antes de leer su página.
  - **Solo atiende al propio equipo.** Pide una clave interna en cada llamada y revisa la
    cabecera Host, para que otra página no lo use.
  - No es para datos de pacientes (GC-03, Ley 1581 de 2012).
- Con `--simulado` corre en modo de prueba: no sale a internet y lo que trae es inventado.

**Cómo se probó:**
- **Con las fuentes de verdad**, desde el contenedor, con datos públicos neutros:
  wikipedia.org, example.com, python.org, 8.8.8.8, AS15169, el NIT de Ecopetrol, el del
  Ministerio del Deporte y el de una ESE pública.
  - Respondieron las 22 consultas, menos el WHOIS.
  - En la prueba salieron tres arreglos:
    - crt.sh dio 502 una vez, y ahora reintenta;
    - la búsqueda «ECOPETROL» traía primero otras empresas, y ahora va primero el nombre
      exacto;
    - una frase de los contratos quedaba torcida.
- **36 pruebas sin internet:**
  - NIT y dígito de verificación (DIAN, Ecopetrol, Bancolombia e ICBF);
  - bloqueos de la red interna;
  - WHOIS con respuestas armadas, incluido el titular «REDACTED», que no se toma;
  - privacidad del SECOP;
  - lectura de una página;
  - el servidor: clave, cabecera Host y no salirse de la carpeta;
  - guardar, abrir, exportar y el registro.
- **Cinco daños a propósito** (seguridad y privacidad): las pruebas notaron los cinco.
- **En Chromium**, con consultas de verdad, en modo claro y oscuro: agregar, consultar, unir a
  mano, guardar, empezar de nuevo, abrir y exportar. No hubo errores de la página, y el
  navegador no le pidió nada a internet por su cuenta. También se probó el modo de prueba.
- **No probado:**
  - el WHOIS (puerto 43), porque el contenedor no lo deja salir;
  - correrlo en Windows;
  - la salida a internet del PC del hospital (si usa un proxy con clave, las consultas lo
    dirán).

**Lo que se le explicó de Maltego** está en la nota de las 14:37.

**Arrancó en el PC de Yesid (17-12, 15:17).** Mandó la pantalla: Chrome en 127.0.0.1, la
página vacía y lista. Fue la primera prueba en Windows. La letra se veía pequeña porque la
página estaba alejada (Ctrl + 0).

**Versión 2026-12-17.2: personas en registros públicos y todo lo legal que se pueda
investigar.** Yesid preguntó «cmo se púede hacer para buscar una persona?». Claude le explicó
lo que había y le ofreció consultas de persona en registros públicos. Él contestó:
- «Agréguelas»;
- «todo lo que puedas agragar agregalo, redes sociales todo»;
- «agrega todo lo que puedas dentro de lo legal pero investigable».

Huella SHA-256 de esta versión: empieza por `97515b462f21`. Trae 27 consultas automáticas y 40
botones.
- **Consultas nuevas de persona** (datos.gov.co), por el nombre completo:
  - contratos con el Estado como persona natural (SECOP II);
  - si está inscrita como comerciante (RUES);
  - si está registrada como prestadora de salud (REPS).
- **Cómo buscan:**
  - se piden palabras completas («ANA» no es «MARIANA»);
  - se busca con y sin tilde;
  - **los homónimos se separan**: en el SECOP, por su documento, que no se muestra, y cada
    persona queda como un punto aparte («persona 1 de N»), con sus contratos.
- **Lo que no se muestra:** documentos, direcciones, teléfonos ni correos de personas
  naturales.
- **Otras consultas nuevas:** las copias de una página en el archivo de internet (Wayback
  Machine) y la ubicación aproximada de una IP (ipinfo.io).
- **Botones nuevos, por grupos**, que se abren en el navegador con la sesión de quien
  investiga y quedan en el registro:
  - buscadores: Google, el texto exacto y DuckDuckGo;
  - redes sociales: Facebook e Instagram por Google, LinkedIn, X, TikTok y YouTube;
  - perfil por usuario: Instagram, X, TikTok, Facebook, YouTube, LinkedIn, GitHub, Telegram y
    Reddit;
  - consultas oficiales: RUES, Rama Judicial, Procuraduría, Contraloría, Policía, ReTHUS,
    SIGEP II y OpenCorporates. En estas, el dato se escribe en la página oficial. El de la
    Policía avisa que esa consulta se hace con autorización de la persona, porque la Policía
    limita su uso;
  - reputación y archivo: VirusTotal, urlscan.io, Shodan, AbuseIPDB, Have I Been Pwned y
    Wayback;
  - imagen: Google Lens, TinEye y Yandex;
  - mapas: OpenStreetMap y Google Maps.
- **Lo que no se agregó, a propósito:**
  - revisar por debajo en qué redes tiene cuenta alguien;
  - averiguar de quién es un correo o un teléfono por las páginas de «olvidé mi clave» o por
    WhatsApp;
  - copiar perfiles.

  Va contra las reglas de esas redes y contra la Ley 1581 de 2012. Una prueba comprueba que
  ningún botón vaya a esas páginas.
- **Las direcciones de los botones se revisaron:**
  - la mayoría responde;
  - algunas bloquean a los programas pero abren en un navegador (Shodan, AbuseIPDB, TinEye,
    OpenCorporates, GitHub);
  - las de ReTHUS, Policía y SIGEP no abren desde el contenedor, y salen de búsquedas en
    páginas oficiales o en documentos de esas entidades.
- **Cómo se probó:**
  - 44 pruebas sin internet (8 nuevas);
  - en vivo, con un nombre común de prueba, de cuyos resultados solo se imprimieron cuentas:
    el SECOP trajo 102 personas distintas, separadas; el RUES, 100 o más inscripciones; el
    REPS, 14;
  - en vivo también Wayback y la ubicación de la IP 8.8.8.8;
  - en Chromium: los grupos de botones, que no aparece ningún número de documento, y que cada
    botón abre la dirección correcta y queda en el registro;
  - **no probado:** en Windows con estas consultas nuevas.

**Versión 2026-12-17.3: las páginas, en una sola ventana al lado (17-12, 15:39).** Yesid ya
usaba la .2 en su PC. Agregó a una persona (las consultas de SECOP y RUES respondieron) y
abrió YouTube. Escribió: «no quiero que se abra en otras pestañas». Huella: empieza por
`c4335c7a2f0b`.
- **Esas páginas no se dejan mostrar dentro de otro programa.** Se revisaron sus cabeceras:
  Google, DuckDuckGo, YouTube, TikTok, RUES, Rama Judicial, Procuraduría, Contraloría,
  VirusTotal, urlscan.io y OpenStreetMap lo prohíben. Por eso no van en un recuadro de la
  herramienta.
- **Ahora se abren en una sola ventana de consulta**, a la derecha de la pantalla, que se
  reutiliza en cada clic. Si se cierra, el siguiente clic abre otra.
- **La herramienta pregunta antes de salir** de su página (otra página, recargar o cerrar)
  cuando hay puntos en el mapa. Así ninguna página de afuera ni un clic equivocado se lleva una
  investigación sin guardar.
- **El registro anota el dato que de verdad sale.** En la pantalla de Yesid, la persona tenía
  «1» como valor y el nombre en «Nombre». La consulta mandó el nombre, pero el registro decía
  «mandó: 1». Ya no.
- **Una persona se escribe con su nombre.** La casilla dice «Nombre completo», la de «Nombre
  (opcional)» se esconde, y un número no se acepta como persona. Cada tipo muestra un ejemplo.
- **Cómo se probó:**
  - 46 pruebas sin internet;
  - en Chromium: una sola ventana nueva para dos clics, con la segunda página en la misma
    ventana;
  - una página de afuera que intenta llevarse la herramienta: el navegador pregunta y la
    herramienta sigue en su sitio;
  - cerrar la ventana y volver a abrir;
  - la persona escrita como «1».

**Versión 2026-12-17.4: no abre páginas; todo queda adentro del mapa (17-12).** Con la .3,
Yesid investigó un correo y la ventana de al lado le abrió Have I Been Pwned. Escribió: «me
saca otra pagina y la idea es que no me arroje paginas». Huella: empieza por `d4e863362643`.
Trae 35 consultas automáticas. Decisiones IV-01 a IV-03 de `docs/DECISIONES_DEL_AUDITOR.md`.
- **Los botones que abren páginas de afuera vienen apagados.** Se prenden con la casilla
  «Páginas de afuera» del panel izquierdo, que arranca apagada cada vez. Apagada, la
  herramienta no abre ninguna página.
- **Ocho consultas nuevas que traen el resultado adentro**, de fuentes públicas sin clave,
  probadas en vivo:
  - IP: puertos abiertos, programas y fallas de seguridad conocidas (Shodan InternetDB), y
    otros dominios en la misma IP (HackerTarget, que deja pocas consultas gratis al día);
  - sistema autónomo: las redes que anuncia (RIPEstat);
  - dominio: si su sitio sufrió filtraciones de datos (Have I Been Pwned), y lo que se ha
    visto de su página en los últimos 30 días: subdominios, IP y títulos (urlscan.io);
  - correo: si aparece en filtraciones de datos conocidas (XposedOrNot). Muestra el
    servicio, el año y qué tipo de datos se filtró, nunca los datos. Es lo que Yesid buscaba
    en Have I Been Pwned, que para un correo pide una clave de pago;
  - organización y frase: resumen, datos y sitio oficial en la enciclopedia (DuckDuckGo, con
    Wikipedia);
  - organización: código LEI, matriz y filiales (GLEIF), con el NIT o con el LEI. GLEIF a
    veces trae la matrícula mercantil en lugar del NIT. Por eso solo se toma como NIT un
    número de empresa (9 cifras que empiezan por 8 o 9) con el dígito correcto.
- **Avisos para no leer de más:**
  - compartir IP (HackerTarget y Shodan) no prueba una relación;
  - el resumen de la enciclopedia puede ser de otra con un nombre parecido;
  - una falla conocida (CVE) no prueba que se pueda aprovechar.
- **Si una fuente corta la conexión, se intenta una vez más.** En la prueba le pasó a
  DuckDuckGo.
- **Lo que no se pudo traer adentro, y por qué:**
  - buscadores, redes sociales y consultas oficiales (Rama Judicial, Procuraduría,
    Contraloría, Policía): no tienen una consulta abierta para programas. Piden captcha,
    cuenta o clave de pago, y no se dejan mostrar dentro de otra página. Quedan en los
    botones apagados;
  - ubicar una dirección en el mapa: OpenStreetMap (Nominatim y Photon) no respondió de
    forma estable desde el contenedor.
- **Cómo se probó:**
  - 58 pruebas sin internet (12 nuevas);
  - seis daños a propósito en lo nuevo, más los cinco de antes: las pruebas notaron los
    once;
  - en vivo respondieron las ocho consultas nuevas, con datos públicos (1.1.1.1, AS27820,
    adobe.com, ecopetrol.com.co, bancolombia.com, Ecopetrol, Bancolombia, ICBF) y el correo
    de prueba test@example.com;
  - en Chromium, en modo claro y oscuro, también con las fuentes de verdad:
    - no se abrió ninguna ventana;
    - el navegador no le pidió nada a internet por su cuenta;
    - la casilla arranca apagada, y al prenderla salen los botones;
    - en una pantalla de 1366 × 768 la página cabe sin barra de desplazamiento;
  - **no probado:** en Windows.

**La .4 en el PC de Yesid (17-12, 16:12).** Corrió en Windows. Investigó un correo suyo y la
consulta de filtraciones trajo el resultado adentro del mapa: el correo aparece en una
filtración, sin contraseñas. El detalle es dato personal de él y no se anota aquí. Después
prendió la casilla «Páginas de afuera» y el botón de Google le abrió la búsqueda en la
ventana de al lado. En esa pantalla se vio un error: en el registro, la hora de esos botones salía
cortada («00 p. m.»).

**Versión 2026-12-17.5: busca sola con el dato, en cadena, y sin ningún botón que abra
páginas (17-12).** Lo que escribió Yesid al ver la .4:
- «PERO NO DA BUSQUEDA HACE LA PENDEJADA DE COLOCAR ESE CORREO EN UN NAVEGADOR ALGO QUE HARIA
  YO ENTONCES PARA QUE MONDA, LA IDEA ES QUE BUSQUE TODO LO QUE PUEDA SOLO CON ESOS DATOS»;
- «NO SOLO ESE BOTON DE CORREO TODOS LOS BOTONES»;
- «mejor dicho todo lo que puedas mirar que este dentro del marco legal o que vaya mas alla sin
  la necesidad de ir en contra de estas leyes».

Huella: empieza por `0eb5d68a9a78`. Trae 48 consultas automáticas y ningún botón que abra
páginas. Decisiones IV-03 (cambiada) e IV-04 de `docs/DECISIONES_DEL_AUDITOR.md`.
- **«Investigar todo desde este punto».** La herramienta busca sola:
  - corre las consultas del punto y luego las de lo que va apareciendo, en cadena;
  - va hasta 3 niveles y 80 consultas; en el tercer nivel solo sigue correos, usuarios,
    personas y organizaciones;
  - no sigue los servicios grandes (gmail.com, google.com, Cloudflare…), los registradores, los
    dueños de redes ni los homónimos;
  - pregunta antes, muestra en qué va y se detiene con «Detener».
- **Se quitaron los 40 botones que abrían páginas.** En su lugar, 13 consultas nuevas que traen
  el resultado adentro:
  - **correo:** su usuario (no se toman como usuario los buzones de oficina, como info@ o
    facturacion@); llave PGP pública con su nombre (keys.openpgp.org); perfil público de
    Gravatar (a Gravatar va la huella MD5 del correo, no el correo);
  - **usuario:** perfiles públicos en 11 servicios que tienen consulta pública para eso
    (GitHub, GitLab, Keybase, Telegram, Bluesky, Mastodon, Docker Hub, dev.to, Hacker News,
    Chess.com y Lichess), con el sitio y las cuentas que cada perfil declara;
  - **persona:** si es persona expuesta políticamente y sus cargos (lista PEP de la Función
    Pública); procesos judiciales (Rama Judicial); posible artículo de enciclopedia, que no se
    copia a la ficha de la persona porque puede ser un homónimo; posibles perfiles en Bluesky;
  - **persona y organización:** Lista Clinton (OFAC) y lista de sanciones de la ONU; multas y
    sanciones como contratista (SECOP I); noticias de 3 meses (GDELT);
  - **dominio e IP:** reportes de amenazas (AlienVault OTX), y páginas vistas en una IP
    (urlscan.io);
  - **ubicación:** dónde queda (OpenStreetMap).
- **Las listas restrictivas no mandan el nombre:** se descargan completas (OFAC con sus alias,
  y la ONU) y se buscan en el PC. De la lista no se copian documentos ni fechas de nacimiento.
  Toda coincidencia sale con «⚠ … NO prueba que sea la misma persona».
- **Arreglos que salieron en la prueba:**
  - la hora del registro se ve completa, también en investigaciones guardadas con la .4;
  - las 262 sanciones del SECOP que no tienen valor en pesos (de 1.720) dicen «sin valor en
    pesos registrado» y no «$0»;
  - las multas van con el valor exacto, sin redondear;
  - «@usuario» y «usuario» son el mismo punto;
  - la huella de la llave PGP se lee aunque traiga dos espacios;
  - si una fuente corta la conexión, se intenta una vez más.
- **Lo que Yesid pidió y no se hizo, a propósito.** Escribió: «ojala que se puede conectar a
  maps salga la ultima ubicacion de esa persona o perfil … hasta fotos si se tiiene videos todo
  es todo». Claude le dijo que no lo construye: no hay una fuente legal para la ubicación de
  una persona, y sacarla o juntar sus fotos y videos sin su permiso va contra la Ley 1581 de
  2012 y la Ley 1273 de 2009. Él contestó con el tercer mensaje de arriba: todo lo que esté
  dentro del marco legal.
- **Lo que no se puede traer adentro:** buscadores (Google cerró su consulta para programas
  nuevos y la apaga el 01-01-2027; Brave cobra y pide tarjeta), Instagram, Facebook, TikTok, X
  y LinkedIn (no dejan consultarlos desde un programa), búsqueda de imágenes, y los
  antecedentes de Procuraduría, Contraloría y Policía (piden cédula y captcha).
- **Cómo se probó:**
  - 77 pruebas sin internet;
  - 18 daños a propósito (8 nuevos): las pruebas notaron los 18;
  - en vivo respondieron usuario del correo, PGP, perfiles (7 servicios para «ben» y 6 para
    «telegram»), PEP con una figura pública (solo cuentas), enciclopedia, Bluesky, OTX,
    urlscan por IP, OpenStreetMap, Lista Clinton y ONU (20.625 registros en 3,7 s; controles a
    favor y en contra) y multas del SECOP;
  - en Chromium, con fuentes de verdad, «Investigar todo»:
    - desde un correo público de una organización: 15 consultas y 19 puntos en 14 s;
    - desde un usuario: 4 consultas y 17 puntos;
    - desde el NIT de Ecopetrol: llegó al tope de 80 consultas, con 64 puntos en 170 s;
  - «Detener» funciona, no se abrió ninguna ventana y el navegador no pidió nada afuera;
  - **no probado desde aquí:** GitHub (el contenedor no lo deja), GDELT (bloqueado por exceso
    de consultas desde el contenedor) y la Rama Judicial (el contenedor no sale por el puerto
    448). Las tres están hechas según la documentación pública de cada una. Si fallan en el
    PC, el aviso lo dice; la de la Rama no confunde un error con «no tiene procesos».

**La .5 en el PC de Yesid (17-12, 16:54), y la versión 2026-12-17.6.** Corrió en Windows: las
cinco consultas de un correo suyo respondieron, todo adentro del mapa. No usó «Investigar
todo» sino «Correr todas las consultas de este punto», que solo corría las del correo y no
seguía con lo encontrado: por eso no buscó los perfiles de su usuario. Los dos botones se
confundían. En la .6 queda uno solo, «Investigar todo desde este punto». Huella: empieza por
`e1c174390f9f`. Probado: 77 pruebas sin internet, los 8 daños a propósito de la .5 notados, y
en Chromium la cadena y «Detener».

**La .6 en el PC de Yesid (17-12, 16:59), y la versión 2026-12-17.7.** Usó «Investigar
todo» con un correo suyo:
- seis consultas, sin abrir nada;
- encontró un perfil público con su usuario en un servicio;
- **GitHub respondió desde su PC**: ya quedó probado;
- dos servicios no respondieron por la red del hospital: Bluesky («CERTIFICATE_VERIFY_FAILED
  … self-signed certificate in certificate chain»: el filtro de seguridad de la red pone su
  propio certificado) y Keybase («WinError 10054»: la conexión se cortó).

Preguntó: «PERO COMO VEO QUE SALIO?». En la .7:
- **«Lo que encontró».** Al terminar «Investigar todo» sale a la derecha un resumen: los
  avisos con ⚠, cada resultado agrupado por tipo (personas y usuarios primero) y con clic para
  ver su ficha, el punto de partida y lo que no respondió. El botón «Ver lo que encontró
  “Investigar todo”» del panel izquierdo lo vuelve a mostrar.
- **Avisos de red en palabras claras.** Cuando la red del PC no deja comprobar el certificado,
  la herramienta lo dice y sugiere pedirle a Sistemas que permita esa página. La
  verificación del certificado sigue prendida: nunca se salta. Lo mismo cuando la conexión se
  corta dos veces o la fuente no responde a tiempo.
- Ya no sale una barra horizontal en los paneles con textos largos.
- Huella: empieza por `8f6b5b32996b`. Probado: 79 pruebas sin internet; los 18 daños a
  propósito notados; en Chromium el resumen, el clic en cada resultado, «Detener» y el botón
  para volver al resumen; en vivo desde el correo público de una organización: 17
  consultas, 19 resultados.

**La .7 en el PC de Yesid (17-12, 17:09), y la versión 2026-12-17.8.** Corrió «Investigar
todo» desde el perfil de Docker Hub que había salido de su usuario. La herramienta leyó la
página del perfil y dibujó lo que esa página enlaza: dockerstatic.com con sus IP, docs.docker.com
y las cuentas de Docker en X, Facebook, LinkedIn y YouTube. En el mapa quedaban como «enlaza a
su red social», como si fueran de él, y eran del propio Docker Hub. En la .8, la página de un
servicio grande (los de la lista de servicios grandes: Docker Hub, GitHub, Telegram, Facebook…)
no dibuja sus enlaces, redes ni correos, y el aviso lo explica. La página de cualquier otro
sitio sigue igual. Huella: empieza por `12f1d3c853d8`. Probado: 80 pruebas sin internet; un
daño a propósito más, notado (19 en total); en vivo, el perfil de Docker Hub da 0 puntos y
python.org sigue dando los suyos; en Chromium, la cadena, el resumen y «Detener». Noticias y
Procesos judiciales siguen sin probarse en su PC.

**La .8 en el PC de Yesid (17-12, 17:14), y la versión 2026-12-17.9.** Corrió «Investigar
todo» desde gmail.com. Fueron 21 consultas, y todo lo que salió es de la infraestructura de
Google, no de una persona. Desde un servicio grande, la cadena investiga ese servicio. A mitad
de camino no los sigue, pero si el punto de partida es uno, ese es el que investiga. En la
.9, la herramienta lo advierte antes de empezar:
- debajo del botón «Investigar todo desde este punto» sale: «Ojo: es un servicio grande. Lo
  que encuentre es de ese servicio, no de una persona.»;
- la pregunta antes de arrancar empieza con el mismo aviso: «OJO: «gmail.com» es un servicio
  grande: lo que salga es de ese servicio (por ejemplo, de Google), no de una persona.»;
- vale igual para la página de un servicio grande, como un perfil de Docker Hub.

Si se acepta la pregunta, sigue: investigar un dominio grande no está prohibido, solo hay que
leerlo como lo que es. Huella: empieza por `415dbd400e02`. Probado:
- 81 pruebas sin internet;
- los 19 daños a propósito, notados;
- en Chromium, el aviso con gmail.com y con un perfil de Docker Hub, y el texto de siempre con
  una empresa cualquiera;
- la cadena, el resumen y «Detener», sin cambios.

**La .9 en el PC de Yesid (17-12, 17:22), y la versión 2026-12-17.10.** Mandó la pantalla sin
texto. Había corrido «Investigar todo» desde una IP de gmail.com (172.217.30.165) y tenía
abierta la ficha de gmail.com. Al revisar lo que mostraba, y después el resto de las consultas,
salieron estas cosas que no cuadraban:
- **«Terminó: 6 consultas y 0 puntos nuevos. Lo que encontró está a la derecha».** No había
  nada nuevo porque lo que trajeron las consultas ya estaba en el mapa, y la página no lo
  decía. Ahora dice «ningún punto nuevo: lo que trajeron ya estaba en el mapa (N puntos)», y
  el resumen de la derecha los muestra, con clic. Si las fuentes no trajeron nada, lo dice así.
- **La IP de gmail.com no tenía el aviso de servicio grande.** Ahora lo tiene: «es de un
  servicio grande («gmail.com» resuelve a esta IP)». También lo tienen las redes y los sistemas
  autónomos de esas empresas (GOOGLE, AS15169).
- **«Primera copia en el archivo: … mírela con el botón de Wayback».** Ese botón no existe
  desde la .5. La causa de fondo era otra: la primera copia se pedía a una parte del archivo de
  internet que se demora y se corta. Ahora se pide a la misma consulta que trae la copia más
  reciente, que responde en menos de un segundo (python.org: 01/05/1997).
- **gmail.com en el archivo de internet.** El archivo responde con un error («query failed
  with status_code=403») y la herramienta lo leía como «no tiene copias». Ahora dice que no se
  puede saber.
- **«Reportes de amenazas (AlienVault OTX): 50».** OTX no cuenta más de 50: gmail.com,
  python.org y example.com dan 50 justos. Ahora dice «50 o más». Los nombres de «conocido y
  legítimo» ya no salen repetidos.
- **Números con tope que salían como exactos.** Se revisaron todas las consultas:
  - urlscan.io no cuenta más de 10.000 (google.com) y trae solo los 100 escaneos más
    recientes. Ahora lo dice;
  - las multas del SECOP I sumaban solo las que se dibujan, hasta 15 por contratista. Ahora
    suman todas. Se comparó contra la propia fuente, con dos empresas: 20 multas por
    $350.981.126, y 70 sanciones sin valor en pesos. Las dos cuentas son iguales a las que da
    datos.gov.co;
  - PEP, REPS, RUES, representante legal y contratos de una entidad dicen «o más» cuando la
    consulta llega a su tope. Bluesky dice que dibuja los 10 primeros.
- **Los nombres de servicios grandes se comparaban por pedazos.** «AMAZON» marcaba como servicio
  grande a la Gobernación del Amazonas y a Corpoamazonia, «TIGO» a cualquier «… CONTIGO», y
  «LIBERTY» a Liberty Seguros. Además, «Investigar todo» se los saltaba. Ahora se comparan
  palabras completas.
- **El blog de una persona en una plataforma se tomaba como el servicio** (ana.blogspot.com,
  ana.wordpress.com, sites.google.com/view/ana). Salía el aviso y no se dibujaban sus enlaces.
  Ahora es el sitio de esa persona.
- A la lista de servicios grandes entraron los nombres de servidores de esas mismas empresas,
  como 1e100.net, de Google.

Huella: empieza por `1acf0fdb7298`. Probado:
- 94 pruebas sin internet (13 nuevas);
- 15 daños a propósito nuevos (11 los notan las pruebas y 4 la prueba en Chromium), más los 19
  de antes: notados los 34;
- en Chromium, en modo de prueba, 21 casos del aviso: la Gobernación del Amazonas, Salud
  Contigo, Liberty Seguros, Amazon, Telefónica, blogs, sites.google.com, redes, sistemas
  autónomos y la IP. También «Investigar todo» dos veces seguidas desde el mismo punto;
- en vivo, en Chromium, lo mismo que hizo Yesid:
  - la IP de gmail.com, con el aviso;
  - la primera vez, 9 consultas y 7 puntos nuevos;
  - la segunda, 6 consultas y «ningún punto nuevo: lo que trajeron ya estaba en el mapa (7
    puntos)»;
  - la ficha de gmail.com, con «50 o más» y el error del archivo explicado.

**El 18-12 (8:02) en el PC de Yesid, y la versión 2026-12-18.1.** Seguía con la .9 y con el
mismo mapa de su correo. Escribió: «el problema es que no me esta encontrando nada de valor nada
wue me sirva».
- **Por qué no salía nada de valor.** El mapa era casi todo de Google: lo que dejó correr
  «Investigar todo» desde gmail.com y desde una IP de Google. Lo único suyo era un perfil de
  Docker Hub y una filtración. El detalle es dato personal de él y no se anota. La herramienta no
  falló: de un correo personal, en fuentes públicas y legales, eso es lo que hay. Lo que no se
  puede hacer (ubicación, fotos, cuentas privadas) ya está en la IV-04.
- **Dónde sí trae valor: empresas por su NIT y personas con un papel público, por su nombre.**
  Se probó en vivo con COOSALUD EPS (NIT 900226715):
  - matrícula ACTIVA en la Cámara de Comercio de Cartagena;
  - proveedor activo en el SECOP II, con 4 contratos con el Estado por $2,8 mil millones;
  - su representante legal, que en el SECOP II también figura en otra empresa: una
    cooperativa que lleva el nombre COOSALUD. La herramienta la encontró sola;
  - ni la EPS ni su representante tienen multas en el SECOP I, ni coincidencias en la Lista
    Clinton o en la de la ONU, y el representante no está en la lista PEP;
  - su dominio, coosalud.com, registrado en 2001, con SPF y DMARC.

  Los procesos judiciales (Rama Judicial) no respondieron desde el contenedor, que no sale por
  el puerto 448. En el PC están por probar.
- **Lo que cambió en la 2026-12-18.1:**
  - **«Lo que dijo cada fuente».** El resumen de «Investigar todo» dice, punto por punto, lo que
    respondió cada consulta, y también lo que NO encontró («no tiene multas», «no está en la
    lista PEP»), que en una revisión también cuenta. Si una consulta no deja nota, muestra los
    datos que puso en la ficha y los puntos que trajo, con su nombre. El punto de partida va
    abierto; los demás, cerrados.
  - **Cuando un correo o un usuario dan poco**, sugiere buscar a la persona por su nombre
    completo, como «Persona». Así se buscan contratos, empresas, procesos, listas, multas y
    noticias.
  - **La búsqueda ya no investiga las entidades públicas** que aparecen como vínculo (le
    contrató, la multó o tuvo un cargo ahí). Con COOSALUD, 40 de las 80 consultas se iban en el
    Departamento de Santander, el INS, el INVIAS y ENTerritorio. Ahora fueron 40 consultas en
    total, todas sobre COOSALUD, su representante, su dominio y la otra empresa.
  - **Una alarma falsa sobre una empresa real.** La herramienta revisó el correo de
    www.coosalud.com, que es el nombre de su página y no maneja correo. Por eso avisó «⚠ no tiene
    SPF, no tiene DMARC: es más fácil suplantar sus correos». Pero coosalud.com sí tiene SPF,
    DMARC en cuarentena y servidor de correo. Ahora el correo, los servidores de nombres, el
    registro, los certificados y las filtraciones del sitio se revisan en el dominio
    (coosalud.com), y la ficha dice dónde se revisó. El DMARC de un subdominio que no tiene uno
    propio es el de su dominio, como dice la norma del DMARC (RFC 7489).
- **Lo único que agregaría mucho más para personas** es buscar en todo internet: páginas y PDF
  públicos que la nombren. Eso solo existe pagando un buscador (Brave, desde unos US$5 al mes y
  con tarjeta). Lo decide Yesid.

Huella: empieza por `47a6a0ee9ccb`. Probado:
- 106 pruebas sin internet (12 nuevas);
- 8 daños a propósito nuevos (4 los notan las pruebas y 4 la prueba en Chromium), más los 34 de
  antes: notados los 42;
- en Chromium, en modo de prueba:
  - el resumen nuevo, desde un correo, desde un correo sin resultados y desde una
    organización;
  - que una entidad pública no se sigue;
  - las pruebas de la .10, la de servicios grandes y la de la cadena;
- en vivo, COOSALUD EPS completo (40 consultas, 15 puntos nuevos y ninguna alarma falsa), y
  www.coosalud.com y www.python.org contra el DNS real.

**Versión 2026-12-18.2: el buscador en internet (18-12).** Claude le ofreció a Yesid buscar en
todo internet con un buscador de pago, Brave, desde unos US$5 al mes y con tarjeta. Él
contestó: «Conecte el buscador». Es la decisión IV-05 de `docs/DECISIONES_DEL_AUDITOR.md`.
- **Lo que se revisó antes de conectarlo**, en la documentación y las condiciones de Brave:
  - el plan «Search» cuesta US$5 por cada 1.000 búsquedas y trae US$5 de crédito gratis al
    mes, unas 1.000 búsquedas. Pide tarjeta;
  - las condiciones (sección 3(b), versión del 1-9-2026) no dejan guardar los resultados,
    salvo lo que el programa necesita mientras corre;
  - la clave se manda en la cabecera X-Subscription-Token;
  - desde el contenedor, api.search.brave.com responde; con una clave inventada contesta
    «SUBSCRIPTION_TOKEN_INVALID».
- **Lo que hace:**
  - la consulta «Lo que dice internet de este dato» busca, entre comillas para que sea exacto,
    el nombre de una persona o una organización, un correo, un usuario, un teléfono, una
    frase o un documento. Para un dominio, busca lo que otros sitios dicen de él. Trae hasta
    20 páginas, de Colombia y en español;
  - la clave se pone en el panel izquierdo, en «Buscador en internet». Antes de guardarla se
    prueba con una búsqueda. Queda en `NO_COMPARTIR_clave_buscador_brave.txt`, en la carpeta
    de investigaciones, o en la variable de entorno BRAVE_SEARCH_API_KEY. No vuelve a la
    página ni va al registro, y se puede quitar;
  - los resultados se ven en el mapa con borde punteado. No se guardan en la investigación
    ni en el Excel, y al guardar se dice cuántos no fueron;
  - si una página ya estaba en el mapa por otra consulta, no se le mezclan los datos del
    buscador;
  - en lo que dicen las páginas se tapan los correos, los teléfonos y los números de
    documento, menos el dato que se buscó. La plata y las fechas se dejan;
  - en «Investigar todo» corre solo en el punto de partida, para no gastar el cupo;
  - los errores de Brave se dicen en palabras: clave no válida, falta de pago, plan, límite.
- **Otro arreglo, por la pantalla de las 8:40.** Yesid volvió a correr «Investigar todo»
  desde gmail.com, y todo salió de Google otra vez. Para un correo gratuito (gmail.com,
  hotmail.com…), el botón y la pregunta ahora dicen que lo que salga es del servicio de
  correo, no de la persona, y que para la persona se arranca desde el correo o desde su
  nombre.

Huella: empieza por `f87b4039aa10`. Trae 49 consultas. Probado:
- 120 pruebas sin internet (14 nuevas);
- 14 daños a propósito nuevos (9 los notan las pruebas y 5 la prueba en Chromium), más los 42
  de antes: notados los 56;
- en Chromium, en modo de prueba:
  - conectar y quitar la clave, que no queda en la página, buscar y el borde punteado;
  - que lo del buscador no se guarde ni en la investigación ni en el Excel, y que no se mezcle;
  - que en la cadena corra una sola vez, y el aviso de gmail.com;
  - además, las pruebas de las versiones anteriores;
- en vivo, contra Brave, con una clave inventada: la herramienta no la guardó, dijo «la clave
  no es válida» y la clave no salió en ningún aviso;
- **no probado:** una búsqueda de verdad, que necesita la clave de Yesid. La primera la hace
  él en su PC.

**Las 9:03 y las 9:06 en el PC de Yesid, y la versión 2026-12-18.3: el buscador gratis
(18-12).**
- A las 9:03 seguía con la versión .1. Corrió «Investigar todo» desde un número de celular,
  y solo salieron el país y el tipo de número, que se calculan en el PC. El número no se
  anota.
- A las 9:06 ya tenía la .2, con «Buscador en internet» sin conectar.
- A las 9:10, en la página de planes de Brave, escribió: «no tengo los 5 usd». Brave pide
  tarjeta aunque dé US$5 de crédito.
- **Tavily** sí da 1.000 búsquedas gratis al mes, sin tarjeta. Se comprobó en su documentación
  (créditos y búsqueda) el 18-12-2026.
- **Lo que hace la .3:**
  - la casilla del buscador acepta una clave de Tavily o una de Brave. La clave dice cuál
    es: las de Tavily empiezan por «tvly-»;
  - Tavily busca exacto (lo que va entre comillas), en Colombia y dando prioridad al
    español;
  - para un dominio, el sitio que se excluye va aparte, porque Tavily no entiende «-site:»;
  - el registro y la ficha dicen a qué buscador fue cada consulta;
  - los errores de Tavily se dicen en palabras: clave no válida, búsquedas del mes
    acabadas, esperar un poco;
  - lo que trae tampoco se guarda, porque sus condiciones no dicen que se pueda;
  - el archivo de la clave ahora se llama `NO_COMPARTIR_clave_buscador.txt`. También sirve
    la variable de entorno TAVILY_API_KEY.
- **Aviso para Yesid:** las condiciones de Tavily (sección 6.5, 4-5-2026) le dejan guardar lo
  que se le pregunta y usarlo para entrenar su IA. Nunca se le mandan datos de pacientes.

Huella: empieza por `00cf80b0189b`. Probado:
- 125 pruebas sin internet (5 nuevas);
- 5 daños a propósito nuevos, más los 56 de antes: notados los 61. En la primera vuelta,
  uno salió «no notado» («la clave queda en el registro»). No era una falla de la
  herramienta, sino de la revisión: Python reusaba el programa ya compilado (.pyc) del daño
  anterior, que cambió el archivo en el mismo segundo y lo dejó del mismo tamaño. Ahora las
  revisiones de daños no usan .pyc. Con eso se volvieron a correr los 61, y se notaron todos;
- en Chromium, conectar y quitar una clave de Tavily, y que la consulta diga que va a
  api.tavily.com. Además, las pruebas de las versiones anteriores;
- en vivo, contra Tavily, con una clave inventada: no la guardó, dijo «la clave no es
  válida» y la clave no salió en ningún aviso;
- **no probado:** una búsqueda de verdad, que necesita la clave de Yesid.

#### PENDIENTE

- **Yesid:** crear la clave gratis de Tavily:
  1. entrar a app.tavily.com y crear la cuenta gratis, sin tarjeta;
  2. copiar la clave, que empieza por «tvly-»;
  3. ponerla en la herramienta, en el panel izquierdo, «Buscador en internet», «Conectar».

  La clave no se pega en el chat. Después, probar con el teléfono, con su nombre (como
  Persona) y con su correo, y mandar la pantalla. Si la red del hospital bloquea
  api.tavily.com, el aviso lo dice: hay que pedirle a Sistemas que la permita.
- **Yesid** (PowerShell, sesión normal, sin administrador): guardar la versión 2026-12-18.3 en
  Descargas, encima de la anterior, y correrla. Antes se cierra la ventana negra de la que
  esté abierta. Abre el navegador; la ventana negra queda abierta mientras se usa.
- **Yesid:** probar en el PC las dos que faltan: «Noticias» y «Procesos judiciales». Sirven
  para una empresa: se agrega Ecopetrol como organización (NIT 899999068, nombre Ecopetrol) y
  en su ficha se da clic en esas dos consultas, sin «Investigar todo». Si alguna falla, mandar
  la pantalla del aviso. GitHub ya quedó probado.
- **Sistemas del hospital, si Yesid los necesita:** permitir public.api.bsky.app (Bluesky) y
  keybase.io, que la red de su PC bloquea.

  ```
  cd C:\motor-glosas\repo
  venv\Scripts\python.exe -I "D:\USUARIO CARTERA\Downloads\INVESTIGADOR_DE_VINCULOS.py"
  ```

  Guarda en `D:\USUARIO CARTERA\Documents\INVESTIGACIONES_DE_VINCULOS`.

#### LO QUE SIGUE

- Con lo que diga Yesid al usarlo:
  - si alguna fuente no responde desde el PC (proxy, puerto 43), arreglarlo;
  - qué consultas le faltan;
  - si quiere revisar correos en Have I Been Pwned o usar VirusTotal, que piden clave, se
    pueden agregar con la clave de él (guardada en su PC, nunca en el repositorio);
  - los estados financieros de las empresas (Superintendencia de Sociedades, en
    datos.gov.co): es una base muy grande que se cortó desde el contenedor; hay que probar la
    consulta por NIT antes de agregarla;
  - con la primera búsqueda de verdad en el buscador (Tavily o Brave), revisar que lo que
    trae y lo que tapa estén bien. Si Yesid quiere guardar lo que trae, eso pide otro plan de Brave,
    con derecho a guardar los resultados. Lo decide él.
- Si va a quedar para el área, pasarlo a un repositorio con sus pruebas. No es del Motor de
  Glosas; dónde vive lo decide Yesid.

#### CHANGELOG

- Fuera del repositorio: `INVESTIGADOR_DE_VINCULOS.py` (versiones 2026-12-17.1 a .10,
  2026-12-18.1 a .3), entregado por el chat, con sus 125 pruebas en el borrador del chat.
- `docs/DECISIONES_DEL_AUDITOR.md`: sección 5.21, decisiones IV-01 a IV-05 (la IV-03 cambió
  con la .5; lo de antes quedó en «Ya no se hace»).
