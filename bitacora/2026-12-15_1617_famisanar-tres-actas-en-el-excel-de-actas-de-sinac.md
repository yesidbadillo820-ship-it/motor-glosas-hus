### FAMISANAR: tres actas en el Excel de actas de SINAC (15-12)

**El pedido.** Yesid subió tres archivos de conciliación de FAMISANAR y escribió: «quiero que
me hagas estas tres actas en el formato de acta de sinac en excel». Los archivos son:
- `ULTIMA ACTRA FAMISANAR 4.xlsx`;
- `Copia de ACTA FAMISANAR 03.xlsb`;
- `ACTA PERTINENCIA.xlsx`.

Los tres traen el detalle por glosa del sistema de FAMISANAR: lo que acepta el hospital, lo
que levanta FAMISANAR, lo ratificado y el texto de la conciliación.

**Lo que se entregó** (por el chat; no está en el repositorio, porque trae datos reales). Son
tres archivos `ACTA Nº [NÚMERO] ESE HUS - FAMISANAR (…).xlsx`, hechos con la plantilla
`plantillas/ACTA_SINAC_2026.xlsx` (MC-25) y el mismo código de la mesa (`armar`,
`texto_de_la_conciliacion`, `escribir_en_modelo`):

| Acta | Hoja usada | Renglones | Facturas | Glosado | Acepta ESE HUS | Levanta FAMISANAR | Ratificado |
|---|---|---|---|---|---|---|---|
| ULTIMA ACTA 4 | Hoja1 | 232 | 56 | $117.744.895 | $50.979.345 | $42.291.913 | $24.473.637 |
| ACTA 03 | HOJA DE TRABAJO | 386 | 117 | $189.198.441 | $71.895.407 | $117.303.034 | $0 |
| PERTINENCIA | Hoja1 | 340 | 71 | $99.983.679 | $37.928.000 | $42.751.604 | $19.304.075 |

Además va `REVISAR_ACTAS_FAMISANAR.xlsx`, con 30 renglones que tiene que mirar Yesid.

**Cómo se comprobó:**
- las actas 4 y 03 cuadran peso por peso con sus archivos (la 03, con su hoja RESUMEN AUD);
- LibreOffice calculó todas las fórmulas, sin errores, y los totales son los de arriba;
- la revisión del motor da 0 renglones pendientes en las tres.

**Lo que aplicó Claude, con las reglas de la mesa:**
- **Frases (MC-01 a MC-07):**
  - el levantado dice «EN CONCILIACION EPS LEVANTA GLOSA» (FAMISANAR es EPS, MC-15);
  - lo ratificado completo dice la frase fija de MC-07;
  - lo aceptado sale con la frase del motor y el valor de la columna. El concepto es el
    texto del gestor, sin el comienzo («EN CONCILIACION ESE HUS ACEPTA GLOSA $X PESOS
    POR…»), para que no se repita el valor. Se toleran sus errores de digitación.
- **Tipo de glosa:** las CL (pertinencia) quedan en «◄ DEFINIR», porque si son MIXTA o
  MÉDICA lo decide el médico auditor (regla del motor): 51, 85 y 55 renglones.
- **Centro de costo y cuenta contable:** N/A, como en la mesa.
- **Fecha y valor de la factura:** en blanco, porque los archivos no los traen.

**Lo que no cuadraba, y cómo quedó** (está en la hoja REVISAR):
- **13 renglones** en que el texto dice «ESE HUS NO ACEPTA» o «ASEGURADORA LEVANTA», pero el
  valor está en ACEPTA IPS. La plata no se cambió: quedó como en el archivo, con la frase de
  aceptación sin concepto (el motor los marca «aceptada sin concepto»). Yesid decide cuál
  está bien.
- **13 renglones** dicen «ACEPTADO EN GLOSA INICIAL»:
  - quedaron en ACEPTA IPS, como en el archivo;
  - el concepto empieza «ACEPTADA EN GLOSA INICIAL:»;
  - si van en la columna de trámite, se cambia.
- **En el acta de PERTINENCIA no sumaban 3 renglones:**
  - fila 58: ratificado $51.620 sobre una glosa de $516.205. El acta calcula $516.205;
  - fila 136: faltaban $900. Quedan ratificados;
  - fila 336: aceptaba $438.800 sobre una glosa de $438.400. Quedó en $438.400, el tope.
- **Un mismo renglón en dos actas:** HUS0000469951, TA0701, $674, está en la 03 y en la de
  pertinencia.

#### PENDIENTE
- Yesid:
  - el número y la fecha de conciliación de cada acta: quedaron «[NÚMERO]» y en blanco;
  - las firmas, como vienen en la plantilla;
  - los 30 renglones de REVISAR;
  - los 191 «◄ DEFINIR».
- **Lo vio Claude:** la Hoja2 de «ULTIMA ACTA 4» no entró.
  - Tiene 439 renglones: 224 sin conciliar y 119 conciliados que no están en la Hoja1.
  - Falta que Yesid diga si esos 119 van en el acta.
- **Lo vio Claude:** el acta de PERTINENCIA no trae radicados, y la columna quedó vacía.
- **Lo vio Claude:** en la plantilla de SINAC, la casilla de arriba «VALOR A REFACTURAR»
  (S9) suma la columna RATIFICADO. Parece que debería decir «VALOR RATIFICADO».

#### LO QUE SIGUE
- Con el número, la fecha y lo que diga de REVISAR y de la Hoja2, rearmar las tres con el
  nombre final.

#### CHANGELOG
- Sin cambios de código. Las actas se armaron con un guion de una sola vez, fuera del
  repositorio. Usa `app/services/acta_conciliacion_armar.py`,
  `app/services/mesa_conciliacion.py` y `app/services/acta_conciliacion_excel.py` (`revisar`).
