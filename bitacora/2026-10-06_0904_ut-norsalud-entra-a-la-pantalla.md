### UT NORSALUD (PPL) entra a la pantalla de Objeciones DGH (01-10, guardado el 06-10)

**El 01-10 Yesid pidió armar el archivo de objeciones de la Unión Temporal
NORSALUD (PPL)**, que la pantalla no conocía. Se hizo el bot, se entregaron
los dos archivos (`OBJECIONES_NORSALUD_01102026.xlsx` y
`CRUCE_NORSALUD_01102026.xlsx`) y **NORSALUD quedó como la entidad 12 del
botón «Objeciones DGH»**.

**Lo particular de NORSALUD:** no manda el servicio en ninguna columna. Va
escondido dentro del texto del motivo, junto con la tarifa SOAT que la UT
reconoce. El bot busca el renglón del DGH en este orden:

1. **La resta de la UT:** facturado − reconocido = glosa. Si da un solo
   renglón de la factura, es ése.
2. **El nombre** que trae el motivo, contra los servicios de esa factura.
3. **La factura tiene un solo servicio:** no hay otro.
4. Si nada de lo anterior alcanza, se completa con un servicio **de esa misma
   factura** y queda marcado en REVISAR (la regla 3: ninguna celda vacía).

**El lote del 01-10:** 170 renglones, **$20.967.419**, los 170 con código de
servicio (todos tal cual existen en el DGH), 152 ALTA, 5 MEDIA y 13 BAJA, y
**16 en REVISAR**. La pantalla y la consola dieron el mismo archivo.

**Un tropiezo que hay que dejar anotado:** el código se había quedado sin
guardar en GitHub y **se perdió cuando el contenedor se reinició**, entre el
01-10 y el 06-10.
Los Excel entregados no se perdieron: los tiene Yesid. Se rehízo el 06-10
reaplicando, uno por uno, los pasos que quedaron registrados en la sesión.
Pasaron todas las comprobaciones de esos pasos y sus 26 pruebas. Lo que ya no
se pudo hacer es volver a correrlo contra el lote real, porque esos archivos
tampoco quedaron en el contenedor. La próxima vez que llegue un lote de
NORSALUD, ése es el caso real que lo confirma.

#### PENDIENTE

- **Decisión de Yesid — `S05801`:** en la HUS0000505307 ($4.517.520) la UT
  escribió el código de glosa con un **cero** (`S05801`) donde va la letra O
  (`SO5801`). Se dejó tal cual lo mandó la UT. Hay que decir si se corrige.
- **Valores que no cuadran en el archivo de la UT** (el bot respetó la columna
  de valor, como manda la regla 5):
  - HUS0000505142: la columna dice **$355.100** y el texto del motivo
    **$186.700**.
  - HUS0000508910: la columna dice **$94.400** y el texto **$94.900** (la
    columna es la correcta).
  - HUS0000505021: no cuadra con la resta facturado − reconocido.
- **Renglones que glosan varios servicios en uno solo** (HUS0000505128,
  HUS0000505307, HUS0000505142 y las audiometrías): una sola celda de
  servicio no los representa. Puede que haya que pedirle a la UT que los
  separe.

#### LO QUE SIGUE

- Con el próximo lote de NORSALUD, comprobar que el bot rehecho da el mismo
  resultado sobre datos reales.

#### CHANGELOG

- **`tools/organizar_objeciones_norsalud.py`** (nuevo). `leer_norsalud()`
  (alias de columnas FACTURA / COD. GLOSA / VALOR GLOSA / MOTIVO DE LA
  GLOSA), `servicio_del_motivo()`, `tarifa_reconocida()`,
  `valor_del_texto()` (los dos sobre `_dinero.a_entero`), y
  `renglon_por_la_resta()`, que devuelve un renglón solo si es el único que
  cumple valor − reconocido = glosa. `construir_filas(..., completar=True)`
  sigue el orden de arriba. Los caminos deterministas (resta, único servicio)
  van como motivo con confianza ALTA y sin aviso. Avisos: `AVISO_VARIOS`,
  `AVISO_CUBRE_VARIOS` (la glosa vale más que el renglón escogido) y
  `AVISO_COMPLETADO`. `avisos_del_lote()` marca un código de glosa inválido y
  la diferencia entre el valor del texto y el de la columna. Opción de consola
  `--dejar-vacias`.
- **`app/services/objeciones_dgh_service.py`**: entidad `norsalud`, antes de
  `capital`. Con sus señas, el archivo de NORSALUD saca 4 puntos contra 2 de
  las demás, y no se queda con el de ninguna otra entidad: se comprobó contra
  los de CAJACOPI, CAPITAL, SALUD TOTAL, MUTUAL, Dispensario, SANITAS y
  FAMISANAR. Se agregan también el armador `_filas_norsalud` y `norsalud` en
  la rama de `escribir_objeciones`.
- **`static/index.html`**: la ayuda del botón nombra a UT NORSALUD.
- **`tests/test_tools/test_organizar_objeciones_norsalud.py`**: 26 pruebas.
