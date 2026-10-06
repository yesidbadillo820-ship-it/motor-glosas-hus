### El acta de la mesa sale en .xlsx, del tamaño exacto y con los totales (06-10)

**Qué pidió Yesid** (con «ACTA_SINAC_6.xlsm» de la mesa con S.O.S. abierta):
«ya sale corregido los valores, pero es mejor que salga en formato .xlsx y
corregir todos estos espacios, porque deberían salir la cantidad de los
valores y demás».

**Qué tenía el acta (comprobado en su archivo):**
- Excel la abría **«[Reparado]»**. El motor guardaba el .xlsm con macros y no
  sabe guardar el botón de la macro. El arreglo de septiembre (reponer a
  mano lo que se perdía) dejaba piezas sueltas en el archivo.
- **251 filas en blanco** entre el último renglón y los totales. El formato
  trae 260 renglones fijos, y el motor solo les quitaba el borde.
- **La fila de totales (la barra azul) vacía.** «VALOR ACEPTA IPS» y «VALOR
  LEVANTA EPS» del encabezado no tenían número, y «VALOR A REFACTURAR» y
  «VALOR REFACTURAR» apuntaban a esa fila vacía.
- Los paneles inmovilizados en la **fila 268**: el acta se abría con la tabla
  escondida.
- Hoja1, Hoja2 y Hoja3 con borradores. Hoja2 traía 260 fórmulas contra un
  libro del disco D: de un PC de cartera, y Excel preguntaba por «vínculos».
- Con más de 260 renglones, el renglón 261 se escribía **encima** de los
  totales.

Todo eso ya venía en la plantilla original: no lo causó la limpieza del
05-10.

**Lo que se hizo:**
- Las tres descargas («Descargar acta completa», «Descargar Excel
  optimizado» y «Armar y descargar acta») dan **.xlsx**. Sin macros. Lo
  que hacía la macro (revisar que ningún renglón acepte más de lo glosado
  y sacar el PDF) ya lo hace el motor en «Acta de la mesa (Excel)».
- El pie del acta (TOTALES, observaciones, firma) **sube hasta el último
  renglón**, con sus celdas combinadas, alturas y área de impresión, como
  en el acta de FAMISANAR. Si la mesa trae más de 260 renglones, se agregan
  filas con el mismo formato.
- La fila **TOTALES** suma glosa inicial, pendiente, acepta, levanta,
  ratificado y refacturar, como fórmulas: si alguien corrige un renglón en
  Excel, el total cuadra solo. **No se suma «VALOR FACTURA»**, porque una
  factura con 9 glosas trae su valor 9 veces (en S.O.S. daría $4.995.900
  por una factura de $555.100).
- El encabezado muestra los totales: VALOR ACEPTA IPS, VALOR LEVANTA EPS,
  VALOR A REFACTURAR (lo ratificado, como ya decía el formato) y VALOR
  REFACTURAR.
- Se quitan Hoja1, Hoja2, Hoja3, el vínculo al disco D: y la inmovilización
  de la fila 268.
- En el Excel optimizado, la columna «RESULTADO DE LA MESA (auto)» quedaba
  en la columna BQ, 45 columnas a la derecha. Ahora va pegada a la tabla
  (columna X) y sale al imprimir.

**Comprobado con los tres archivos reales del 05-10**, por la mesa completa
(acta y optimizada), con un revisor que busca lo que hace reparar a Excel:

| Archivo | Renglones | Fila TOTALES | Última fila | Para reparar |
|---|---|---|---|---|
| Hoja de trabajo S.O.S. | 9 | 21 | 28 | nada |
| ACTA_SINAC_NUEVA (1) | 146 | 158 | 165 | nada |
| FAMISANAR 20253 | 125 | 137 | 144 | nada |

**Lo que no se pudo comprobar aquí:** que Excel la abra sin «[Reparado]».
El revisor mira las causas conocidas (piezas sueltas, enlaces rotos,
nombres que apuntan a otra hoja, vínculos externos), pero el que decide
es Excel. Hay que abrir un acta nueva en el PC.

**Pruebas:** en `tests/test_services/test_acta_conciliacion_armar.py`,
`TestElActaNoSaleReparada` (el revisor del paquete: también encuentra la
pieza suelta del acta reparada) y `TestElActaSaleDelTamanoExacto`
(1, 9, 260 y 300 renglones; totales; encabezado; pie con su combinación).
Se ajustaron las de la mesa y la pantalla para el .xlsx. La ruta vieja
`.xlsm` sigue respondiendo (entrega el .xlsx) para una pantalla que haya
quedado abierta.

#### PENDIENTE

- **Confirmar en el PC que el acta nueva abre sin «[Reparado]».** Descargar
  una acta de la mesa y abrirla en Excel.
- La regla de la plantilla «VALOR A REFACTURAR = lo ratificado» viene del
  formato (T9 = P272) y del acta de FAMISANAR (R7 = N135). Se respetó tal
  cual. Si el área quiere otra cosa ahí, decirlo.

#### LO QUE SIGUE

- Fusionar el PR de este arreglo. No toca la base de datos. El PC lo baja
  solo; para hacerlo al momento, con la sesión normal:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- La segunda parte del pedido (la pantalla de la mesa más clara y la
  sugerencia de aceptar o no por renglón) va en el PR siguiente.

#### CHANGELOG

## Sesión 06-oct-2026 — El acta de la mesa en .xlsx, del tamaño exacto y con TOTALES

- **`app/services/acta_conciliacion_armar.py`** — `escribir_en_modelo()`
  carga el modelo sin `keep_vba` y devuelve **.xlsx**; se retiran
  `_reponer_lo_que_openpyxl_se_lleva()` y `_borrar_renglones_sobrantes()`.
  Nuevos:
  - `_quitar_hojas_de_borrador()` (Hoja1–3 y `wb._external_links`);
  - `_acomodar_la_tabla()` (`delete_rows` / `insert_rows`);
  - `_desplazar_lo_de_abajo()`: celdas combinadas, alturas, formatos
    condicionales y área de impresión, que openpyxl no mueve;
  - `_escribir_totales()`: `=SUM` de las columnas «VALOR …» dentro del área
    de impresión, menos «VALOR FACTURA», y las fórmulas del encabezado.

  Además, `freeze_panes = None` y `calculation.fullCalcOnLoad = True`.
- **`app/services/acta_conciliacion_excel.py`** —
  `_columna_libre_junto_a_la_tabla()`: el resultado del optimizador va en
  la primera columna libre después de la tabla, no en `max_column + 1`.
- **`app/api/routers/conciliacion.py`** — `GET /mesa/{id}/acta.xlsx` y
  `/acta-optimizada.xlsx` (las rutas `.xlsm` quedan como alias ocultos);
  `/acta-excel/armar` devuelve `ACTA_SINAC_<n>.xlsx`; media type
  `spreadsheetml.sheet`.
- **`static/index.html`** — descargas `.xlsx`.
- **Pruebas** — `_problemas_del_paquete()` revisa el .xlsx sin Excel:
  tipos declarados, relaciones a partes que existen, partes sin usar,
  `definedName` con `localSheetId` coherente y vínculos externos.
