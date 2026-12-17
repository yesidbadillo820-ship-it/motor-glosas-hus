### Auditoría Guane–Comparta: las matrices de GC-05 y el Excel de factura por factura (17-12)

Después del informe del 17-12, Yesid aprobó las cinco matrices de GC-05: «Sí, después del
informe». Mientras se hacían preguntó dónde están las carpetas para argumentar. Se le dijo que
están en `D:\AUDITORIA_GUANE_COMPARTA_2026\10_INFORMES_POR_FACTURA\EVIDENCIA_POR_FACTURA_20261217_155118`,
con su índice al lado. También se le dio el comando que cuenta las carpetas de cada grupo y abre
la carpeta.

Después subió `ESTADO_SIIFA_GLOSAS_Y_DEVOLUCIONES_ISABU_17DIC.xlsx`, que le sacó otro chat, y
pidió: «tambien quiero un excel con la factura por factura de lo que se evidencio de cada una
como este excel». Quedó como GC-11 en `docs/DECISIONES_DEL_AUDITOR.md`.
- Del Excel de SIIFA solo se miró la forma: las hojas, los títulos, los colores, los anchos y
  las fórmulas.
- Se guardó en una carpeta aparte del scratchpad y no va al repositorio, porque trae
  facturas del ISABU.

**La herramienta nueva: `tools\MATRICES_AUDITORIA.cmd`** (`matrices_de_la_auditoria.py`,
versión 2026-12-17). Con un solo comando saca:
- las cinco matrices de GC-05, cada una en su carpeta:
  - la maestra de facturas;
  - la de servicios y soportes;
  - la económica;
  - la de demanda y pruebas;
  - la de hallazgos, con 17 hallazgos;
- `EVIDENCIA_FACTURA_POR_FACTURA_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`, con el formato
  del de SIIFA:
  - la hoja RESUMEN, con cada cuadro, lo que quiere decir y los totales en fórmulas;
  - una hoja por grupo, con lo que se evidenció de cada glosada en palabras;
  - la hoja TODAS.

No vuelve a leer los orígenes: junta los Excel que ya dejaron las demás herramientas.
- De cada uno toma el más nuevo; del índice de las carpetas, el más completo.
- Cada matriz trae la hoja Léame, que dice de dónde sale cada columna, y la hoja Fuentes, con
  la huella de cada fuente.
- Cada factura lleva su identificador interno, F-0001… (GC-03).
- Las matrices no copian frases de las páginas, que pueden traer el nombre de un paciente.

El detalle está en `docs/AUDITORIA_GUANE_COMPARTA.md`, en «Las matrices de GC-05 y el Excel de
factura por factura».

**Cómo se probó.**
- **Las pruebas:** son 19, con el caso inventado de las carpetas pasado por todas las
  herramientas.
- **Los daños a propósito:** fueron 21, y las pruebas los notaron todos.
  - En la primera tanda se aplicaron 18 y quedaron 2 vivos: el índice del piloto más viejo y
    seguir sin el cruce por factura. Se reforzaron esas dos pruebas.
  - La prueba de GC-03 busca el nombre inventado del paciente de las pruebas en todas las
    celdas de las seis salidas. Notó el daño que copiaba a la matriz la frase de una página.
- **Las pruebas de calidad:** pasaron las 425.
- **No probado:** con los Excel de verdad. Lo corre Yesid.

**La corrida de verdad (17-12, 17:14).** Yesid fusionó el PR #1563 y la corrió en el PC.
Salieron las seis, en
`D:\AUDITORIA_GUANE_COMPARTA_2026\…\<nombre>_20261217_171449.xlsx`, y el resumen en
`00_CONTROL_Y_BITACORA\RESUMEN_PARA_EL_CHAT_MATRICES_20261217_171449.txt`.
- Tomó las mismas fuentes que cita el informe, salvo la radicación: la de las 15:31 y no la de
  las 15:23, que da las mismas cifras.
- **Todo cuadra con el informe:** 1.741 glosadas, $325.304.839 en juego, 1.062 radicadas,
  965 y 41 frente al ESCANER, el grupo A, los sellos, el NAS, el archivo de la Clínica, las
  retenciones y lo aceptado. El detalle está en la guía, en «Con los Excel de verdad».
- **H14 no explica los $75.373.036.** En la sábana del recurso, lo glosado y lo reclamado se
  diferencian en 3.311 facturas, pero sumadas solo en $3.021.437. Los $75.373.036 son de la
  RCG2964, donde lo glosado es el título menos los pagos ($661.201.637).
- **H16 da 61 aceptadas** ($7.701.420), y el informe nombra 57, las del 27 al 31-07-2021.

#### PENDIENTE

- **Las 4 aceptadas de más (H16).** Ver cuáles son en la hoja Facturas_por_hallazgo de
  `MATRIZ_HALLAZGOS_20261217_171449.xlsx` y, si hace falta, precisarlo en el informe.
- **Los $75.373.036 de la RCG2964** siguen siendo la pregunta 9 para la apoderada.
- **El informe del 17-12** todavía dice en el anexo B que las matrices están «por hacer», y las
  trae en el punto 9 del plan. Actualizarlo si Yesid lo pide: él llena el nombre y el
  destinatario en su copia.
- Lo del informe del 17-12: el Anexo Técnico 5, la revisión a mano, el CD y la hoja que hay que
  volver a bajar del NAS.

#### LO QUE SIGUE

- Con los Excel de verdad, revisar a mano una muestra de cada matriz. Si algo no cuadra con el
  informe, se arregla la herramienta, con su prueba.
- Cuando se cargue el texto oficial del Anexo Técnico 5, la columna «lo que pide el Anexo
  Técnico 5» de la matriz de soportes deja de decir «sin calificar».

#### CHANGELOG

- `tools/auditoria_documental/matrices_de_la_auditoria.py` (nuevo, versión 2026-12-17).
- `tools/MATRICES_AUDITORIA.cmd` (nuevo; CRLF, solo ASCII).
- `tests/test_tools/test_matrices_de_la_auditoria.py` (nuevo, 19 pruebas).
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección de las matrices y la fila «6 a 11» del
  estado.
- `docs/DECISIONES_DEL_AUDITOR.md`: GC-11 y cómo quedaron las matrices.
