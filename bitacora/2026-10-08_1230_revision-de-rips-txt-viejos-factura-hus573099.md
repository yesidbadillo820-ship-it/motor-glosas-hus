### Revisión de unos RIPS en TXT del formato viejo: factura HUS573099, Positiva ARL (08-10)

**Qué pidió Yesid.** Un zip con 7 TXT de la «antigua resolución», para saber
si están bien. Son RIPS de la Resolución 3374 de 2000 de una sola factura,
HUS573099, cobrada a POSITIVA como ARL (contrato 000525-2017). Los archivos
son CT, AF, US, AC, AP, AM y AT del paquete 236971.

**Cómo se revisó.**
- Se cuadraron los números directamente sobre los archivos.
- Siete agentes trabajaron así:
  - dos buscaron el texto oficial de la norma: la Res. 3374 con su anexo, el
    lineamiento del Ministerio de 2019, y las resoluciones 2275/2023,
    1884/2024 y 948/2026;
  - uno revisó los archivos a ciegas;
  - cuatro intentaron tumbar cada hallazgo.
- Los archivos tienen datos del paciente: se quedaron en la máquina de
  trabajo y no entraron al repositorio.
- El informe no lleva el nombre ni el documento del paciente.

**Lo más importante.**
- **Formato que ya no aplica.** El AF dice que la factura se expidió el
  08/10/2026, y los servicios son del 17/10/2024.
  - El HUS está en el Grupo 1 del Ministerio: el RIPS en JSON es
    obligatorio desde el 01/10/2024.
  - La Res. 948 de 2026 (Diario Oficial 53.495, 19-05-2026) derogó la 2275,
    la 558 y la 1884.
  - Su art. 3 dice que el pagador no puede recibir una factura sin CUV.
  - **Conclusión:** si esa fecha es real, la factura no se radica con TXT;
    va con el RIPS JSON validado.
  - Que la norma aplique a este caso es deducción: ningún texto lo trata
    literalmente.
- **El valor no cuadra.**
  - Los servicios suman $135.904.936; el AF dice $131.291.212.
  - Sobran $4.613.724 en el detalle, sin descuento registrado.
- **Todas las fechas en un solo día.** Las 24 consultas y los 526
  procedimientos tienen el 17/10/2024, aunque se cobran 22 días de estancia
  (20 en UCI y 2 en intermedio). Quedan cientos de renglones idénticos, que
  pueden parecer cobros dobles.
- **Falta el archivo de hospitalización (AH).**
- **El ámbito dice «ambulatorio»** en los 526 procedimientos.
- **El código de la entidad dice «2415».** Debe ser de 6 caracteres; la
  guía del Ministerio de 2015 da ARL001 para Positiva.
- **El oxígeno no cabe en el campo:** 358.560 unidades (6 dígitos) en un
  campo de 5.

**Lo que se entregó.** El Excel `REVISION_RIPS_HUS573099.xlsx`, generado en la
máquina de trabajo, no en el repositorio. Trae cuatro hojas:
- **RESUMEN:** el cuadre del valor y los conteos;
- **HALLAZGOS:** 19, cada uno con prioridad, renglón, campo, norma citada,
  qué está verificado, corrección y quién decide;
- **LO_QUE_ESTA_BIEN;**
- **FUENTES.**

Ninguna corrección se hizo sobre los TXT: casi todas necesitan datos que solo
tiene el hospital (fecha real de la FEV, fechas de cada servicio, egreso,
descuento pactado).

**Segunda revisión (la versión corregida, el mismo 08-10).** El Excel es
`REVISION_2_RIPS_HUS573099.xlsx`.
- **Quedó bien:**
  - agregaron el AH (urgencias, del 17/10/2024 11:08 al 07/11/2024 23:44, vivo) y el CT lo cuenta;
  - la fecha final del AF es la del egreso;
  - los procedimientos dicen «hospitalario»;
  - las fechas ya van repartidas.
- **Lo que se dañó al corregir:**
  - los códigos 012506 y 013101 perdieron el cero (quedaron 12506 y 13101, lo que pasa al guardar el TXT en Excel);
  - la causa externa del AH es 13 (enfermedad general) y la del AC es 01 (accidente de trabajo);
  - la consulta de urgencias quedó fechada el 13/11/2024, después del egreso.
- **Sigue igual:**
  - las fechas repartidas por código: 109 terapias en un solo día;
  - diagnósticos distintos en cada archivo;
  - sobran $4.613.724;
  - el código «2415»;
  - el oxígeno con 6 dígitos;
  - y lo de fondo: la factura dice 2026 y va en TXT.

#### PENDIENTE

- **Del hospital (Cartera / Facturación):**
  - confirmar la fecha real de expedición de la FEV HUS573099;
  - confirmar si ya se había radicado antes;
  - averiguar por qué Positiva pidió TXT.

  Si la fecha es del 08/10/2026, la Res. 948 (art. 15) da 22 días hábiles
  para radicar con CUV.
- **Defecto del motor encontrado de paso (sin arreglar).**
  `app/services/homologador_cups.py` y `app/data/cups_soat_homologacion.json.gz`
  describen distinto cinco códigos CUPS. Por ejemplo, el 903895 es «AST» en
  el primero y «creatinina» en el segundo. Los cinco son 890208, 890402,
  901225, 903866 y 903895. No se comparó todavía con la tabla CUPS oficial
  para saber cuál está bien.

#### LO QUE SIGUE

- Si se confirma que va en JSON: armar el RIPS JSON desde estos TXT, con lo
  que sí está, y dejar marcados los datos que debe poner el hospital.
- Revisar el diccionario de `homologador_cups.py` contra la tabla CUPS
  oficial.
