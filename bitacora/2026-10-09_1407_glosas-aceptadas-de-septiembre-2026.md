### Glosas aceptadas de SEPTIEMBRE 2026 (09-10)

Se diligenció el consolidado «GLOSAS ACEPTADAS MES SEPT 2026» con la
circularización de glosas 2026, con la misma herramienta de cada mes
(`tools/completar_tramite_glosas_aceptadas.py` o el bot de doble clic
`tools/GLOSAS ACEPTADAS.bat`).

- **85 de 85 filas de acta** quedaron con respuesta y gestor. Las 196 de
  trámite no se tocaron.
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

#### LO QUE SIGUE
Mejoras de la herramienta que encontró la revisión independiente (el Excel
de septiembre ya salió corregido a mano en lo visual):
- que al insertar la columna del gestor corran también los anchos de las
  columnas;
- que la novedad redondee los centavos de la nota en vez de cortarlos
  (7 notas salían con $1 de diferencia en el texto);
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
