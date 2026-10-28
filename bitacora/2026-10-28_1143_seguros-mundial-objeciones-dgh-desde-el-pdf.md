### SEGUROS MUNDIAL entra a Objeciones DGH, desde la liquidación en PDF (28-10)

**Lo que pasó.** Yesid mandó el lote de SEGUROS MUNDIAL: dos PDF de liquidación
de siniestros SOAT (`LIQ-20261023008200.pdf` y `LIQ-20261023007991.pdf`) y el
export `SERVICIOS_DE_FACTURAS_DGH.xlsx`. Pidió el OBJECIONES y el CRUCE. Lo
había pasado por el botón «Objeciones DGH» y no pasó: el botón tomaba todo PDF
como de EMSSANAR.

**Cómo viene la liquidación.** Cada PDF trae una carta de pago y una
liquidación por reclamación. Cada liquidación tiene una tabla con todos los
renglones de la cuenta, objetados o no, y su observación. La observación
empieza por la causal con el código viejo de la Res. 3047, de cuatro cifras
(6072, 2063…), y casi siempre nombra el ítem entre (** **).

**El lote del 23-10-2026:**

| Factura | Renglones objetados | Objetado |
|---|---:|---:|
| HUS0000554066 | 17 | $1.980.234 |
| HUS0000565638 | 6 | $479.300 |
| HUS0000552942 | 25 | $2.900.973 |
| HUS0000551657 | 52 | $11.031.564 |
| HUS0000556306 | 1 | $3.139.400 |
| **Total** | **101** | **$19.531.471** |

- **Cuadra al peso.** Cada liquidación se comprobó contra sus propios totales
  (lo reclamado, lo aprobado y lo objetado).
- **Ningún SLNSERPRO quedó vacío** (DGH-06).
- CTNCENCOS va vacía y CROTIPOBJ se calcula por factura.

**Lo que no cuadraba y se dijo:**

- **El pedido decía «dejando SLNSERPRO vacío en los que no logres cruzar».**
  Eso se hacía antes del 17-09, y desde ese día vale DGH-06, porque DGH
  rechaza el archivo con la celda vacía. Lo que no cruza se completa con un
  servicio de la misma factura y va a REVISAR.
- **La HUS0000551657.** En DGH tiene los 92 medicamentos e insumos con un solo
  código, MED «MEDICAMENTO ANULAR» ($1.145.408). Van con ese código, que es el
  único que tiene, y se avisa: hay que mirar en DGH si están anulados.
- **El PDF escribe «ti», «tí», «fi» y «fí» con letras especiales**: sin
  cambiarlas se leía «per nente» o «elas cas». El bot las cambia.

**Lo que propuso Claude y falta que Yesid confirme (P-124):**

- **La tabla de los códigos de glosa, de la 3047 a la 2284.**
  - Las 7 causales iguales a las de AXA llevan el código que él aprobó allá
    (OT-05). Las otras salen del catálogo oficial.
  - La 1231 no tiene equivalente claro: va con FA5801, y la otra opción es
    TA5801.
  - Cuando MUNDIAL usa una causal en otro servicio del que nombra, el código
    sigue al servicio y el renglón va a REVISAR: la 1115 en 8 laboratorios
    «incluidos en la estancia» va con FA0105, la 2012 en una consulta con
    TA0201, y la 6062 en la glucometría con CL0801.
- **Los procedimientos van con el SOAT que nombra MUNDIAL**, como en AXA
  (P-80). Las partes de una cirugía (14165C, 14165AN…) van con el código de la
  cirugía (14165).

**La revisión independiente (tres revisores, el mismo día).**

- **Ninguno encontró algo que DGH vaya a rechazar.** Rehicieron la lectura de
  los PDF por su cuenta: dan los mismos 101 renglones, en el mismo orden y por
  los mismos valores.
- **Dos textos de CRDOBSERV estaban mal y se arreglaron:**
  - el 14165CX de la HUS552942, que empieza en una página y sigue en la
    otra, había perdido la razón de MUNDIAL;
  - el 21101 decía «Radiogra a» y «examen sico».
- **Se arreglaron fallas del bot que habrían salido en otro lote**, cada una
  con su prueba:
  - completar con el insumo más barato cuando ninguno alcanza;
  - una cirugía sin su parte (14332) que caía en un insumo;
  - medicamentos que el export trae con código de medicamento pero con forma
    de procedimiento (MG0038, 150101);
  - una factura sin suministros que dejaba la celda vacía;
  - dos liquidaciones distintas de la misma factura, de las que se botaba
    una.
- **Las etiquetas del CRDOBSERV** llevan ahora la descripción de MUNDIAL, y no
  la última palabra de su texto («diferencia»).
- **Archivo corregido.** Le cambian 15 códigos de glosa y textos. Los valores y
  los SLNSERPRO son los mismos. Se le volvió a entregar completo.

#### PENDIENTE

- Que Yesid confirme la tabla de códigos de glosa y el SOAT en los
  procedimientos (P-124).
- Que mire en DGH si los medicamentos de la HUS0000551657 («MEDICAMENTO
  ANULAR») están anulados.
- El resultado del cargue en DGH. Si sale con errores, se corre otra vez con
  el archivo de errores y se sube el archivo COMPLETO (DGH-01).

#### LO QUE SIGUE

- Si DGH rechaza los SOAT de los procedimientos, se ajusta el bot como en AXA
  (`--errores`) con ese archivo de errores.

#### CHANGELOG

- **`tools/_cruce_dgh.py`**: `LineaDgh.cod_med`, el código de medicamento del
  export (sólo se guarda; ningún criterio del cruce cambia).
- **`tools/organizar_objeciones_mundial.py`** (nuevo):
  - `_palabras()`: las palabras armadas letra por letra (la «fí» sin ancho), y
    `_ligadura_partida()`.
  - `codigo_de_glosa()`: el código sigue al servicio en 1115, 2012 y 6062.
  - `leer_liquidacion()` y `leer_liquidaciones()`: leen el PDF con pymupdf por
    las rayas de la tabla, cambian las letras especiales (`LIGADURAS`) y
    comprueban cada reclamación contra sus totales.
  - `objeciones_de()` y `nombre_del_item()`.
  - `CODIGO_DE_CAUSAL`: la tabla de la 3047 a la 2284.
  - `codigo_soat()`, `construir_filas()` y `_completar()`: el SOAT en los
    procedimientos, el código del DGH en los suministros, el único código de
    suministros de la factura y, si no, completar (DGH-06).
  - `lineas_para_verificar()`, `topes_del_lote()`, `avisos_del_lote()` y
    `es_liquidacion_mundial()`.
- **`app/services/objeciones_dgh_service.py`**: la entidad `mundial` (la 15)
  y `_filas_mundial()`. Un PDF se reconoce por su texto: si es la liquidación
  de MUNDIAL va a MUNDIAL, y si no, a EMSSANAR.
- **`static/index.html`**: la ayuda del botón nombra a SEGUROS MUNDIAL.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-07 y P-124, y DGH-06 y DGH-16 al
  día.
- **Pruebas** en `tests/test_tools/test_organizar_objeciones_mundial.py`: la
  lectura del PDF, la tabla de códigos, el servicio de cada renglón, la línea
  de comandos y la pantalla, con PDF armados a propósito.
