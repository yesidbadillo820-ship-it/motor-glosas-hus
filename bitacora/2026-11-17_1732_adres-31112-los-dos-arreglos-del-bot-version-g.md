### ADRES 31112: los dos arreglos del bot, versión G (17-11)

**Lo que pidió Yesid el 17-11-2026.** Después de la corrida completa, que dejó
35 completas y la HUS462496 otra vez pendiente: «haga los dos arreglos del bot
de una vez».

**Lo que mostró esa corrida.**
- **HUS462496 volvió a quedar pendiente.** Su nota crédito de lo aceptado
  (N° 277294, $401.300) ya estaba dentro del folio publicado. Esa nota nombra
  la HUS462496 y, dentro del texto de la respuesta a una glosa, la HUS464255. El
  bot frenaba toda nota del folio que nombrara otra factura del paquete.
- **Lo ya publicado se armaba otra vez.** La HUS464163 se armó y se volvió a
  publicar, con las mismas páginas (73 + 5), y su archivo anterior pasó a la
  carpeta de lo anterior. La HUS462678, la HUS465452 y la HUS468782 se armaron de
  nuevo en la carpeta de resultados, y en el servidor dijeron «ya estaba en». Con
  `--solo` de otra factura, salían «listas para armar». La causa:
  la nota del folio sale del folio que está en la carpeta, y ese, ya publicado,
  es el que dejó el mismo bot. La corrida siguiente lo veía «cambiado».

**Lo que se hizo** (`tools/expedientes_adres.py`, versión `17-11-2026-G`).
Primero se escribieron 5 pruebas con los casos de verdad, y las 5 fallaban:
1. **La nota del folio se mira hoja por hoja.** La hoja que nombra otra factura
   del paquete y no esta frena, y el motivo dice qué hoja (así era la hoja 18
   de la HUS462678, de la HUS465872). La que nombra esta factura y además otra
   entra con aviso: es un documento de esta que menciona la otra.
2. **El folio que armó el bot se reconoce** aunque alguna hoja no salga igual en
   el dibujo de control, si es la misma pieza por pieza: la misma comprobación
   del armado.
3. **Lo que se copia tal cual y ya está igual en resultados está al día**,
   aunque la vez anterior se hubiera armado de otra forma. Se anota con el plan
   de hoy, para que la próxima vez esté al día de una.

Pruebas del bot: de 189 a 194. Verificación completa: se anota en el PR.

#### PENDIENTE

- **Correr la versión G en el PC** con el comando completo. La HUS462496 debe
  quedar completa (con aviso de que su nota menciona la HUS464255). Las demás,
  «ya estaba armada» y «ya estaba en». En la corrida siguiente, todas «ya
  estaba armada».
- **HUS461890**: su representación gráfica buena, del sistema de facturación.

#### LO QUE SIGUE

1. Yesid fusiona el PR, actualiza el PC y corre el comando completo.
2. Con la representación gráfica buena de la HUS461890, la misma corrida la
   deja completa: 37 de 37.

#### CHANGELOG

- `tools/expedientes_adres.py` (`VERSION = "17-11-2026-G"`):
  - `planear_factura()`: la nota del folio del gestor, hoja por hoja (`ajenas`
    frena con el número de hoja; `mencionadas` avisa y entra);
  - `_es_el_que_armo_el_bot()`: el folio del bot, reconocido también pieza por
    pieza (usa `las_mismas_por_contenido()`);
  - `_al_dia()`: lo que se copia tal cual y ya está igual en resultados está al
    día; `asentar()` lo usa y vuelve a anotar el plan.
- `tests/test_tools/test_expedientes_adres.py`: `TestLoQuePasoAlCorrerOtraVez`
  (5 pruebas); de 189 a 194.
- `tools/README_expedientes_adres.md` y `docs/DECISIONES_DEL_AUDITOR.md` (AD-24).
