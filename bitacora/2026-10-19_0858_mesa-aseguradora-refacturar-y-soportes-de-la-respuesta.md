### Mesa de conciliación: la frase dice EPS o ASEGURADORA, «Refacturar» va en la frase, y se ven los soportes de la respuesta de glosa ya enviada (19-10)

**Lo que pidió Yesid** (19-10, con la mesa del acta 897 de POSITIVA COMPAÑÍA DE
SEGUROS abierta, donde la frase decía «EN CONCILIACION EPS LEVANTA GLOSA»):

1. Ver en la mesa, además de los soportes de la carpeta de radicación, los de la
   respuesta de glosa que ya se le envió a la entidad. Están en `RESPUESTA
   GLOSAS (GI-GR-DEV)`, en el servidor de glosas (Z:). Después agregó: «en 2025
   tambien».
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

**Lo que quedó: la frase.**

- Sale con la palabra de la mesa en la pantalla, en el acta y en la
  observación de la nota crédito. Las mesas abiertas, como la 897, cambian
  solas.
- Al cambiar el tipo de entidad (o la razón social), toda la mesa se vuelve a
  pintar con la frase nueva, y lo guardado queda igual a lo que se ve.
- Las frases de antes («ESE HUS ACEPTA…», actas subidas en Excel) se siguen
  leyendo. La revisión del acta también las revisa.
- **Mesa cerrada:**
  - sale con la frase que tenía al cerrarla (al cerrar se guarda la que se
    veía);
  - no deja cambiar el tipo de entidad.

  Así un acta firmada no cambia al volver a descargarla. Queda como pregunta,
  P-72.
- **Lo propuso Claude**, y está marcado así en el registro:
  - con solo refacturar, la casilla se bloquea, pero el renglón sigue «sin
    decidir»: no queda RATIFICADO;
  - con un ratificado parcial la casilla sigue abierta;
  - un texto escrito a mano no se toca.

**Lo que quedó: los soportes de la respuesta ya enviada.**

- **De dónde sale.** Un índice nuevo (`respuestas_glosa_enviadas`) recorre, desde
  2025 hasta el año en curso, las dos formas de carpeta:
  - 2026: `<año>\RESPUESTA GLOSAS (GI-GR-DEV)\<mes>\<entidad>\<consecutivo>`;
  - 2025: `<año>\01-CONSOLIDADOS TRAMITE GLOSA\02 - RESPUESTA GLOSAS
    (GI-GR-DEV)\…`.

  Lee los Excel de cada mes y el consolidado del año (factura → GI, GR o DEV).
- **Qué se junta para cada factura:**
  - los archivos con su número en el nombre: `RGI_HUS547353.pdf` y
    `HUS314238 TRAMITE RESPUESTA GLOSA.pdf`, sin importar los ceros;
  - los papeles sueltos en la carpeta de su consecutivo, como «CARGUE EN
    PLATAFORMA…», «Enviados _ Correo…» y «REMISION DE GLOSAS…».
- **En la pantalla:**
  - en la tabla, 📨 con la cuenta junto al 📎 de radicación;
  - en «Gestionar», la sección «Respuesta de glosa enviada a la entidad», con
    «👁 Ver» en el mismo visor, el consecutivo y el mes con su año.
- **Sin trabar el motor.** El recorrido va en un hilo aparte, se guarda en
  `data\indice_respuestas_glosa.json` y se rehace cada 12 horas; si le faltó
  leer algo, a los 15 minutos. Mientras no se sabe, la mesa dice «📨?» y vuelve
  a preguntar sola cada 30 segundos.
- **Rutas largas.** En Windows se recorren con la forma larga de las rutas: el
  listado de Yesid no pudo abrir una carpeta de agosto de 2025 por pasar de
  260 caracteres.

**Lo que encontró la revisión en contra, y quedó arreglado:**

- Una carpeta sin permiso, o la red caída a mitad del recorrido, hacía decir
  «no se contestó» por 12 horas. Ahora:
  - si faltó leer algo, dice «no se pudo revisar»;
  - con la red caída no se borra lo que se sabía;
  - un índice viejo dice «se está actualizando».
- Un Excel dañado tumbaba todo el índice y la mesa se quedaba para siempre en
  «se están recorriendo». Ahora se anota y se siguen los demás, y si el
  recorrido falla no se relanza en cada consulta.
- «👁 Ver» podía abrir otro papel de la misma factura si el índice se rehacía
  con el renglón abierto. Ahora cada archivo tiene un número que sale de su
  ruta y no cambia.
- Un archivo sin número de factura dentro de SOPORTES se le mostraba a todas
  las facturas del GI. Ahora solo cuenta como papel del envío lo que está
  suelto en la carpeta del consecutivo o lo lleva en el nombre.
- Se reconoce el consecutivo escrito de varias formas: «GI13-05588-2026»,
  «GI-13-5588-2026_SAVIA», «RESPUESTA_GI-…».
- También los títulos de columna «No. CONSECUTIVO GI» y «No. FACTURA».
- Un índice guardado con otras carpetas, o de otra versión, se descarta.
- Con solo «Refacturar», el renglón contaba como decidido y quedaba RATIFICADO
  entero. Era un error de este mismo cambio.
- En una mesa cerrada se podía cambiar el tipo de entidad.

#### PENDIENTE

- **Preguntas para Yesid** (registro, sección 7):
  - P-72: ¿un acta cerrada sale con la frase con que se firmó? Mientras tanto,
    sí.
  - P-73: ¿qué cuenta como aseguradora? Hoy las ARL sin la palabra SEGUROS
    (ARL SURA, POSITIVA a secas) y los nombres cortos (MAPFRE, LA PREVISORA
    S.A., HDI…) se sugieren como EPS, y el gestor los cambia.
- **Sin comprobar contra el archivo real:** si el Excel de algún mes combina
  celdas del consecutivo. Con la lectura rápida, solo la primera factura del
  rango quedaría enlazada.
- **Sin comprobar en el PC:**
  - cuánto tarda el primer recorrido de 2025 y 2026, unos 33.000 archivos en
    la red (el revisor midió 8 s con 30.000 archivos en disco local);
  - que la forma larga de las rutas abra las carpetas de más de 260
    caracteres.

#### LO QUE SIGUE

- Después de fusionar y del autodespliegue, abrir la mesa del acta 897:
  - la frase debe decir ASEGURADORA;
  - «Datos del acta» → Tipo de entidad debe decir «Según la razón social
    (ASEGURADORA)»;
  - probar Refacturar en un renglón.
- **La primera vez,** la columna de soportes va a mostrar 📨? unos minutos,
  mientras se recorren las carpetas.
- **Después:**
  - abrir «Gestionar» en una factura con respuesta enviada y probar «👁 Ver»;
  - mandar `data\indice_respuestas_glosa.json` → «duracion_s» y «errores», con
    el comando que se le pase (solo mira).

#### CHANGELOG

- `app/services/mesa_conciliacion.py`:
  - la frase: `texto_de_la_conciliacion(…, refacturar, quien)`,
    `frase_solo_refacturar`, `_es_frase_fija`, y `texto_del_acta` con la
    palabra de la mesa y la mesa cerrada;
  - el tipo de entidad: `tipo_de_entidad`, `tipo_de_entidad_sugerido` y
    `datos_del_tipo_de_entidad`;
  - `guardar_encabezado` rearma las frases si cambia el tipo, salvo con la
    mesa cerrada;
  - `cerrar` guarda la frase que se veía;
  - la mesa trae `respuesta_glosa` en el detalle y en `/soportes`.
- `app/services/respuestas_glosa_enviadas.py` (nuevo): el índice de lo enviado.
- `app/models/db.py`: `mesas_conciliacion.tipo_entidad`, con su ALTER.
- `app/api/routers/conciliacion.py`:
  - `tipo_entidad`, `frase_armada` y la mesa cerrada en el JSON;
  - `/mesa/{id}/respuesta-glosa/archivo` (número estable y auditoría);
  - `/sugerencias` no consulta lo enviado.
- `app/services/acta_conciliacion_excel.py`: la revisión del acta reconoce las
  frases nuevas; solo refacturar no saca el renglón de «sin decidir».
- `static/index.html`:
  - Tipo de entidad;
  - 📨 y 📨? en la tabla;
  - la sección de lo enviado y las dos listas del visor;
  - la casilla del texto según el servidor;
  - la guía de la mesa y «Anote» (sin voseo).
- `tests/conftest.py`: las pruebas no leen ni pisan el índice real.
- Pruebas nuevas: `tests/test_api/test_mesa_aseguradora_y_refacturar.py` y
  `tests/test_services/test_respuestas_glosa_enviadas.py`. Las pruebas viejas
  que esperaban «ESE HUS ACEPTA» se ajustaron a MC-14; las que leen frases de
  antes no se tocaron.
