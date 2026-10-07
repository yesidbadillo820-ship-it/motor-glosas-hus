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

**Lo que se corrió en VCO (07-10, de 11:00 a 11:34).** Las 10 quedaron
**cerradas**, aunque la del piloto de la pasada 2 falta confirmarla con su
salida. Primero se actualizó el índice de soportes con las carpetas
`Y:\9.SEPTIEMBRE - SOPORTES RADICACION` y `Y:\8. AGOSTO 2026 - SOPORTES
RADICACION`. Ese día el índice ganó 11.812 facturas, y las 3 de soportes
aparecieron con su PDF (`PDX_900006037_HUS…pdf`). Todas estaban en «En
Pausa», no en la Bolsa. El bot las encontró ahí solo, aunque tarda un minuto
más en cada una.

| Factura | Valor (trámite DGH) | Pasada | En VCO antes de correr | Qué se contestó | Cómo quedó |
|---|---|---|---|---|---|
| HUS0000551596 | $3.745.627 | 1 (piloto) | 73 glosas, 1 sin contestar | La de soportes, con RE9901 y su PDX | **Cerrada** |
| HUS0000552185 | $3.290.707 | 1 | 45 glosas, 1 sin contestar | La de soportes, con RE9901 y su PDX | **Cerrada** |
| HUS0000547360 | $12.398.152 | 1 y 2 | 249 glosas, 14 sin contestar | En la 1, las 10 de soportes con su PDX. En la 2, las 4 de calidad con el texto de pertinencia | **Cerrada** |
| HUS0000545287 | $54.283.172 | 3 | 1.017 glosas, 455 sin contestar | Las 455, con el texto de la médica (RE9901), en 3 tandas | **Cerrada** |
| HUS0000555837 | $14.420.651 | 2 | 158 glosas, 4 sin contestar | Las 4 de calidad, con el texto de pertinencia | **Cerrada** |
| HUS0000556938 | $24.999.696 | 2 | 433 glosas, 1 sin contestar | La de calidad, con el texto de pertinencia | **Cerrada** |
| HUS0000548817 | $14.549.918 | 2 | No se vio en la salida | Calidad, con el texto de pertinencia | **Cerrada**: el bot dio OK en las 6 de la corrida |
| HUS0000550988 | $12.212.636 | 2 | No se vio en la salida | Igual | **Cerrada**: igual |
| HUS0000552146 | $23.788.956 | 2 | No se vio en la salida | Igual | **Cerrada**: igual |
| HUS0000556521 | $14.946.277 | 2 (piloto) | No se vio en la salida | Igual | **Falta confirmar**: no se vio la salida del piloto |
| **Total** | **$178.635.792** | | | | |

- El valor sale de sumar los renglones de cada trámite de DGH (los 10 PDF del
  07-10). Todos los renglones son RE9901 con $0 aceptado.
- La pasada 2 se corrió de 11:21 a 11:34. Donde se vio la cuenta, el portal
  mostró justo las glosas de calidad que dejó el 22/23-09 (4, 1 y 4).
- El bot solo dice OK cuando el portal confirma el «Terminar» y saca el
  pantallazo.
- Los pantallazos de cierre (`HUS…_cierre.png`, del 07/10/2026) quedaron en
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

- **Confirmar el piloto HUS0000556521** y la cuenta de HUS0000548817,
  550988 y 552146. Esas líneas de la pasada 2 no aparecen en la salida que
  pegó el auditor. Debían mostrar 1, 3, 3 y 2 glosas sin contestar.
- **El GI-33-5531-2026 para estas 10**, con fecha de notificación
  07/10/2026 y medio PLATAFORMA (la fecha es la de los pantallazos). El
  número es el que dio el auditor el 30-09 y se aplica tal cual (regla del
  valor explícito). Ya se le avisó una vez que el 28-09 el 5531 fue el del
  Dispensario y el 5532 el de COOSALUD.
- **Ojo con el bot del GI (`tools/armar_gi_notificacion.py`).** El 28-09 armó
  en `D:\USUARIO CARTERA\Documents\GI-33-5531-2026\` el paquete del
  **Dispensario**: 26 pantallazos y su PDF. Si se corre ahora con
  `--gi-coosalud GI-33-5531-2026` y la carpeta de siempre, el bot usa esa
  misma carpeta. Rehace `GI-33-5531-2026.pdf` solo con las páginas de
  COOSALUD, y **el PDF del Dispensario se pierde**. Los pantallazos del
  Dispensario se quedan en SOPORTES, pero fuera del PDF. Se le avisó en el
  chat del 07-10. Para usar el bot hay que darle otra carpeta con `--raiz` y
  buscar los pantallazos con `--buscar-tambien`. Otra salida es poner a mano
  el GI de las 10. Arreglar el bot para que no reemplace el paquete de otra
  entidad queda por decidir.
- **Siguen pendientes en VCO otras 48 facturas** ($14.829.202 glosados). El
  auditor pegó la lista sacada del portal el 07-10, en la tarde. Todas
  tienen factura del 09/07 al 02/08 y se radicaron del 04/08 al 11/08.
  - **5 son médicas del paquete del 07-09**, de las 16 de la hoja roja del
    30-09: HUS0000535113 (DGH 190950, $2.466.020, ZULAY GONZALEZ), 537965
    (191079, $1.326.510, LAURA DIAZ), 543996 (191390, $3.208.720), 545250
    (191427, $438.400) y 544998 (191419, $438.400), estas tres de LEIDY
    SANGUINO. En DGH su respuesta entró con los MASIVO del 18-09. Se
    cierran como la HUS0000545287: con el texto de la médica que sale de su
    trámite de DGH.
    **Corrección:** en este archivo se había dicho que «lo más probable» era
    que ya estuvieran cerradas. No lo estaban.
  - **Las otras 43 no aparecen en ningún registro del proyecto**
    ($6.951.152). En 26 la glosa es el 17 % del valor de la factura; en 6, el
    100 %.
  - **Lo que encontró `tools/buscar_gi_facturas.py` en el PC (07-10).** Ese
    bot solo mira, no toca el portal. Recorrió Documentos y Descargas: 115
    reportes y archivos de carpetas GI.
    - **Las 5 médicas** salen en los reportes del robot del 07-09
      (`reporte 0709 1.csv`, `2.csv` y `4.csv`) como `SOLO_CALIDAD`. El
      robot no las abrió porque solo tenían calidad: 1 glosa cada una, y 2
      la HUS0000543996. En total son 6 glosas.
    - **Las 43 salen SIN RASTRO.** Ningún reporte del robot las nombra, no
      tienen pantallazo y no están en ningún archivo de las carpetas GI. Lo
      más probable es que nunca hayan entrado en un paquete, es decir, que
      nunca se bajaron de VCO. No se ha comprobado, porque ese bot no lee las
      planillas de respuestas.
  - El paquete del 07-09 tenía plazo en el portal hasta el 14/09, según esta
    bitácora. El portal todavía recibe la respuesta: HUS0000545287 era de
    ese paquete y se cerró hoy.
- **Las 43 SÍ tienen respuesta en DGH (07-10, noche).** El auditor mandó el
  export del trámite (`CRRPTRAMITEOBJECION`, Excel): 72 renglones de las 43,
  con recepción del 25-08-2026 y trámite del 01-09-2026. Todo es RE9901 con
  $0 aceptado, y **cada factura cuadra al peso** con el valor de la glosa en
  VCO. Las 43 suman $6.951.152.
  - En DGH las contestaron el 01-09, pero en VCO nunca se contestaron.
  - Cada factura tiene un solo texto. En total son 4 textos:
    - tarifas, en 35 facturas: TA2901, y una TA0701;
    - el mismo de tarifas con «E.S.E.», en 3;
    - autorización, en 3: AU0202;
    - el mismo de autorización con «E.S.E.», en 2.
  - Se entregaron los 4 textos tal cual están en DGH, las listas y un LEEME
    con la tabla de las 43. Se cierran con `--cerrar-residuales` y
    `--texto-residuales`, en 5 corridas: piloto HUS542175, las otras 34 de
    tarifas y luego cada grupo pequeño. Las glosas de tarifas y de
    autorización no llevan PDF; tampoco lo llevan con la planilla.
  - **Se corrieron el 07-10, de 15:00 a 15:28.** El auditor pegó solo el
    final: las corridas 4 y 5, que son las 5 de autorización. Todas quedaron
    en OK con su pantallazo. El portal mostró en el aviso de asignación el
    cartel «Continuar», y el bot lo pasó solo.
    - En las de autorización, VCO tenía exactamente el doble de glosas que
      renglones en DGH. HUS0000543220 tenía 6 contra 3; HUS0000545375,
      536658 y 538347, 2 contra 1. El valor cuadraba al peso, pero no se vio
      de qué tipo era cada glosa en VCO. Todas quedaron con el texto de
      autorización.
    - **Confirmado con los 5 reportes `vco_tramite_*.csv`:** 43 renglones,
      los 43 en OK. La carpeta `CIERRES VCO 07-10-2026` tiene **53
      pantallazos**: las 10 de la mañana más estas 43. Eso confirma también
      el piloto de la mañana (HUS0000556521), cuya salida no se vio.
- **Las 5 médicas: llegaron sus trámites de DGH (07-10, 4 p. m.).** Son 5 PDF
  del reporte `CRRPTramiteObjecion`, confirmados, de tipo Médico y con fecha
  07/09/2026. Todos los renglones son CL0101 con RE9901 y $0 aceptado. Cada
  factura cuadra al peso con VCO, y entre las 5 suman $7.878.050.
  - En DGH tienen 1, 1, 2, 1 y 1 renglones, el mismo número de glosas de
    calidad del reporte del 07-09.
  - Trámites: HUS0000535113, 191764; 537965, 191186; 543996, 192081;
    544998, 192193; 545250, 192218.
  - Cada factura tiene un solo texto. La 535113 y la 537965 comparten el de
    estancia hospitalaria; las otras tres tienen el suyo, escrito por la
    médica para ese caso.
  - Se entregó un TXT por factura, copiado tal cual de DGH. Los de la 543996
    y la 544998 traen errores de digitación, y se le avisó al auditor.
  - **Se corrieron en el PC el 07-10, hacia las 4 p. m.** Primero el piloto
    HUS535113 y luego las otras 4. Los 5 reportes `vco_medica_*.csv`
    quedaron en OK.
- **Resultado del día: 58 facturas cerradas en VCO, $193.464.994.**

  | Parte del día | Facturas | Valor |
  |---|---|---|
  | Mañana | 10 | $178.635.792 |
  | Tarde | 43 | $6.951.152 |
  | Noche (médicas) | 5 | $7.878.050 |

  Todas quedaron en OK según los reportes del bot. La carpeta `CIERRES VCO
  07-10-2026` tiene 58 pantallazos de cierre: el auditor los contó. Se le
  entregó `CERRADAS EN VCO 07-10-2026 - 58 FACTURAS COOSALUD.xlsx` para el
  GI, que reemplaza al de 53. Trae una fila por factura con:
  - su consecutivo de recepción y de trámite en DGH;
  - el valor y de qué archivo sale;
  - qué se contestó;
  - la fecha 07/10/2026, el medio PLATAFORMA, el pantallazo y el reporte.

  La columna del GI va vacía: el número lo decide el auditor.
- **HUS0000547990** ($182.930, vencía el 06/10) no está en la lista de
  pendientes del portal, pero tampoco tiene pantallazo de cierre.
- **DGH**: los renglones de calidad de las 7 mixtas quedaron con el texto de
  tarifas. Decidir si se corrigen con el Ing. Si se corrige algo, se sube el
  archivo COMPLETO.

#### LO QUE SIGUE

**Ponerles el GI a las 58**, con el número y el camino que escoja el auditor
(a mano, o con el bot y una carpeta aparte). Ojo con el bot del GI y el
GI-33-5531-2026: con la carpeta de siempre, rehace el PDF del paquete del
Dispensario del 28-09. El Excel de las 58 ya está listo para el GI.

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
