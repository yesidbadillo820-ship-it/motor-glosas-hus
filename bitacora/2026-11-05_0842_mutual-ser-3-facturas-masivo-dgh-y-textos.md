### MUTUAL SER: tres facturas para Zona Ser y el MASIVO para DGH (05-11)

Yesid, 05-11-2026, desde el portal Zona Ser de MUTUAL SER: «tenemos estas
HUS0000554729, HUS0000555612, HUS0000569939 facturas para subirlas al portal de
ellos». Pegó el export de SEGUIMIENTO de DGH y pidió: «dame las respuestas para
subirlas en DGH, trata de darme una respuesta concatenada y general por tipo de
glosa ya sea tarifa, facturación, pertinencia, soportes, coberturas».

**Lo que se entregó** (fuera del repositorio, enviado en el chat):
- `MASIVO MUTUAL SER 05112026.xlsx`, para el cargue en DGH. Tiene el formato
  del MASIVO (CO-26): la hoja `CRRPSEGUIMIENTORECEPCIONOBJECIO`, las 34 columnas
  del export tal cual y las cuatro del cargue (fecha 05/11/2026, RE9901, valor
  aceptado 0 y la observación). Se escribió y se comprobó con las mismas
  funciones de `tools/masivo_tramites_dgh.py`.
- El correo para el Ing. Nelson (CO-30).
- `RESPUESTAS MUTUAL SER 05112026 - PORTAL Y TEXTOS.xlsx`, con tres hojas:
  LEAME, el texto que se pega en Zona Ser por factura y código, y los textos
  por tipo.

**Las cifras, comprobadas contra el portal:**

| Factura | Conceptos | Valor | Códigos |
|---|---:|---:|---|
| HUS0000554729 | 67 | $7.883.928 | 34 TA2901, 33 TA0201 |
| HUS0000555612 | 35 | $3.691.302 | 21 TA2901, 14 TA0201 |
| HUS0000569939 | 2 | $132.149 | 1 TA2901, 1 TA0201 |
| **Total** | **104** | **$11.707.379** | |

Los Oid y los valores no se teclearon: se sacaron del texto que pegó Yesid. Los
184 renglones del export traían sus 34 columnas.

**Los plazos (calendario del motor, con festivos):**
- **Ninguna glosa es extemporánea.** La 554729 y la 555612 se radicaron el 15-09
  y se glosaron el 14-10, a los 20 días hábiles, justo en el límite. La 569939
  se glosó al día siguiente de radicada.
- **Para contestar:** la 554729 y la 555612 vencían el 05-11 (el día 15 hábil);
  la 569939, el 06-11.

**Los textos.** La observación de cada concepto dice «ESE HUS NO ACEPTA GLOSA
<código> - <causal>.» y luego el texto de su tipo.
- **TA2901, tarifa distinta a la del contrato 20352.** La facturación se hizo
  con las tarifas propias del HUS. La glosa no identifica la cláusula ni el
  anexo firmado que fije esa tarifa, ni su vigencia, y sin eso no caben
  descuentos unilaterales. A falta de tarifa pactada rige la institucional, y
  el SOAT de manera supletoria (MG-06).
- **TA0201, servicio que no está en el contrato.** Que no esté en el anexo no
  exime de pagarlo. Una glosa de tarifa solo puede objetar la diferencia, no
  el valor total, y la glosa no trae ese cálculo.
- **Los dos cierran igual:** se pide el levantamiento, y si no, la frase fija
  de MG-07. No llevan citas entre comillas (MG-08).
- **Facturación, soportes, cobertura y pertinencia** quedaron como
  **borradores**. No se usaron aquí, y hay que revisarlos contra cada glosa:
  ofrecen la historia clínica sin afirmar lo que ella dice (MG-10).
- Todas las observaciones caben en los 1.000 caracteres del portal (de 861 a
  977).

#### PENDIENTE

- **El contrato 20352 (pendiente desde el 10-09, decide Yesid).** MUTUAL glosa
  con las tarifas de ese contrato. Si el HUS lo tiene firmado y vigente para
  agosto y septiembre de 2026, las TA2901 ($10.117.379 en las tres facturas) se
  deberían aceptar y su texto cambia. Mientras tanto se entregó la defensa,
  que es lo que el motor hace con una entidad sin contrato cargado.
- **No se trabajaron** (vienen en el mismo export y no se pidieron):
  - HUS0000513550: glosa TOTAL, 49 FA1305 «no habilitado», $6.745.100;
  - HUS0000562049: 31 conceptos, $9.648.404.
- **El soporte de Zona Ser** es el PDF «Trámite de Objeción» de DGH de cada
  factura (CONTEXTO_MUTUAL_SER §6). Sale después del cargue del Ing. Nelson.

#### LO QUE SIGUE

- **Si este formato sirve para más entidades:** la observación por tipo es una
  opción `--texto-por-tipo` para `tools/masivo_tramites_dgh.py`, con su prueba.
  Hoy esa herramienta solo pone un texto antes de la causal.

#### CHANGELOG

- Sin cambios de código. Los archivos se armaron en el espacio de trabajo de la
  sesión con las funciones de `tools/masivo_tramites_dgh.py`.
