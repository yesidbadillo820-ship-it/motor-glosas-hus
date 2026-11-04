### Auditoría previa a la radicación: DUSAKAWI, facturas HUS582271 y HUS582307 (27-10-2026)

Yesid pidió una auditoría integral (factura, RIPS, historia clínica, autorizaciones,
tarifas) de la carpeta `\\Prime\SERVIDOR_CARTERA_GLOSAS\dusakawi\4. Nueva factura 27-10-2026`.
Son la refacturación en TXT que DUSAKAWI pidió en su oficio del 23-10-2026: HUS582271
reemplaza a HUS0000445628 ($ 25.010.011) y HUS582307 a HUS0000445612 ($ 52.918.090).
**Plazo para radicar: 06-11-2026.**

Se entregó un informe en Word con el membrete de SINAC (secciones A a K, 28 hallazgos):
`INFORME_AUDITORIA_DUSAKAWI_HUS582271_HUS582307_27102026.docx`. No se guardó en el
repositorio porque tiene datos de pacientes.

**Cómo se trabajó.** La sesión en la nube no ve `\\Prime`. Se le dieron a Yesid comandos
que solo leen el share y dejan lo producido en
`D:\USUARIO CARTERA\Documents\DUSAKAWI 27-10-2026\`:
- los RIPS, el oficio y el texto de los PDF, en `PARA_CLAUDE.zip`;
- las 38 páginas escaneadas, en `PAGINAS_ESCANEADAS.zip`.

El PDF de HUS582307 pesa 259 MB y no se puede subir al chat. Para eso sirve sacar el texto
con pymupdf (`venv\Scripts\python.exe`).

**Lo principal:**
- **Las facturas cuadran al peso con el AF. El RIPS no.** En AC y AP, cuando un servicio
  tiene varias unidades, cada renglón lleva el valor total del grupo en vez del unitario
  (890602, 939403, 931001, 911111, 912005 y glucometría). Con eso el RIPS suma
  $ 72.390.211 y $ 184.156.890. Además trae fechas posteriores al egreso. Hay que
  corregir el generador del RIPS, no solo estos archivos.
- **No hay acuerdo de voluntades.** La autorización 75834 de DUSAKAWI dice «TARIFA SOAT
  PLENO VIGENTE 2024». Las tarifas no se pudieron cotejar porque en el sistema solo
  está el SOAT 2026.
- **Dos órdenes salieron a nombre de otro prestador** (Instituto de Salud de Bucaramanga
  / Hospital Local del Norte): la 73507 (HUS582271) y la 919385 (HUS582307).
- **HUS582271:**
  - el tiempo de trombina no se hizo;
  - el 902050 se facturó como «cofactor II», pero lo que se hizo fue una tromboelastografía
    (902050H). Pasa lo mismo en HUS582307;
  - la epicrisis dice «A000 CÓLERA»;
  - la colonoscopia se cobra como total y no lo fue;
  - una sola anestesia y una sola sala se liquidaron dos veces.
- **HUS582307:**
  - se cobran 27 días de aislamiento, cuando la solicitud 3610 del propio HUS dice 17;
  - la reconstrucción 3D no tiene informe;
  - el cultivo 901229 no tiene orden ni resultado;
  - el PSA no tiene indicación prostática.

#### PENDIENTE
- Que Facturación regenere el RIPS de las dos cuentas: valor unitario, fechas reales,
  números de autorización, diagnóstico y fecha de ingreso del AH. Después, validarlo en
  ARYUWISOFT antes del 06-11-2026.
- El Manual SOAT 2024, para cotejar las tarifas (H-15). No está cargado en el sistema.
- Pedir a DUSAKAWI que corrija las órdenes 73507 y 919385.
- El nombre y el cargo de quien firma el informe, que van entre [corchetes].
- Lo de pertinencia, al auditor médico: H-07, H-23, H-24 y H-27.

#### LO QUE SIGUE
- Cuando llegue el RIPS corregido, revisarlo contra la factura con el mismo cruce:
  sumar AC+AP+AM+AT y compararlo con el AF, y revisar las fechas contra el periodo de
  atención.

#### CHANGELOG
- Sin cambios de código. Los scripts del cruce quedaron en el scratchpad de la sesión.
