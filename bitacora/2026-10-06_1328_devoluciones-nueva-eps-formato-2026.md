### Devoluciones de NUEVA EPS: el bot AUDITAR_DEV_EPS llena el Excel nuevo (FEV, PDE, RIPS-JSON y SAT) (06-10)

**Qué pidió Yesid:** con el Excel `NUEVA_EPS_DEV.xlsx` (1.569 facturas de
septiembre, radicadas el 1-oct y devueltas el 2 y el 5-oct, en 159 envíos),
llenar desde las carpetas de radicación (`\\Prime\radicacion_2026\…`):
- **SOPORTES FEV (FACTURA):** todos los tipos y números de documento del
  paciente que traiga la factura, y su nombre completo;
- **SOPORTES PDE (AUTORIZACION):** tipo, número y todas las autorizaciones de
  cada servicio, separadas por «||»;
- **RIPS - JSON:** lo que se envió en el JSON;
- **AFILIACION POR SAT:** las autorizaciones tramitadas por SAT.

**Lo que se encontró:** ya existía un bot para esto, `AUDITAR_DEV_EPS.cmd`
(del 28-09), pero con el Excel nuevo no servía:
- buscaba una columna «FAC» que el Excel nuevo no trae, así que ni lo abría;
- escribía por posición fija: habría puesto el RIPS donde va el FEV, y la
  observación y las rutas encima del bloque RIPS y de la columna SAT;
- no leía el FEV: la factura en PDF iba revuelta con los soportes.

**Lo que se hizo (sin tocar el formato viejo, que sigue igual):**
- El bot reconoce solo el Excel nuevo y ubica cada columna **por su título**.
- Llena los cuatro bloques pedidos, con «||» cuando hay varios valores. No
  toca el bloque FACTURA DGH ni el Excel original: deja una copia
  `_AUDITADO`.
- Todo sale del **mismo envío en la carpeta de radicación**: FEV_, PDE_ y
  Rips_. Busca primero en el mes de radicación (octubre) y en el de la
  factura (septiembre). Si la factura está en dos envíos, gana el de la
  columna ENVIO.
- En rojo lo que no cuadra (documento del FEV o del PDE distinto al del JSON,
  autorizaciones distintas); en amarillo, el JSON con una autorización en
  null.
- Hojas nuevas:
  - **FUENTES:** de qué archivo salió cada dato, y lo que no cuadra;
  - **DETALLE:** los servicios del JSON;
  - **LEEME:** cómo se lee el archivo.
- Pregunta al arrancar **cuántas facturas**, para hacer una prueba primero.
  Guarda lo ya leído: volver a correrlo no repite el OCR.
- De paso, la búsqueda en el servidor: con 1.569 facturas, el bot probaba
  1.569 patrones contra cada archivo (horas). Ahora lee el número una vez y
  lo busca en una lista.

**Comprobado:**
- Las columnas se ubican bien en el Excel real de Yesid (K-M, N-P, Q-S y T).
- Una corrida completa sobre una copia de servidor armada a propósito con
  sus tres primeras facturas: cuadra, recién nacido con RC provisional, y
  factura en dos envíos.
- 12 pruebas nuevas; las 30 de antes siguen pasando.

**Lo que NO se pudo comprobar:** cómo viene escrito el paciente en un FEV
real del HUS. El lector del FEV busca el documento con su tipo cerca de
«PACIENTE / USUARIO / AFILIADO» y el nombre después de esas etiquetas; deja
por fuera a la EPS, al hospital, al médico y a quien elaboró la factura.
Falta correrlo con un caso real (mandamiento 12).

#### PENDIENTE

- **La prueba con facturas reales.** Yesid corre el bot con 10 facturas
  (sesión normal, sin administrador) y revisa el bloque FEV contra los PDF.
  Si algún dato sale mal, se ajusta con ese FEV.

#### LO QUE SIGUE

- Con la prueba buena, correrlo con las 1.569. Puede tardar de 15 minutos a
  más de una hora, según cuántos PDE sean escaneados (OCR). Va mostrando
  cuánto falta, y si se corta, lo ya leído no se repite.

#### CHANGELOG

- **`tools/auditar_devoluciones_eps.py`**:
  - `detectar_formato_2026()` y `procesar_2026()`; `procesar()` elige el
    formato.
  - Lectores nuevos: `extraer_documentos_fev()`, `extraer_nombre_fev()` y
    `leer_fev()`.
  - Búsqueda en el servidor: `indexar_radicacion()` (por meses, con
    prioridad), `elegir_paquete()` (envío del Excel, mes de radicación,
    más archivos) y `_Cache` (`*_cache_lectura.json`).
  - `indexar_arbol()` usa `_facturas_en()`, con el mismo criterio que
    `_patron_factura()`.
  - En el índice, «fev» y «jsons» propios; el FEV sigue también en «otros»
    para el formato viejo.
  - El NIT de NUEVA EPS va en `_INSTITUCIONALES`.
  - Opción `--limite`; la base por defecto es `\\Prime\radicacion_2026`.
- **`tools/AUDITAR_DEV_EPS.cmd`**: copia embebida al día; pregunta la carpeta
  de radicación y cuántas facturas; PERMISOS.
- **`tools/README_AUDITAR_DEV_EPS.md`**: sección «Formato 2026».
- **Pruebas** (`tests/test_tools/test_auditar_dev_eps.py`):
  `TestFormato2026` (9) y `TestElPacienteDeLaFactura` (3).
