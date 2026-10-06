### La pestaña Conciliación queda con un solo camino: se quitó lo viejo (06-10)

**Qué pidió Yesid:** «quiero hacer una reestructura en este apartado, porque
esto es un trabajo grande; primero quitar esta parte», con una captura del
formulario «Nueva Conciliación / Programar Audiencia» y su tabla. Pasó
también el modelo de acta nuevo (MODELO_ACTA_2026), la hoja de trabajo que
manda el ingeniero y el PDF del acta N° 868 con COLMENA ARL como debe salir.

**Lo que decidió (06-10):**
- Quitar **todo lo viejo** de la pestaña.
- Las columnas que la hoja del ingeniero no trae salen del motor y de la
  mesa.
- El ratificado se calcula solo, como en el modelo.
- Las firmas se escriben al abrir la mesa.

**Cómo se reparte el trabajo:** es grande, así que va en tres partes, cada
una con su PR para que se pueda usar apenas esté:
1. Quitar lo viejo de la pestaña. **Es esta.**
2. El modelo 2026 en .xlsx, la lectura de la hoja del ingeniero con todas
   sus columnas, las columnas nuevas en la mesa (aceptado en trámite,
   abogado, valor a refacturar, ratificado automático) y las firmas.
3. El PDF igual al acta N° 868.

**Lo que se quitó de la pantalla:**
- el formulario «Nueva Conciliación / Programar Audiencia» y su tabla;
- la ayuda vieja «¿Cómo funciona Conciliación?»;
- las cuatro cifras de arriba (Total, Acuerdo total, Parcial, Sin acuerdo);
- el botón verde «Generar Acta SINAC (multi-glosa)» con su ventana.

Con eso se fueron también unas 15 funciones de la página que solo servían
a esas partes. En su lugar quedó una ayuda corta de tres pasos: subir la
hoja de trabajo, abrir la mesa y descargar el acta. Al entrar a la pestaña
se carga la lista de mesas.

**Lo que NO se borró:** las conciliaciones que ya estaban guardadas siguen
en la base de datos. Lo que se quitó es la pantalla vieja, no los datos.

**Comprobado:** foto de la pestaña nueva (queda limpia: la ayuda, «Armar el
acta», la mesa y «Acta de la mesa (Excel)»). La prueba nueva
`tests/test_frontend/test_conciliacion_un_solo_camino.py` (13 casos) impide
que lo viejo vuelva. Se ajustaron dos pruebas que contaban cosas de lo
quitado: la ventana de impresión del acta multi-glosa y el aviso «El
resultado NO quedó registrado».

**Lo que se vio en los archivos de Yesid (para las partes 2 y 3):**
- **MODELO_ACTA_2026** trae un renglón de ejemplo con valores de prueba
  (10.000, 1.000, 9.000), una fórmula con un **0 escrito a mano** en el
  total de «VALOR ACEPTA IPS» (N13) y un carácter suelto «º» en L34. La
  etiqueta del encabezado dice «VALOR A REFACTURAR» y la casilla suma lo
  RATIFICADO; en el PDF del acta 868 esa casilla dice «VALOR RATIFICADO».
- **La hoja de trabajo del ingeniero viene vacía** (solo los títulos), y
  sus hojas ocultas (GLOSAS, TRAMITES, RATIF, NOTAS…) traen **datos reales
  de Nueva EPS**. La plantilla «en blanco» no está en blanco, como pasó con
  la del acta vieja.
- El PDF del acta 868 es el acta de Excel impresa en una hoja horizontal,
  con los logos, la tabla de 21 columnas, el TOTAL y dos firmas.

#### PENDIENTE

- **Una hoja de trabajo del ingeniero ya llena**, para probar las partes 2
  y 3 con un caso real. La plantilla que llegó viene vacía.
- Confirmar el rótulo del encabezado: «VALOR A REFACTURAR» (como dice el
  modelo) o «VALOR RATIFICADO» (como dice el PDF 868). La casilla suma lo
  ratificado.

#### LO QUE SIGUE

- Fusionar el PR de esta parte 1. No toca la base de datos.
- Partes 2 y 3, ya mismo.

#### CHANGELOG

## Sesión 06-oct-2026 — Conciliación: se quita lo viejo, queda un solo camino

- **`static/index.html`**:
  - Se quitan el acordeón «¿Cómo funciona Conciliación?», `#concil-stats`, el
    botón y la ventana `#acta-sinac-modal` (multi-glosa) y `.concil-grid`
    (formulario «Nueva Conciliación» + `#concil-body`).
  - Se quitan las funciones que solo los servían: `loadConciliaciones`,
    `_cachedConcil`, `panelContraRespEPS`, `panelPosturaHUS`,
    `panelCerrarActa`, `simularConciliacion`, `verPdfActa`,
    `crearConciliacion`, `registrarResultadoConciliacion`,
    `abrirActaSinac`, `cerrarActaSinac`, `as_*` y `AS_FILAS`.
  - `fnMap['p-conciliacion']`, el cambio de pestaña y el borrado
    administrativo llaman a `mesaListar`.
  - Nueva tarjeta `.concil-camino` con los tres pasos.
- **Sin cambios en el backend**: las rutas de `ConciliacionRecord` siguen
  vivas y los datos guardados se conservan.
- **Pruebas**: `tests/test_frontend/test_conciliacion_un_solo_camino.py`
  (13). `test_el_navegador_no_traduce_el_motor` pasa de ≥8 a ≥7 ventanas
  de impresión, y `test_formato_unico_y_design_system` deja de exigir el
  aviso del formulario quitado.
