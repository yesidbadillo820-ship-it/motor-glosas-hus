### Las 15 facturas del 17-11, una por una (24-11) (Claude Code)

Yesid, el 24-11-2026, con el libro GLOSAS_Y_DEVOLUCIONES_17_NOVIEMBRE.xlsx: «paso
ahora con el paso a paso de esas 15 que tengo, prueba, error, corrección,
implementación». Son las 15 facturas de prueba del 17-11, una por entidad
(`bitacora/2026-11-17_1649_las-15-facturas-reales-la-ficha-sale-por-el-nit.md`).

**Cuáles son.** Se sacaron del libro del 17-11. Cuadran con lo anotado ese día:
2.001 renglones de DGH y $ 293.737.971. Por valor y renglones no se podía
saber cuál era la de SURA ni la del Dispensario: la de SURA es la que se trabajó
en vivo el 23-11, y la del Dispensario es la de P-224.

La fecha de vencimiento es la columna «VENCE» de la hoja INICIAL. Los renglones
y los códigos salen de la hoja «I», que es el export del DGH.

| # | Vence | Entidad | Factura | Valor | Renglones | Códigos |
|---|---|---|---|---|---|---|
| 1 | 26-11 | PROTEGER | HUS0000574344 | $ 1.012.500 | 3 | TA0101 |
| 2 | 27-11 | ARL SURA | HUS0000574652 | $ 263.500 | 3 | CL0101, CL0801 ×2 |
| 3 | 27-11 | FOMAG | HUS0000580849 | $ 117.300 | 1 | TA0201 |
| 4 | 27-11 | FAMISANAR contributivo | HUS0000577566 | $ 523.009 | 44 | CO0701 ×35, CO0601 ×5 y 3 más |
| 5 | 27-11 | FAMISANAR subsidiado | HUS0000576192 | $ 1.095.900 | 66 | CO0701 ×41, CO0601 ×20 y 3 más |
| 6 | 30-11 | BOLÍVAR | HUS0000220099 | $ 54.825 | 1 | 112 (extemporánea, 706 días) |
| 7 | 30-11 | MUNDIAL | HUS0000570786 | $ 1.727.390 | 4 | CL2301 |
| 8 | 30-11 | PPL 2024 | HUS0000577048 | $ 4.791.295 | 6 | CL0801 ×4, CL0101 ×2 |
| 9 | 30-11 | SALUD MIA | HUS0000577180 | $ 1.044.018 | 9 | SO0801 ×5, FA, CL |
| 10 | 30-11 | SALUD TOTAL subsidiado | HUS0000568783 | $ 4.821.440 | 29 | CO0601, TA2301, TA0701, TA0601 |
| 11 | 30-11 | SANITAS | HUS0000570465 | $ 21.488.164 | 40 | SO3601 (la misma glosa en los 40) |
| 12 | 30-11 | SALUD TOTAL contributivo | HUS0000566818 | $ 177.349.951 | 1.328 | SO3601 ×1.140, FA5701 ×121, FA0601 ×67 |
| 13 | 01-12 | DISPENSARIO | HUS0000568991 | $ 1.700 | 1 | TA0801 (por SIMED) |
| 14 | 01-12 | SEGUROS DEL ESTADO | HUS0000570942 | $ 12.654.362 | 136 | CO4601 (la misma glosa en los 136) |
| 15 | 01-12 | POSITIVA | HUS0000573099 | $ 66.792.617 | 330 | SO0803, TA0801, TA0601 y 3 más |

**Cómo se trabaja cada una:** Bandeja → buscar la factura (debe salir una sola
fila, PN-82) → «Abrir en Analizar» → «Analizar todos» → Yesid pega el resultado →
se revisa contra la glosa y la norma → si el error es del escrito, «Refinar»; si es
del motor, arreglo con PR → PDF radicable → radicar por el canal de la ficha →
«Marcar radicada».

**Lo que no cuadra: «Analizar todos» hace un análisis por renglón.** Está en
`static/index.html` (`responderTodosLosConceptos` y `_correrLote`): los renglones
van uno detrás de otro, y cada uno es un análisis de la IA. La caché no ayuda,
porque cada renglón trae su propio servicio y su valor.
- En la 12 serían 1.328 análisis, y solo hay 203 glosas distintas.
- En SANITAS (40) y en SEGUROS DEL ESTADO (136), todos los renglones traen la
  misma glosa.
- Medido en la hoja I, no en el PC. Cuánto tarda cada análisis en el PC no está
  medido: se mide con los 3 de PROTEGER.

**PROTEGER (la primera, vence el 26-11).** La glosa dice que el HUS no es de su
red ni tiene contrato. Paga el día de cuidado intermedio pediátrico a «manual
tarifario UVB pleno», $ 1.216.300, y el HUS lo cobró a $ 1.553.800 ($ 4.661.400
por 3 días). La diferencia es $ 337.500 por día, y por 3 días da $ 1.012.500. El
DGH la partió en 3 renglones de $ 337.500. El canal es el de la ficha del NIT
901543211 (OT-13).

**MUNDIAL (la 7, SOAT, vence el 30-11): la historia clínica que mandó Yesid.**
Yesid subió el PDF de la historia (18 páginas, con texto que el motor puede leer)
con «soporte de mundial». Se cruzó con la glosa:
- **La glosa.** MUNDIAL objeta la factura entera, $ 1.727.390, con su causal 6232,
  que en DGH es CL2301 (OT-07): «procedimientos sin justificación médica… de
  acuerdo con las lesiones y el cuadro clínico descrito, sujeto a nueva
  auditoría». Son 4 renglones: la aplicación de la toxina botulínica ($ 650.100),
  el frasco de toxina de 100 UI ($ 782.890), los derechos de sala ($ 292.000) y
  un electrodo de ECG ($ 2.400).
- **Lo que muestra la historia.** El egreso del 28-06-2026 (p. 2, folio 39)
  dice que el paciente tuvo un accidente de tránsito el 11-06-2026, con fractura
  de la mastoides derecha hasta la unión petroclival, diplopía y oftalmoparesia
  del ojo derecho. Oftalmología anotó parálisis del recto lateral y lo mandó al
  especialista de estrabismo. El 13-08 (p. 4, 8, 11 y 15), oftalmología: parálisis
  del VI par derecho con endotropia y 5 U de toxina en el recto medio derecho.
- **Lo que no cuadra en la historia:**
  - el 13-08 la causa externa dice «enfermedad general», no accidente de tránsito;
  - el diagnóstico H50.1 (estrabismo concomitante divergente) no corresponde a
    una endotropia por parálisis del VI par (H49.2);
  - la hoja quirúrgica está tres veces: la 66 se anuló porque traía unos
    tornillos que, según la nota del folio 69, no corresponden a ese
    procedimiento; la 70 todavía los trae y la 71 está limpia;
  - se aplicaron 5 U y se cobró el frasco de 100 UI;
  - el monitoreo del electrodo no aparece en las 18 páginas.

#### PENDIENTE
- **MUNDIAL, lo decide Yesid con el médico auditor (es clínico):** si se defiende
  con la cadena accidente → parálisis del VI par → toxina, y qué se hace con el
  electrodo de $ 2.400.
- **PROTEGER, lo decide Yesid (es plata):** con qué tarifa le cobra el HUS a una
  EPS sin contrato. Comprobado: los $ 1.216.300 del día son el SOAT 38625
  (cuidado intermedio en la unidad de quemados, 100,44 UVB × $ 12.110), y los 3
  renglones son del centro de costo de quemados. El 106M02 a $ 1.553.800 no está
  en el catálogo del motor: Yesid lo busca en el ZIP de la Resolución 124 de 2026.
  El texto fijo que el motor tenía para esta glosa decía cosas falsas; se arregló
  en `bitacora/2026-11-24_0843_…` (P-247).
- **SURA (la 2):** falta el «Refinar» del concepto 1, la decisión de la VDRL y
  radicar a más tardar el 27-11.
- **Las de muchos renglones (4, 5, 11, 12, 14 y 15):** no se les da «Analizar
  todos» hasta saber cuánto tarda un análisis y decidir cómo se hacen sin repetir
  la misma glosa cientos de veces.

#### LO QUE SIGUE
- Yesid corre `tools\autodeploy_motor_local.cmd YA`, para que entre el control de
  calidad del PR #1261, y abre la HUS0000574344 en la Bandeja.
- Con lo que tarden los 3 análisis de PROTEGER, decir cuánto tardaría cada una de
  las grandes antes de lanzarla.
