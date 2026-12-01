### El robot de SIAIS deja pantallazos de cada cargue, y la HUS0000577048 quedó entera (01-12)

**La HUS0000577048 (PPL) en SIAIS: 6 de 6.**
- **8:36 a. m.:** el CL0101 de $ 1.315.200, con el robot de antes. Yesid abrió la ventana
  con el libro (📖).
- **10:45 a. m.:** los 4 CL0801. El ensayo, el piloto de 1 ($ 1.034.000) y los otros 3
  ($ 105.602, $ 218.145 y $ 90.728). El robot abrió la ventana solo, con el arreglo del
  libro del PR #1337. SIAIS contestó «La glosa fue respondida» en cada uno.
- **10:51 a. m.:** el CL0101 de $ 2.027.620. Había quedado NO LISTO por el recuadro pegado
  de «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ». Yesid fusionó el #1347, corrió el
  autodespliegue con YA, y el motor lo dejó LISTO. SIAIS devolvió «001» y la tabla de la
  factura quedó vacía.
- El PDF que se adjuntó (`HUS0000577048.pdf`, 11 páginas) dice el radicado limpio, sin
  `_x000D_`. La marca solo sale en la vista del escrito en el motor.

**Lo que faltaba: la evidencia.** Yesid: «pero no me esta sacando pantallazos de evidencia
del cargue me saco fue un cvs». Según G-30, un cargue sin pantallazo queda SIN EVIDENCIA, y
G-59 dice que el motor «radica, toma el pantallazo, marca la respuesta radicada». El robot
de SIAIS no tomaba ninguno.

**Lo que se hizo** en `tools/radicar_ppl_siais.py`:
- **Dos pantallazos por renglón**, en la carpeta de `--salida`
  (`C:\Users\cartera\Documents\PPL SIAIS`):
  - `HUS0000577048_CL0801_1034000_antes.png`: la ventana llena (código, valores,
    observación y PDF), justo antes de «Responder»;
  - `HUS0000577048_CL0801_1034000_cierre.png`: lo que dijo SIAIS al recibirla. El robot
    espera hasta 8 segundos el aviso «La Glosa fue Respondida Exitosamente!» para que
    salga en la foto.
- **El informe (CSV)** trae la columna «pantallazo» con la ruta del de cierre.
- **Al final, el robot cuenta** «con pantallazo de cierre». Si alguno no quedó, dice
  SIN EVIDENCIA.
- **Un pantallazo nunca pisa otro:** si el nombre ya existe, sale con _2, _3.
- **`--pantallazo NOMBRE`:** toma lo que muestra SIAIS ahora en el Chrome del robot, sin
  tocar nada. Es para la evidencia de lo que ya se contestó, por ejemplo «Reporte Glosas
  IPS» con la factura filtrada: `--pantallazo reporte` deja
  `HUS0000577048_reporte_<fecha>.png`.

**Prueba.**
- 7 pruebas nuevas en `tests/test_tools/test_radicar_ppl_siais.py` (40 en total), que
  fallan sin el cambio: el nombre, que no pisa, qué hace si no se pudo tomar, el orden
  dentro de `contestar`, la columna del informe y `--pantallazo` solo con pestañas de
  SIAIS.
- **En un Chromium de verdad**, con una página que muestra el aviso a los 1,2 segundos
  como SIAIS: el robot lo esperó 1,5 segundos y el pantallazo de cierre salió con el
  aviso verde.
- La parte de SIAIS de verdad se ve en el próximo cargue de PPL.

**Fusionado el 01-12 a las 11:26 a. m. (PR #1351).** La revisión completa dio VERDE:
34.792 pruebas, sobre el PR con la rama principal ya juntada. GitHub también salió en
verde.
- **Un ROJO que no era del código.** La revisión del #1347 salió ROJO por 2 pruebas del robot
  de NUEVA EPS. Claude había instalado Playwright en el entorno de la revisión con la
  batería ya corriendo, para probar los pantallazos en un Chromium de verdad. El robot de
  NUEVA EPS se había cargado sin Playwright, y sus pruebas corrieron ya con él.
- **La lección:** no se instala nada en el entorno de la revisión mientras corre. Si hace
  falta, se instala aparte, y la revisión se repite de principio a fin.

**La evidencia de lo ya contestado (11:31 a. m.).** Yesid corrió `--pantallazo reporte` con
«Reporte Glosas IPS» abierto. El robot dijo «Pantallazo: …HUS0000577048_reporte_….png»,
pero la foto mostraba solo renglones de la HUS574847: el reporte trae todas las glosas de
la IPS, sin filtrar. Esa foto no prueba nada, y el robot la dio por buena.
- **Arreglo:** antes de la foto, el robot filtra por la factura las tablas de SIAIS
  (DataTables) y lleva a la pantalla lo primero que la nombra. Es solo la vista: en SIAIS
  no cambia nada, y después quita el filtro.
- **Si la factura no se ve,** el pantallazo lleva `_SIN_LA_FACTURA` en el nombre. El robot
  dice «NO SIRVE COMO EVIDENCIA» y termina con error.
- **Prueba en un Chromium de verdad:**
  - con jQuery y DataTables 1.10 reales, y la factura en la página 4 de la tabla: antes del
    filtro no estaba; con el filtro quedó 1 renglón, el suyo, a la vista; al quitarlo
    volvieron los 100;
  - una factura parecida (HUS5770481), o la factura dentro de un script, no cuentan;
  - «Individual» con la factura escogida (select2) sí cuenta.
- **Lo que no se probó:** cómo filtra el reporte real de SIAIS. Si su tabla se pide al
  servidor, el filtro depende de él. Si no filtra, el robot lo dice.

**El reporte, página por página (12:01 p. m.).** Con el arreglo de arriba, el robot ya
no dio por buena ninguna foto: dos veces marcó `_SIN_LA_FACTURA`. Yesid mandó la página del
reporte guardada (`siais_reporte.html`). Ahí se vio por qué no encontraba la factura:
- con la fecha 16/10/2026 (la de la factura en el trámite de DGH, `FacturaCartera.Fecha`)
  el reporte trae 21 registros de a 10 por página, y la primera página es toda de la
  HUS577320;
- SIAIS pide cada página a su servidor y no atiende el buscador de la tabla;
- la tabla tiene 18 columnas, varias con textos largos en un solo renglón, y la foto solo
  alcanzaba a mostrar las primeras.

**Arreglo:**
- Si el buscador no sirve, el robot pone la tabla de a 100 renglones y la mira página por
  página, hasta 120 páginas. Cada 5 páginas dice por dónde va.
- Para la foto deja a la vista solo las columnas que prueban la respuesta: factura, fecha,
  código de glosa, valor, código de respuesta, aceptado, sustentado y estado. Achica la
  letra (85 %).
- Después deshace solo lo que cambió: la tabla de «Individual», con la que contesta el
  robot, tiene columnas que SIAIS esconde a propósito y que siguen escondidas.
- **Prueba en un Chromium de verdad,** con DataTables real, el buscador apagado, los 18
  títulos del reporte y la factura en la segunda página de a 100: la encontró en 3,3 s. La
  foto salió con las 8 columnas y los 6 renglones (RE9901, $ 0,00 aceptado, RESPONDIDA). Al
  final, la tabla quedó en la página 1, de a 10, con sus 18 columnas.

#### PENDIENTE
- **La evidencia de los 6 de la HUS0000577048.** Se mandaron sin pantallazo del robot. Lo
  más seguro: «Respuesta Glosa → Individual» con la factura escogida, que dice «Ningún
  dato disponible», y `--pantallazo pendientes`. Quedan también las capturas de Yesid, la
  de las 8:36 y la de la tabla vacía de las 10:51, y los 3 CSV con RESPONDIDA.
- **Marcar la HUS0000577048 como radicada en el motor.** El robot todavía no lo hace
  (G-59).
- **Ver en «Reporte Glosas IPS»** que los 6 salgan con RE9901, $ 0 aceptado y el valor
  completo sustentado.

#### LO QUE SIGUE
- Que el robot marque en el motor lo que contestó en SIAIS (G-59).

#### CHANGELOG
- `tools/radicar_ppl_siais.py`:
  - `nombre_de_la_evidencia`, `ruta_libre`, `pantallazo`, `_esperar_el_aviso_de_siais`,
    `solo_el_pantallazo` y `_solo_la_evidencia`;
  - `contestar(…, evidencias)` devuelve `(lo que dijo SIAIS, pantallazo de cierre)`;
  - `--pantallazo`, y la columna «pantallazo» del informe.
- `tests/test_tools/test_radicar_ppl_siais.py`: `TestLaEvidencia`, 7 pruebas.
- `docs/DECISIONES_DEL_AUDITOR.md`: OT-13, la factura entera y la evidencia.
