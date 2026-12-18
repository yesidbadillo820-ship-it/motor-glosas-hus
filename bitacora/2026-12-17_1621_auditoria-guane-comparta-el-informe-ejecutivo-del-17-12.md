### Auditoría Guane–Comparta: el informe ejecutivo del 17-12 (17-12)

Yesid, el 17-12, con las carpetas ya hechas: «va asi que hace falta para tener ya todo listo el
informe con todo?». Claude propuso el informe al día y después las 5 matrices de GC-05, y él
contestó «Sí, después del informe». Después pidió, molesto, saber dónde está cada cosa: «NECESITO
QUE ME DIGA DONDE PUEDO ENCONTRAR LO QUE ME DICE QUE HACE FALTA».

**Los informes anteriores no estaban en el PC.** Su captura mostró vacía
`D:\AUDITORIA_GUANE_COMPARTA_2026\11_INFORMES_CONSOLIDADOS`, y en su listado de los .docx y .xlsx
de D: no había ningún INFORME_EJECUTIVO. Los del 19-11, el 20-11 y el 10-12 se entregaron por el
chat y nunca se guardaron ahí. El del 17-12 se armó con la guía y las notas, sin pedirle más
archivos.

**Se le entregó por el chat** `INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261217.docx`, para
guardarlo en `11_INFORMES_CONSOLIDADOS`. Reemplaza a todos los anteriores:
- es uno solo y está escrito como de hoy (GC-10): no dice «nuevo» ni «viejo» y no lleva número de
  versión;
- va sin membrete (GC-09), en Bookman Old Style y en hoja carta;
- tiene 13 páginas en la vista previa del contenedor, que usa otra letra. En Word, con la Bookman,
  salen más;
- no va al repositorio, porque trae las cifras del caso. Tampoco el programa que lo arma.

**Cómo quedó: 10 partes y 2 anexos.**
1. Lo esencial, en 9 puntos.
2. La plata, cada valor por separado (GC-06): facturado, pagado, glosado, radicado, aceptado,
   reconocido y reclamado judicialmente.
3. Lo que pasó, en orden.
4. Cómo se hizo, con la nota de las 3.030 copias que se descomprimieron dentro de la descarga de
   la acreencia el 20-11.
5. Lo que se encontró. Tiene 10 puntos:
   - la 8.1;
   - los grupos A a D;
   - la radicación de Comparta;
   - los sellos;
   - el NAS;
   - el archivo de la Clínica;
   - los papeles del envío;
   - lo que no cuadra;
   - el libro de conciliación;
   - las carpetas.
6. Cómo está cada grupo hoy, a favor y en contra.
7. Lo que puede hacer perder plata.
8. El plan.
9. Diez preguntas para la apoderada.
10. Lo que el informe no dice.

Los anexos:
- **Anexo A:** de dónde sale cada cifra.
- **Anexo B:** dónde está cada archivo de la auditoría, con lo hecho y lo que falta. Es la
  respuesta a «DONDE PUEDO ENCONTRAR».

**Lo que trae que no traía el del 10-12:**
- **La radicación según las hojas de Comparta.** Registran 1.062 de las 1.741 glosadas
  ($269.790.148, el 83 %), y 965 tienen la misma fecha que la hoja ESCANER. Por grupo: A, 2; B, 0;
  C, 636; y D, 424.
- **Lo que deduce Claude, dicho así en el informe:** las de los grupos A y B no se radicaron antes,
  y la acreencia pudo ser su primera presentación. Ningún registro, ni el de Comparta ni el de la
  Clínica, muestra su radicación: en el A, 392 de 395, y en el B, 96 de 98. Sale de
  `REVISION_RADICACION_20261217_141135.txt`.
- **El NAS:** no trae ningún soporte de la atención de las 1.344 por buscar, y le faltan 2 hojas.
- **Las fechas de corte**, que no cuentan como radicación.
- **Las carpetas de evidencia.**
- **Los sellos de la corrida 2026-12-10.4:** 332 de las 1.741, y 169 de 232 fechas iguales al
  registro de la Clínica (73 %). Esa corrida está anotada en la guía de la rama del otro chat
  (`claude/invoice-audit-bot-qa2koy`, commit 8ed1a942), que no se ha fusionado.

**Cómo se comprobó.**
- Los 231 números distintos del informe se buscaron uno por uno en la guía, en las notas del caso
  y en lo que Yesid pegó en el chat. Todos están, salvo dos fechas que la guía escribe con barras y
  tres restas de Claude: lo en juego sin radicación de los grupos A, C y D ($26.939.841, $83.750 y
  $23.816.150).
  - Con lo de B, que es el grupo entero, esas restas dan el total del resumen: $55.514.691.
  - El anexo A dice que son una cuenta de la auditoría.
- Se revisó el PDF de la vista previa página por página: las tablas, los cortes y el pie.

**Lo que se corrigió antes de entregarlo,** porque decía más que su fuente:
- **El formulario:** la guía dice que «está firmado», no quién lo firmó.
- **El grupo B:** no trae soportes. La deducción de la primera presentación dice «las del grupo A,
  con sus soportes».
- **Los dos Excel entregados por el chat:** el cruce por factura del 19-11 y la revisión del libro
  del 09-12. Se citan por su nombre y su fecha, no por una carpeta de D:, porque no se sabe si se
  guardaron.
- **La demanda:** está en el paquete RAR_012, no en el expediente, al que le faltan los documentos
  001 a 005.
- **Las 180 páginas con tinta:** el informe dice lo que «suelen ser» por la tinta, una firma o un
  sello, no lo que se vio.
- **Los 360 PDF nuevos del NAS:** salen de sus 1.587 PDF, contando los de adentro de sus ZIP, no de
  los 1.451 sueltos.

#### PENDIENTE

- **Yesid:**
  - guardar el informe en `D:\AUDITORIA_GUANE_COMPARTA_2026\11_INFORMES_CONSOLIDADOS\`;
  - llenar en la portada `[nombre]` y `[destinatario]`;
  - si necesita un PDF con la letra exacta, abrir el informe en Word y guardarlo como PDF.
- **Yesid:** volver a bajar del NAS la hoja que no se deja leer. Pesa 0,17 GB y figura en la hoja
  `Descargas_sin_confirmar` del Excel `QUE_TRAE_EL_ORIGEN_5_20261217_155245.xlsx`. Después, correr
  otra vez el bloque 3 y el cruce de radicación.
- **Yesid:** mandar completo el `RESUMEN_PARA_EL_CHAT_EVIDENCIA_20261217_155118.txt`. Solo se vio el
  final, y el número de carpetas que da el informe sale del cálculo del piloto.
- **El plan del informe (parte 8):**
  - el Anexo Técnico 5 y la revisión a mano del grupo A;
  - las 98 del grupo B y las 127;
  - el CD;
  - una muestra de las hojas de radicación y las 80 sin NIT;
  - los sellos del lote del 13-05-2021;
  - la relación entre factura y paciente;
  - los pagos de las 2.654.

#### LO QUE SIGUE

- Las 5 matrices de GC-05:
  - la maestra de facturas;
  - la de servicios y soportes;
  - la económica;
  - la de demanda y pruebas;
  - la de hallazgos.

  Van como herramienta nueva del repositorio, con su .cmd, sus pruebas y la guía, y Yesid las
  saca con un solo comando. El PR va solo al 100 % (G-77).
- Cuando el bloque 3 esté completo, rehacer las partes 5.3 y 5.5 del informe si cambian las
  cifras.

#### CHANGELOG

- Sin cambios de código. El informe lo arma un programa con python-docx en la carpeta temporal de
  la sesión, que no va al repositorio porque trae las cifras del caso.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: el informe del 17-12, en «El informe ejecutivo
  preliminar», y la fila «6 a 11» del estado.
