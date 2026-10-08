### Arreglos al informe de lo radicado en Y: después de la revisión adversarial (08-10)

El informe de `Y:` (PR #932, ya fusionado) lo revisaron tres agentes. Lo contrastaron con los tres listados reales que corrió Yesid y cada hallazgo lo verificó otro agente.

**Resultado de la revisión:**
- 31 hallazgos; 29 se confirmaron.
- Dos no se sostuvieron:
  - leer como ratificada una INICIAL solo por el texto de su referencia;
  - dudar de la columna «DEVOLUCION S/N».

  Los dos quedan como están: el DGH respalda la clasificación, y en las muestras reales nunca hubo una «S».
- Otro hallazgo parecido sí se arregló: una fila de INICIAL que dice «GLOSA RATIFICADA» ahora cuenta como ratificada, igual que en la recepción del motor.

**Lo que cambiaba las cifras (ya arreglado):**
- **Las ratificadas se sumaban varias veces.** Cuando la misma glosa se ratifica dos o tres veces, se sumaba cada ronda. Ahora vale la más reciente, en `Z:` y en el motor.
- **Lo cargado en el motor se contaba doble.** Se sumaban la fila de la recepción (el valor total del documento) y las filas de cada concepto analizado. Ahora se cuenta un documento del DGH una vez.
- **La etapa se decidía por el estado.** Que la glosa fuera inicial o ratificada dependía de un estado que el flujo cambia: al responder una ratificada pasaba a contarse como inicial. Ahora se mira la marca que deja la recepción.
- **Una devolución hecha dos veces valía el doble.** Ahora vale la factura una vez.
- **Lo que está fuera de los meses se sumaba.** Las facturas que solo están en «Con inconvenientes» (de otros años, devueltas) entraban en los totales del período. Ahora van en su propia hoja y no se suman.
- **Hojas mal clasificadas.** Una hoja de glosa inicial sin fila de título se leía entera como devoluciones, porque el encabezado trae «DEVOLUCION S/N». Ahora el tipo sale del nombre de la hoja, del título o de sus columnas.

**Lo que ensuciaba la revisión de nombres o de quién radicó:**
- **Archivos que no son soportes.** Los certificados y constancias del portal que quedan en la raíz del envío se juzgaban como soportes de la factura. Lo mismo `Thumbs.db` y los `~$` de Office.
- **Septiembre quedaba como el mes más viejo**, porque su carpeta no dice el año. Una factura re-radicada en septiembre se reportaba con el mes y la persona de antes.
- **Entidades tomadas como persona.** «SOLICITUD CARTERA» se tomaba como entidad, y las EPS de debajo pasaban como persona (ECOPETROL, SOS…).
- **La misma entidad partida en dos renglones:** «ASMET SALUD» y «ASMETSALUD».
- **La carpeta de cada fila no siempre era la de la radicación reportada.**

**Lo que faltaba de `Z:`:**
- La causal de la devolución, que solo viene en la hoja de detalle D.
- Las facturas notificadas que no tienen carpeta en `Y:`.
- El rastro de las hojas y renglones que no se pudieron leer.
- En la pantalla, lo notificado y el aviso cuando `Z:` no se pudo leer.

**El índice de soportes del motor:**
- «1. COMPARTIDA FACTURACION» salía como EPS. Era un defecto viejo; ahora se reconoce como carpeta de Facturación.
- El arreglo de septiembre no les llegaba a las carpetas ya guardadas en el índice. Ahora el índice recalcula el mes y la EPS al cargarse, sin volver a recorrer `Y:`.

**El trabajo en segundo plano:**
- El archivo temporal se veía como «el último Excel» y se podía bajar a medias.
- Un informe cortado por un reinicio del motor ahora se avisa en la pantalla.
- Si una consulta falla, la pantalla sigue preguntando y no se queda muda.

**Cómo se comprobó:**
- 19 pruebas nuevas, una por hallazgo, con la forma real de las carpetas y de los Excel donde apareció cada falla.
- 51 pruebas del informe y 4 de la API en verde.

#### PENDIENTE

- **La primera corrida real**, en el motor: «Radicar en portales» → «Generar informe».
- **Dos límites conocidos, sin arreglar:**
  - Los RIPS en TXT del formato viejo (por envío, en otra carpeta) no se cruzan con la factura. La columna dice «no se encontró en sus carpetas» y la guía lo explica.
  - Un archivo que nombra dos facturas («DEV HUS1 - HUS2.pdf») queda en el índice solo con la primera. Solo se vio en «Con inconvenientes».

#### LO QUE SIGUE

- Con la corrida real, ver cuánto tarda y qué nombres de entidad o de persona no se reconocen.

#### CHANGELOG

- `app/services/informe_radicacion_y.py`:
  - conteo por documento y última ronda de la ratificada;
  - etapa estable de la glosa;
  - fuera del período, aparte;
  - archivos del envío y del sistema;
  - año de orden para septiembre;
  - entidad frente a persona y nombres de entidad juntados;
  - tipo de hoja por columnas y causal desde la hoja D;
  - rastro de lo que no se pudo leer en `Z:`;
  - notificadas sin carpeta en NO_CRUZAN;
  - fechas al revés;
  - temporal seguro y estado guardado en disco.
- `app/services/soportes_autodiscovery_service.py`: COMPARTIDA como carpeta de Facturación; `VERSION_METADATOS` para recalcular el índice guardado.
- `static/index.html`: lo notificado, el aviso de `Z:`, el informe cortado y el sondeo que no se cae.
- `docs/INFORME_RADICACION_Y.md`: cómo se cuenta y los límites.
- `tests/test_services/test_informe_radicacion_y.py`: 19 pruebas nuevas y la prueba de devoluciones con la causal en la hoja D.
