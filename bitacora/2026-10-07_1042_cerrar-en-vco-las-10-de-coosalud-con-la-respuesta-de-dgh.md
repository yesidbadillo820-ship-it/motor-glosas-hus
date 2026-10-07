### COOSALUD: cerrar en VCO las 10 facturas que siguen en la Bolsa (07-10)

**El pedido.** Yesid mandó un zip con 10 PDF: el «TRÁMITE DE OBJECIÓN» de DGH
de cada factura, impreso el 07-10. Son facturas que siguen en la Bolsa de VCO
sin cerrar, y ya tienen respuesta en DGH. Hay que cargar esas respuestas en
VCO para cerrarlas.

**Lo que se comprobó en los PDF.** Se leyeron ítem por ítem. Los 10 cuadran
al peso con el valor del GI. Todas las respuestas son RE9901, con valor
aceptado en $0.

| Factura | Qué tiene | Qué falta en VCO (según la corrida del 22/23-09) |
|---|---|---|
| HUS0000545287 | Médica: 414 glosas CL0101, $54.283.172. En DGH lleva la respuesta clínica de la médica (un solo texto para todas) | Sus glosas de calidad |
| HUS0000548817, 550988, 552146, 555837, 556521, 556938 | Mixtas | Solo las de calidad: 14 glosas |
| HUS0000547360 | Mixta | Las de SOPORTES (sin PDF) y las de calidad |
| HUS0000551596, 552185 | Administrativas | Las de SOPORTES: el bot no halló el PDF de soporte en el índice |

**Lo que no cuadra.** En DGH, los renglones de calidad de las 7 mixtas no
llevan una respuesta de pertinencia. Llevan el **texto de tarifas** («E.S.E.
HUS NO ACEPTA GLOSA POR TARIFAS…»), porque DGH juntó en ese renglón la glosa
de tarifa del mismo ítem. Ese texto no contesta una glosa de pertinencia. En
VCO esas glosas se cierran con el texto de pertinencia del bot (el mismo que
se aprobó el 16-09 para cerrar residuales).

**Lo que se cambió en el bot de VCO.** Nueva opción `--texto-residuales`. Con
`--cerrar-residuales`, toma el texto de un TXT en vez del genérico, para
cerrar HUS0000545287 con la respuesta de la médica. Va con 6 pruebas
automáticas.

**El orden de las pasadas importa.** `--cerrar-residuales` responde con el
mismo texto **todo** lo que siga sin respuesta. Por eso las que tienen
soportes pendientes van primero con la planilla del 22-09 y su PDF. Si a una
se le diera cierre de residuales antes, la glosa de soportes quedaría
contestada con el texto de pertinencia y sin el soporte.

**Lo que ya se corrió en VCO (07-10, de 11:00 a 11:08).** Van **3 de 10
cerradas**. Primero se actualizó el índice de soportes con las carpetas
`Y:\9.SEPTIEMBRE - SOPORTES RADICACION` y `Y:\8. AGOSTO 2026 - SOPORTES
RADICACION`. Ese día el índice ganó 11.812 facturas, y las 3 de soportes
aparecieron con su PDF (`PDX_900006037_HUS…pdf`). Las cuatro facturas
estaban en «En Pausa», no en la Bolsa. El bot las encontró ahí solo, aunque
tarda un minuto más en cada una.

| Factura | En VCO antes de correr | Qué se hizo | Cómo quedó |
|---|---|---|---|
| HUS0000551596 | 73 glosas, 1 sin contestar | La de soportes, con RE9901 y su PDX | **Cerrada** (piloto) |
| HUS0000552185 | 45 glosas, 1 sin contestar | La de soportes, con RE9901 y su PDX | **Cerrada** |
| HUS0000547360 | 249 glosas, 14 sin contestar | Las 10 de soportes, con RE9901 y su PDX | Abierta: le faltan sus 4 de calidad |
| HUS0000545287 | 1.017 glosas, 455 sin contestar | Las 455, con el texto de la médica (RE9901), en 3 tandas | **Cerrada** |

Los pantallazos de cierre quedaron en
`D:\USUARIO CARTERA\Documents\CIERRES VCO 07-10-2026`.

**Un número que no es igual y por qué.** En VCO, HUS0000545287 tenía 455
glosas sin contestar. En DGH tiene 414 renglones. No es un error. VCO cuenta
cada glosa por separado, y en DGH un renglón puede juntar varias glosas del
mismo servicio, como ya se vio en las mixtas. Lo mismo pasa en las otras:
HUS0000547360 tiene 249 glosas en VCO y 222 renglones en DGH; HUS0000551596,
73 y 57. Que las 455 eran solo de calidad es **muy probable, pero no se
comprobó glosa por glosa**. Desde el 11-09 la bitácora dice que de ese
paquete ya estaba cargado todo lo demás y que esta factura esperaba solo a la
médica.

#### PENDIENTE

- **La pasada 2: 7 facturas**, con cierre de residuales y el texto de
  pertinencia. Primero va el piloto con HUS556521, después las otras 6 juntas
  (comandos en el chat del 07-10, sesión normal). El reporte del 22/23-09
  confirma que lo único sin contestar en cada una era calidad. Estas son las
  glosas que debe mostrar el bot en cada factura:

  | Factura | Sin contestar (solo calidad) |
  |---|---|
  | HUS0000548817 | 3 |
  | HUS0000550988 | 3 |
  | HUS0000552146 | 2 |
  | HUS0000555837 | 4 |
  | HUS0000556521 | 1 |
  | HUS0000556938 | 1 |
  | HUS0000547360 | 4 (lo que dejó la pasada 1) |

  Si una muestra más, hay que mirarla: las de más quedarían contestadas con
  el texto de pertinencia.
- **DGH**: los renglones de calidad de las 7 mixtas quedaron con el texto de
  tarifas. Decidir si se corrigen con el Ing. Si se corrige algo, se sube el
  archivo COMPLETO.
- **El GI de estas facturas:** el auditor pidió el 30-09 el
  **GI-33-5531-2026** y es el que se aplica (regla del valor explícito). Ya
  se le avisó una vez que el 28-09 el 5531 fue el del Dispensario y el 5532
  el de COOSALUD.

#### LO QUE SIGUE

Correr la pasada 2. Después, con los reportes CSV de las pasadas, poner el GI
a las que cierren. Ya están los de la 1 y la 3 (`vco_paso1_piloto.csv`,
`vco_paso1_soportes.csv` y `vco_paso3_545287.csv`, en Descargas). El bot del
GI encuentra solo los pantallazos `HUS…_cierre.png`.

#### CHANGELOG

- `tools/responder_glosas_coosalud.py`: argumento `--texto-residuales <TXT>`.
  Se exige junto con `--cerrar-residuales`, y el archivo debe existir y no
  estar vacío; los espacios se normalizan. `procesar_factura` recibe
  `texto_residuales` y lo usa en el grupo residual en lugar de
  `TEXTO_GENERICO_RESIDUALES`.
- `tests/test_tools/test_responder_coosalud_cerrar_residuales.py`: 6 casos
  nuevos. El texto propio reemplaza al genérico; sin texto queda el genérico;
  sin `--cerrar-residuales` es error; el archivo inexistente o vacío es error;
  con un texto válido arranca.
- `tools/README_responder_glosas_coosalud.md`: la opción, en la tabla de
  argumentos y con un ejemplo.
