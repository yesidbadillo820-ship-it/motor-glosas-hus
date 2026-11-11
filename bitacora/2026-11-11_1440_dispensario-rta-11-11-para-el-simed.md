### Dispensario: lote DISPENSARIO_RTA_11112026 para el SIMED (11-11)

**Qué llegó.** Yesid pidió subir estas respuestas del Dispensario.
- `RTA_DISPENSARIO.xlsx`, subido al chat: el export del DGH
  «CRRPSEGUIMIENTOTRAMITEOBJECION», con 68 renglones. Todos son Glosa_Inicial
  y están Confirmados, del Dispensario (U220311).
- `D:\USUARIO CARTERA\Downloads\SOPORTES.zip`, que no se subió al chat
  porque pesa 770 MB.

**Cómo es el lote.**
- 35 facturas y 68 objeciones, por **$10.383.419** objetados.
- Trámites del DGH del 05, 10 y 11-11. Glosas del 23 y 26-10.
- Códigos: TA0801 (26), SO4201 (17), TA0301 (13), TA0201 (3) y CL0101 (3),
  y uno de cada uno de TA0401, TA2301, FA0801, TA0101, FA2301 y FA0301.
- **Una aceptación:** la HUS0000569782, objeción 2 (CL0101, RE9801), acepta
  **$1.279.443**. El SIMED no deja enviar esa factura sin su nota crédito.
- **3 CL0101 médicas** (HUS0000569367 y HUS0000569782). El texto lo escribió
  auditoría médica y está confirmado en el DGH el 05-11. Se suben igual, como
  dice DS-27, y se le avisa a Yesid en una línea (P-171).
- **49 textos prometen un anexo.** 48 dicen «SE ANEXA COPIA DE LA RESOLUCIÓN
  TARIFARIA COMO SOPORTE» y la HUS0000570339 dice «SE ADJUNTA
  INTERCONSULTA». Por eso van con los soportes del zip. Así se entendió que
  lo mandara, y se le avisó en una línea (P-117 y DS-16).
- Lo que se le marcó en la hoja CONTROL, sin cambiar nada, porque los textos
  van igual que en el DGH (DS-27):
  - un «21» y un tabulador sueltos en la HUS0000568589, objeción 5;
  - un tabulador en la HUS0000570417;
  - «LOCALIZACIOM» y «COMN».
- Los textos citan las resoluciones 054 de 2026, 288 de 2025 y 100 de 2026.
  Ninguno dice que el contrato no está vigente.

**El paquete** (`DISPENSARIO_RTA_11112026.zip`). Se armó en el chat y no está
en el repositorio, porque trae datos reales.
- `RESPUESTAS_DISPENSARIO_RTA_11112026.xlsx`, con tres hojas:
  - «Respuestas Glosa», hecha con `tools/convertir_tramite_masivo.py`;
  - CONTROL, con 57 avisos y lo de plata primero;
  - RESUMEN, con fórmulas.
- Se leyó con el propio lector del robot: 35 facturas, 68 objeciones,
  $10.383.419 objetados, $1.279.443 aceptados, ningún texto vacío. El más
  largo tiene 921 caracteres.
- `LEEME.txt`, con los comandos.

#### PENDIENTE

- **El listado de SOPORTES.zip.** El comando solo lee. De lo que traiga
  depende cómo se adjuntan los soportes: `--soportes-glosa`, si trae un
  `HUS<n>.pdf` por factura, o `--indice`, si trae una carpeta por factura.
- **La nota de la HUS0000569782.** Se le dio el comando de
  `verificar_cuv_notas.py` que la busca en 202611 y 202610. Si no está, hay
  que pedirla.
- El piloto con la HUS0000567727 (1 objeción, $1.700), después `--todas` y la
  segunda pasada (DS-16).
- El GI del lote (DS-20) y la clave del SIMED (DS-17).

#### LO QUE SIGUE

- Con el listado del zip, dar el comando del piloto con los soportes.
