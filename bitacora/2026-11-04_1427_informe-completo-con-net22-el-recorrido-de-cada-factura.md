### Informe completo con net22: el recorrido de cada factura, de expedida a glosada (04-11)

Yesid dio luz verde el 04-11-2026: «Informe completo con net22: Procede a
incorporar la lectura de net22 entendiendo los nombres de la DIAN y del validador
(CUV). Extrae la entidad del XML, crúzala por NIT con nuestra base y unifica el
recorrido completo de la factura (expedida, en Y:, radicada,
glosada/devuelta/ratificada). El tiempo extra de lectura en segundo plano es
aceptable si nos da la trazabilidad completa».

En el mismo mensaje confirmó que el «OK» del envío quiere decir radicada: «Esa
regla para clasificarla como radicada es correcta y firme» (RF-07). También pasó el
listado de la carpeta `pdf` de net22 (RF-09):
- una carpeta por día y, en ella, una por factura;
- en cada factura, `HUS….zip` y `ArchivosAdicionales.zip`.

**Lo que hace ahora «Actualizar el informe» en «Radicación y plazos».** Además de
Y:, el DGH y Z:, lee **net22** en los meses del informe:
- **Cada carpeta de factura** de `<AAAAMM>\FACTURAS_SALUD\HUS…`, con los nombres
  de verdad:
  - `fv` es la factura (PDF y XML);
  - `ad` es el documento adjunto de la DIAN;
  - `ar` es la respuesta de la DIAN;
  - `RIPS\` lleva el JSON y `ResultadosDoker`, que es el CUV.
- **La carpeta `pdf\AAAA\MM\DD\HUS…`:** dice de qué día es. Los ZIP no se abren
  todavía; no se sabe qué trae `ArchivosAdicionales.zip`.
- **Del XML de la factura,** solo la cabecera: la fecha de expedición, el NIT y
  el nombre de quien compra, y el total. La entidad se cruza por NIT con la ficha
  de 146 entidades. Si dos filas comparten el NIT, como FAMISANAR PLATAFORMA y
  FTP, se usa el nombre sin el canal. Lo leído se guarda en
  `data\net22_facturas.json` y no se vuelve a leer, salvo que el XML cambie.

**Lo que muestra.**
- **En la pantalla,** el bloque «El recorrido de las facturas expedidas»:
  - expedidas → llegaron a Y: → radicadas / pendientes en Y: / sin llegar a Y:;
  - de ellas, glosadas, ratificadas y devueltas;
  - lo que les falta en net22;
  - una tabla por entidad.
- **En el Excel,** la hoja **RECORRIDO**: una fila por factura expedida, con su
  entidad por NIT, la fecha de expedición, lo que le falta en net22, si llegó a
  Y:, su estado, la fecha de radicación, lo glosado, ratificado y devuelto, y el
  veredicto.
- **Las que no han llegado a Y:** dicen «FACTURACIÓN NO HA DEJADO SUS SOPORTES EN
  Y:». Se agrega la DE56 si pasaron más de 22 días hábiles desde la expedición,
  y lo que les falte en net22. Si el DGH ya las tiene radicadas, salen
  «RADICADA (sin carpeta en Y:)».
- **Las pendientes sin la fecha del DGH** cuentan los 22 días con la fecha del
  XML.

**Tiempo.** La primera vez lee unas 14.000 carpetas y XML por mes. Las siguientes,
solo los XML nuevos. Las pruebas nunca leen el servidor real: el informe solo lee
net22 cuando se pide desde la pantalla.

#### PENDIENTE

- **Probar en el PC:** fusionar → «Actualizar el informe» (la primera vez tarda
  más) → ver el bloque del recorrido → «Bajar el Excel», hoja RECORRIDO. Es la
  primera corrida con datos reales (mandamiento 12): revisar que los números
  cuadren con lo que se sabe, por ejemplo las 14.458 facturas de octubre.
- Las cifras de arriba de «Lo radicado en Y:» siguen contando todo lo que está en
  Y:, radicado y pendiente. El recorrido ya da las cuentas separadas.
- Qué trae `ArchivosAdicionales.zip` (para el armado de paquetes).
- **El arreglo de «Vencidas»** (PR aparte, ya pedido por Yesid).

#### LO QUE SIGUE

- **PR aparte:** «Vencidas» siempre en 0 (`dias_restantes_hoy` nunca baja de 0).
- **Los paquetes por entidad** (fase 2).

#### CHANGELOG

- `app/services/net22_facturas.py` (nuevo): `cabecera_de_la_factura`,
  `revisar_carpeta`, `faltan`, `carpetas_pdf`, `meses_entre` y `leer_net22`, con
  su caché en `data/net22_facturas.json`.
- `app/services/radicacion_entidades.py`: `entidad_por_nit`; la ficha guarda el
  NIT.
- `app/services/informe_radicacion_y.py`:
  - `armar_informe(…, raiz_net22="", cache_net22=None)` y
    `generar(…, raiz_net22="")`; solo `_trabajar` pasa la raíz de net22;
  - `_campos_de_net22`, `_expedida_sin_y`, `_filas_del_recorrido` y `_recorrido`;
  - la hoja RECORRIDO, la fecha de expedición en PENDIENTES y las filas
    «Recorrido» y «Pendiente» (ya confirmado) en NORMA_Y_FUENTES.
- `static/v2/v2-pantallas.js`: `recorridoCompleto`.
- Pruebas:
  - `tests/test_services/test_net22_facturas.py` (nuevo): 15 pruebas;
  - `tests/test_services/test_informe_radicacion_y.py`: 7 más, del recorrido.
- `docs/DECISIONES_DEL_AUDITOR.md`: RF-07 (P-169 resuelta) y RF-09.
