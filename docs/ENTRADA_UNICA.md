# La entrada única y el buzón (06-11-2026)

Yesid, 06-11-2026: «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL BUZÓN
ME ENTREGA LOS PROBLEMAS. YO DECIDO QUÉ REQUIERE AUTORIZACIÓN Y QUÉ MEJORA
IMPLEMENTAR.»

## Qué es

Una pantalla de la página nueva, **«Subir Excel»** (`#/entrada`, en «Más herramientas»), donde se sube el
libro **GLOSAS_Y_DEVOLUCIONES** que manda Cartera. El motor lo revisa solo y
entrega:

- qué encontró, **una fila por causa raíz**: las 50 FA1305 «no habilitado» de una
  factura son un solo caso;
- por entidad: cuántas facturas y glosas hay, cuánto valen, qué se vence y por
  dónde se contesta (el canal y el robot que le corresponde);
- lo que espera una autorización: cargar a la bandeja y responder a cada
  entidad;
- el reporte en Excel, con cada caso, su hoja y su fila;
- el historial del proceso: quién subió qué, qué se hizo y quién autorizó.

Los problemas quedan en el **«Buzón»** (`#/buzon`, en «Más herramientas», para la coordinación), el mismo
buzón de sugerencias que ya existía. Ahí cada incidencia dice quién la arregla:

| Categoría | Qué quiere decir |
|---|---|
| El archivo | El dato vino mal en el libro: lo corrige Cartera. |
| Una persona | Alguien decide o completa: contestar, defender o aceptar, llenar la ficha. |
| El motor (código) | Hay que cambiar el motor: se puede volver **tarea de mejora**. |

El seguimiento va solo:

- lo resuelto que vuelve a aparecer se reabre;
- lo resuelto que un proceso posterior, con las mismas entidades, ya no
  encuentra, queda **verificado**.

## Qué NO hace

Es a propósito (G-47):

- **No carga a la bandeja.** «Importar a la bandeja» es una autorización: usa la
  importación de recepción de siempre, que pone a la IA a responder (cuesta plata)
  y les manda a los gestores su Excel por correo. Queda anotado quién la
  autorizó.
- **No envía nada a ninguna entidad** ni corre los robots del PC. La pantalla
  dice qué robot le toca a cada entidad. El envío se autoriza en la tarjeta del
  robot, factura por factura.
- **No cambia ninguna cifra.** Si algo no cuadra, lo dice.
- **No revisa todavía las devoluciones** (hoja DEVOLUCIONES y sus conceptos DE):
  las cuenta y lo dice.

## Las reglas

Todas son deterministas, sin IA. Están en `app/services/entrada_unica.py`.

| Regla | Quién la arregla | Qué mira |
|---|---|---|
| VENCIDA, VENCE_HOY, POR_VENCER | Una persona | La columna VENCE, contra hoy y el umbral crítico (PN-24). Lo ya trabajado en el motor no sale. |
| VENCE_FUERA_DE_REGLA | El archivo | Las filas cuyo VENCE no sigue la cuenta del resto de su hoja (10 filas o más, y la cuenta común en el 80 %). |
| SIN_CONCEPTOS_DGH, VALOR_NO_CUADRA, CONCEPTOS_SIN_LISTA | El archivo o una persona | La lista de Cartera contra los conceptos de DGH, por factura y consecutivo. |
| GLOSA_TOTAL, OBJETADO_MAYOR | Una persona / el archivo | La suma de los conceptos contra el valor de la factura. |
| CAUSAL_NO_CONCUERDA | Una persona | La causal y la observación no dicen lo mismo (la FA1305 con «no habilitado», la HUS0000513550). |
| CODIGO_FUERA_DE_CATALOGO, SIN_CODIGO, VALOR_CERO, OID_REPETIDO, FILA_INCOMPLETA | El archivo | Lo que viene mal concepto por concepto. |
| SIN_CANAL | Una persona | La ficha de entidades no dice por dónde se contesta. |
| FICHA_AMBIGUA | El motor | La búsqueda de la ficha empata entre varias filas. El canal queda por confirmar y no se adivina. |

Lo que se aprendió de los dos libros reales (20-10 y 26-10) está en el
encabezado del archivo. Por ejemplo: la columna `ValorObjecion` de DGH viene en
0, así que no sirve para cuadrar.

## Cómo se agrega lo que sigue

- **Otra regla:** se agrega en `REGLAS` y en `analizar_libro`, con su prueba en
  `tests/test_services/test_entrada_unica.py` y un caso real.
- **Otro bot que reporte al buzón:** arma `buzon.Incidencia` (la estructura
  común) y llama `buzon.registrar(...)`, con su propio nombre de bot.
- **Otro tipo de archivo:** se reconoce en `entrada_unica._leer` por sus
  encabezados, nunca por el nombre de la hoja.

## Dónde está

| Pieza | Archivo |
|---|---|
| La revisión | `app/services/entrada_unica.py` |
| El proceso y su historial | `app/services/procesos_entrada.py` (`procesos_entrada`; el historial va en `audit_log`) |
| El buzón | `app/services/buzon.py` (la tabla `sugerencias`, con sus campos nuevos) |
| Las rutas | `app/api/routers/entrada_unica.py` y `app/api/routers/buzon.py` |
| La pantalla | `static/v2/v2-entrada.js` |
| Las pruebas | `tests/test_services/test_entrada_unica.py`, `test_buzon.py`, `tests/test_api/test_entrada_unica_api.py` y `tests/test_frontend/test_la_entrada_unica_pantalla.py` |
