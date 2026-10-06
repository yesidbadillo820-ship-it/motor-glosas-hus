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
- **Ya no pasa en silencio:** cuando el bot junta una doble glosa, el renglón
  sale en «Para revisar» (y en la hoja REVISAR) diciendo con qué se juntó y
  cuánto baja el total. Esta vez la diferencia la tuvo que encontrar Yesid
  sumando a mano.

**El archivo corregido se entregó el mismo día y quedó comprobado contra el de
MUTUAL:**

- 118 renglones, cada uno igual a su renglón de MUTUAL (factura, código y
  valor) y en el mismo orden. Total **$29.517.105**.
- Ningún servicio vacío: la CL0101 lleva **10A004**, sacado del DGH.
- CTNCENCOS vacía y factura mixta (CROTIPOBJ 2).
- Confianza: 112 ALTA, 5 MEDIA, 1 BAJA y ninguna sin cruce.

En REVISAR quedan las mismas 3 que ya mostraba la pantalla: vancomicina,
vitamina D3 y lactato.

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

#### LO QUE SIGUE

- Que Yesid suba a DGH el archivo corregido
  (`OBJECIONES_MUTUAL_24092026.xlsx`, 118 renglones, $29.517.105).

#### CHANGELOG

- **`tools/organizar_objeciones_mutual.py`**:
  - `fusionar_dobles_glosas()` deja por fuera de la fusión todo renglón cuyo
    código empiece por `CL` (`GRUPO_CLINICO`). La fusión solo agrupa los no-CL
    por (factura, servicio, cantidad), con la lógica de siempre: valor mayor,
    y si el código se repite no fusiona.
  - `aviso_doble_glosa()` (nuevo, usa `_dinero.a_texto`) le pone al renglón
    que absorbe, en su traza, el aviso con lo juntado y lo que baja el total.
    Por la regla que ya existía (`aviso` → REVISAR), eso lo lleva a la hoja
    REVISAR y a «Para revisar» de la pantalla.
  - Se actualizó el docstring del módulo.
- **`tests/test_tools/test_organizar_objeciones_mutual.py`**: sale
  `test_una_glosa_clinica_absorbida_deja_la_factura_mixta`, que era
  sintético y decía lo contrario del caso real. Entran
  `TestLaGlosaMedicaNoSeJunta` (el caso real del 24-sep, una CL junto a una
  doble administrativa y dos CL del mismo servicio) y
  `TestLaDobleGlosaSeVeEnRevisar`. 49 pruebas.
