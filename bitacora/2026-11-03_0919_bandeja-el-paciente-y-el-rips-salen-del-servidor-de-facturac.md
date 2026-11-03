### Bandeja: el paciente y el RIPS salen del servidor de facturación electrónica (03-11)

Yesid mostró la bandeja nueva con casi todas las glosas en «Paciente: Sin
dato — La factura está escaneada (sin texto)». La causa: la bandeja buscaba la
factura (FEV) solo en el servidor de radicación (`Y:`), donde está el paquete
que se radicó y donde muchas facturas están escaneadas. Sin texto, el nombre no
se puede leer sin OCR, y el OCR de Gemini está sin saldo.

Yesid dijo de dónde sacarlo: «\\172.16.32.83\factura_electronica_net22 -
serian que escaneara los rips de esta ruta y aca en esta ruta que es global
\\Prime\radicacion_2026 dejarla y quitar la de Y:». Quedó así:

- **El nombre del paciente** se lee primero de la factura que expidió el
  hospital, en la carpeta de la factura del servidor de facturación
  electrónica (`<AAAAMM>\FACTURAS_SALUD\<factura>\`). Muy probablemente esa
  factura trae texto, porque de ahí leen sus fechas la pre-auditoría y el bot
  de devoluciones; falta comprobarlo en el PC. Si ahí no está, se lee la
  radicada, como antes.
- **El documento del paciente** se lee del RIPS de esa misma carpeta, y si ahí
  no está, del servidor de radicación.
- **El mes donde se busca** sale de las fechas de la glosa: la de radicación
  de la factura (ese mes, los dos anteriores y el siguiente) y la de recepción
  de la glosa (del mes anterior hacia atrás). No se recorre el servidor
  entero: se va directo a la carpeta, como ya lo hacían el RIPS de la
  pre-auditoría y el bot de devoluciones.
- Si no sale, la pantalla dice por qué, en los dos servidores (por ejemplo,
  «la glosa no tiene fecha» o «se miraron los meses …»).
- Los textos de la bandeja ya no dicen «Y:»: dicen «los PDF radicados».
- El motor espera hasta 5 segundos a los dos servidores, en vez de 3.
- Registro de decisiones: G-10 dice ahora que el motor usa las rutas de red y
  no la letra `Y:`.

Verificado con pruebas armadas (factura con texto en el servidor de
facturación y escaneada en el de radicación; RIPS solo en el servidor de
facturación; glosa sin fechas). **Falta probarlo con una glosa real en el PC.**

#### PENDIENTE

- En el PC de cartera, escribir las dos rutas en `config\soportes_root.txt` y
  `config\facturacion_electronica_root.txt`, y reiniciar el motor. Al cambiar la
  carpeta de soportes, el índice viejo (el de `Y:`) no sirve y se arma de
  nuevo: la primera vez tarda, y mientras tanto la bandeja dice «El índice de
  soportes se está armando».
- Probar con 3 glosas de la bandeja que hoy dicen «escaneada».
- Las glosas sin fecha de radicación ni de recepción no se pueden ubicar en el
  servidor de facturación. Si son muchas, hay que ver de dónde sacar la fecha
  de la factura.

#### LO QUE SIGUE

- Con la prueba real, ver cuántas quedan sin nombre y por qué.

#### CHANGELOG

- `app/services/bandeja_glosas.py`: `periodos_de_la_glosa`,
  `_del_servidor_de_facturacion` (usa `rips_localizador.carpetas_candidatas` y
  `fechas_declaradas_factura._archivos_en`), `_filas_del_indice` y
  `_documentos_del_rips`. `documento_del_paciente` y `paciente_de_la_factura`
  reciben los meses y leen primero el servidor de facturación electrónica, y
  después el índice de radicación. `ESPERA_RIPS_S` pasa de 3 a 5 segundos.
- `app/api/routers/bandeja_glosas.py`: `/documento` pasa
  `periodos_de_la_glosa(g)`.
- `static/v2/v2-bandeja.js`: textos sin «Y:».
- `tests/test_api/test_bandeja_de_glosas.py`: 4 pruebas nuevas.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-10, rutas de red.
- `seguridad/vulnerabilidades_conocidas.txt`: PYSEC-2026-4298 (python-jose,
  publicada el 15-10-2026) tumbó el chequeo de seguridad de GitHub en el #1050.
  Se revisó: no hay versión que la corrija, y el motor no es atacable por ahí,
  porque firma con una clave simétrica y fija el algoritmo HS256 al verificar.
  Quedó anotada con el motivo.
