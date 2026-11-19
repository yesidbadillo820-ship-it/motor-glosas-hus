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

#### PENDIENTE

- **Yesid, P-229:** ¿la Clínica tiene el CD del 24-09-2021, o una copia completa? Es lo
  que decide qué se entregó con la acreencia.
- **Yesid:**
  - fusionar el PR y correr `RELACIONAR_AUDITORIA` (sesión normal);
  - correr la etapa 2 completa si no la ha corrido, y volver a correr el cruce cuando
    termine;
  - pegar en el chat los dos resúmenes.
- **Claude:**
  - leer el resumen del cruce;
  - armar la herramienta del OCR, solo para los PDF distintos y empezando por los de las
    1.741 facturas de la 8.1;
  - cargar el texto oficial del Anexo Técnico 5 de la Res. 3047 de 2008.

#### LO QUE SIGUE

El resumen del cruce y el de la etapa 2, y la respuesta sobre el CD.

#### CHANGELOG

- `tools/auditoria_documental/relacionar.py` (nuevo) y `tools/RELACIONAR_AUDITORIA.cmd`
  (nuevo, con finales de línea de Windows). Los pesos los lee `tools/_dinero.py`, como
  exige la guardia de `test_un_solo_lector_de_pesos.py`: la primera versión traía un
  lector propio y la verificación salió ROJO hasta quitarlo.
- `tests/test_tools/test_relacionar_auditoria.py`: 46 pruebas con carpetas inventadas.
- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - lo que dicen los papeles de la acreencia y del recurso;
  - la etapa 4, primera parte;
  - lo que se subió al chat.
- `docs/DECISIONES_DEL_AUDITOR.md`: cómo quedó aplicado el 19-11 en la tarde, y P-229.
