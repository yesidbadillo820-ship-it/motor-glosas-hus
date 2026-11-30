### P-267: las copias viejas de la caja de conceptos se ocultan sin volver a analizar (30-11) (Claude Code)

Yesid corrió el contador en el PC el 30-11-2026 a las 07:59, sesión normal. Encontró 224
copias viejas de la caja de conceptos ($ 266.408.751, en 29 facturas) que se cuentan
aparte de su glosa del libro:
- 168 dicen «Se oculta» ($ 158.955.515);
- 42 son gemelas ($ 44.498.310);
- las otras 14 son de las demás clases.

La lista quedó en `C:\Users\cartera\Documents\COPIAS_DE_LA_CAJA_DE_CONCEPTOS_30112026_0759.xlsx`.
A la pregunta de P-267 («¿Qué hago con ellas?»), escogió «Ocultar las 168
(Recomendado)». Quedó en el registro como PN-89. Va en la rama
`opencode/p267-ocultar-copias`.

- **La misma herramienta del contador ahora también las oculta**, con tres opciones,
  como la de PN-62:
  - `--piloto`: oculta las copias de un solo concepto y dice qué factura mirar;
  - `--arreglar`: las oculta todas;
  - `--deshacer`: lo devuelve todo como estaba.

  Sin opciones sigue igual que antes: solo cuenta y deja la lista en Excel. Ahora dice
  también cuántas se pueden ocultar, y la lista trae una columna nueva, «CONCEPTO QUE
  CONTESTA».
- **Qué le pasa a cada copia que se oculta.**
  - Queda enlazada a su concepto y «duplicada oculta». No se borra.
  - Si el concepto no tenía respuesta, recibe la de la copia más reciente que tenga
    escrito, con quién la hizo y cuándo. Si ya tenía una, no se pisa.
  - Cada cambio queda en «Auditoría», a nombre de
    `herramienta:copias_de_la_caja_de_conceptos`.
  - No se toca la glosa del libro, ni la plata, ni la factura, ni las fechas.
  - Las 42 gemelas y las otras 14 se quedan a la vista hasta que se analice su
    concepto, como hoy.
- **Lo que no se adivina (lo propuso Claude; falta que Yesid lo confirme).**
  - Solo se oculta una copia cuyo concepto es el único de su factura con su código,
    su vuelta y su valor. Es lo que decía P-267: «y un solo concepto así».
  - Si una factura tiene dos glosas del libro con un concepto así, no se sabe de cuál
    es la copia, y se queda a la vista. La herramienta dice cuántas son. Puede que de
    las 168 se oculten menos; el número exacto sale en el PC.
  - El piloto escoge un concepto que recibe una respuesta. Así se miran las dos cosas
    en la pantalla: que la copia ya no sale en la Bandeja, y que el concepto sale con
    su ✓ en «Analizar glosa».
  - `--deshacer` no devuelve una copia que alguien trabajó después, por ejemplo si se
    volvió a analizar su concepto. Esa ya es la respuesta del concepto. Tampoco suelta
    un escrito del concepto que alguien cambió.
- **Se vuelve a mirar todo justo antes de escribir.** No se toca:
  - la copia que mientras tanto se radicó, se cerró o quedó enlazada;
  - el concepto cuya glosa del libro se cerró.
- **Pruebas:** 19 nuevas, con la factura inventada del contador y otra más. Las 10 del
  contador siguen pasando, también la que comprueba que su archivo de reglas no escribe
  nada: lo que escribe va en otro archivo.
- **Batería completa VERDE** sobre `50623e81` (todo el código de este cambio): 34.396
  pasaron y 59 se saltaron, en 16 min 36 s. Las comprobaciones de GitHub fallaron en
  segundos porque la cuenta no tiene minutos de Actions («recent account payments have
  failed»), como en los PR anteriores: no es de este cambio.
- **La batería del #1312** (lo de la FAMISANAR 576192, fusionado hoy a las 07:56) había
  salido VERDE sobre `b5d77897` el 28-11 a las 21:40: 34.359 pasaron y 59 se saltaron,
  en 17 min 3 s. La descripción del PR quedó diciendo «todavía está corriendo», y el
  resultado no estaba anotado en ninguna bitácora.
- **En el PC, el mismo día.** Yesid fusionó el #1313 a las 09:09 y corrió la herramienta
  en sesión normal. Las cifras son las que imprimió la herramienta:
  - **Piloto (09:11).** Ocultó la GL-9528 ($ 391.700), del concepto 114864 (SO0301) de
    la glosa del libro GL-5834, factura HUS0000412949. Su respuesta pasó al concepto.
    Las copias a la vista bajaron de 224 ($ 266.408.751, en 29 facturas) a 223
    ($ 266.017.051, en 28). Las 168 «Se oculta» tenían su concepto claro, de 84
    conceptos: ninguna quedó por fuera por tener dos conceptos así.
  - **Arreglar (09:16).** Ocultó las otras 167 ($ 158.563.815), de 83 conceptos, y a 65
    de esos conceptos les pasó su respuesta.
  - **En total:** 168 copias ($ 158.955.515) de 84 conceptos dejaron de contarse
    aparte, y 66 respuestas pasaron a su concepto.
  - **Quedan a la vista 56 ($ 107.453.236) en 15 facturas**, como decidió Yesid:
    - 42 gemelas ($ 44.498.310);
    - 5 sin un concepto de su valor ($ 55.986.100);
    - 1 de la otra vuelta ($ 0);
    - 5 sin un concepto de su código ($ 0);
    - 3 con la glosa del libro cerrada ($ 6.968.826).
  - Las listas en Excel quedaron en Documentos:
    `COPIAS_DE_LA_CAJA_DE_CONCEPTOS_30112026_0911.xlsx` (antes del piloto) y
    `…_0916.xlsx` (antes de arreglar).
  - En el chat no quedó dicho cómo se vio el piloto en la pantalla (el ✓ del concepto y
    la copia fuera de la Bandeja). Lo comprobado son las cifras de la herramienta.

#### PENDIENTE
- **Mirar en la pantalla una factura arreglada**, por ejemplo la HUS0000412949: el
  concepto SO0301 debe salir con su ✓ en «Analizar glosa», y la factura una sola vez en
  la Bandeja. Si algo se ve mal, `--deshacer` lo devuelve todo.
- **Las 56 que quedan siguen contando aparte.** Las que más pesan son las 5 sin un
  concepto de su valor ($ 55.986.100): el motor solo las ocultaría si se vuelve a
  analizar con el mismo texto. *Lo propuso Claude:* que Cartera las mire a mano en la
  lista de Excel (columna «QUE LE PASA»). Lo decide Yesid.
- **Lo confirma Yesid (PN-89, lo propuso Claude):**
  - que la copia que podría ser de dos conceptos se quede a la vista;
  - cómo escoge el piloto;
  - los dos frenos de `--deshacer`.
- Lo que esperaba a Yesid sigue igual: P-266, P-268, P-269, P-261 a P-264, G-62, los dos
  estados viejos de éxito y el singular del texto del correo.
- **Cambiar la clave de Horus** y **borrar del `.env` del PC el renglón
  `GLOSAS_CORREO_CLAVE=`**. Los dos los hace Yesid: aquí las claves no se leen.

#### LO QUE SIGUE
- De P-267 no queda nada por correr en el PC: el #1313 se fusionó y el piloto y el
  arreglo ya se hicieron (arriba). Si algo se ve mal en la pantalla:
  `venv\Scripts\python.exe tools\copias_de_la_caja_de_conceptos.py --deshacer`, desde
  `C:\motor-glosas\repo`, en sesión normal.

#### CHANGELOG
- `app/services/copias_de_la_caja_de_conceptos.py` (sigue solo leyendo):
  - `Copia.concepto`: el concepto que contesta cada copia que se oculta. Va solo si es
    el único de su factura con su código, su vuelta y su valor;
  - `_clase` lo devuelve; las clases y las cuentas no cambian.
- `app/services/ocultar_copias_de_la_caja.py` (nuevo):
  - `ocultar(db, quien, solo_uno)`, `deshacer(db, quien)` y `cuentas(diag)`;
  - las notas `COPIA_DE_LA_CAJA_EN_SU_CONCEPTO` y `…_DESHECHA`;
  - `_trabajadas_despues`: lo que tiene una nota de otra acción más nueva no se devuelve.
    Mira las notas con las dos tablas de la glosa, «glosas» e «historial»;
- `tools/copias_de_la_caja_de_conceptos.py`:
  - `--piloto`, `--arreglar` y `--deshacer` (una opción a la vez);
  - la cuenta de lo que se puede ocultar;
  - la columna «CONCEPTO QUE CONTESTA» en la lista.
- `tests/test_services/test_ocultar_copias_de_la_caja.py` (nuevo, 19 pruebas). Usa el
  caso de `test_copias_de_la_caja_de_conceptos.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-89, y P-267 resuelta. `PROYECTO.md`: al día.
