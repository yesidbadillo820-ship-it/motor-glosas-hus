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

#### PENDIENTE

- **Correr en el PC las 3 pasadas** (comandos entregados en el chat del
  07-10, sesión normal):
  1. Las 3 de soportes, con la planilla del 22-09 y el índice actualizado.
  2. Las 6 mixtas, con cierre de residuales; primero el piloto con
     HUS556521.
  3. HUS0000545287, con el texto de la médica. Necesita el bot actualizado.
- **HUS0000547360**: el cierre de residuales se le da **solo si** la pasada 1
  contestó sus soportes (estado `OK_CALIDAD_ABIERTA`, no `PENDIENTE_PDX`).
- **DGH**: los renglones de calidad de las 7 mixtas quedaron con el texto de
  tarifas. Decidir si se corrigen con el Ing. Si se corrige algo, se sube el
  archivo COMPLETO.
- **El GI de estas facturas:** el auditor pidió el 30-09 el
  **GI-33-5531-2026** y es el que se aplica (regla del valor explícito). Ya
  se le avisó una vez que el 28-09 el 5531 fue el del Dispensario y el 5532
  el de COOSALUD.

#### LO QUE SIGUE

Con los reportes CSV de las 3 pasadas, poner el GI a las que cierren. El bot
del GI encuentra solo los pantallazos `HUS…_cierre.png`.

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
