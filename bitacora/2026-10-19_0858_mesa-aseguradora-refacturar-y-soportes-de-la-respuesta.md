### Mesa de conciliación: la frase dice EPS o ASEGURADORA, «Refacturar» va en la frase, y los soportes de la respuesta de glosa (19-10)

**Lo que pidió Yesid** (19-10, con la mesa del acta 897 de POSITIVA COMPAÑÍA DE
SEGUROS abierta, donde la frase decía «EN CONCILIACION EPS LEVANTA GLOSA»):

1. Ver en la mesa, además de los soportes de la carpeta de radicación, los de la
   respuesta de glosa que ya se le envió a la entidad. Están en `RESPUESTA
   GLOSAS (GI-GR-DEV)`, en el servidor de glosas (Z:).
2. Que «Refacturar» saque una frase, como ya lo hacen «Levanta» y «Ratifica».
3. Que la frase distinga a las EPS de las aseguradoras.

**Lo que decidió** (registro, MC-13 a MC-16; lo escogió en las preguntas del
chat):

- La frase nombra a la entidad también al aceptar: «EN CONCILIACION EPS ACEPTA
  GLOSA…» o «EN CONCILIACION ASEGURADORA ACEPTA GLOSA…», en vez de «ESE HUS
  ACEPTA». Al levantar: «EN CONCILIACION ASEGURADORA LEVANTA GLOSA».
- Lo que se refactura se agrega al final: «… SE REFACTURA POR EL VALOR DE $X.».
  Si solo hay refacturar: «EN CONCILIACION SE REFACTURA POR EL VALOR DE $X».
- EPS o aseguradora se escoge en «Datos del acta» → Tipo de entidad. El motor
  marca ASEGURADORA cuando la razón social dice SEGUROS o ASEGURADORA, y el
  gestor lo puede cambiar.
- ADRES, Dispensario, Policía, FOMAG y secretarías siguen con «EPS».

**Lo que quedó (parte 1: la frase):**

- La frase se arma con la palabra de la mesa en la pantalla, en el acta y en la
  observación de la nota crédito. Las mesas ya abiertas, como la 897, cambian
  solas.
- Al cambiar el tipo de entidad (o la razón social), toda la mesa se vuelve a
  pintar con la frase nueva, y lo guardado queda igual a lo que se ve.
- Las frases de antes («ESE HUS ACEPTA…», actas subidas en Excel) se siguen
  leyendo: de ellas sale el concepto y la frase sale con la palabra de hoy. La
  revisión del acta las sigue revisando.
- Lo propuso Claude (está marcado así en el registro):
  - con solo refacturar, la casilla del texto se bloquea, como con las otras
    frases fijas;
  - un texto escrito a mano no se toca.

#### PENDIENTE

- Parte 2: los soportes de la respuesta de glosa en la mesa (MC-16). Ya se sabe
  cómo están las carpetas: una por mes, una por entidad dentro del mes y una
  por consecutivo dentro de la entidad (`GI-13-5588-2026\SOPORTES\RGI_HUS547353.pdf`,
  más «CARGUE EN PLATAFORMA GI-….pdf»). Los Excel de cada mes relacionan la
  factura con el consecutivo GI, GR o DEV. En el listado no apareció ninguna
  carpeta GR ni DEV con ese nombre: hay que ver dónde quedan esas respuestas.

#### LO QUE SIGUE

- Después de fusionar y del autodespliegue: abrir la mesa del acta 897. La frase
  debe decir ASEGURADORA, y «Datos del acta» → Tipo de entidad debe decir
  «Según la razón social (ASEGURADORA)». Probar Refacturar en un renglón.

#### CHANGELOG

- `app/services/mesa_conciliacion.py`:
  - `texto_de_la_conciliacion(…, refacturar, quien)`;
  - `tipo_de_entidad`, `tipo_de_entidad_sugerido`, `datos_del_tipo_de_entidad`;
  - `_es_frase_fija`, `_COLA_REFACTURA`;
  - `texto_del_acta` y `_rehacer_texto` con la palabra de la mesa;
  - `guardar_encabezado` rearma las frases si cambia el tipo.
- `app/models/db.py`: `mesas_conciliacion.tipo_entidad` (con su ALTER en
  `COLUMNAS_NUEVAS_MESA`).
- `app/api/routers/conciliacion.py`: `tipo_entidad` en el encabezado y en el
  JSON de la mesa.
- `app/services/acta_conciliacion_excel.py`: la revisión del acta reconoce «EPS
  ACEPTA», «ASEGURADORA ACEPTA» y «ASEGURADORA LEVANTA».
- `static/index.html`: la casilla Tipo de entidad, la frase reconocida en la
  pantalla y la guía de la mesa.
- Pruebas: `tests/test_api/test_mesa_aseguradora_y_refacturar.py` (nuevo). Las
  pruebas viejas que esperaban «ESE HUS ACEPTA» se ajustaron a MC-14; las que
  leen frases de antes no se tocaron.
