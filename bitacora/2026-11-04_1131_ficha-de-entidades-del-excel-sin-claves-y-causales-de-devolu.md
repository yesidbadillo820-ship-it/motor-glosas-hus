### Radicación de facturas, paso 1: la ficha de entidades del Excel (sin claves) y las causales de devolución de la Res. 2284 (04-11)

Es el primer PR del ecosistema de radicación de facturas (RF-01). Yesid
contestó P-165 a P-168 y dijo: «Avanza con el primer PR para cargar el Excel
como ficha de entidades sin las claves». Sus decisiones quedaron como RF-02 a
RF-05 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que se hizo.**
- **La ficha de entidades viene del Excel nuevo:** 146 entidades, antes 143.
  Por estado: 58 operativas (con portal de radicación), 79 por armar (solo
  correo) y 9 sin datos.
- **Sin contraseñas.** Los campos de clave no se escriben. La clave escrita
  dentro de un texto (observaciones, dirección, manual) queda tapada con «[en el
  archivo local de claves]» y el resto del texto sigue igual. La ficha anterior
  traía 12 celdas así.
- **Los usuarios se quedan, como pidió Yesid** («DEJALAS»). Tampoco se reescribe
  el historial de GitHub.
- **Las claves van al archivo local** `entidades.credenciales.json`, que no se
  sube al repositorio. La Suite lo une con la ficha al abrir, así que en el PC
  se ve todo.
  - Las dos FAMISANAR del Excel tienen el mismo NIT; se unen por nombre para
    que no se crucen sus claves.
- **Lo hace un cargador nuevo:** `herramientas/importar_ficha_excel.py`. Si el
  Excel cambia de columnas, se detiene y dice cuál no encontró. En el PC se
  corre con `--solo-credenciales`, que solo actualiza el archivo local.
- **El texto oficial de las 4 causales de devolución** (DE16, DE44, DE50 y
  DE56), con sus 6 códigos de aplicación y sus notas, queda como dato del motor.
  - Sale del Anexo Técnico No. 3 de la Res. 2284 de 2023, hojas 19 y 20.
  - Se copió de la imagen de la página, porque el PDF es escaneado y su capa de
    texto decía «aqgada», «pertenecla», «0E50» y «5048».
  - El PDF quedó en `docs/normas/Resolucion_2284_de_2023.pdf`.
- **Lo que dice el anexo:** «Las causas de devolución son taxativas». Un soporte
  que falta o está mal nombrado no se devuelve: se glosa. El filtro de la fase 1
  se arma sobre eso.

**Cómo se comprobó.**
- El cargador se probó con un Excel inventado y después se corrió con el Excel
  real. El archivo de claves de esa corrida se escribió fuera del repositorio y
  se borró.
- Se revisó que ninguna clave de un campo de contraseña reaparezca en la ficha
  pública. Las únicas coincidencias son portales donde la clave es igual al
  usuario o al NIT del hospital, y la palabra «Fisico» en dos filas.

**Comprobado en el PC de cartera el 04-11-2026, después de fusionar el
#1065.** Yesid corrió el cargador con el Excel de `Z:` y `--solo-credenciales`.
Respondió «[OK] 146 entidades leídas», con 58 operativas, 79 por armar, 9 sin
datos y 58 entidades con claves en el archivo local. Es lo mismo que dio en las
pruebas con su Excel.

El archivo local quedó con la forma esperada:
- las dos FAMISANAR se unen por nombre;
- las celdas tapadas en la ficha están completas.

Yesid subió ese archivo al chat. No se copió a ningún lado; se le dijo que basta
con la salida del comando.

#### PENDIENTE

- **Hecho el 04-11 (ver arriba).** En el PC de cartera, después de cada cambio
  del Excel, se corre el cargador con `--solo-credenciales`. Así el archivo
  local queda con las claves nuevas y con el texto completo de las celdas
  tapadas. Comando:
  ```
  cd C:\motor-glosas\repo\tools\suite_cartera_hus
  python herramientas\importar_ficha_excel.py "Z:\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\RADICAR ENTIDADES\RADICAR FACTURAS ENTIDADES.xlsx" --solo-credenciales
  ```
  Es una ventana normal de PowerShell, sin «Ejecutar como administrador».
- **Falta probar:**
  - En la Suite (`INICIAR_SUITE.bat`), la lista de entidades debe mostrar 146,
    con 58 🟢, 79 🟡 y 9 🔴.
  - En el motor, «Radicación ante entidades» muestra el canal nuevo de cada
    entidad.
- Yesid corre la prueba de solo lectura de `tools/radicar_facturacion.py` y sube
  `revision_octubre.csv`.
- En el Excel hay filas que no son entidades («CUV», «DIAN», «PDF24 TOOLS»,
  «SUPERSALUD»). Quedaron como vienen.

#### LO QUE SIGUE

- **Paso 2:** el revisor antes de radicar.
  - Lee los soportes de `\\Prime\radicacion_2026\<N. MES 2026 - SOPORTES
    RADICACION>` y el RIPS y la factura de net22 (RF-03).
  - Las revisiones son las del radicador.
  - El veredicto por factura usa las 4 causales oficiales.
  - Se arma el libro de radicación de facturas.
- **Paso 3:** el piloto con una factura falsa que nunca sale a una entidad
  (RF-04).

#### CHANGELOG

- `tools/suite_cartera_hus/herramientas/importar_ficha_excel.py` (nuevo).
- `tools/suite_cartera_hus/config/entidades.json`: regenerada (146, del
  04-11-2026).
- `tools/suite_cartera_hus/LEEME.txt`: cómo se actualiza la ficha.
- `app/data/res2284_causales_devolucion.json` y
  `app/services/causales_devolucion.py` (nuevos).
- `docs/normas/Resolucion_2284_de_2023.pdf` (nuevo).
- Pruebas nuevas:
  - `tests/test_tools/test_importar_ficha_excel.py`: 15 pruebas. Las 2 de la
    ficha del repositorio fallaban con la ficha del 10-07.
  - `tests/test_services/test_causales_devolucion_res2284.py`: 13 pruebas.
- `docs/DECISIONES_DEL_AUDITOR.md`: RF-01 a RF-06 (la RF-06 es la ruta del Excel en `Z:`); P-165 a P-168 resueltas.
