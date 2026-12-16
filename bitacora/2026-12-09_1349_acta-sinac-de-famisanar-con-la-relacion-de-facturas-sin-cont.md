### acta sinac de famisanar con la relacion de facturas sin contrato (09-12)

**09-12-2026.** Yesid subió `RELACION_FACTURAS_SIN_CONTRATO_HUS_CORTE_311026_ADM.xlsx` y
pidió: «ayudame a consolidar esta informacion en el formato de actas sinac que tenemos».

El archivo tiene dos hojas:

- **FAC:** una tabla dinámica por factura (7 facturas).
- **DETALLE GLOSA:** 85 renglones ya conciliados, con lo que levanta la entidad
  («ACEPTA EPS») y lo que acepta el hospital («ESE HUS ACEPTA»), más el texto del
  hospital.

Cuadra al peso: $8.630.009 glosados = $7.810.139,80 que levanta la entidad +
$819.869,20 que acepta el hospital, y nada ratificado.

Se entregó el acta en el Excel de actas de SINAC (`plantillas/ACTA_SINAC_2026.xlsx`,
MC-25), escrita con `escribir_en_modelo`, como la que baja la mesa del motor:
`ACTA Nº [NÚMERO] ESE HUS - FAMISANAR.xlsx`.

- **La entidad.** El archivo no la nombra en ninguna columna, pero 48 glosas dicen
  «TARIFA CONTRATADA CON EPS FAMISANAR». El NIT (830003564-7) es el que tiene el motor
  para FAMISANAR. La razón social es la del tercero en DGH: «ENTIDAD PROMOTORA DE SALUD
  FAMISANAR SAS EN INTERVENCION BAJO LA MEDIDA DE TOMA DE POSESION». Encaja con el
  contrato que conoce el motor (vigente desde el 15-04-2026): los servicios son de
  abril de 2025 a marzo de 2026.
- **Las frases** salen con la regla del motor (lo aplicó Claude con MC-01 a MC-04):
  - los 78 renglones que solo levanta la entidad dicen «EN CONCILIACION EPS LEVANTA
    GLOSA» (MC-03);
  - los 7 en que acepta el hospital dicen «EN CONCILIACION ESE HUS ACEPTA GLOSA … POR EL
    VALOR DE $X POR CONCEPTO DE, …». El concepto es el texto del hospital, tal cual, y el
    valor es el de la columna. Cuando además levanta la entidad, se agrega «EPS LEVANTA
    LA DIFERENCIA POR EL VALOR DE $Y» (MC-04).
  - La observación de la nota crédito es la misma frase, solo en esos 7, como en la mesa.
- **Con eso cambiaron tres textos del hospital:**
  - HUS0000398131 decía «$132.48», y la columna dice $132.480;
  - HUS0000398590 (TA0801) decía «PARCIAL», pero el hospital acepta toda la glosa del
    renglón ($35.596), así que dice «TOTAL» (MC-02);
  - HUS0000491172 decía «$77.553», y la columna dice $77.553,20.
- **Columnas del acta:**
  - TIPO DE GLOSA: ADMINISTRATIVA en todos los renglones, porque todos los códigos son
    TA, CO, SO o AU;
  - CENTRO DE COSTO y CUENTA CONTABLE: «N/A», como en la mesa;
  - FECHA FACTURA y VALOR FACTURA quedan en blanco, porque la relación no las trae.
- **Comprobado:**
  - LibreOffice calculó las 97 fórmulas sin errores;
  - los totales del acta son los de la hoja FAC;
  - el revisor de actas del motor (`acta_conciliacion_excel.revisar`) da 85 renglones
    conciliados, 0 pendientes, 0 hallazgos y «lista para firmar: SÍ».

#### PENDIENTE

- El **número del acta** y la **fecha de la conciliación** quedaron entre corchetes en
  el encabezado, y las firmas, como vienen en la plantilla. Los pone Yesid, o los dice y
  se rearma.
- Tres textos del hospital dicen «AJUSTE A LA TARIFA UVT 2026». La tarifa SOAT de 2026
  va en UVB: se le preguntó si debe decir UVB.
- El motor todavía no lee este formato («Armar el acta» encuentra 0 renglones). Si
  FAMISANAR sigue mandando estas relaciones, se le puede enseñar.

#### LO QUE SIGUE

- Poner número y fecha, revisar el «UVT» y firmar.

#### CHANGELOG

- Sin cambios de código. El acta se armó con un guion de una sola vez, fuera del
  repositorio, que usa `app/services/acta_conciliacion_armar.py`
  (`escribir_en_modelo`) y `app/services/mesa_conciliacion.py`
  (`texto_de_la_conciliacion`).
