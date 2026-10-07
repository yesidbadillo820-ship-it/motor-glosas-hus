### Herramientas PDF, visor de JSON/XML, «Radicar en portales» y el caché que mostraba datos viejos (07-10)

Segunda parte del pedido de Yesid sobre el Centro de Automatización (la
primera, los bots del PC, salió en el PR #910 y ya está fusionada): «un
apartado para radicar a las entidades desde el motor mismo», «unas
herramientas como las de la página ILOVEPDF» y «un visualizador de json».

**Lo que se hizo:**

- **El Centro de Automatización quedó en cuatro pestañas:** Bots del
  hospital · Herramientas PDF · Visor JSON/XML · Conversores. Antes era una
  sola página y, para llegar a un conversor, había que pasar las 38
  tarjetas de los bots.

- **Herramientas PDF (16), en el propio motor.** Hacen lo que se hacía en
  iLovePDF, pero **el archivo no sale del hospital**: se procesa en una
  carpeta temporal que se borra al terminar y no se guarda en ninguna
  parte. Hoy las historias clínicas, con nombre y documento del paciente, se
  suben a un servicio de terceros.
  - Unir (también fotos), dividir (cada N páginas o por rangos), comprimir.
  - Rotar; sacar, quitar y ordenar páginas.
  - Numerar o foliar («Folio 1», arriba a la derecha).
  - Marca de agua, imágenes→PDF, PDF→imágenes.
  - Ponerle y quitarle la clave; tachar datos (se borran de verdad).
  - Reparar, y PDF→.cmd.

  **No se escribió lógica nueva de PDF:** es la misma caja de herramientas
  de la Suite Cartera (`pdf_tools.py`, con sus pruebas). La compresión es la
  del bot de unir PDF: baja los escaneos a 150 dpi y no pierde páginas.
  Comprobado con un escaneo de 2,5 MB por página: queda en menos de la
  mitad. La auditoría guarda quién usó qué y sobre qué archivo (nombre y
  peso), **nunca la clave ni lo que se mandó tachar**.

- **Visor de JSON (RIPS) y XML (factura electrónica DIAN)** en el
  navegador: el archivo **no se sube a ninguna parte**.
  - Árbol plegable, que se arma a medida que se abre, para que un RIPS
    grande no congele la pantalla.
  - Búsqueda que dice dónde está cada coincidencia y lleva hasta ella.
  - Resumen del RIPS: usuarios, servicios y suma de `vrServicio` por tipo, y
    cuántos no traen número de autorización.
  - Resumen de la factura o nota: número, CUFE, emisor, adquirente, total y
    líneas. También abre la factura que viene **adentro** de un
    AttachedDocument.
  - Cuando hay centavos, el valor exacto se muestra al lado, porque el
    formato de pesos redondea.

- **«Radicar en portales»**, entrada nueva del menú. El libro de radicación
  y sus robots (COOSALUD, SIMED, Mutual Ser) existían desde septiembre
  (V3, Pilar 1), con el libro «En espera de EPS». Pero **ninguna pantalla
  mandaba las respuestas al libro ni le pedía al robot que radicara.**
  Ahora, por portal, se ve:
  - cuántas están listas, cuántas en el libro, radicadas, por mirar, a mano
    y fallidas;
  - en qué va el robot;
  - los botones «▶ Radicar 1 de piloto» y «Radicar más…». Este último solo
    con la casilla de que ya se revisó el piloto en el portal.

  Abajo va la lista de respuestas listas para mandar al libro. **Nada viene
  marcado**: cada una la marca una persona. El aviso de no radicar dos
  veces está a la vista, y **mandar al libro solo lo puede hacer
  coordinación** (el servidor ya lo exigía). Al mandar se corren los
  escudos; las que no pasan vuelven con su motivo y siguen en la lista.

- **El caché del navegador mostraba datos viejos en muchas pantallas.**
  Esto **es de antes y no se limita a lo nuevo**; se descubrió probando la
  pantalla de radicación en un navegador real, porque después de mandar
  dos respuestas al libro la tarjeta seguía diciendo cero. La causa es el
  `sw.js` de la plataforma (el «service worker» de la app instalable):
  - Tenía una lista de rutas que pedían el dato fresco (`/glosas`,
    `/analizar`…).
  - Todo lo demás caía en la regla de las imágenes: «primero del caché».
    Eso incluía `/bots`, `/radicacion`, `/lotes`, `/alertas/vencimientos` y
    `/autopilot`.
  - Esas pantallas mostraban **la respuesta anterior** (a veces la de la
    visita del día antes) y se ponían al día por detrás: cada refresco iba
    un paso atrás.

  Ahora la API va siempre al servidor y del caché solo sale lo estático.
  El caché cambia de nombre (v9) para que cada navegador bote lo viejo.

**Cómo se comprobó:**
- **Pruebas nuevas:**
  - 38 de las herramientas PDF, con PDF y escaneos de verdad armados en la
    prueba;
  - 6 del visor, con las funciones reales de la página;
  - 10 de radicación;
  - 10 del caché: el `sw.js` real corrido en node; con el `sw.js` viejo
    fallan 7.
- **Todo probado en un navegador real (Chromium) contra el motor de
  verdad:**
  - unir dos PDF y descargarlos;
  - abrir un RIPS y buscar un código;
  - abrir un AttachedDocument;
  - mandar dos respuestas al libro y ver la tarjeta ponerse al día;
  - lanzar el piloto de 1.

#### PENDIENTE

- **Lo que no se pudo probar aquí:** el robot radicando en un portal de
  verdad. Necesita el portal, las credenciales del PC y el agente
  conectado, que con el #910 ya debería estarlo.
- Mientras llega este cambio, si la tarjeta de los bots o el letrero no se
  ponen al día, **Ctrl+F5** fuerza la recarga sin el caché.
- La pantalla de radicación ofrece todo lo que está RESPONDIDA y no ha
  pasado por el libro. **Si alguna se radicó a mano sin marcarla en el
  motor, va a aparecer como lista**: el motor no tiene cómo saberlo. Por eso
  nada viene marcado y el aviso está a la vista. Si se quiere un filtro por
  fecha (por ejemplo, solo las del último mes), **lo decide Yesid**.
- Las herramientas PDF no hacen OCR (pasar un escaneo a PDF con texto
  buscable): el servidor del motor tendría que tener Tesseract, y eso no se
  comprobó.

#### LO QUE SIGUE

- Primer piloto de radicación real en COOSALUD desde la pantalla, con el
  agente conectado en PCSINAC07.
- Sugerencias que quedaron dichas:
  - que el agente arranque solo con Windows (sin administrador);
  - descargar desde la plataforma lo que produjo un bot del PC;
  - aviso en la campana cuando un bot o una radicación terminen o fallen.

#### CHANGELOG

- `app/services/herramientas_pdf.py` (nuevo): catálogo de 16 herramientas
  sobre `nucleo/pdf_tools.py` y `unir_pdfs_carpetas.comprimir_pdf`.
  Carpeta temporal que se borra siempre, nombres sin rutas ni repetidos, y
  topes de 80 MB, 60 archivos y 2.000 páginas (300 para pasar a imágenes).
- `app/api/routers/herramientas_pdf.py` (nuevo): `GET /herramientas-pdf`,
  `POST /herramientas-pdf/info`, `POST /herramientas-pdf/{id}`. Registrado
  en `app/main.py`.
- `tools/suite_cartera_hus/nucleo/pdf_tools.py`: `numerar()` con
  `formato` y `posicion`; por defecto igual que antes.
- `app/services/radicacion_eps.py`: `listas_para_radicar()` y
  `BOT_DEL_PORTAL`; `GET /radicacion/listas` en
  `app/api/routers/radicacion.py`.
- `static/index.html`:
  - pestañas del Centro de Automatización;
  - herramientas PDF (`pdf*`) y visor (`visor*`);
  - panel «Radicar en portales» (`radicar*`), con su entrada en el menú y
    en `AUDITOR_TABS_PERMITIDAS`.
- `static/sw.js`: la API nunca sale del caché; regla de estáticos por
  extensión o `/static/`; caché `hus-glosas-v9`.
- Pruebas:
  - `tests/test_api/test_herramientas_pdf.py`;
  - `tests/test_frontend/test_visor_json_xml.py`;
  - `tests/test_api/test_radicar_en_portales.py`;
  - `tests/test_frontend/test_service_worker_no_cachea_la_api.py`;
  - `tests/test_tools/test_pdf_tools.py` (+2 del foliado).
