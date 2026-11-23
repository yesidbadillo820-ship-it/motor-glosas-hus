### Dispensario: lote DISPENSARIO_RTA_13112026 para el SIMED (13-11)

**Qué llegó.** Yesid subió al chat `Document (1).xlsx`, el export del DGH
«CRRPSEGUIMIENTOTRAMITEOBJECION», y `SOPORTES (1).zip`, con 39 PDF que pesan
4,1 MB. Pidió: «necesito subir estas de dispensario».

**Cómo es el lote.**
- 39 facturas y 44 objeciones. Todas son Glosa_Inicial, Administrativo,
  Confirmado y RE9901.
- **$1.675.431** objetados y **$0** aceptados, así que no lleva notas
  crédito.
- Códigos: TA0201 (29), TA0801 (14) y SO4201 (1, de $1.000.000, la
  HUS0000571985).
- Glosas del 06-11; trámites del DGH del 11 y el 12-11.
- Hay un PDF por factura, `HUS<n> - TR.pdf`: el TRÁMITE DE OBJECIÓN, de 1
  página. Ninguno sobra y ninguno falta.
- **38 textos dicen «SE ANEXA COPIA DE LA RESOLUCIÓN TARIFARIA COMO
  SOPORTE»**, pero ningún PDF trae una resolución. Van así, como las 3 del
  11-11, para las que Yesid dijo «que vayan así, sin esperar la resolución».
  Que eso valga para este lote lo propuso Claude; se le avisó.
- Un tabulador en la HUS0000571297. Los corchetes de la HUS0000571129
  («[ACAF]») son del nombre del servicio.

**El «_x000D_», un defecto del robot.** Los 44 textos traen el retorno de
carro que Excel guarda escrito, «_x000D_». openpyxl lo entrega literal, y
`sanitizar()` del robot del SIMED dejaba «x000D» en medio de la respuesta.
- **Así se subieron 65 de las 68 respuestas del lote del 11-11**
  («…COMO SOPORTE x000D NOTA CONFORME…»). Se comprobó con el lector del
  robot sobre el Excel de ese día.
- El SIMED no deja corregir una respuesta ya enviada. Muy probable, sin
  comprobar: al lote del 10-11 le pasó igual.
- Los robots de SIIFA y de trámites de DGH ya lo limpiaban; el del SIMED no.
- Se arregló en la causa: `sanitizar()` quita los códigos `_xHHHH_` antes de
  limpiar.
- Además, este paquete ya va con los textos limpios, para no depender de que
  el PC tenga el arreglo.

**El paquete** (`DISPENSARIO_RTA_13112026.zip`). Se armó en el chat y no está
en el repositorio, porque trae datos reales.
- `RESPUESTAS_DISPENSARIO_RTA_13112026.xlsx`, con tres hojas: «Respuestas
  Glosa», CONTROL y RESUMEN.
- Los 39 PDF en `SOPORTES\`.
- El LEEME, con 4 comandos:
  1. desempacar;
  2. el piloto con la HUS0000572991 ($1.700) y, solo si sale OK, `--todas`;
  3. la segunda pasada;
  4. revisar pantallazos y armar el PDF de evidencias.
- El lector del robot lee 39 facturas, 44 objeciones, $1.675.431 objetados,
  ningún texto vacío y ninguno con «x000D». El más largo tiene 899
  caracteres.

**El arreglo del robot quedó fusionado (13-11).** Yesid fusionó el PR #1153
a las 16:07. GitHub no corrió nada: ningún job tuvo máquina y todos terminaron
en 3 segundos. La verificación local dio **VERDE**: 25.733 pruebas pasadas, 56
saltadas y 297 del juego dorado. El PC lo baja con el autodespliegue.

#### PENDIENTE

- El cargue en el PC con los comandos del LEEME, y sus reportes.
- El GI del lote, para la carátula del PDF de evidencias (DS-20 y DS-21).
- Avisarle a Yesid que los lotes del 10 y el 11-11 quedaron con «x000D» en el
  SIMED, y que no se pueden corregir allá.

#### LO QUE SIGUE

- Si sale OBJECION_NO_CUADRA, armar el Excel «según el SIMED» con los
  pantallazos, como el 11-11.

#### CHANGELOG

- `tools/responder_glosas_simed.py`: `sanitizar()` cambia por un espacio
  los códigos de control de Excel (`_x000D_`, `_x000A_`, `_x0009_`…,
  mayúscula o minúscula) antes de transliterar.
- `tests/test_tools/test_simed_texto_sin_retornos_de_excel.py` (nuevo, 10
  pruebas):
  - el caso real del 11-11;
  - las variantes del código;
  - que un texto sin códigos queda igual que antes;
  - que el lector del Excel entrega el texto limpio.

  Sin el arreglo fallan 9 de las 10.
