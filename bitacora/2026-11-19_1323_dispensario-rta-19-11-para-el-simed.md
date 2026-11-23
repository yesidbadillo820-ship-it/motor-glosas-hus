### Dispensario: lote DISPENSARIO_RTA_19112026 para el SIMED (19-11)

**Qué llegó.** Yesid subió al chat `RTA_GLOSA_DISPENSARIO.xlsx`, el export del
DGH, y `SOPORTES (2).zip`, con 28 PDF que pesan 7 MB. Pidió: «necesito subir
estas respuesta de dispensario».

**Cómo es el lote.**
- 28 facturas y 41 objeciones. Todas son Glosa_Inicial, Administrativo,
  Confirmado (por MRO) y RE9901.
- **$1.731.980** objetados y **$0** aceptados, así que no lleva notas.
- Códigos: TA0801 (24), TA0201 (13), SO4201 (2) y SO0601 (2).
- Glosas del 29-10; trámites del 17 y el 19-11.
- Un PDF de trámite por factura, de 1 o 2 páginas. Ninguno trae una
  resolución.

**El export traía una columna de más: «CCCC».** Es una copia de la factura,
metida después de la factura, y todo lo de la derecha quedó corrido un
lugar. `convertir_tramite_masivo.py` leía por posición, así que habría tomado:
- como valor objetado, el nombre del Dispensario;
- como respuesta, el código del centro de costo.

El control del valor objetado del robot lo habría frenado, pero el Excel
salía errado. Se arregló en la causa: ahora el convertidor busca cada columna
por su nombre. Si el export no trae esos nombres, usa las posiciones de
siempre. Si trae solo algunos, se para.

**Los textos.** Son del motor web, con varios defectos. Se le preguntó a
Yesid por 12 que se habrían subido con errores. Eligió **«Corregir solo esos
(Recomendado)»**; quedó en el registro, junto a DS-27:
- en 9 se quitó la nota interna del motor «EL CONTRATO Y LA TARIFA SE
  DECLARAN NO AFIRMAR (FALTA LA FECHA DEL SERVICIO).»;
- la HUS570366 y la HUS570611 nombraban la factura HUS0000561808; ahora
  nombran la suya. El servicio sí era el de cada una;
- la HUS569406 decía «$ 269.8084»; ahora dice $269.808, que es lo objetado.

Además:
- 6 textos venían dañados en el DGH («SESUSCRIBI», «PRESTACIN»). Se cambiaron
  por el bien escrito que trae el mismo lote, como el 16-10 (DS-27, «El bien
  escrito»). Se comprobó que es el mismo texto, salvo las letras con tilde.
- Se quitó el «_x000D_» de 36 textos.

Va igual que en el DGH, marcado en CONTROL:
- 5 textos dicen que el contrato 440 «NO SE ENCUENTRA VIGENTE», y otros 9 del
  mismo lote dicen que estaba vigente hasta el 30-07-2026 (DS-09);
- la HUS569738 habla de «catéter» y «punción epidural» para unas agujas de
  biopsia;
- la HUS568334 dice «no se ha proporcionado ningún valor facturado»;
- la HUS568822 cita la «Resolución 288 de 2026».

**La nota interna en el texto es un defecto del motor web.** Cuando falta la
fecha del servicio, la IA recibe «NO AFIRMAR (FALTA LA FECHA DEL SERVICIO)» en
vez de la ficha del contrato (`glosa_ia_prompts.NO_AFIRMAR_SIN_FECHA`).
`glosa_service` ya lo detecta en las casillas del recuadro, pero no en el
cuerpo del escrito, y la IA lo copió como frase. Es del frente del motor, y
se dejó propuesta una tarea aparte.

**El paquete** (`DISPENSARIO_RTA_19112026.zip`). Se armó en el chat y no está
en el repositorio.
- El Excel, con tres hojas: «Respuestas Glosa», CONTROL (con el antes y el
  después) y RESUMEN.
- Los 28 PDF en `SOPORTES\`.
- El LEEME, con el piloto en la HUS0000567754, que es la más pequeña y trae el
  texto más largo (unos 2.700 caracteres).
- El lector del robot lee 28 facturas, 41 objeciones, $1.731.980 objetados y
  ningún texto vacío. Ya no queda la nota, la otra factura, el valor mal
  escrito, el texto dañado ni el «x000D».

**El cargue (19-11, hasta las 13:46).** La subida masiva tardó 17 minutos:
- 23 OK;
- 1 NO_PENDIENTE (el piloto);
- 4 OBJECION_NO_CUADRA: HUS0000569406, HUS0000569738, HUS0000570020 y
  HUS0000570843.

Con pantallazo de cierre quedaron **24 de 28**, y el PDF de evidencias salió de
24 hojas. A las 4 que faltan el SIMED les reparte el valor objetado distinto
que el DGH. Se le pidió a Yesid el zip con los pantallazos de la grilla para
armar su Excel «según el SIMED», como el 11-11.

**Las 4 que no cuadran.** Con los pantallazos de la grilla del SIMED, las sumas
cuadran al peso con el DGH:

| Factura | DGH | SIMED |
|---|---|---|
| HUS0000569406 | #1 bloqueo $269.808 · #2 ecografía $42.747 | #1 y #2 de $134.904 · #3 $42.747 |
| HUS0000569738 | #3 coloración $90.862 (de 5) | #3 y #4 de $45.431 (de 6) |
| HUS0000570020 | #1 monitoría EEG $61.248 | 4 de $15.312 |
| HUS0000570843 | #3 sodio $2.159 · #4 potasio $1.561 | #3 $1.561 · #4 $2.159 (al revés) |

- Se armó `RESPUESTAS_DISPENSARIO_RTA_19112026_SEGUN_SIMED.xlsx`, con 17
  objeciones y CONTROL. Cada objeción del SIMED lleva el texto, ya corregido,
  de la del DGH de la que sale su valor (como el 11-11; lo propuso Claude).
- El texto del bloqueo de la HUS0000569406 cita los $269.808, que es la suma de
  las dos del SIMED (como la 567110 del 10-11).

#### PENDIENTE

- Correr las 4 «según el SIMED»: el piloto con la HUS0000570843 y después
  `--todas` con ese Excel; luego rehacer el PDF de evidencias con las 28.
- Si sale TEXTO_CORTADO en los textos de 2.700 caracteres, acortarlos.
- Del lote del 13-11: el Excel «según el SIMED» de la HUS0000573458, que falta
  el zip con sus fotos, y qué pasó con la HUS0000571429.
- Del lote del 11-11: la nota 337493 de la HUS0000569782, que espera a
  SISTEMAS por el certificado.
- Los GI de los lotes del 11, 13 y 19-11, para las carátulas.

#### LO QUE SIGUE

- Los reportes del cargue y el PDF de evidencias.

#### CHANGELOG

- `tools/convertir_tramite_masivo.py`: `COLUMNAS` e
  `indices_de_columnas()` leen cada columna por su nombre en el encabezado.
  Si el export no trae los nombres, usan las posiciones de siempre. Si faltan
  algunos, se para con ValueError.
- `tests/test_tools/test_convertir_tramite_masivo_columnas.py` (nuevo, 5
  pruebas): el export normal y con la columna «CCCC» dan lo mismo, un export
  sin nombres se lee por posición, uno incompleto se para, y los índices se
  corren. Sin el arreglo fallan 3.
- `docs/DECISIONES_DEL_AUDITOR.md`: el lote del 19-11 junto a DS-27, con la
  decisión de Yesid.
