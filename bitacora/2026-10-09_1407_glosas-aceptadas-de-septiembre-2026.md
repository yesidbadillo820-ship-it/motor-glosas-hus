### Glosas aceptadas de SEPTIEMBRE 2026 (09-10)

Se diligenció el consolidado «GLOSAS ACEPTADAS MES SEPT 2026» con la
circularización de glosas 2026, con la misma herramienta de cada mes
(`tools/completar_tramite_glosas_aceptadas.py` o el bot de doble clic
`tools/GLOSAS ACEPTADAS.bat`).

- **85 de 85 filas de acta** quedaron con respuesta, y **79 con gestor**
  (las 6 del acta 800 no tienen, ver PENDIENTE). Las 196 de trámite no se
  tocaron.
- **Corrección a mano en el Excel entregado (filas 205, 206 y 222):** el
  concepto del acta traía dos párrafos, uno «ESE HUS ACEPTA» por lo que
  acreditó la nota y otro «ESE HUS RATIFICA» por plata que no se acreditó
  ($704.700, $84.800 y $2.099.900). Por la regla de siempre del auditor
  («que solo vaya lo que se acepta»), se quitó el párrafo RATIFICA. La
  herramienta todavía no lo hace sola (ver LO QUE SIGUE).
- Un revisor aparte recalculó las 85 respuestas sin usar la herramienta y
  **coinciden letra por letra**. El archivo se comparó celda por celda contra
  el original: solo cambiaron la respuesta, el gestor y la novedad.
- Entregado por chat: «GLOSAS ACEPTADAS MES SEPT 2026 - DILIGENCIADO.xlsx» y
  «… - REVISAR.csv».

**Arreglos a la herramienta (PR #940, ya fusionado):**
- Este mes la columna de la observación vino como «OBSREV NOTA», con las
  letras cambiadas, y la herramienta se detenía. Ya la reconoce.
- El acta 869 trae el valor aceptado escrito como fórmula (`=E9917`) y se
  leía como $9.917 en vez de $293.792. Ahora se lee el resultado que muestra
  Excel.
- **40 notas del Departamento de Santander** (vigencia anterior) acreditan
  menos que el acta. La propia nota dice «SE ACREDITA $X LA DIFERENCIA ESTÁ
  APLICADA COMO SANEAMIENTO», y la novedad ahora lo explica así.
- Dos falsas alarmas del acta 867 ya no salen: eran varias partidas que
  suman exacto, y una cifra que venía de una nota anterior.
- El control de calidad local salió en **VERDE** (17.298 pruebas). El CI de
  GitHub no corrió por el bloqueo de facturación de la cuenta.

#### PENDIENTE
- **HUS0000420099: posible nota crédito doble.** La misma glosa CL0301 por
  $79.407 aparece aceptada en el **acta 709** (28-01-2026, gestor Yesid
  Pérez, «aceptado en glosa inicial») y otra vez en el **acta 869**
  (09-09-2026). Septiembre le hace nota por la 869. Hay que confirmar si por
  la 709 ya se había hecho nota.
- **Acta 800 (COMFAORIENTE) no está en CONCILIACIONES REALIZADAS:** 6 filas
  quedan sin gestor. Hay que registrarla o decir quién fue el gestor.
- **Fechas que no coinciden con la circularización** (no se cambiaron):
  - HUS0000399927, acta 800: la fila dice 26/05 y la circularización 01/06;
  - HUS0000515820, acta 873: la fila dice 25/09 y la circularización 28/09.
- **Acta 869, HUS0000486894:** el texto del acta dice «LA ESE HUS LEVANTA
  GLOSA TOTAL» en tres renglones que sí tienen valor aceptado (la plata
  cuadra: $391.180). Esa redacción pasa tal cual a la respuesta, así que
  conviene corregirla en la circularización.
- **Acta 846, errores de digitación del texto:**
  - HUS0000296441: el texto dice $2.236.600 y el valor es $2.238.600;
  - HUS0000297063: el texto dice $1.085.925 y el valor es $1.085.926.
- **Acta 866:** no tiene fecha de firma en la circularización.
- **HUS0000515820 (acta 873):** con la fecha de la circularización (28/09,
  confirmada también en CONCILIACIONES REALIZADAS), la nota crédito (25/09)
  habría salido tres días antes de firmarse el acta. Además el NIT de esa
  acta en CONCILIACIONES REALIZADAS tiene un dígito de menos (86066942 en
  vez de 860066942).
- **Código de glosa distinto entre el consolidado y la circularización:**
  - fila 244, HUS0000408895: SO3405 frente a SO0801;
  - fila 276, HUS0000515820: TA0801 frente a TA0201.
  En las dos la plata cuadra.
- **HUS0000310822 (acta 816):** el desglose del texto suma $110.922, no los
  $105.922 que anuncia ($5.000). El total del renglón sí cuadra.
- **Filas 260 y 278:** la respuesta dice «ESE HUS NO ACEPTA» en una parte del
  mismo párrafo donde después acepta. Es fiel al acta y la plata cuadra, pero
  se lee raro en una nota crédito.

#### LO QUE SIGUE
Mejoras de la herramienta que encontró la revisión independiente (el Excel
de septiembre ya salió corregido a mano en lo visual):
- que al insertar la columna del gestor corran también los anchos de las
  columnas;
- que la novedad redondee los centavos de la nota en vez de cortarlos. En
  2 notas el texto sale con $1 de diferencia (HUS0000113783 y
  HUS0000118623); en otras 5, que terminan en ,50, los 50 centavos no se
  pueden evitar con pesos enteros;
- que quite sola el párrafo «ESE HUS RATIFICA» cuando viene separado del de
  «ACEPTA» en el mismo concepto (hoy se hizo a mano en 3 filas);
- que una fila de TRÁMITE con la respuesta vacía no se trabaje nunca. Hoy
  entraría y tomaría el número de trámite como si fuera un acta. En
  septiembre no pasó;
- que el chequeo de las cifras que siguen a «ACEPTA» no salte de renglón
  ni cuente «NO ACEPTA». Hoy calla un aviso en el acta 874 (HUS0000494437),
  que puede llegar en octubre;
- que la consola diga la columna real de las novedades (decía Z y quedó en
  AA por la columna del gestor);
- que el «sin gestor» y las fechas que no cuadran se vean también en el
  Excel, no solo en el CSV;
- que se avise sola una glosa con el mismo código y el mismo valor aceptada
  en dos actas, como la HUS0000420099.

#### CHANGELOG
- `tools/completar_tramite_glosas_aceptadas.py`:
  - alias `OBSREV NOTA` / `OBSERV NOTA`;
  - `valor_calculado()` y doble lectura (normal + `data_only`) en
    `cargar_general` y en el VLR NOTA / número de acta del consolidado;
  - `acreditado_por_saneamiento()`;
  - `cifras_aceptadas()` en el chequeo de redacción;
  - avisos de fecha distinta y de acta sin gestor en el reporte.
- `tests/test_tools/test_completar_tramite_glosas_aceptadas.py`: 12 pruebas
  nuevas, con casos reales de septiembre.
- Guía `tools/GLOSAS_ACEPTADAS_COMO_USAR.md` y tabla de estado de
  `docs/HANDOVER_TRAMITE_GLOSAS_ACEPTADAS.md` al día.
