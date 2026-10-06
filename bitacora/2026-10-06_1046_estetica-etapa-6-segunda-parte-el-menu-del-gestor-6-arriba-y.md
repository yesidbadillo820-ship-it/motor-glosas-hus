### Estética, etapa 6 (segunda parte): el menú del gestor, 6 arriba y el resto plegado; y el buscador del menú ya no destapa lo escondido (06-10)

**La decisión.** El plan proponía dejarle al gestor solo 6 tareas. Pero en el
código había tres decisiones de Yesid en sentido contrario (21-08, 01-09 y
02-09: que el gestor vea todo menos 5 pantallas). Además, el 31-08 los 28
gestores se quedaron sin Glosas ADRES por un botón escondido. Se le preguntó, y
el 06-10 escogió **«6 arriba, el resto plegado»**.

**Cómo queda el menú del gestor (rol AUDITOR):**
- **Arriba, «Su trabajo diario»**, en el orden que aprobó Yesid: Analizar
  glosa, Mis glosas, Vencimientos, Historial, Consulta normativa y Mi día.
- **Debajo, «Más herramientas (13)», plegado.**
  - Se abre con un clic y adentro está todo lo demás que el gestor ya veía:
    Mi desempeño, Malla contractual, Automatización, Contratos, Tarifas,
    Conciliación, Papelera, Glosas ADRES, Salud Total, Validador ADRES,
    Soportes, Importación masiva y Pre-auditoría de facturas.
  - Recuerda si se dejó abierto.
  - Se abre solo cuando la pantalla en uso está adentro, o cuando lo que se
    busca está adentro.
- **No se le quitó nada:** al abrirlo hay 19 botones, los mismos de antes.
- **El menú del coordinador y el del administrador no cambiaron.**

**El defecto que apareció en el camino: el buscador del menú destapaba lo
escondido.**
- Si el gestor escribía algo en «Buscar en menú…» y lo borraba, pasaba de 19
  botones a 35. Le aparecían:
  - las 5 pantallas que Yesid pidió esconderle el 21-08: Inteligencia,
    Expediente, Usuarios, Mando ejecutivo e Importar recepción;
  - las que pidió quitar del menú el 04-09: Plata recuperada, Alertas,
    Resumen del mes y Gobierno IA;
  - y otras que no son de su cargo (Diagnóstico, Sugerencias, Auditoría…).
- **La causa:** el buscador usaba para esconder el mismo interruptor con el que
  el menú esconde lo de cada cargo. Al borrar la búsqueda, lo encendía todo.
- **El arreglo:** el buscador ahora esconde con su propia marca, y lo que el
  cargo esconde sigue escondido.
- Se midió con el código de antes y con el de ahora, en la pantalla de prueba.

**Medido en la pantalla de prueba:**
- **gestor:**
  - al entrar ve sus 6 tareas y «Más herramientas (13)» cerrado;
  - al abrirlo, 19 botones; al cerrarlo, otra vez 6;
  - buscando «adres» salen Glosas ADRES y Validador ADRES, aunque estén
    plegados;
  - al buscar y borrar, vuelven a ser las mismas 6;
- **coordinador:** 28 botones, sin plegado, y buscar y borrar ya no le cambia
  nada;
- **los dos:** ningún botón repetido, y ninguno contesta «sin permiso» al
  abrirlo.

#### PENDIENTE

- **Ver con Yesid, en el PC**, si «Su trabajo diario» y «Más herramientas»
  quedan como los quería. Las capturas del antes y el después se le mandaron
  por el chat ese día.
- **«Consulta Normativa» lleva la N en mayúscula**; los demás botones no. Es
  un detalle de la etapa 8.

#### LO QUE SIGUE

- La etapa 7: el lote como tablero.

#### CHANGELOG

- `static/index.html`:
  - `ordenarMenuDelGestor()` (solo AUDITOR, después de
    `aplicarRestriccionesRol()`):
    - arma «Su trabajo diario» con `MENU_DIARIO_GESTOR`;
    - arma «Más herramientas» con lo que el gestor ve, y lo escondido se queda
      donde está;
    - esconde los grupos que quedan vacíos;
  - `snAbrirMas()` abre y cierra el grupo y lo recuerda en `hus_menu_mas`;
    `_snMasGuardado()`;
  - `sidebarTab()` abre el grupo si la pantalla está adentro;
  - `paFiltrarSidebar()` usa las clases `sn-no-coincide` y
    `sn-sin-coincidencias`, y ya no toca `style.display` de botones ni grupos;
  - estilos `.sn-mas-*`, también con el menú plegado (solo el icono y su
    globo).
- `tests/test_frontend/navegador/pantalla.js`: `medirElMenu` (lo que se ve,
  abrir y cerrar, buscar «adres», buscar y borrar); `recorrerMenu` abre
  «Más herramientas» antes de recorrer.
- `tests/test_frontend/test_todo_se_lee_y_se_entra_sin_estorbos.py`: las
  exigencias del menú del gestor y del buscador, en el navegador y en el
  código.
- `tests/test_frontend/test_menu_lateral.py`:
  - el DOM de mentira entiende las clases nuevas;
  - dos pruebas nuevas, que fallaban con el buscador de antes: buscar y borrar
    no destapa lo que el cargo esconde, y lo escondido no sale al buscarlo;
  - el ejemplo de buscar por la pista pasa de «admin» a «export» (Objeciones
    DGH), porque «Diagnóstico» ya no lleva «(admin)».
