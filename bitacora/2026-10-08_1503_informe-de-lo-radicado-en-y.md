### Informe de lo radicado en el servidor de radicación (Y:) y su cruce con las glosas y devoluciones (08-10)

**Qué pidió Yesid:**
- **Lo radicado.** Revisar las carpetas de `Y:` (de febrero a octubre de 2026, más «Con inconvenientes», «recepcion» y las demás): el total radicado, a qué entidades, quién lo radicó y en qué valores.
- **Los soportes.** Si los soportes enviados y su tipificación cumplen la norma.
- **Lo glosado y lo devuelto.** Qué se ha glosado y devuelto de todo eso.
- **La fuente de las notificaciones.** Después dio la carpeta de las notificaciones de glosas, devoluciones y ratificadas: `Z:\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\1-INFORMACION GESTORES\01. NOTIFICACION GLOSAS Y DEVOLUCIONES\2026`.

**Cómo es de verdad la unidad.** Se supo por tres listados que corrió Yesid el 08-10.
- `Y:` es `\\Prime\radicacion_2026`. La carpeta de cada mes es el mes en que se radicó. Septiembre se llama «9.SEPTIEMBRE - SOPORTES RADICACION», sin el año.
- **Hay dos zonas por mes:**
  - La **carpeta compartida de Facturación** («1.DD FACTURACION», después «1. COMPARTIDA FACTURACION» y en octubre «1. COMPARTIDA»). Lleva `ESCANEO` con los PDF y `RIPS` con el JSON, el XML y el CUV. No dice persona.
  - Las **carpetas por entidad**. Debajo de cada una va la carpeta de **quién radicó**: KARIN, LILIANA, SOFIA o VANESSA. FAMISANAR usa carpetas por fecha, sin persona.
- **El ADRES** va por paquetes, oficios y FHUS-AS-…, con su propia nomenclatura: `FAC_`, `RIP_`, `FUR_`, `680010079201_HUS…_EPICRIS.pdf`.
- **`Z:`** es `\\Prime\servidor_cartera_glosas`. Las notificaciones son 101 Excel de entrega a los gestores:
  - hojas resumen: INICIAL, RATIFICADA y DEVOLUCIONES;
  - hojas de detalle: I, R y D.
- **Cosas raras que se vieron:**
  - `Y:\A4B50F7CA328` es un archivo vacío de 0 KB.
  - `Y:\recepcion` y `Y:\soportes_mesa` los escribe el propio motor.
  - A la Policía se le mandaron en septiembre RIPS en TXT del formato viejo.
  - En octubre, a AXA SOAT y Compañía Mundial les van archivos sin abreviatura: `FACTURA.pdf`, `HISTORIA CLINICA.pdf`, `OTROS.pdf`.

**Lo que se hizo.** Un informe que se saca desde el motor, sin volver a recorrer `Y:` (2,2 millones de archivos).
- **Dónde está:** pantalla **«Radicar en portales» → «📊 Lo radicado en el servidor (Y:)» → «Generar informe»**. Trabaja en segundo plano, la pantalla dice por dónde va, y al final se descarga el Excel.
- **De dónde sale cada número:**
  - **Qué, a quién, quién y cuándo:** la ruta de cada archivo en el índice de soportes que el motor ya rehace cada noche.
  - **El nombre de cada soporte:** se lista la carpeta de cada factura en el momento del informe. El índice solo guarda los archivos que traen el número de factura en el nombre, y justo los mal nombrados se le escapaban.
  - **El valor, la fecha de radicación y la entidad oficial:** la fuente DGH «Radicación de Cuentas» que ya se carga en Pre-auditoría.
  - **Lo glosado, ratificado y devuelto:** los Excel de notificaciones de `Z:`, leídos directamente y en columnas aparte de lo que esté cargado en el motor. La inicial y la ratificada nunca se suman. Cada documento del DGH se cuenta una vez aunque venga en dos entregas. Las reasignaciones no se cuentan.
- **La regla de los nombres:** la Res. 2284 de 2023, Anexo Técnico 2. Son 16 abreviaturas y el patrón es `ABREVIATURA_NIT_FACTURA.pdf`. La factura, el RIPS y el CUV no llevan abreviatura en la norma y no se marcan como error. Lo único obligatorio siempre es el XML, el RIPS y el CUV; los demás soportes dependen del contrato, y eso lo decide el auditor.
- **Lo que trae el Excel:**
  - un RESUMEN que dice de dónde sale cada cifra;
  - totales por entidad, por quién radicó y por mes;
  - una hoja con cada factura y otra con cada nombre que no cumple;
  - las glosadas y devueltas;
  - lo que no cruza: está en `Y:` y no en el DGH, o al revés;
  - la norma.
- **Plazos:** marca las facturas radicadas fuera de los 22 días hábiles (Res. 948/2026, art. 15) y las devoluciones con una causal que no es de la Res. 2284 (las únicas son DE16, DE44, DE50 y DE56).

**Arreglos que salieron de paso:**
- **El índice de `Y:` ya reconoce septiembre.** Antes, por no tener el año en el nombre de la carpeta, todo septiembre quedaba sin mes ni EPS.
- **Las pruebas ya no tocan el índice real.** Las pruebas del índice de soportes guardaban su índice de juguete en `data/soportes_indice.json`, que en el PC del motor es el índice real de `Y:`. Se vio pasar en el contenedor. Una corrida de `VERIFICAR.cmd` lo podía pisar, y el motor tendría que recorrer `Y:` entero otra vez (horas). Ahora las pruebas lo guardan en una carpeta temporal.

**Cómo se comprobó:**
- 36 pruebas con carpetas que copian la forma de las rutas reales y Excel con los encabezados reales de las notificaciones, con números inventados.
- Nada de esto se ha corrido todavía contra el `Y:` ni el `Z:` de verdad.

#### PENDIENTE

- **Primera corrida real:**
  1. En el motor: «Radicar en portales» → «Generar informe».
  2. Revisar el RESUMEN y la hoja POR_QUIEN.
  3. Ver si `Z:` se leyó (el RESUMEN lo dice). Si el motor no alcanza `\\Prime\servidor_cartera_glosas`, dejar la ruta en `config/notificaciones_glosas_root.txt`, que no se versiona.
- **Dos cosas para preguntarle al área de radicación:**
  - qué significan los sufijos del envío (`-OK`, `-OKDGH`, `-OK-C-DGH`, `-C`, `-R-C`);
  - si la carpeta compartida de Facturación la radica alguien en particular.
- **Medir cuánto tarda listar las carpetas de las facturas.** Es lo caro del informe; en el contenedor no se puede medir.

#### LO QUE SIGUE

- Con la primera corrida real, ajustar lo que no encaje: nombres de entidad, personas y archivos que no se reconozcan.
- El motor no lee las hojas RATIFICADA que traen el encabezado `FacturaCartera.Factura` (vistas en enero): en la recepción de glosas esa hoja se descarta entera. El informe sí las lee, pero el motor no. Revisarlo en la recepción.

#### CHANGELOG

- `app/services/informe_radicacion_y.py` (nuevo) y `app/api/routers/informe_radicacion_y.py` (nuevo):
  - `POST /radicacion-y/generar`;
  - `GET /radicacion-y/estado`;
  - `GET /radicacion-y/descargar`;
  - perfil de auditor o superior.
- `app/main.py`: registra el router.
- `app/services/soportes_autodiscovery_service.py`:
  - el año del mes es opcional;
  - `todas_las_entradas()`;
  - `SOPORTES_INDICE_RUTA`.
- `tests/conftest.py`: las pruebas guardan el índice en una carpeta temporal.
- `static/index.html`: sección «Lo radicado en el servidor (Y:)» en «Radicar en portales».
- `docs/INFORME_RADICACION_Y.md` (nuevo).
- Pruebas:
  - `tests/test_services/test_informe_radicacion_y.py` (32);
  - `tests/test_api/test_informe_radicacion_y_api.py` (4).
