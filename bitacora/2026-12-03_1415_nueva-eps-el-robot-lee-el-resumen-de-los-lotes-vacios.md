### NUEVA EPS: el robot lee el «Resumen» de los lotes con el certificado vacío (03-12)

**Qué pidió Yesid.** Con los 7.671 lotes de las tres cuentas, 204 traen el certificado
vacío: dicen tener 2.342 facturas, pero el certificado no trae cuáles. Se le ofreció que
el robot leyera la pestaña «Facturas» del «Resumen» de esos lotes, y contestó: «si arregla
el bot apara los lotes vacios» (queda como NE-10 en el registro de decisiones).

**Qué se hizo (versión 03-12-2026-F del robot y del consolidado).**
- **El robot tiene un modo nuevo, «lotes vacíos»** (opciones 5 y 6 del lanzador). De cada
  lote vacío de la cuenta con la que se entró, abre el «Resumen» y anota:
  - los campos de la pestaña «Lote» (N. Lote, Cantidad facturas, Valor Total Radicado…);
  - lo que muestran las pestañas «Detalle» y «Facturas»: todas las tablas, con todas sus
    páginas, y el texto.

  Solo mira. Oprime las pestañas y el «Siguiente» de las tablas, nada más: no abre
  «Acciones» ni oprime nada que guarde. Lo deja en `_robot\resumenes\<lote>.json`, un
  archivo por lote. Si se corta, sigue donde iba.
- **Antes lee un lote de comparación.** Esas dos pestañas no se habían visto por dentro:
  solo se conoce el pantallazo de la pestaña «Lote». Por eso el robot las lee como vengan,
  y por eso lee primero el lote más nuevo de la cuenta que tenga un certificado normal.
  Compara las facturas de su pestaña con las de su certificado:
  - si son las mismas, lo dice («BIEN: …») y sigue con los vacíos;
  - si no reconoce ninguna, lee un solo lote vacío, deja las pantallas de los dos en
    `_robot\mapa_resumen` y para. Con esa carpeta se ajusta el robot. No recorre los 204
    a ciegas.
- **El Excel trae dos hojas nuevas y cuatro columnas nuevas:**
  - `FACTURAS DE LOTES SIN RADICAR`: lo que trae la pestaña «Facturas» de cada lote, con
    las columnas como las muestra el portal. Dice cuál es el número de la factura y si
    quedó radicada en otro lote, con el lote y el radicado;
  - `DETALLE DE LOTES SIN RADICAR`: lo que trae la pestaña «Detalle», tal cual. Solo sale
    si trajo algo;
  - en `SIN FACTURAS RADICADAS`: el «Valor Total Radicado» del «Resumen», cuántas
    facturas trae la pestaña, cuántas quedaron radicadas en otro lote y cuándo se leyó.
- **Una versión nueva del programa ya no obliga a releer los certificados.** Las
  lecturas guardadas iban en una carpeta con la versión del programa. Ahora van con la
  versión del lector de los PDF, que no cambió: los 7.671 ya leídos sirven.
- **El lanzador** (`DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd`) tiene las opciones 5 (piloto:
  un solo lote vacío) y 6 (todos). «Salir» pasó a ser la 7.

**Cómo escoge el robot la pestaña y la columna.**
- La pestaña «Facturas» es la que está junto a «Lote» y «Detalle». Un renglón del menú
  que se llame igual no se oprime (hay una prueba con ese caso).
- Si al oprimir una pestaña la pantalla no cambia, no anota nada como de esa pestaña.
- La columna de la factura es la que trae números con el prefijo de las facturas ya
  radicadas (HUS). Así no se confunde con el radicado («FMED…»).

**Qué quedó comprobado y qué no.**
- Comprobado aquí, con un portal de pruebas y un navegador de verdad: lee las pestañas
  cuando ya vienen en la página y cuando se piden al oprimirlas, pasa las páginas de la
  tabla, sigue donde iba, vuelve a entrar si se cae la sesión y para si no reconoce las
  facturas.
- **Sin comprobar: cómo son esas dos pestañas en el portal de verdad.** Lo del portal de
  pruebas es inventado. Hasta el piloto (opción 5) no se sabe si el robot las reconoce.
  Puede que la pestaña «Facturas» de un lote vacío tampoco traiga nada.

**El piloto en el portal de verdad (03-12, 2:32 p. m.; lo corrió Yesid con el ZIP).**
- **El robot sí lee las pestañas de verdad.** En el lote de comparación, el 720847, la
  pestaña «Facturas» trajo una tabla con 10 renglones y el robot reconoció las mismas 10
  facturas de su certificado («BIEN»). La pestaña «Detalle» trajo una tabla con 1 renglón.
- **El primer lote vacío, el 23866, también está vacío en el portal.** «Detalle» y
  «Facturas» traen su tabla sin renglones, aunque Mis Radicaciones dice que el lote tiene
  24 facturas. El robot lo anotó como aviso y siguió. Tardó 10 segundos.
- De los 204 lotes vacíos, 68 son de la cuenta con la que se corrió.
- **El Excel del disco ya es el nuevo**, y dio lo que se había calculado: 7.671
  certificados, 77.785 facturas, $ 339.421.754.551,25, 3 notas de ajuste por
  $ 16.321.901,00 y 229 lotes sin facturas radicadas (204 vacíos y 25 con todas como NO
  RADICADAS). Ninguno en REVISAR.
- Sin comprobar todavía: si los otros 203 lotes vacíos también vienen sin facturas en el
  portal. Con uno solo no se puede decir.

**Lo que traen esas pestañas, visto en los dos lotes del piloto (2:40 p. m.).**
- **La pestaña «Facturas» se titula «Facturas radicadas».** Lista solo lo que sí se
  radicó, con estas columnas: N. radicación, N. factura, Total factura, Glosas y Detalle.
  En el lote vacío dice «No hay datos disponibles en la tabla».
- **La pestaña «Detalle» es un resumen por IPS:** Nit, razón social, cantidad de facturas,
  soportes indexados, facturas glosadas y valor total. En el lote vacío no trae renglones.
- **Por ese camino no se va a saber qué facturas traían los 204 lotes.** El certificado
  vacío y esa pestaña vacía son la misma información vista dos veces. Leer esa pestaña lo
  propuso Claude sin haberla visto por dentro.
- **Un defecto del robot:** los campos de la pestaña «Lote» (Valor Total RIPS, Valor Total
  Radicado…) salieron en blanco en los dos lotes. El robot no los reconoce en la página de
  verdad. En el Excel, la columna del «Valor Total Radicado» del «Resumen» queda vacía.
- **Lo que falta por mirar:** el menú «Acciones» del «Resumen» tiene «Descargar registro
  de información transaccional» y «Descargar liquidaciones», que nunca se han abierto.

**Los 204 lotes vacíos, leídos (2:36 a 2:45 p. m.; Yesid corrió las tres cuentas a la vez).**
- **Los 204 vienen sin facturas también en el portal.** Eran 43, 68 y 93 por cuenta. En
  todos, «Detalle» y «Facturas» traen su tabla sin renglones. Ninguno dio error.
- **El robot leyó bien en las tres cuentas:** los tres lotes de comparación (719485,
  720847 y 720844) trajeron en la pestaña las mismas facturas de su certificado (10, 10 y
  15). El de 15 tiene dos páginas en la tabla.
- Tardó unos 4 segundos por lote: entre 4 y 7 minutos por cuenta.
- **Ya no es una suposición:** el «Resumen» del portal no dice qué facturas traían los
  lotes vacíos. El Excel lo deja escrito lote por lote en FACTURAS DE LOTES SIN RADICAR.
- Yesid mandó un pantallazo de la pestaña en un lote normal (el 657906): se titula
  «Facturas radicadas», muestra de a 10 y trae, por factura, el número de radicación, el
  total, cuántas glosas tiene y si está «Abierta» o «Cerrada».
- El lote 23866, el del piloto: Mis Radicaciones dice 8/10/2025 3:04 p. m., 24 facturas y
  $ 6.840.642,00.

#### PENDIENTE

- **Se le pidió a Yesid** (falta que lo mande; el ZIP ya lo armó en Descargas):
  - la carpeta `_robot\mapa_resumen` en un ZIP, para ver cómo está armada la pantalla y
    arreglar la lectura de los campos de «Lote»;
  - lo que baja, a mano y en el lote 23866, «Acciones → Descargar registro de información
    transaccional» (y «Descargar liquidaciones» si baja algo).
- **Arreglar la lectura de los campos de la pestaña «Lote»**, cuando llegue esa carpeta.
- **Si el registro transaccional trae las facturas del lote**, agregarle al robot que lo
  baje para los 204 lotes y lo pase al Excel. Si tampoco las trae, se le pregunta a NUEVA
  EPS, o se cruza con lo que el hospital subió ese día (la hoja SIN FACTURAS RADICADAS
  tiene la fecha, la cantidad y el total de cada lote).
- Sigue pendiente la versión E en el portal de verdad (el último día de cada mes) y
  rehacer el Excel con el consolidado nuevo: el del disco era el viejo.

#### LO QUE SIGUE

- Con lo que traigan esas pestañas, Yesid decide qué se hace con los lotes vacíos (P-304).

#### CHANGELOG

- `tools/descargar_certificados_nueva_eps.py` (versión 03-12-2026-F):
  - `--vacios`; `leer_vacios`, `leer_resumen`, `abrir_pestana`, `esperar_la_pestana`,
    `leer_tabla`, `leer_tablas_visibles`, `Trafico`;
  - `lotes_vacios_de_la_cuenta`, `lote_de_comparacion`, `comparar_con_el_certificado`;
  - `guardar_resumen`, `resumen_guardado`, `CifrasVacios`.
- `tools/consolidar_certificados_nueva_eps.py` (versión 03-12-2026-F):
  - `VERSION_DEL_LECTOR`: la carpeta de las lecturas guardadas ya no lleva la versión del
    programa;
  - `resumenes_del_portal`, `facturas_del_resumen`, `_columna_de_factura`,
    `clave_de_factura`, `TablaDelResumen`, `LoteLeido`, `FacturaLeida`;
  - `Consolidado.resumenes`, `prefijos`, `de_los_sin_radicar`; `_hojas_del_resumen`.
- `tools/DESCARGAR_CERTIFICADOS_NUEVA_EPS.cmd`: opciones 5, 6 y 7.
- `tools/LEEME_certificados_nueva_eps.txt`: el paso 7 y «LOS LOTES VACÍOS».
- `tests/test_tools/test_certificados_nueva_eps.py`: el portal de pruebas con las tres
  pestañas del «Resumen»; pruebas del consolidado, de la columna de la factura y del
  recorrido, sin navegador y con él.
- `docs/DECISIONES_DEL_AUDITOR.md`: NE-10, y P-304 queda con lo que falta decidir.
