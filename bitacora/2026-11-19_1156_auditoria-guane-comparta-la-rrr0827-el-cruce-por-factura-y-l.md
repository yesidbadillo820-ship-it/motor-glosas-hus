### Auditoría Guane / Comparta: la RRR0827, el cruce por factura y la herramienta del cruce (19-11)

**Lo que se leyó.** Yesid subió en `RAR_012.zip` los papeles de la acreencia y del recurso
(GC-08):
- la demanda y el auto admisorio;
- los formularios FUPD (de la acreencia) y FUPRR (del recurso);
- la RRR0827 en PDF y en Word, y las sábanas D07 y R07;
- el CSV de la acreencia y el formulario de radicación;
- la constancia, la evidencia de FileZilla y la de la copia del CD;
- los acuses de notificación.

Lo que dicen quedó en `docs/AUDITORIA_GUANE_COMPARTA.md`. Lo más importante:
- **La RRR0827 cambió la decisión.** Es del 15-11-2023 y se notificó el 29-11-2023:
  - revocó la RCG2964 y reconoció **$7.701.420**;
  - levantó la causal 1.1 en todas las facturas;
  - dejó la 8.1, la de los soportes, en las mismas 1.741 facturas.
- **Lo que sigue en discusión por soportes** son esas 1.741 facturas: $347.753.399
  reclamados. De eso, $325.304.839 caben en el saldo que registra Comparta.
- **Los otros $230.373.782 no aceptados no son de soportes:** Comparta da por pagadas
  esas 2.654 facturas.
- **Cómo cayó la 8.1:**
  - en 1.741 de las 1.798 facturas con saldo, y en ninguna de las que da por pagadas;
  - con corte por fecha (hasta el 26-07-2021);
  - con el mismo texto en todas.
- **Sobre el envío hay de los dos lados:**
  - a favor: el sello de Comparta del 24 SEP 2021, que recibe «cuerpo cierto sin
    verificación de contenido 1 CD»;
  - en contra: el FUPD de Comparta dice que por el FTP llegaron 262 PDF, con dos
    subcarpetas vacías;
  - con límite: la copia del CD que aportó la Clínica trae 2.764 PDF para 4.395
    facturas, y una carpeta se llama «Facturas 2021 sin anexos».
- **Hay dos versiones de la RRR0827**, una de julio y otra de noviembre de 2023, con los
  mismos valores.
- **El recurso:** el FUPRR dice que fue extemporáneo, pero la RRR0827 lo tuvo por
  presentado a tiempo.

**Lo que se le entregó a Yesid.** El Excel `CRUCE_RCG2964_RRR0827_POR_FACTURA.xlsx`
trae, factura por factura, lo reclamado, lo que decidieron las dos resoluciones, las
pruebas de envío y lo que no cuadra. No va al repositorio, porque trae los datos del caso.

**La herramienta nueva: `tools\RELACIONAR_AUDITORIA.cmd`.** Es la primera parte de la
etapa 4:
- dice qué PDF hay de cada factura reclamada y en cuál de los orígenes, buscándolo por
  el nombre (`D07_<NIT>_…_<número>.pdf`);
- a una factura que va sola en su ZIP le anota los demás archivos de ese ZIP;
- si ya corrió la etapa 2, suma las páginas y la fecha de cada PDF dentro de su ZIP;
- no abre los PDF;
- la base la abre en modo de solo consulta, así que puede correr mientras la etapa 2
  trabaja.

Se probó con las dos sábanas y el CSV de verdad: dio las mismas cifras de las
resoluciones.

**La etapa 2 terminó en el PC** (19-11, 12:16, en 1:01:56): los 4.572 archivos, sin
errores. Lo que mostró:
- **Casi todo es copia:** de 199,98 GB, solo 0,84 GB son distintos (2.903 documentos).
  Casi todos los ZIP del recurso son copias exactas de unos pocos.
- **El OCR es mucho menos de lo estimado:** 8.719 páginas distintas sin texto, no 715 mil.
  Serían unas 1,7 horas en el PC.
- **Las fechas dentro de los ZIP** dan dos grupos:
  - 2.764 documentos distintos de enero de 2022, tantos como los PDF de la copia del CD;
  - 20 documentos de noviembre de 2022, repetidos 20.614 veces, que encajan con los
    «listados de radicación» del recurso.

  Falta comprobarlo con el cruce.
- **Las huellas de SAMAI** coinciden en los 76 documentos del expediente.

**El cruce cuenta ahora lo distinto.** Con las huellas de la etapa 2, la herramienta dice
cuántos PDF distintos hay de cada factura y cuántos ZIP distintos hay en cada origen.
También avisa qué facturas traen el mismo PDF que otra, byte por byte.

**El PR quedó con conflicto** en el registro de decisiones: otro chat anotó su propia
P-229, la de la mesa de conciliación, y fusionó antes. Se conservaron las dos, y la del
CD pasó a ser la P-230.

**En la bitácora del PC, una línea quedó con un carácter dañado:** la de las 11:14, con
«·». La escribió el comando de PowerShell que le dio Claude, en la codificación de
Windows y no en UTF-8. Se le dio a Yesid el comando para repararla.

#### PENDIENTE

- **Yesid, P-230:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa? Es lo
  que decide qué se entregó con la acreencia.
- **Yesid:**
  - fusionar el PR y correr `RELACIONAR_AUDITORIA` (sesión normal);
  - pegar en el chat el resumen del cruce;
  - bajar `spa.traineddata` para el OCR, si no lo ha hecho.
- **Claude:**
  - leer el resumen del cruce;
  - armar la herramienta del OCR, solo para los PDF distintos y empezando por los de las
    1.741 facturas de la 8.1;
  - cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008.

#### LO QUE SIGUE

El resumen del cruce y la respuesta sobre el CD.

#### CHANGELOG

- `tools/auditoria_documental/relacionar.py` (nuevo) y `tools/RELACIONAR_AUDITORIA.cmd`
  (nuevo, con finales de línea de Windows). Los pesos los lee `tools/_dinero.py`, como
  exige la guardia de `test_un_solo_lector_de_pesos.py`: la primera versión traía un
  lector propio y la verificación salió ROJO hasta quitarlo.
- `relacionar.py`, después de la etapa 2: los distintos por la huella de cada factura y
  de cada origen, los PDF idénticos bajo números distintos y los ZIP repetidos.
- `tests/test_tools/test_relacionar_auditoria.py`: 48 pruebas con carpetas inventadas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - lo que dicen los papeles de la acreencia y del recurso;
  - la etapa 4, primera parte;
  - lo que mostró la etapa 2;
  - lo que se subió al chat.
- `docs/DECISIONES_DEL_AUDITOR.md`: cómo quedó aplicado el 19-11 en la tarde, y P-230.
