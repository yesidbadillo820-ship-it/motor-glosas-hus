### MUTUAL 24-sep: el archivo salía $357.700 corto porque se tragaba una glosa médica (06-10)

**Lo que vio Yesid:** pasó el lote de MUTUAL del 24 de septiembre por el
botón «Objeciones DGH», y el Excel que bajó no daba lo mismo que el archivo de
MUTUAL.

| | Renglones | Total |
|---|---:|---:|
| Archivo de MUTUAL | 118 | **$29.517.105** |
| Lo que bajó de la pantalla | 117 | $29.159.405 |

**Faltaba un renglón:** HUS0000553650 · estancia **10A004** · **CL0101** ·
**$357.700**. Es la glosa médica del 19/02, por inoportunidad quirúrgica (la
enfermería aplicó enoxaparina sin orden y se rompió el ayuno, y se canceló la
cirugía).

**Por qué se perdió.** El bot de MUTUAL tiene una regla de «doble glosa» que
nació del lote del 7-sep. Ese día MUTUAL listaba el mismo servicio bajo dos
conceptos de contrato (TA0201 y TA0601, o TA2901 y FA1305) y en su total lo
contaba una sola vez, así que el bot deja un renglón con el valor mayor. La
regla estaba escrita para tragarse **también** una glosa médica, pero eso
solo lo suponía una prueba armada a mano, nunca un caso real. El 24-sep la
estancia venía por tarifa (TA2901 $5.226.291) y por la CL0101, y el bot se
quedó solo con la de tarifa.

**Lo que se arregló:**

- **Una glosa médica (CL) nunca se junta con otra.** Siempre va en su propio
  renglón. Es otra objeción: la pone el auditor médico, MUTUAL la cuenta
  aparte y en DGH hay que poder contestarla por separado.
- Las dobles glosas de contrato se siguen juntando como el 7-sep.
- **Ya no pasa en silencio:** cuando el bot junta una doble glosa, la
  pantalla lo dice en **una línea del lote**: cuánto suman los renglones de
  MUTUAL, cuánto el archivo, la diferencia y qué servicios se juntaron. Esta
  vez la diferencia la tuvo que encontrar Yesid sumando a mano. (La primera
  versión, la del PR #876, lo ponía renglón por renglón en REVISAR. La
  revisión de la tarde lo corrigió, ver abajo.)

**El archivo corregido se entregó el mismo día y quedó comprobado contra el de
MUTUAL:**

- 118 renglones, cada uno igual a su renglón de MUTUAL (factura, código y
  valor) y en el mismo orden. Total **$29.517.105**.
- Ningún servicio vacío: la CL0101 lleva **10A004**, sacado del DGH.
- CTNCENCOS vacía y factura mixta (CROTIPOBJ 2).
- Confianza: 112 ALTA, 5 MEDIA, 1 BAJA y ninguna sin cruce.

En REVISAR quedan las mismas 3 que ya mostraba la pantalla: vancomicina,
vitamina D3 y lactato.

**La revisión de la tarde (06-10).** Antes de darlo por bueno, el arreglo se
puso a prueba con 13 revisores independientes: tres trataron de romperlo y
diez revisaron los bots de las demás entidades. En el lote real el arreglo
resistió. La verificación completa salió **VERDE** (15.873 pruebas). Pero
encontraron dos fallas en lo que se había agregado ese día:

1. **El aviso por renglón decía una cifra falsa.** Cada renglón decía «el
   archivo queda $X por debajo», con X igual a solo lo de ese renglón. En un
   lote como el del 7-sep, con 34 dobles glosas, habría 34 cifras distintas y
   ninguna sería la diferencia real. Además habría llenado REVISAR con 34
   avisos que tapan las dudas de cruce de verdad. **Se cambió por una sola
   línea del lote**, con la diferencia exacta.
2. **La pantalla de Objeciones DGH no mostraba ningún aviso del lote.** El
   servidor ya los calculaba: «servicio glosado por más de lo facturado»,
   «el DGH no recibe más de N facturas por archivo» y avisos del export del
   DGH. Pero la página nunca los pintaba. Por eso el exceso de $235.900 de
   CAJACOPI (10-09) solo se supo por el chat. **Ahora salen en la tarjeta del
   resultado**, debajo de las reglas verificadas.

Comprobado con el lote real: el archivo sale idéntico al que se entregó, y
sin aviso de doble glosa, porque en este lote no se juntó nada.

#### PENDIENTE

- **Para la respuesta a MUTUAL (no cambia el archivo):**
  - La TA2901 de la estancia no sale exacta. (357.700 − 86.711) × 19 días da
    **$5.148.791**, y MUTUAL glosó **$5.226.291**: **$77.500 de más**.
  - El día 19/02 queda cobrado dos veces: entero en la CL0101 y su diferencia
    de tarifa dentro de la TA2901.
  - La observación de la CL0101 viene cortada en el propio archivo de MUTUAL
    (termina en «…ESTANCIA HOSPITALARIA,»).
- **El lote de MUTUAL del 8-sep** trae el mismo formato de cinco columnas. Si
  tenía un caso así, también salió corto. Sin ese archivo no se puede
  comprobar; con él, se revisa en minutos.
- **La regla 3 (ninguna celda vacía) sigue sin ponerse en el bot de MUTUAL.**
  Este lote no la necesitó, porque no hubo ninguna celda vacía, así que no
  hubo un caso real con qué probarla.

- **Lo que encontraron los revisores en los demás bots (decisión de Yesid si
  se arregla; nada de esto se vio en un lote real, todo es con archivos
  armados a propósito):**
  - **Ningún bot compara el total del archivo con el de la entidad.** El
    total de la pantalla es la suma de lo que salió, así que un renglón
    perdido nunca se nota. Es lo que dejó pasar lo de hoy.
  - En CAPITAL, CAJACOPI, SANITAS, VCO y Dispensario, un renglón con la celda
    de FACTURA vacía (o combinada con la de arriba) **se salta sin avisar**,
    aunque traiga código y valor.
  - Un renglón «TOTAL» al pie del archivo **entra como una objeción más** y
    duplica el total (todas las entidades de Excel).
  - Solo se lee la hoja activa del Excel; si la glosa está en otra pestaña,
    se pierde sin aviso.
  - **MUTUAL:** las glosas del auditor médico de MUTUAL (las que empiezan con
    «*GCM») no siempre son CL. En este lote hay 6 con código FA o TA (FA5801,
    FA0801, TA0701). Si una de esas cae sobre un servicio que también tiene
    glosa de contrato, el bot todavía las junta. Hay que decidir si una
    «*GCM» tampoco se junta nunca.
  - **EMSSANAR:** su fusión sí absorbe la CL, y así lo respalda su lote real
    (HUS0000515948, cuadrado contra el total del PDF). Pero la pantalla no
    muestra el «NO CUADRA» que sí dice la consola, y si se suben dos PDF de
    la misma factura, el segundo se descarta sin aviso.
  - **Dispensario (Excel):** un valor numérico con decimales se lee diez
    veces más grande (29159,4 → 291.594).
  - Los documentos del plan (`docs/CONTRATO_CONSTRUCCION_SINAC_OS.md`,
    MOT-12) piden llevar la doble glosa al núcleo como regla de todas las
    entidades, con la CL absorbida. El caso de MUTUAL 24-09 dice que no es
    igual en todas. La prueba `TestLaGlosaMedicaNoSeJunta` lo cuida si
    alguien lo construye así.

#### LO QUE SIGUE

- Que Yesid suba a DGH el archivo corregido
  (`OBJECIONES_MUTUAL_24092026.xlsx`, 118 renglones, $29.517.105).

#### CHANGELOG

- **`tools/organizar_objeciones_mutual.py`**:
  - `fusionar_dobles_glosas()` deja por fuera de la fusión todo renglón cuyo
    código empiece por `CL` (`GRUPO_CLINICO`). La fusión solo agrupa los no-CL
    por (factura, servicio, cantidad), con la lógica de siempre: valor mayor,
    y si el código se repite no fusiona.
  - (PR #876) `aviso_doble_glosa()` ponía el aviso en la traza de cada
    renglón que absorbía. **Retirado en la revisión de la tarde**, y en su
    lugar va `resumen_dobles_glosas(objeciones)`: una línea por lote con la
    suma bruta, la neta, la diferencia y hasta `MAX_JUNTADAS_EN_AVISO` (8)
    servicios juntados. Usa `_dinero.a_texto`.
  - Se actualizó el docstring del módulo.
- **`tests/test_tools/test_organizar_objeciones_mutual.py`**: sale
  `test_una_glosa_clinica_absorbida_deja_la_factura_mixta`, que era
  sintético y decía lo contrario del caso real. Entran
  `TestLaGlosaMedicaNoSeJunta` (el caso real del 24-sep, una CL junto a una
  doble administrativa y dos CL del mismo servicio) y
  `TestLaDobleGlosaSeVeEnRevisar`. 49 pruebas.
- **`app/services/objeciones_dgh_service.py`**: los 12 armadores reciben la
  lista `avisos` del lote (antes no tenían por dónde avisar).
  `_filas_mutual` agrega ahí `resumen_dobles_glosas()`.
- **`static/index.html`** (`objPintar`): pinta `d.avisos`, escapados con
  `objEsc`, en la tarjeta del resultado. El API los devolvía desde siempre
  (`ObjecionesOut.avisos`) y la página no los mostraba.
- Pruebas: `TestElResumenDeDoblesGlosas` (reemplaza a
  `TestLaDobleGlosaSeVeEnRevisar`), dos de servicio
  (`test_mutual_no_cuenta_dos_veces_la_misma_glosa` ahora exige el aviso, y
  `test_mutual_la_glosa_medica_no_se_junta`) y
  `tests/test_frontend/test_objeciones_muestra_los_avisos_del_lote.py`.
