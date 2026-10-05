# Registro de cambios

## Sesión 05-oct-2026 (noche) — Conciliación: el acta con un solo archivo, y la plantilla en blanco de verdad

Pedido de Yesid para la mesa con S.O.S.: subir solo la hoja de trabajo (o un
acta ya empezada), trabajarla en la mesa y bajar el Excel al final.

**`app/services/acta_conciliacion_armar.py`**
- `preparar_un_archivo(contenido, encabezado, memoria_de)` → `Entrada`
  (`resultado`, `encabezado`, `facturas`, `forma`, `hoja`, `otras_hojas`).
  Primero prueba el libro como acta SINAC (`leer_acta`); si no tiene esa
  forma, como hoja de trabajo. `ValueError` con mensaje para el auditor si no
  es ninguna. Formas: `FORMA_LISTA_Y_EPS`, `FORMA_HOJA_DE_TRABAJO`, `FORMA_ACTA`.
- `desde_acta()`: conserva acepta/levanta/ratifica/texto, tipo y tipificación
  escritos; completa solo lo vacío o «◄ DEFINIR»; `pendiente = glosa − repartido`
  (el libro leído con `data_only` no trae el valor de las fórmulas). Lo escrito
  en la pantalla manda sobre el encabezado del archivo.
- `leer_archivo_eps_con_hoja()`: recorre todas las hojas y busca el encabezado
  en las primeras 15 filas. Alias nuevos: `VALOR GLOSA INICIAL`, `CODIGO DE
  GLOSA`, `CONCEPTO DE GLOSA INICIAL`, `FECHA FACTURA` (nuevo campo, gana sobre
  la fecha de atención), `TIPIFICACION` (nuevo campo: la escrita gana sobre la
  deducida). Rótulos normalizados (`_rotulo`).
- `leer_lista_facturas()`: si el libro trae una tabla con columna FACTURA, lee
  solo esa columna (antes, 14.103 «facturas» de la hoja de S.O.S.).
- `CO → COBERTURA` y `AU → AUTORIZACION`, ambas ADMINISTRATIVA (decisión de Yesid).

**`app/services/acta_conciliacion_excel.py`** — `Acta.numero_acta` y
`Acta.fecha_conciliacion` se leen del encabezado; `_vecino_derecha` no toma
como valor la etiqueta de la casilla vecina (con el NIT vacío devolvía
«Razon Social :»).

**`app/services/mesa_conciliacion.py`** — `abrir_con()` guarda como mesa un
`Resultado` venga de donde venga, con los valores ya conciliados;
`abrir()` queda como envoltura. `_aviso_del_renglon()`: el aviso va solo en el
renglón sin tipo o sin código (antes en todos los de la factura).

**`app/api/routers/conciliacion.py`**
- `/mesa/abrir` y `/acta-excel/armar`: los dos archivos son opcionales;
  `_preparar_entrada()` decide la forma (el mismo archivo en las dos casillas
  cuenta como uno). La respuesta trae `entrada` / `forma`, `hoja`, `otras_hojas`.
- `/mesa/abrir` revisa que haya renglones ANTES de crear la mesa (antes
  quedaba una mesa vacía en «Retomar»).
- Nuevo `GET /mesa/{id}/acta-optimizada.xlsm`: `a_excel` + `optimizar`, con
  `X-Hallazgos`, `X-Lista-Para-Firmar` y `X-Renglones-Pendientes`.

**`static/index.html`** — un solo archivo basta (casilla 2 opcional);
`armarOrigen()` dice de qué hoja salió y cuáles no se usaron; botón
«Descargar Excel optimizado» (`mesaDescargarOptimizada()`).

**`plantillas/ACTA_SINAC_modelo.xlsm`** — era la copia de un acta trabajada:
45.658 celdas con datos de otras entidades (R1 con la nota del acta N° 710;
la banda de la tabla, filas 12–271; Hoja1/2/3; y las ocultas GLOSAS, TRAMITES
y NOTAS). Se quitaron los valores; quedan fórmulas, encabezados, formatos, 18
combinadas, nombres definidos y `vbaProject.bin` (607.835 → 291.880 bytes). Se
pierden solo las cachés `calcChain.xml` y `sharedStrings.xml`.

**Pruebas:** `test_acta_un_solo_archivo.py` (23, 22 fallan con el código de
antes), `test_la_plantilla_del_acta_esta_en_blanco.py` (11, 10 fallan con la
plantilla de antes) y 24 más en `test_mesa_conciliacion.py`,
`test_conciliacion_armar_acta.py` y `test_acta_conciliacion_armar.py`. Dos
pruebas viejas cambian de código porque CO ya no es «familia sin usar»
(SA0101 y CL0301 en su lugar). Verificado con los tres archivos reales de
Yesid por la ruta completa de la mesa (no se versionan).

## Sesión 30-sep-2026 — `SERVICIOS FACTURADOS`: 34 códigos sin su sufijo

El export del DGH del 25-09 nombra la columna del código de servicio
**`SERVICIOS FACTURADOS`**, que no estaba en `COLUMNAS_DGH_SERVICIOS["codigo"]`.
`leer_servicios_dgh()` cayó al respaldo (`cups or cod_med`) y tomó
`SLNSERPRO_CUPS`, que trae el código **sin el sufijo** que el DGH sí le pone:
171 de los 1.416 renglones del export difieren (`903883H`/`903883`,
`881302AMB`/`881302`, `129A02H`/`129A02`). En el lote del Dispensario 25-sep
eso son **34 de 104 `SLNSERPRO` no cargables**.

`verificar_reglas()` no lo vio porque compara con `variantes_codigo()`, que
—correctamente, para *emparejar*— trata `903883` y `903883H` como el mismo
código. Emparejar y escribir no son lo mismo.

**`tools/_cruce_dgh.py`** — se agregan `SERVICIOS FACTURADOS` y
`SERVICIOS_FACTURADOS` a los alias de `codigo`. La lista se amplía, no se
corrige: el DGH ya ha usado cuatro nombres para esa columna y los exports
viejos deben seguir funcionando. Verificado sobre los 11 exports del histórico:
ninguno trae dos de esos nombres a la vez, así que ninguno cambia de columna.
Tras el cambio, los 104 códigos del lote coinciden **verbatim** con el export
(antes 34 no).

**`AVISO_SOLO_VALOR`** (nuevo) — un cruce que gana por los motivos de valor sin
ningún motivo de nombre baja a MEDIA y se marca «cruzó por el valor, no por el
nombre: confirmar el renglón», así que entra a la hoja REVISAR por la regla que
ya existía (`aviso` o BAJA/SIN CRUCE). Es el simétrico de `AVISO_NOMBRE`
(código igual, nombre distinto), que sí existía. Los dos renglones más caros
del lote (implantes de $5.369.500 y $3.072.100, cruzados contra «SUTURAS
MENISCALES» y «PLACA PARA RADIO DISTAL») quedaban en MEDIA sin alerta y no
llegaban a REVISAR. **No cambia ningún `SLNSERPRO`**: verificado byte a byte
sobre el lote.

Efecto en REVISAR de los lotes del histórico (los códigos no se mueven):
Dispensario 25-sep 0→2, SALUD TOTAL 9-sep 22→26, CAPITAL 2→2, MUTUAL 8-sep
3→3, MUTUAL 7-sep 1→1, CAJACOPI 0→0.

9 pruebas nuevas en `test_cruce_dgh.py`: el alias nuevo, el respaldo al CUPS con
su aviso, y los tres desenlaces del cruce por valor (se marca, no se marca
cuando el nombre también cuadra, no se marca cuando la entidad no manda nombre).

`tests/test_tools` + `tests/test_services`: 9.818 pasan. Dos fallas ajenas al
cambio, ambas reproducibles sin él: `test_entorno_de_pruebas` (LibreOffice
ausente en el contenedor) y `test_la_gl4679_boton::test_la_ficha_de_campos_no_
queda_encima_del_escrito`, que sólo falla cuando corre la suite completa —
dependencia de orden que ya venía en `motor-glosas`.

## Sesión 24-sep-2026 (noche, 2) — ADRES: DGH contestó, y las 3 que faltaban

Yesid subió el archivo de las 9 y DGH dejó entrar 6
(`462534, 462678, 465590, 466660, 466916, 468782`). Rechazó cuatro filas de
las otras tres, todas por código: el `37504` del catéter yugular (`389102`)
en la `HUS0000462496` y la `HUS0000463165`, y el `31122` de las dos ecografías
(`881701`) en la `HUS0000467077`.

- `armar_desde_el_dgh()` vuelve a recibir el `veredicto`: **sólo cuando DGH
  rechazó la traducción del manual en esa cuenta**, escribe el código que
  nombra la glosa si DGH lo aceptó (en esa cuenta o en otra): `31108` y
  `9185`. Sin rechazo no toca nada (la `HUS0000465872` entró con `31122`). No
  lo hace si otro renglón de la cuenta se traduce a ese código. El renglón
  queda con ese código para que el cupo y las comprobaciones lo cuenten.
- Rearmadas las 37 facturas, las 28 que ya entraron salen idénticas; cambian
  exactamente las cuatro filas rechazadas.
- 6 pruebas nuevas (133 en el archivo); README 3.septies.

## Sesión 24-sep-2026 (noche) — ADRES: las 9 facturas que DGH dejó por fuera

El cargue del `OBJECIONES_ADRES_22092026.xlsx` entró en 28 facturas y dejó
**9 por fuera** (DGH tumba la factura entera si una fila falla):
`HUS0000462496, 462534, 462678, 463165, 465590, 466660, 466916, 467077, 468782`.
No llegó el archivo de errores de ese cargue; se reconstruyó con lo que DGH
ya había contestado antes (ERRRORES_1, ERRORES y ERRORES_2).

**Una causa probada, que el bot ahora corrige solo — `HUS0000466660`, el
valor.** La bomba `FMQ0158` vale $82.236 en el export y **$82.234 en DGH**; se
objetó por $82.236. DGH lo había dicho al grabar el 22-09. Nuevo
`leer_valores_de_dgh()` lee la hoja `VALIDACIONIMPORTACION` junto con el
archivo que se subió (el `Documento` es el `CDCONSEC`), y
`ajustar_al_valor_de_dgh()` baja al valor de DGH el único renglón que vale
hasta $100 más. Nunca sube un valor; si dos renglones podrían ser, avisa y no
toca. Opción nueva `--errores-al-grabar ERRORES SUBIDO` (repetible).

**Descartada:** que la `HUS0000467077` cayera por el `31122` de la ecografía
`881701` (la glosa nombra `31108`). La misma ecografía entró con `31108` y con
`31122` en la `HUS0000465872` y la `HUS0000468465`. Se había programado la
regla «el código de la glosa aceptado por DGH gana sobre el manual» y se quitó
antes del commit: rearmando las 37 facturas, cambiaba dos que ya habían entrado.

- **El manual perdía los códigos con cero adelante.** Excel guardó 6.080
  códigos del MANUAL_SOAT_UVB como número: el bloqueo simpático `053114` está
  como `53114`, así que el bot no lo encontraba y lo tomaba del homologador.
  `leer_manual_soat()` ahora registra también el código con el cero (el CUPS
  tiene seis cifras) y quita el `.0` de las celdas numéricas. El manual pasa a
  cubrir 435 códigos que antes tapaba el homologador; en este lote no cambia
  nada (los dos dicen `1503`).
- `leer_veredicto_dgh()` ahora dice con qué opción va el archivo de
  `VALIDACIONIMPORTACION` si se lo pasan por `--errores`.

**Sin explicar con los datos que hay** (se necesita el mensaje de DGH o su
pantalla de la cuenta): ver `BITACORA.md`, 24-09 noche.

- `tools/organizar_objeciones_adres_base.py`, `tools/README_organizar_objeciones_adres_base.md`
  (sección 3.septies), 10 pruebas nuevas (127 en el archivo).

## Sesión 23-sep-2026 (noche) — El código del auditor se sella al momento, no se adivina después por el nombre

Minutos después del cambio anterior, Yesid reportó un caso real: el PDF de
un oficio de devolución mostró **"EDGAR SILVA"** (el nombre real) en vez de
un código. La causa no fue un defecto de la lógica de reconstrucción por
nombre —esa ya funcionaba— sino que **"EDGAR SILVA" es el nombre de DOS
cuentas a la vez** (`carterahus02` y `devoluciones1`), el mismo tipo de
ambigüedad ya conocido del "EQUIPO ASEGURADORAS". El sistema, por diseño,
se niega a adivinar cuál de las dos decidió, así que cae al nombre — que es
justo lo que el PDF no debe mostrar.

**El arreglo de fondo:** en vez de reconstruir el código DESPUÉS del hecho
buscando por nombre (que nunca puede deshacer una ambigüedad real), ahora
se guarda el código de quien decide **en el momento mismo del evento**
—cuando sí se sabe con certeza qué cuenta está actuando, sin nada que
adivinar—. Mismo patrón ya usado para el código de quien genera el oficio
completo (`generado_por_codigo`), aplicado ahora también a cada evento de
factura (`FacturaEventoRecord.auditor_codigo`).

- **`app/models/db.py` + `app/main.py`:** columna nueva `auditor_codigo` en
  `preaud_factura_eventos`, con su `ALTER TABLE` manual de siempre.
  **Necesita reiniciar el motor.**
- **`app/services/preauditoria_service.py`:** `_nuevo_evento()` y
  `auditar_factura()` reciben el código de quien está decidiendo y lo
  sellan en el evento.
- **`app/api/routers/preauditoria.py`:** al radicar/devolver, se pasa
  `codigo_de_usuario(current_user)`; al armar el PDF, se prefiere el código
  ya sellado en el evento y solo se reconstruye por nombre para los eventos
  de ANTES de este cambio (con el mismo riesgo de ambigüedad de siempre para
  esos, ya documentado).

**Además, en el camino:** al escribir el comentario de este cambio se
descubrió que una prueba ya existente —`test_edgar_silva_aparece_una_sola_vez`,
de un incidente real de agosto (la cuenta `devoluciones1` rebotaba correos;
el área ya había decidido dejar solo `carterahus02` como la cuenta de
Edgar)— se rompía por casualidad: el comentario nuevo escribía
`"EDGAR SILVA"` entre comillas dobles, coincidiendo con la expresión que esa
prueba usa para vigilar que ese nombre no se vuelva a sembrar dos veces.
Se reescribió el comentario sin comillas para no chocar con esa prueba.

**5 pruebas nuevas** (4 de la migración de la columna, con el mismo caso
real reproducido con SQL crudo; 1 de punta a punta con dos cuentas
compartiendo el nombre "EDGAR SILVA", confirmando que cada una queda con SU
propio código y ninguna con el nombre real). Suite completa: **14.518
passed, 37 skipped** (la única caída sigue siendo el chequeo de LibreOffice
de este contenedor de nube, ajeno al código).

## Sesión 23-sep-2026 (noche) — El PDF de devolución dice, por CADA factura, quién la auditó

Pedido de Yesid: en el PDF del oficio de devolución, además del código de
quien GENERA el documento (ya resuelto en un cambio anterior de hoy), cada
factura debe decir quién la gestionó/auditó A ELLA — porque un mismo oficio
puede juntar facturas que decidieron auditores distintos, y hasta ahora el
único código impreso era el de quien hace clic en "Generar oficio" (que no
siempre es quien las auditó una por una).

**La fuente correcta ya existía, sin usarse:** cada `FacturaEventoRecord`
(el historial inmutable de una factura) guarda su propio `auditor`, y al
generar el oficio ese evento de la devolución queda sellado a
`oficio_devolucion_id` — así que aunque la factura se vuelva a auditar
después, el PDF de ESTE oficio sigue mostrando quién la auditó EN ESTA
ronda. El PDF ya leía esos eventos sellados; solo le faltaba imprimir ese
dato.

**El arreglo:**

- **`app/api/routers/preauditoria.py`:** al armar la fila de cada factura
  para el PDF, se agrega `auditor_codigo` resuelto igual que el código de
  quien genera (nombre → código interno vía `codigo_desde_nombre`; si el
  nombre es compartido o no se encuentra, se cae al nombre tal cual —nunca
  una celda vacía—).
- **`app/services/oficio_devolucion_pdf.py`:** nueva columna **AUDITOR** en
  la tabla de facturas. Los anchos de las demás columnas se ajustaron para
  hacerle campo, cuidando que la columna MOTIVO (la sensible: una
  observación larga puede volver una fila más alta que la hoja, ver el
  hotfix del 16-09) quede con el mismo ancho exacto de antes.

**13 pruebas nuevas**: 4 de servicio (la columna aparece, cada código queda
pegado a SU factura y no a la del vecino, el respaldo por nombre no deja
nada vacío) y 1 de API de punta a punta (dos auditores distintos deciden
dos facturas, un tercero —coordinador— genera el oficio, y el PDF trae el
código de cada uno pegado a SU factura, ninguno de los tres nombres reales
aparece, y el código de quien generó el oficio no se cuela en ninguna
factura ajena).

## Sesión 23-sep-2026 (noche) — Hotfix: la alerta de facturas sin enviar congelaba el navegador ("La página no responde")

Tercer incidente real de la misma tanda, reportado por Yesid después de que
otro auditor no pudo generar un oficio de devolución: la pantalla se quedaba
en blanco con el aviso de Chrome **«La página no responde»**. Esta vez NO
era el servidor —el hotfix anterior ya lo había dejado respondiendo en
0,2s—: era el **navegador**, congelado armando en un solo golpe una tabla
con la lista completa de "facturas que Facturación aún no ha enviado".

**La causa:** la fuente RADICACIÓN tiene del orden de **190.000 filas**
(dato que ya dejaba escrito un comentario del propio código, en la búsqueda
de oficios). Como el módulo de Pre-auditoría es nuevo, casi ninguna tiene
factura cruzada todavía, así que el listado de "pendientes" —que corre
SOLO, sin que el auditor pida nada, apenas se abre la página— venía
devolviendo decenas de miles de filas de un tirón, y el navegador se
trababa construyendo esa tabla entera de una vez. Ni la consulta al
servidor ni la suite de pruebas lo alcanzaban a ver: las pruebas de este
hotfix se hicieron con 120 facturas, un número que ya alcanza a mostrar el
problema (aunque no a congelar nada), porque una prueba con 190.000 filas de
verdad sería lenta de correr cada vez.

**El arreglo:** el mismo patrón que ya usa la tabla de Oficios desde hace
meses —paginar de a 50—, aplicado ahora también a esta lista nueva:

- **`app/api/routers/preauditoria.py`:** `GET
  /preauditoria/fuentes/pendientes-facturacion` ahora recibe `page` y
  `per_page` y solo devuelve esa página en `items`; `total`, `vencidas` y
  `valor_vencido` siguen contando TODAS las pendientes, no solo la página
  visible, para que el aviso no mienta sobre cuántas faltan.
- **`static/preauditoria.html`:** la tarjeta de la pestaña Fuentes ahora
  trae su paginador (los mismos botones ← Pág X/Y →  de la tabla de
  Oficios) y pide de a 50 en vez de todo junto.

No hace falta reiniciar el motor para nada de la base de datos esta vez —es
código de la página, no una columna ni un índice nuevos—, pero sí toca
bajar el código nuevo con `ACTUALIZAR_PAGINA.cmd` (o esperar el
autodespliegue) y refrescar el navegador con Ctrl+F5 en cada PC.

**8 pruebas nuevas** (5 en la API, comprobando que con muchas pendientes
`items` viene recortado pero `total`/`vencidas` cuentan todo y que las
páginas no se repiten filas; 3 en el frontend, comprobando que la tarjeta
trae su paginador y que la función de verdad lo llama). Suite completa del
repositorio en verde (14.509 pruebas; la única caída es un chequeo de que
este contenedor de nube tenga LibreOffice completo, un tema del entorno de
este chat, no del código).

## Sesión 23-sep-2026 (noche) — Hotfix: la alerta de facturas sin enviar dejaba el motor sin atender a nadie

Incidente real, minutos después del hotfix anterior: la página cargó, pero
quedó muy lenta y dejó lentos **todos los PC** donde estaba abierta a la
vez. El registro del servidor mostró la causa exacta: `GET
/preauditoria/fuentes/pendientes-facturacion` tardando **139s, 144s y 67s**
por llamada — mientras esa consulta corre (síncrona, en un hilo del motor),
ninguna otra pantalla de ningún otro PC puede avanzar.

**Dos causas, las dos del PR de ayer (#799):**

1. `preaud_fuente_radicacion.factura` —la columna por la que ahora se cruza
   contra `preaud_facturas`— nunca tuvo índice. Sin él, el cruce es un
   recorrido completo de la tabla en cada llamada.
2. `festivos_colombia.dias_habiles_entre()` contaba **un día a la vez**
   entre la fecha de la factura y hoy. Para una factura de meses o años
   atrás son cientos o miles de vueltas; multiplicado por miles de facturas
   sin cruzar en el peor de los casos, la cuenta se volvió el cuello de
   botella real.

**El arreglo:**

- **`app/models/db.py` + `app/main.py`:** `index=True` en
  `RadicacionCuentaRecord.factura` y el `CREATE INDEX IF NOT EXISTS`
  correspondiente para la tabla que ya existía en producción (misma lección
  del hotfix anterior, para un índice en vez de una columna). **Requiere
  reiniciar el motor.**
- **`app/services/festivos_colombia.py`:** `dias_habiles_entre()` reescrito
  para contar con aritmética (semanas completas × 5, más el resto) y restar
  solo los festivos de los años que el rango toca, en vez de recorrer cada
  día. El costo pasa de «un paso por día» a «un paso por año» — una factura
  de hace 3 años cuesta casi lo mismo que una de ayer. Usado también por el
  plazo de radicar (22 días) y el plazo de envío de Facturación (12 días):
  ambos quedan más rápidos sin cambiar ni un resultado.

**Verificación de la velocidad:** con 5.000 facturas de prueba sin cruzar
(fechas de hasta ~3 años atrás, el peor caso real), la consulta pasó de
139s a **0,2s**.

**9 pruebas nuevas**: 4 comparan el conteo nuevo contra el método viejo
(día por día) en más de 1.900 combinaciones de fechas a lo largo de 10
años —incluida la fecha exacta del caso real— para probar que el resultado
es idéntico, y una blinda contra que alguien vuelva a meter un bucle día a
día; 5 prueban que el índice se crea solo, es idempotente y no cambia lo
que se puede consultar. Suites locales en verde (269 pruebas de las áreas
tocadas + suite completa del repositorio).

## Sesión 23-sep-2026 (noche) — Hotfix: el PDF de oficio de devolución revienta sin la migración de la columna nueva

Incidente real minutos después de mergear el PR de ayer (código del auditor):
descargar CUALQUIER PDF de oficio de devolución contestaba error 500.
Confirmado con el registro del servidor (`data\servidor.log`, sin Docker en
este PC): `sqlalchemy.exc.OperationalError: no such column:
preaud_oficios_devolucion.generado_por_codigo`.

**Causa:** `Base.metadata.create_all()` (lo que corre siempre al arrancar)
crea tablas que faltan, pero **nunca agrega columnas nuevas a una tabla que
ya existía** — `preaud_oficios_devolucion` ya existía desde antes. Este
repositorio resuelve ese caso con un `ALTER TABLE` manual guardado por
`_tiene_columna()` en `app/main.py` (ya hay ~20 ejemplos); a la columna
`generado_por_codigo` del PR de ayer le faltó ese paso.

- **`app/main.py`:** agregada la migración
  `ALTER TABLE preaud_oficios_devolucion ADD COLUMN generado_por_codigo VARCHAR(80)`,
  guardada igual que las demás (no revienta si ya existe, no revienta si la
  tabla no existe). **Requiere reiniciar el motor** para tomar efecto — un
  simple `git pull` no alcanza, la migración corre al arrancar.
- **4 pruebas nuevas** que reproducen el error 500 real con SQL crudo (fila
  insertada como quedaría con el código de antes de este cambio, sin la
  columna) y confirman que con la migración deja de reventar, que correrla
  dos veces no falla, y que un despliegue de cero no la necesita.

**Por qué la suite completa (14.416 pruebas) no lo agarró:** el fixture
`client` de los tests de API reemplaza a propósito el arranque real de
producción —donde viven estas migraciones— por uno mínimo que solo llama
`create_all()` (para no cargar con los reintentos y schedulers del arranque
real en cada prueba). Ninguna prueba existente ejercitaba el camino real de
agregar una columna a una tabla vieja; la nueva sí, de forma aislada. Sigue
siendo un hueco de cobertura para el próximo cambio de este tipo — no hay
arreglo estructural en este PR, solo se dejó anotado en la bitácora.

## Sesión 23-sep-2026 (tarde) — La alerta de los 12 días hábiles de Facturación

Reunión de Yesid con Facturación: acordaron que ellos tienen **12 días
hábiles desde que se genera la factura** para entregarla a Cartera/
Pre-auditoría. Precisado con Yesid (`AskUserQuestion`) para no inventar la
regla: el plazo se detiene **cuando llega el oficio que trae la factura**
(el mismo `f_recibido` canónico que ya guarda el sistema, no el de la
fuente de Radicación); y la quería ver tanto en un listado nuevo como en
el Excel del consolidado.

- **`app/services/plazo_envio_facturacion.py` (nuevo):** `dictamen_envio()`.
  Dos mediciones distintas, no una sola relabeleada: si la factura **ya
  llegó** (se conoce `f_recibido`), el reloj ya paró — cuenta los días
  hábiles ENTRE la factura y esa llegada, congelado para siempre («A TIEMPO
  (tardó N háb.)» / «TARDÍA (tardó N háb., M de más)»); si **todavía no ha
  llegado**, cuenta desde la factura hasta HOY, igual que el plazo de
  radicar («VENCIDA» / «VIGENTE (quedan N háb.)»).
- **`preauditoria_service.facturas_pendientes_de_facturacion()`:** las
  facturas de la fuente Radicación que aún no tienen fila en la factura
  canónica (no han entrado a ningún oficio) — un LEFT JOIN, nunca una
  consulta por factura. Endpoint nuevo `GET
  /preauditoria/fuentes/pendientes-facturacion`.
- **Pantalla (pestaña Fuentes):** tarjeta nueva «⏰ Facturas que Facturación
  aún no ha enviado (12 días hábiles)», con el total, cuántas vencidas y su
  valor, y la tabla ordenada de la más atrasada a la más reciente. Se
  refresca al entrar a la pestaña y al subir un Excel de Radicación.
- **Excel del consolidado:** dos columnas más (Z, AA) — *Días hábiles que
  tardó Facturación* y *¿A tiempo el envío de Facturación? (12 háb.)*, roja
  cuando se pasó. El filtro del encabezado ahora cubre `A4:AA`.

**20 pruebas nuevas**: el plazo en sí (9, incluida que el conteo no sigue
creciendo tras la llegada), la consulta de pendientes por API (5), las dos
columnas del Excel (2) y la tarjeta de la pantalla (4, una de ellas corre
el JavaScript de verdad con Node para comprobar el resaltado en rojo).
Suites locales en verde.

## Sesión 23-sep-2026 — El PDF que se entrega a Facturación ya no lleva el nombre del auditor

Pedido de Yesid: en el PDF del oficio de devolución (el que se entrega a
Facturación), el pie decía «Elaborado por: ELIAS CARVAJAL» — debe salir el
código interno del auditor (`glosashus09`, `glosashus11`, `glosashus02`…), no
su nombre. En el resto del sistema (listado de oficios, consolidado, quién
auditó cada factura) el nombre real sigue exactamente igual.

- **`app/services/codigo_auditor.py` (nuevo):** `codigo_de_usuario()` toma el
  prefijo del correo corporativo (`glosashus15@sinacsc.com` → `glosashus15`),
  que ya es el identificador único de cada persona — no se inventó nada.
  `codigo_desde_nombre()` lo reconstruye buscando por nombre para los oficios
  de antes de este cambio; si el nombre le pertenece a varios usuarios a la
  vez (el EQUIPO ASEGURADORAS comparte nombre entre 4 correos), devuelve
  `None` en vez de adivinar — nunca el código de otra persona.
- **`OficioDevolucionRecord.generado_por_codigo` (columna nueva):** se guarda
  al crear el oficio, junto al nombre (que no se toca). El PDF usa el código
  guardado; si es un oficio viejo sin código, lo reconstruye por nombre; si
  ni eso resuelve, cae al nombre tal cual — nunca una celda vacía.
- Cambio aislado al endpoint del PDF (`generar_pdf_oficio_devolucion` ya era
  agnóstico al contenido del parámetro `generado_por`): no se tocó ninguna
  otra pantalla.

**12 pruebas nuevas**: el código en sí (prefijo del correo, respaldo al
nombre, nombre compartido → `None`) y el PDF completo por API (código nuevo,
respaldo por nombre de un oficio viejo, nombre compartido sin adivinar, y que
el listado de oficios sigue mostrando el nombre real). Suites locales en
verde.

## Sesión 22-sep-2026 (noche) — El export del consolidado no se muere por la memoria de egresos

Caso real minutos después del deploy: «Exportar Excel» → error 500. Causa:
el arranque del motor tolera una base bloqueada (reintenta y **arranca
igual**, main.py) — arrancó sin crear `preaud_egresos_rips` y el export nuevo
murió con «no such table» por una columna agregada.

- **`egreso_rips_service`:** `_memoria_de()` lee la memoria **por lotes de
  500** (SQLite viejos limitan el `IN` a ~999 variables) y, si la tabla no
  existe, **la crea ahí mismo** (`checkfirst=True`) y sigue con memoria
  vacía; si ni eso se puede, devuelve `None` y todas las celdas salen con
  `NOTA_SIN_MEMORIA` — sin lecturas ni escrituras que fallarían igual. La
  lectura viva de cada factura y el `commit` final quedan guardados con
  try/except: un tropiezo anota su nota y sigue.
- **`preauditoria_excel._reunir` y `preview_envio`:** cinturón propio — si
  `egresos_de` revienta por lo que sea, el Excel y la vista previa salen
  igual, con la nota en la celda y el detalle en el log.
- **Router del export:** mismo patrón del PDF del 16-09 — el 500 ahora dice
  el motivo técnico («Motivo técnico: X. Mándele esta pantalla al chat»),
  que el frontend ya muestra (`motivoDescarga` usa `detail`).

**7 pruebas nuevas** (4 de servicio: tabla ausente ×2, lotes de 1.200
facturas, el tropiezo por factura; 3 de API: export 200 con tabla ausente y
autocurada, preview 200, error 500 que habla).

## Sesión 22-sep-2026 (tarde) — El consolidado avisa el plazo de radicar, los meses del egreso y el envío repetido

Pedido de Yesid sobre el Excel del consolidado de Pre-auditoría, con las dos
reglas confirmadas por él: los **22 días hábiles se cuentan desde la fecha de
la factura** (CxC.Fecha) y los **meses se cuentan desde el egreso real del
RIPS** (solo el entero de meses).

- **`app/services/plazo_radicacion.py` (nuevo):** `dictamen_plazo()` con el
  calendario colombiano de festivos (`festivos_colombia`). Textos:
  `VENCIDA` / `VIGENTE (quedan N háb.)` / `ya radicada` / `sin fecha de
  factura`. Los 22 días son **regla operativa del área (22-09-2026)**, no una
  cita normativa — queda documentado porque este repo ya tuvo una cita legal
  inventada con ese mismo número.
- **`app/services/egreso_rips_service.py` (nuevo) + tabla
  `preaud_egresos_rips`:** memoria de egresos del RIPS. Memoria primero;
  lo que falte se lee del servidor con presupuesto de 45 s por export (el
  túnel corta las respuestas largas) y queda «pendiente de leer»; las fallas
  se recuerdan y se reintentan a los 7 días; sin ruta configurada la celda
  dice «ruta del servidor sin configurar». La revisión de atención
  (`preauditoria_atencion_service.revisar`) **también escribe la memoria**:
  auditar llena el Excel.
- **`preauditoria_excel.py`:** 4 columnas nuevas **al final** de la hoja
  FACTURAS (V–Y; las 21 de siempre no se mueven, las fórmulas de las otras
  hojas siguen apuntando igual): días hábiles desde la factura, ¿vencida para
  radicar? (rojo si VENCIDA), meses desde el egreso (o la nota de por qué no),
  y el envío ya venía en otro oficio (ámbar, con el radicado). El mapa
  envío→oficios se arma con una sola consulta, nunca una por factura.
- **`preview_envio` + pantalla:** el botón «Ver antes» valida el envío ANTES
  de ingresarlo — alerta con las facturas que ya pasaron los 22 días hábiles,
  los meses de las que ya se conocen y (como ya hacía) el otro oficio donde
  venía el envío.

**29 pruebas nuevas:** `tests/test_services/test_plazo_radicacion.py` (10),
`tests/test_services/test_egreso_rips_service.py` (9), 2 del guardado desde
la revisión de atención y 9 de columnas del Excel + validación del preview en
`tests/test_api/test_preauditoria.py`.
## Sesión 22-sep-2026 (noche) — El archivo se arma desde los servicios del DGH

**El cambio de fondo, y el que hizo que cuadraran los servicios y no sólo la
plata.** Se venía partiendo de la glosa del ADRES y buscándole un servicio
donde colgarla. Es al revés: DGH lleva la cuenta por cobrar servicio por
servicio, y la objeción se le pone a cada servicio que él ya tiene glosado,
por el valor que ese servicio vale.

Lo enseñó la `HUS0000462678`: DGH tiene **88 renglones por $16.024.268** —lo
que el ADRES reporta, con $97 de diferencia— mientras el detalle del ADRES
traía **111 glosas por $18.933.217**. No sobra plata: sobran causales. El
hemocultivo `19514` viene glosado seis veces en el ADRES y DGH lo tiene tres.

`armar_desde_el_dgh()` recorre los renglones del export y a cada uno le busca
su glosa —por código traducido al tarifario, por nombre y valor, o sólo por
valor—, usando cada glosa una sola vez. El renglón que ninguna glosa nombra no
se objeta. Y si con eso no se llega a lo que el ADRES reporta, un segundo paso
sigue objetando servicios de mayor a menor con las glosas que sobraron, todo
marcado en `REVISAR`.

Sobre el lote completo:

| | antes | después |
|---|---|---|
| Servicios que no están en el DGH de su factura | 0 | **0** |
| Renglones que pasan el valor de su servicio | 0 | **0** |
| Servicios cuya suma pasa su valor | 0 | **0** |
| Con código que DGH ya rechazó | 0 | **0** |
| Facturas que cuadran | 37/37 | **37/37** ($261.806.946) |
| Renglones | 1.383 partidos | **1.243**, uno por servicio |

La `HUS0000462678` queda con sus **88 renglones exactos por $16.024.171**, los
mismos que muestra la pantalla de glosas de DGH.

Queda pendiente llenar `IDRIPS`: es el `Id RIPS` de esa pantalla y el export de
servicios facturados no lo trae. Con él, el emparejamiento deja de depender de
nombres. `--desde-la-base` arma como antes, para comparar.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **117 pruebas**
(10 nuevas).


## Sesión 22-sep-2026 (tarde) — Ningún servicio carga más plata de la que vale

**El tercer filtro de DGH**, y el que tumbó el cargue con 49 mensajes:

    El VALOR OBJECION no puede ser mayor al valor del servicio (72.000,00).
    El TOTAL de conceptos objetados al servicio 35102 es mayor que el valor
    del servicio.

Dos reglas: ningún renglón objeta más de lo que vale su servicio, y la suma de
los que caen sobre el mismo servicio tampoco. El `Vr_SERVICIO` del export es el
cupo bueno —los importes que DGH reclamó coinciden con él uno a uno—. El bot
colgaba la glosa del servicio que mejor encajaba **por nombre**, sin mirar la
plata: en la `HUS0000462372` había $409.500 sobre un servicio de $72.000.

`repartir_por_capacidad()` reparte por cupo: primero las glosas que nombran su
servicio, después las demás de mayor a menor al servicio que mejor encaje —y
entre los que caben, al que menos cupo le sobre, que baja las partidas de 326 a
86—, y lo que no cabe en ninguno suelto se reparte entre varios sin tocar la
plata ni la causal. `valores_que_no_caben_en_el_servicio()` lo comprueba sobre
el archivo terminado.

**El homologador tapa los huecos del manual.** El `053114` del bloqueo
simpático no está en el `MANUAL_SOAT_UVB` y el *Homologador Gold Standard 2026*
lo da como `1503`; sin él la `HUS0000462534` se quedaba sin cupo para
$3.488.200. Con `--homologador` se usa de respaldo —2.586 códigos que el manual
no traía— y **el manual sigue mandando donde los dos hablan**.

Sobre el lote:

| | antes | después |
|---|---|---|
| Renglones que pasan el valor de su servicio | 34 | **0** |
| Servicios cuya suma pasa su valor | 29 | **0** |
| Renglones con código que DGH ya rechazó | 0 | **0** |
| Facturas que cuadran | 37/37 | **37/37** ($261.806.946) |

El archivo pasa de 1.107 a **1.383 renglones**: son los mismos pesos, partidos
como DGH los pide, uno por servicio.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **107 pruebas**
(10 nuevas).


## Sesión 22-sep-2026 — En la celda va el SOAT, y DGH tiene la última palabra

**Dos errores míos, los dos del mismo cargue.**

**1. Se escribía el código del hospital.** El paso que cambia el servicio
cuando la cuenta no lo tiene ponía **el código del export del DGH tal cual**,
sin pasarlo por el `MANUAL_SOAT_UVB`. El manual estaba cargado y la traducción
existía. La prueba, en el propio archivo de errores: `10A004` rechazado y
`38134` —su traducción— aceptado en 9 facturas; `221401` rechazado cuando
debía ir `18108`. Ahora `_mejor_renglon()` devuelve el código ya traducido y
**en la celda va siempre el del tarifario**.

**2. La regla de la sesión anterior estaba mal.** Del primer archivo de errores
se concluyó que «un código del export del DGH de esa factura pasa». El segundo
lo desmiente: rechazó **65 códigos que estaban en ese export**. El export no es
la lista de lo que la cuenta por cobrar tiene.

Lo único que lo sabe es lo que DGH ya dictaminó. `leer_veredicto_dgh()` lee los
archivos de errores (`--errores`, varios a la vez) y saca, por factura, lo que
aceptó y lo que rechazó: **287 códigos aceptados y 124 rechazados** en los
1.607 renglones de los dos archivos, y el veredicto es del código, no del
renglón — ni uno solo aceptado en una factura y rechazado en otra. Ese
veredicto manda sobre el export en `_codigos_de_la_cuenta()`, y los cuatro
escalones y el cambio **nunca vuelven a escribir un código tumbado**.

Sobre el lote del 21-09, que ya se había entregado:

| | antes | después |
|---|---|---|
| Renglones con código que DGH ya rechazó | 77 | **0** |
| Códigos del hospital sin traducir | 102 | **0** |
| Renglones con código que DGH ya aceptó | — | **1.035 de 1.107** |
| Facturas que cuadran | 37/37 | **37/37** ($261.806.946) |

**El manual manda sobre el homologador.** Donde discrepan —`814505` es `18235`
para el `MANUAL_SOAT_UVB` y `13725` para el *Homologador Gold Standard 2026*—,
vale el manual: de los 124 rechazados, su traducción acierta 30 veces y la del
homologador ninguna. Lo confirmó el área.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **97 pruebas**
(10 nuevas).


## Sesión 21-sep-2026 (noche) — DGH sólo acepta servicios que la cuenta tenga

**El archivo de errores del cargue del 18-09 lo dejó medido.** De 927
renglones subidos, DGH rechazó **146**, todos con el mismo mensaje:

    Consecutivo (7), fila (45), cuenta por cobrar (HUS0000462027),
    servicio (39006): la cuenta por cobrar no tiene asociado el servicio.

Cruzando los 927 contra el export del DGH, sin una sola excepción en contra:

| Lo que llevaba el renglón | Aceptados | Rechazados |
|---|---|---|
| Un código del export del DGH de esa factura | **408** | 0 |
| Su traducción con el `MANUAL_SOAT_UVB` | **368** | 0 |
| Cualquier otra cosa | 5 | **146** |

Veníamos dando por hecho que el código SOAT que la glosa nombra siempre
servía. Sirve sólo cuando coincide con lo que la cuenta por cobrar tiene.
Los 88 más repetidos de los rechazados son la familia quirúrgica —honorarios
de cirujano (28), de anestesiólogo (21), de ayudantía (20) y derechos de sala
(19)—: el hospital no los registra como servicio aparte en la cuenta del
ADRES.

`cambiar_los_que_la_cuenta_no_tiene()` corre después de los cuatro escalones y
cambia el código que la cuenta no tiene por el renglón de esa misma factura
que mejor encaja, marcándolo en `REVISAR` con el que la glosa nombraba. La
plata y la causal no se tocan. `codigos_que_la_cuenta_no_tiene()` lo comprueba
sobre el archivo terminado y devuelve error si queda alguno.

De paso se sacó el escogedor de renglón a `_mejor_renglon()`, que ahora
comparten el cuarto escalón y el cambio.

**Sobre el lote del 21-09 ya entregado: llevaba 151 renglones que DGH habría
rechazado igual.** Con el arreglo son **0**, y sigue cuadrando en
$261.806.946 con 0 celdas vacías.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **87 pruebas**
(10 nuevas).


## Sesión 21-sep-2026 (tarde) — Las 547 sin código, y que todo cuadre

Dos cosas pidió el área, y las dos quedaron: **ninguna celda de servicio vacía**
y **cada factura sumando lo que el ADRES reporta glosado**.

**Las 547.** El tarifario SOAT no codifica dispositivos, insumos ni material de
osteosíntesis, así que el ADRES los manda sin código: 547 de las 1.650 glosas
del lote. DGH no acepta `SLNSERPRO` en blanco. Ahora el bot baja cuatro
escalones hasta llenarla, y ninguno inventa nada —el código siempre sale de esa
misma factura—:

1. el código SOAT que la propia glosa nombra;
2. el renglón que el cruce encontró en el export del DGH de esa factura,
   traducido al SOAT cuando `MANUAL_SOAT_UVB` lo traduce (`--manual-soat`);
3. el único código SOAT que nombran las otras glosas de su factura;
4. **nuevo** — `completar_de_la_factura()`: el renglón de esa factura que mejor
   encaja, por palabras compartidas (2 puntos) y valor exacto (1 punto); si
   nada puntea, el de más peso. Dos glosas no se amontonan en un renglón
   mientras quede otro libre.

El escalón 4 es el que cerró el archivo: 531 celdas las llenó el escalón 2 y
las **16** que quedaban, el 4. Ahí caen el dispositivo que cada uno llama
distinto —«CAUCHO SUCCION 3M X 6.4 MM. REF LM-86-300» del ADRES contra «TUBO
SILICONADO PARA SUCCION SIN CANULA DE YANKAUER» del hospital, los dos de
**$37.800**— y las causales que van por la reclamación entera. Todo lo que
llena el escalón 4 sale marcado en `REVISAR`.

**El cuadre.** El detalle del ADRES cuenta la misma plata más de una vez:
sumaba **$445.185.555** contra los **$261.806.946** que el propio ADRES reporta.
Con `--valor-glosado` el bot deja cada factura en su cifra exacta, quitando de
menos invasivo a más —las causales de la reclamación entera, un grupo de causal
completo (combinaciones de hasta cuatro códigos), el subconjunto más ajustado
por encima de la meta y, de último recurso, ajustar el renglón mayor—. Lo
quitado y lo ajustado va al archivo de cruce con su motivo. Como `CROTIPOBJ` es
de la factura entera, se vuelve a decidir con los renglones que quedaron.

Resultado del lote del 21-09: **1.107 objeciones · 37 facturas ·
$261.806.946**, **37 de 37 facturas cuadran**, **0 celdas vacías** y ningún
código que no salga de su propia factura.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **77 pruebas**
(19 nuevas: el manual del SOAT, los escalones 2 y 4, y el cuadre).


## Sesión 21-sep-2026 — El ADRES cambió la forma de la observación

El bot no podía leer el paquete nuevo. El ADRES manda el servicio metido en el
texto de la observación, y cambió el orden:

    forma A (31073)   …-Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
    forma B (21-09)   SE GLOSA--Terapia física, sesión-Procedimientos-29112

En la forma B el código va de último y no hay valor al final, así que la
expresión de la forma A no calza con ninguna de las 1.650 glosas del lote.

`servicio_de_la_observacion()` ahora prueba las dos. La forma B se ancla en el
**tipo de elemento** —vocabulario cerrado: `Procedimientos`, `Medicamentos`,
`Dispositivos Médicos`, `Material de Osteosíntesis`, `Insumo`, `No incluido
manual tarifario`, `Reclamacion`— y no en contar guiones: los códigos de
medicamento son registros INVIMA con guión adentro (`1982214-2`, `39007-02`) y
contarlos de atrás para adelante los partiría en dos.

Sobre el lote real: **1.103 de 1.650 glosas** salen con código (893 del
tarifario SOAT y 202 registros INVIMA). Las otras 547 son dispositivos médicos,
insumos y material de osteosíntesis, que el tarifario SOAT **no codifica**: el
ADRES las manda sin código y el bot rescata el nombre.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **58 pruebas**.


## Sesión 17-sep-2026 (noche) — En el ADRES, `SLNSERPRO` lleva el código SOAT

**El bot ponía el código equivocado.** `organizar_objeciones_adres_base.py`
llenaba `SLNSERPRO` con el CUPS del hospital que encontraba en el export del
DGH —`890793` para la consulta de urgencias, `873313` para la radiografía de
pierna—, y hasta lo tenía escrito como regla: «el código SOAT del texto NO se
escribe en SLNSERPRO, sería inventar un código». Era al revés.

Para las cuentas del ADRES, DGH tiene los servicios registrados por el
**tarifario SOAT**. Con el CUPS rechaza todas las filas:

    cuenta por cobrar (HUS0000405315), servicio (890793):
    la cuenta por cobrar no tiene asociado el servicio.

Así se cayó el cargue del **02-09-2026**, las 41 filas, una por una. Lo corrigió
el área el 17-09 con el archivo de errores y el `MANUAL_SOAT_UVB` en la mano.

Ahora `SLNSERPRO` lleva **el código SOAT que la glosa nombra**, que el bot ya
sacaba del texto de la observación para cruzar. El cruce contra el export del
DGH se mantiene, pero sólo para mostrarle al auditor a qué renglón facturado
apunta cada glosa y para los avisos: ya no decide la celda.

**`completar_codigos_soat()`** reemplaza a `completar_servicios()` y
`repartir_repetidos()`, que se habían armado sobre la premisa equivocada. Sólo
les falta código a las glosas que no nombran servicio (las causales de la
reclamación entera): se completan con el código SOAT que nombran las otras
glosas de esa misma factura, y sólo si es uno solo.

**`codigos_que_no_nombra_la_glosa()`** reemplaza al contrato «el código existe
en el export del DGH», que para el ADRES no aplica. La regla de no inventar se
comprueba igual sobre el archivo terminado: todo `SLNSERPRO` escrito tiene que
ser un código SOAT que salga de la propia BASE.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **49 pruebas**. Se
reescribieron 15 que afirmaban el comportamiento equivocado.


## Sesión 17-sep-2026 — Objeciones del ADRES desde la BASE ya codificada

**`tools/organizar_objeciones_adres_base.py`** (nuevo). Hermano de
`organizar_objeciones_adres.py` para la otra forma en que llega el trabajo del
ADRES: la `BASE_PARA_GLOSAS_CODIFICADA` de cuatro columnas —FACTURA, CODIGO,
VALOR GLOSA, OBSERVACION— con el código del Manual Único ya puesto, en vez del
Excel «ADRES DANIEL» crudo. Entrega el par que pide el área,
`OBJECIONES_ADRES_<DDMMAAAA>.xlsx` + `CRUCE_ADRES_<DDMMAAAA>.xlsx`, sobre el
motor de puntaje común (`tools/_cruce_dgh.py`) y con `verificar_reglas()`
corriendo sobre el archivo terminado.

El servicio no viene en una columna: va metido en el texto de la observación
(`-Procedimientos-39145-Consulta de urgencias. . POR VALOR $100`). El bot lo
rescata de ahí para cruzar, y **nunca escribe ese código en `SLNSERPRO`**: es
del tarifario del SOAT, no de DGH.

**Una glosa que no nombra servicio no cruza, aunque el valor calce.** Las
causales de la reclamación completa vienen sin código ni nombre
(`-Reclamacion--`). Sin nombre, lo único que queda para cruzar es el valor — y
en el lote del 17-09 la factura `HUS0000464331` tenía un solo servicio por el
mismo monto de la glosa, así que el cruce por valor le puso ese código a una
glosa que habla del formulario de reclamación: la factura quedaba objetada dos
veces sobre el mismo renglón.

**`avisos_de_repetido()`.** Avisa cuando dos objeciones de una factura quedan
sobre el mismo `SLNSERPRO`. Puede ser legítimo, pero también es como se ve un
cruce que erró, y `avisos_de_valor()` no lo alcanza a ver: las glosas de cien
pesos nunca se pasan de lo facturado. Con esto salió `HUS0000413717`, donde dos
glosas cayeron sobre la radiografía de hombro teniendo la factura dos
radiografías.

**`avisos_de_saldo()`.** Con `--saldos`, avisa las facturas donde el ADRES
objeta más de lo que la factura tiene de saldo. Ninguno de los tres avisos toca
el archivo: la regla del 100% de los renglones manda.

**El último corte manda al leer la observación.** La expresión que rescata el
servicio tomaba el PRIMER corte posible, así que en
`4308- corto-Procedimientos-21102-…` el código salía como
`Procedimientos-21102`. En este lote no se notó por casualidad —el texto de la
causal era más largo que el tope del grupo— y en el siguiente habría salido
mal. Lo encontró una prueba, no el archivo entregado.

**Ninguna celda de servicio sale vacía.** DGH rechaza el archivo con
`SLNSERPRO` en blanco, así que lo que el cruce no resuelve se completa con un
servicio de ESA factura —nunca inventado— y queda marcado en `REVISAR`. Elige
el que la glosa nombra: el ADRES no pone el nombre de un servicio sino la lista
de partes del cuerpo del tarifario SOAT («Brazo, pierna, rodilla, fémur,
hombro, omóplato»), y esa lista es justamente lo que desempata entre las
radiografías de la factura. Con `--dejar-vacias` se entrega tal como salió del
cruce.

**`repartir_repetidos()`.** El cruce mira cada renglón por separado, así que dos
glosas iguales de una factura caen las dos en el mismo servicio aunque la
factura tenga con qué repartirlas. En `HUS0000413717` había dos glosas de cien
pesos y dos radiografías —húmero y hombro—: el ADRES dice «brazo» y el DGH
«húmero», así que el cruce no los relaciona. Se reparten a un renglón de la
misma familia que esté libre. Es aritmética, no anatomía.

`tests/test_tools/test_organizar_objeciones_adres_base.py`: **52 pruebas**.


## Sesión 16-sep-2026 (noche) — El folio de la factura del ADRES 31078

**El paquete 31078 quedó armado entero: 76 facturas, 152 folios**, todos en la
carpeta de entrega (`5.FACTURAS - XML\XML`), con las 76 facturas originales
guardadas aparte antes de que el folio las pisara. 1.169 páginas en los EPICRIS
y 810 en los FACTURA.

De esas 76, **28 no tenían carpeta de soportes** y estuvieron a punto de
quedarse por fuera. Sí tenían todo lo demás en el paquete —factura, detallado
ajustado, respuesta a glosa y 17 con nota crédito—, así que bastó crearles la
carpeta vacía y correr el mismo bot.


**Los 96 folios del paquete.** CAROLINA (25 facturas: 759 páginas de folio
clínico + 320 del folio de la factura) y OSCAR (23: 316 + 233). El folio de la
factura sale en el orden del área —factura · detallado sin lo aceptado ·
representación gráfica · nota crédito—; como la representación gráfica ya viene
dentro del PDF del XML, el bot parte ese PDF y mete el detallado en la mitad en
vez de pegar una segunda.

**`indice_facturas()` ya no entrega un folio como si fuera la factura.** El
folio se llama igual que la factura del XML (`<NIT>_<FACTURA>_FACTURA.pdf`), y
el área entrega el paquete dejando los folios en esa misma carpeta, encima de
la original. En la corrida siguiente el bot se llevaría el folio: quedaría un
folio DENTRO de otro, con la carátula vieja en la mitad. `copiar_facturas()`
ahora mira la firma que el bot le deja adentro a lo que escribe
(`es_folio_nuestro()`), y si el PDF es suyo no lo copia, no arma el folio de esa
factura y avisa con el estado `ES UN FOLIO, NO LA FACTURA ORIGINAL` y la ruta
que hay que corregir. La factura que ya esté en la carpeta del gestor sigue
mandando sobre la del XML, así que volver a correr el bot sobre lo ya armado
—cuando lleguen las notas crédito que faltan— no cambia nada.

`tests/test_tools/test_unir_soportes_adres.py`: de 236 a **239 pruebas**.


## Sesión 16-sep-2026 (tarde) — Los folios de soportes del ADRES 31078

Tres defectos salieron armando los folios de CAROLINA, los tres con prueba.

**El paréntesis que cerraba el bloque (7 bots).** `UNIR_SOPORTES_ADRES.cmd` moría
al arrancar con «No se esperaba ... en este momento»: el `)` de
`echo Instalando pypdf (solo la primera vez)...` **cierra el bloque del `if`** en
CMD, y los tres puntos quedan de comando suelto. Como CMD lee el bloque entero de
una vez, el bot moría aunque el `if` no se cumpliera. Mismo renglón en
`OBJECIONES_ADRES`, `RESPUESTA TRAMITES DGH ADRES`, `DETALLADOS SIN ACEPTADO Y
PDF`, `BUSCAR_FACTURA`, `VIGILANTE_NOCTURNO` y `CONSOLIDAR COOSALUD`. Se escribe
`^(` y `^)`. Guarda: `echos_que_rompen_el_bloque()` en
`tests/test_icfes/test_bots_windows.py`, sobre los 62 `.cmd` y `.bat` del repo.

**`hoja_de_la_macro()` compartido.** `respuestas_adres_por_factura.py` tenía el
mismo `wb.worksheets[0]` que ya se le había corregido al descontador: con el
export nuevo contestaba «La macro no trae ninguna factura» y generaba cero
documentos. El ayudante se movió a `ajustar_detallado_glosas.py` —de donde los
dos bots ya importan `_abrir_libro` y `normalizar_factura`— con la columna de la
factura como parámetro. Con el export del 16-09: 81 PDF y 81 Word, $27.353.361.

**`copiar_respuestas()` y `--respuestas`.** La respuesta a glosa era el único de
los tres documentos del folio que había que copiar a mano a las 76 carpetas; la
factura ya la traía `--carpeta-facturas` y el detallado `--detallados`. Hermana
de las otras dos, con los mismos candados. Hizo falta `_sumar_al_clinico()`,
porque el `_sumar_al_folio()` que había solo servía para el folio de la factura.

Pruebas: `test_unir_soportes_adres.py` de 207 a 225;
`test_respuestas_adres_por_factura.py` de 26 a 27; `test_bots_windows.py` de 12 a
15.

**Resultado en el 31078:** 25 folios clínicos de CAROLINA, 759 páginas.

## Sesión 16-sep-2026 — Detallados del ADRES 31078 sin lo aceptado, y en PDF

Encargo del auditor sobre el paquete **31078**: quitarle al detallado de cada
factura la plata que el hospital ya aceptó y dejar un PDF por factura. Se usó
`tools/descontar_aceptado_detallado.py` (que ya existía, del 31068) y salieron
seis defectos, todos reproducidos con facturas reales y con prueba.

**`hoja_de_la_macro()`.** El bot leía `wb.worksheets[0]`. El Excel que hoy
exporta el motor trae primero CÓMO LEER, RESUMEN, POR QUÉ NOS GLOSAN, POR ÁREA Y
CENTRO, POR GESTOR y FACTURAS, y el detalle queda en `Hoja1`. Resultado: cero
facturas leídas y el mensaje «la macro no trae ningún VALOR ACEPTADO». Ahora se
busca la primera hoja cuya columna C traiga facturas `HUS…`.

**`_procedimiento_informativo()` + `filas_que_cuentan()`.** Segundo modelo del
subtotal: el procedimiento se imprime como dato y lo que cobra es el desglose.
Se prueban los dos modelos y gana el que reproduce **exacto** el subtotal del
archivo; si ninguno lo reproduce se conserva la salida conservadora de siempre
(solo renglones numerados) con el aviso REVISAR A MANO. Caso: **HUS411830**,
$105.400.

**`padre_que_suma()`.** Lo aceptado en un renglón de desglose ahora también le
baja al procedimiento que lo contiene, que es el que va al subtotal. Solo cuando
el modelo reproduce el subtotal. Caso: **HUS455655**, $12.900. *Cambia una
conducta documentada:* antes el subtotal no se movía —la prueba
`test_cuando_el_desglose_no_suma_el_subtotal_solo_baja_lo_del_padre` lo
afirmaba—, lo que dejaba el detallado cobrando plata ya aceptada. La prueba se
reescribió como `test_lo_aceptado_en_el_desglose_tambien_le_baja_al_procedimiento`.

**`ya_venia_descontado()`.** No volver a descontar lo que el gestor ya descontó a
mano. Se reconoce por el unitario —(tarifa − unitario) × cantidad == aceptado— y
se exige que cantidad × unitario dé el valor del renglón. Mirar solo el total
daba falso positivo en la **HUS413200** (una ampolla de dos reclamadas) y en la
**HUS408311** (unitario impreso que no corresponde). Casos reales: HUS407676,
HUS409911, HUS410035.

**`bajar_item()`.** Si lo aceptado son unidades enteras y queda al menos una,
baja la **cantidad** y deja la tarifa quieta. Antes repartía el descuento en el
unitario e imprimía tarifas inexistentes (**HUS407819**: `19 x $10.094,74` en vez
de `14 x $13.700`), que invitan a una glosa nueva por tarifa.

**`emparejar_por_parecido()`.** Última ronda de cruce por parecido ≥ 0,92, única
de los dos lados. `HUMIFICADOR` (ADRES) contra `HUMIDIFICADOR` (hospital):
$13.200 de la HUS407819 que no se descontaban de ninguna parte.

**`tools/DETALLADOS SIN ACEPTADO Y PDF.cmd`** (nuevo, CRLF): encadena el
descuento y `excel_a_pdf.py`. Sesión normal, sin elevación.

**Resultado del 31078:** 76 facturas, de $343.646.447 a $316.867.471
(−$26.778.976). Los $27.353.361 que acepta la macro quedan explicados: $26.778.976
descontados, $499.595 de cinco facturas sin detallado en el paquete y $74.790 que
ya venían descontados.

Pruebas: `tests/test_tools/test_descontar_aceptado_detallado.py` pasa de 40 a 56.

## Sesión 15-sep-2026 — Glosas ADRES: tope del aceptado y servicio repetido

Dos defectos reportados por el auditor, los dos reproducidos con facturas
reales del paquete 31078.

**Tope por renglón (HUS405942).** `revisar_topes_del_renglon()` y
`cantidad_en_discusion()` en `app/services/preauditoria_adres.py`, conectadas en
`guardar_decision()`: no se puede aceptar más plata ni más ítems de los que el
ADRES glosó en ese renglón. El `ValueError` sale en español y el router ya lo
traduce a 400. Deja pasar el caso de la glosa de **tarifa** (cantidad glosada 0
con plata glosada: el ítem en discusión es el reclamado) y el **texto libre** de
la macro en la casilla de cantidad. Solo mira lo que llega en el guardado, no lo
que ya está en la base: una factura con un valor viejo inflado se sigue
pudiendo trabajar y corregir.

**Las facturas CERRADAS conservan sus cifras.** `esta_cerrada(ficha)` decide, y
se consulta en `consultar_factura`, `texto_respuesta_factura`, el avance por
gestor y el informe Excel. `aceptado_sin_duplicar` (la regla vieja, por
`cuenta_valor`) se conserva íntegra con sus ocho pruebas y es la que se usa en
las cerradas; `aceptado_topado_por_servicio` (la nueva, por causales) solo
corre en las que siguen abiertas. `_fila_macro(con_codigo=...)` y
`armar_texto_respuesta(topar_por_servicio=...)` van apagados por defecto, así
que los bots de consola no cambian de comportamiento. Pedido del auditor: una
factura ya radicada no puede cambiar de cifra en el sistema.

**El tope de lo aceptado dejó de depender de `cuenta_valor` (HUS405985).**
`aceptado_sin_duplicar()` en `tools/glosas_adres_por_factura.py` ahora recibe
`(clave del ítem, causal, glosado, aceptado)` y saca el tope de las causales del
propio grupo, con `items_reales()` y `tope_del_item()`. La marca `cuenta_valor`
se calcula en el cargue con `bloques_de_item()`, que solo junta renglones
**contiguos**: cuando el reporte los trae salteados —18 de 18 filas en
HUS405985— quedaban todos marcados y el tope salía al doble. Los cuatro
desenlaces documentados de la función se conservan, con sus pruebas reescritas
sobre causales de verdad. **El valor glosado no se tocó.**

**`_fila_macro()` copia el CUPS.** Sin él, la carta agrupaba por
`(factura, "", valor glosado)` y dos servicios **distintos** del mismo valor
glosado se confundían: dos estudios de $159.400 aceptados salían declarados
como $159.400. Iba en el sentido contrario al defecto principal — declaraba de
menos, no de más.

**`_clave_item()` incluye el consecutivo y el nombre del servicio.** El ADRES
numera cada ítem de la reclamación: dos aplicaciones del mismo medicamento
llevan consecutivos distintos y son dos servicios. Y los renglones sin CUPS
—materiales de osteosíntesis— necesitan el nombre para no confundirse entre
ellos ($2,9 millones en una sola factura del paquete 31078).

**`items_reales()` no junta ciclos incompletos.** Con causales 4302, 4302, 4302
y 4308 la división `4 // 2` da 2, pero la 4302 sola ya aparece tres veces: son
al menos tres servicios. Solo se juntan renglones cuando TODAS las causales
aparecen el mismo número de veces; si no, se cuentan todos y el tope queda más
alto, nunca más bajo.

**`items_repetidos()`** (nuevo, expuesto en `consultar_factura`) — los servicios
que el reporte trae en más de un renglón, agrupados con la misma clave con la
que se consolida la plata. Deja por fuera los renglones **sin CUPS** (sin
código la clave colapsa y el aviso sería falso) y las **glosas totales** (que la
pantalla no muestra). Dice cuántas veces viene, en qué causales, cuántos
servicios parecen ser y cuánto hay ya aceptado en cada causal.

**`aplicar_sugerencias()` sigue llenando cada renglón con su valor.** Se probó
dejar el renglón hermano en cero y salió peor: `rta_glosa_completa` imprime los
renglones sin plata con la plantilla de los objetados, así que la carta quedaba
con una línea «SE ACEPTA … POR VALOR DE $104.300» sin cantidad y mal formada.
La plata no se duplica donde importa —el total declarado va topado— y el aviso
de la pantalla le dice al gestor que el servicio viene repetido.

**Pantalla (`static/index.html`).** `gaTopeCantidad`, `gaItemRepetidoDe`,
`gaAvisoRepetidoEnFila`, `gaAvisoItemsRepetidos` y `gaIrAlRenglon` (nuevas);
`gaCeldaAceptado(g, d)` recibe el dictamen; `max` en la casilla de plata, aviso
antes de mandar el guardado, `detail` del servidor leído en vez de «HTTP 400»,
marca roja sobre lo que quedó guardado de más, y `gaDecidir` ya no precarga la
plata en un renglón cuyo hermano ya la tiene.

**Pruebas:** `test_adres_topes_del_renglon.py` (19) y `test_adres_items_repetidos.py`
(11) nuevos; `TestElTopeDeLoAceptado` en `test_glosas_adres.py`;
`TestElCasoDeLaHUS405985` y dos pruebas de la carta en
`test_adres_aceptado_no_se_cuenta_doble.py`; `TestNoLlenaDosVecesElMismoServicio`
en `test_adres_aplicar_sugerencias_llena_el_valor.py`; y nueve de pantalla
corridas con Node en `test_glosas_adres_cantidades.py`.

## Sesión 14-sep-2026 (9) — CAJACOPI (entidad 11) y dos correcciones del cruce

**`tools/organizar_objeciones_cajacopi.py`** (nuevo) — undécima entidad. Su
export trae `FACTURA | CODIGO GLOSA | CODIGO SERVICIO | SERVICIO | CANTIDAD DE
SERVICIOS | VALOR GLOSA`: es de las pocas que manda **código y nombre** del
servicio en columnas propias, así que el cruce tiene las tres señales.
`codigo_servicio()` separa el sufijo entre paréntesis (`441302 (I)` → `441302`,
que en el DGH es `441302H`) y deja que el valor desempate. Registrada en
`app/services/objeciones_dgh_service.py` (señas `CANTIDAD DE SERVICIOS` +
`CODIGO SERVICIO`, que ninguna otra usa) y nombrada en la ayuda de la pantalla.
Lote del 10-sep: 25/25 en ALTA, 0 en REVISAR, 0 vacías; pantalla y consola dan
el mismo archivo byte a byte.

**`avisos_de_valor()` en `tools/_cruce_dgh.py`** (nuevo, para todas las
entidades) — suma `CROVALOBJ` por `(factura, SLNSERPRO)` sobre el archivo
terminado y lo compara con lo facturado para ese servicio. No cambia el
archivo; sale en `Resultado.avisos` y en el log. Detecta la doble glosa que en
MUTUAL costó $2.173.710 el 7-sep.

**Dos defectos del cruce por palabras propias (sesión 8), que ese aviso
destapó:**

1. La señal de nombre (hasta 5,0 puntos) podía superar una coincidencia exacta
   de valor (3,5). En `HUS0000541476`, «PORTATIL REGION RADIOGRAFIA DE TORAX»
   se cruzaba con `871121` (RADIOGRAFÍA DE TÓRAX, vu $140.000) en vez de
   `ART27P12` (PORTÁTILES, vu $102.700 y total $205.400 exacto). Igual con la
   extensión de anestesia.
2. Entre dos servicios con el mismo valor unitario no se miraba cuántas
   unidades facturó el hospital: `FMQ2053` (×5) y `FMQ3598` (×7) a $61.200, y
   la objeción de $428.400 iba al de 5.

**La regla que los resuelve**, verificada contra los 12 casos decisivos: el
valor identifica sólo si el renglón que coincide **comparte al menos una
palabra propia** con el nombre que mandó la entidad (`ctx["valor_senala_otro"]`
y el tope `TOPE_NOMBRE_SIN_VALOR = 2.0`); si no comparte ninguna, la
coincidencia es casualidad y manda el nombre — una jeringa no es un catéter
porque valgan lo mismo. Se suma `cuadra con el total facturado del servicio`
(+1,0), con la misma condición.

Dos de los «5 códigos corregidos» que reportó la sesión 8 en SALUD TOTAL
(RADIOGRAFÍA PORTÁTIL y EXTENSIÓN DE ANESTESIA) eran en realidad regresiones;
quedan corregidos. Sobre el archivo entregado esa mañana: 10 renglones cambian
a un código mejor y BAJA pasa de 26 a 10. DISPENSARIO, MUTUAL 7-sep, MUTUAL
8-sep y CAPITAL salen **idénticos**.

17 pruebas nuevas del bot de CAJACOPI y 9 más en `test_cruce_dgh.py` con los
casos reales (jeringa/catéter, proteína C/Coombs, portátil/radiografía, las dos
bombas de nutrición).
## Sesión 14-sep-2026 (12) — Cuadrar la factura con lo que hay, y cuatro defectos del derrame

El auditor: cargar en DGH la objeción que falta ya no es posible. «Cuadre el
archivo con la información que tenemos y no me ponga problemas.»

- **`_cuadrar_la_factura()`.** Lo aceptado que no cabe en el renglón de su
  servicio se aplica en otros renglones de la MISMA factura con saldo. La cuenta
  cierra con lo que se le respondió a la ADRES y se sigue respetando que ningún
  renglón acepte más de lo que objetó. Cada renglón que recibe deja escrito de
  qué respuesta salió y por qué cayó ahí. 80 de 81 facturas cuadran exacto
  ($29.287.661 de $29.676.761); la que falta, la HUS413877, ya está aceptada al
  100 % de lo que DGH tiene objetado.
- **Cuatro defectos que halló la verificación adversarial**, todos cerrados:
  la clave de grupo no llevaba el nombre del servicio (CATETER 18 y 20 comparten
  código INVIMA y precio, y 115 respuestas vienen sin código); un renglón podía
  recibir plata de otro servicio solo porque el cruce lo había amarrado por el
  texto pegado en sus observaciones (`_es_del_servicio` le exige prueba propia);
  $173.700 cayeron sobre renglones cuyo texto decía «SE OBJETA» (ahora la
  observación encabeza con la respuesta que reconoce el valor); y el paso de
  cirugías inscribía el renglón en grupos que no le habían dado un peso.
- **45 pruebas.** Controles sobre el paquete completo: 0 renglones por encima de
  lo objetado, 0 facturas por encima de lo declarado, 0 renglones con plata cuyo
  texto no diga «SE ACEPTA».

## Sesión 14-sep-2026 (11) — El soporte decía «SE SUBSANA» sobre $2.692.000 aceptados

El auditor abrió la HUS407666 en los dos Excel: el motor $4.282.100, el trámite
$3.530.200. *«Necesito que todo cuadre, no que me pase y diga que no se puede.»*
La pantalla dejaba ver dos defectos, y detrás de ellos el motivo real.

- **El derrame dejaba el texto viejo.** Un renglón podía recibir la plata de la
  respuesta que acepta y quedarse con la observación de la que subsana: la fila
  del «Abdomen total» tenía $2.692.000 aceptados bajo un texto que empezaba
  «2108-SE SUBSANA». Ahora el derrame **añade la respuesta de la que salió la
  plata**, con su causal, para que el soporte diga lo que el valor hace.
- **Amarres de otra causal, callados.** Un renglón objetado por 3209 podía
  quedarse con la respuesta de 3109 del mismo servicio sin avisar. Ahora lo dice
  en la observación.
- **`falta_por_objetar()`.** Cuando una factura no cuadra no es que el cruce
  falle: es que el hospital aceptó de un servicio MÁS de lo que ese servicio
  tiene objetado en DGH. El informe final ahora nombra el servicio, cuánto hay
  objetado, cuánto se aceptó y **cuánta objeción falta cargar** — que es lo único
  que lo arregla. En el 31078: 21715 de la HUS407666 ($751.900), 21709 de la
  HUS413877 ($389.100) y 19399 de la HUS405985 ($69.900).
- **4 pruebas nuevas** (44), entre ellas la que recorre el archivo entero y exige
  que **ningún renglón con plata lleve un texto que no diga «SE ACEPTA»**.

Comprobado sobre las 81 facturas del 31078: cero renglones con el soporte
contradiciendo al valor, 78 de 81 cuadran exacto, y las 3 que no traen escrito
qué hay que cargar en DGH para que cuadren.

## Sesión 14-sep-2026 (10) — El sobrante del cruce volvía a nadie, y el bot no cuadraba solo

El auditor filtró una factura en los dos Excel y comparó las sumas de la barra de
estado: el motor decía $104.900 y el trámite $99.800. Y pidió resolverlo «no solo
este caso sino cualquier otro caso igual».

- **`_derramar()`.** El cruce casa UNA respuesta con UN renglón, pero la ADRES y
  DGH no parten el cobro igual: la ADRES glosó el catéter cinco veces de $5.100
  (aceptó las cinco, $25.500) y DGH lo cargó en cuatro líneas de $5.100, $5.100,
  $10.200 y $5.100 (también $25.500). El cruce ponía $5.100 en cada línea y
  dejaba la quinta respuesta colgando. Ahora todo sobrante se vierte en los
  renglones del MISMO grupo de servicio (factura, código, valor glosado) que
  tengan hueco, sin pasar de lo objetado de cada uno y sin cruzar de servicio.
  Los renglones sin respuesta —los que dicen «NO SE ACEPTA»— no pertenecen a
  ningún grupo y no reciben nada: su texto no puede contradecir al valor.
- **La nota del reparto se escribe al final**, con el valor ya definitivo, para
  que no diga «ya está agotado» sobre un renglón al que el derrame le devolvió
  plata.
- **`cuadre_por_factura()`.** Declarado por el motor contra colocado en el
  trámite, factura por factura, impreso al terminar. Es el control que el auditor
  hacía a mano. Avisa en vez de hacer fallar —hay descuadres legítimos, cuando la
  plata no tiene dónde descontarse en DGH— pero lo contrario, escribir MÁS de lo
  que el motor declara, sí es una queja de `--revisar`.
- **Corrección de la sesión (8).** Allí se dijo que `VALOR ACEPTADO` (W) repetía
  la plata y se cambió a `VALOR ACEPTADO QUE SE DECLARA` (AI). **Era falso**: las
  dos columnas suman lo mismo ($29.676.761), solo que la W viene renglón por
  renglón y la AI consolidada por servicio. Se vuelve a leer la W —la que el
  auditor suma en pantalla— y la AI queda de respaldo, repartiéndola solo si de
  verdad viene consolidada. La única diferencia real entre ambas son $389.100 en
  un renglón de la HUS413877, donde el gestor homologó un servicio y declaró más
  de lo glosado; no se topa ahí a propósito, porque el tope que manda es lo
  objetado en DGH y topar dos veces escondería el descuadre.
- **8 pruebas nuevas** (40): los cinco catéteres contra cuatro líneas, el tope por
  renglón, que no se pase a otro servicio, que no caiga en un «NO SE ACEPTA», que
  la nota concuerde con el valor final, y el cuadre que avisa sin hacer fallar.

RADICADO 31078: **$28.465.861** colocados de $29.676.761 declarados, **78 de 81
facturas cuadran exacto**. Los $1.210.900 restantes están en tres facturas donde
los renglones de ese servicio ya están llenos hasta lo objetado (HUS407666,
HUS413877, HUS405985): no es un error del cruce, es que en DGH no hay dónde
descontarlos.

## Sesión 14-sep-2026 (9) — El trámite del ADRES leía la columna de plata equivocada

El auditor: *«No trae bien los valores aceptados»*, y mandó el Excel que saca el
sistema con fecha de hoy. El error era doble.

- **La columna.** El export del motor trae `VALOR ACEPTADO` (W) y `VALOR
  ACEPTADO QUE SE DECLARA` (AI). Se leía la W, que **repite** la cifra en cada
  renglón de un servicio cobrado varias veces —cuatro catéteres de $5.100 salen
  con $5.100 cada uno— y **no está topada**: en la HUS413877 declaraba $551.400
  aceptados sobre una glosa de $162.300. Ahora se lee la AI, que viene
  consolidada y topada; si el Excel es viejo y no la trae, se cae a la W.
- **`_repartir_lo_declarado()`.** La AI deja el total del grupo en un renglón y
  ceros en los demás. Tomada tal cual, ese renglón solo puede descontar su propio
  tope y el resto se pierde: de los $20.400 de los cuatro catéteres se colocaban
  $5.100. Se reparte de vuelta entre los renglones de (factura, código, valor
  glosado), topando cada uno en lo suyo.
- **El PDF ya no pisa una decisión del motor.** El PDF radicado se imprime en un
  momento dado; si el gestor decidió después, el motor va más adelante. Antes el
  PDF sobrescribía y devolvía la cifra vieja. Ahora solo llena los renglones que
  el motor dejó sin decidir.
- **El export es una foto.** Queda escrito en el README: hay que sacarlo el mismo
  día que se arma el trámite. Con el del 02-09 (412 glosas decididas de 1.087)
  salían $22.051.435; con el del 14-09 (las 1.087), $26.053.361.
- **4 pruebas nuevas** (32): que la columna declarada le gane a la otra, que tope
  el valor inflado de la HUS413877, que lo consolidado se reparta sin perder
  plata, que un export viejo sin esa columna siga sirviendo, y que el PDF viejo
  no pise una decisión del motor.

RADICADO 31078: 2.109 de 2.109 renglones, cero vacíos, **$26.053.361** aceptados
($4.001.926 más que la entrega anterior) y ninguna factura aceptando por encima
de lo objetado.

## Sesión 14-sep-2026 (8) — El cruce contra el DGH ahora pesa las palabras propias

El lote de SALUD TOTAL del 9-sep dejó **37 de 268 renglones sin `SLNSERPRO`**.
La causa no era el archivo de la entidad: `parecido_desc()` compara los dos
nombres completos con `SequenceMatcher` y el parecido se hunde cuando la
entidad manda el nombre reglamentario largo («CEFTRIAXONA (SAL SODICA) POLVO
PARA RECONSTITUIR A SOL. INY. 1 G») contra el nombre corto del hospital
(«CEFTRIAXONA AMP X 1 GR»). Peor: las palabras de presentación pesaban igual
que el principio activo, así que en la factura HUS0000549009 **MIDAZOLAM
(0,712) le ganaba a CLINDAMICINA (0,582)** para la objeción de CLINDAMICINA —
el motor escribía el código equivocado o ninguno.

**`tools/_cruce_dgh.py`** — señal nueva, aditiva, sin tocar ninguna de las
cuatro reglas fijas del archivo de OBJECIONES:

- `PRESENTACION_DESC` — lista de palabras de forma/envase/unidad (SOLUCION,
  INYECTABLE, AMP, TABLETA, ML, MG…) que pesan **cero**: dicen cómo viene el
  producto, no cuál es.
- `pesos_propios(lineas)` — peso IDF de cada palabra **dentro de esa factura**:
  la que usan muchos servicios no distingue; la que usa uno solo, sí.
- `parecido_propio(ta, linea, peso)` — media armónica de la cobertura en los
  dos sentidos, para que un nombre corto del DGH no «cruce» con cualquier
  nombre largo que lo contenga. Empareja variantes de escritura
  (FOLLEY/FOLEY, HUMIDIFICADOR/HUMIFICADOR) con `SequenceMatcher ≥ 0,86`.
- `_calificar_propias()` decide **por código, no por renglón**, y exige margen
  sobre el segundo candidato: `PROPIO_FUERTE=0,55` con margen `0,12`, o
  `PROPIO_MINIMO=0,30` con margen `0,15`. En empate no califica ninguno — la
  celda queda vacía (regla 6).
- En `_puntuar()` los dos caminos del nombre (texto completo / palabras
  propias) se toman **por el máximo, nunca sumados**, para no inflar la
  confianza.
- `Cruce.candidato` — cuando no alcanza, el reporte dice contra qué comparar
  («lo más parecido: FMQ0535 …» / «empatan FMO00223 y FMO01332»). No se
  escribe en `SLNSERPRO`.

**Rendimiento — de 42 s a 5 s** en ese mismo lote (8×). El cuello era
`SequenceMatcher` (6,1 M llamadas, 61 s de CPU): se memoiza `parecido_desc()`,
se precalculan los pesos por factura al leer el export, y un índice de palabras
evita puntuar renglones que no comparten nada con la objeción.

**Verificación sobre los cinco lotes ya entregados**, comparando `SLNSERPRO`
renglón por renglón: **ninguna celda que tenía código quedó vacía**. SALUD
TOTAL 37→5 vacías (y 5 códigos que estaban **equivocados** quedaron
corregidos), DISPENSARIO 1→0, MUTUAL 8-sep 4→2; MUTUAL 7-sep y CAPITAL sin
cambios. `verificar_reglas()` pasa en los cinco.

Las 9 celdas que siguen vacías son sinónimos farmacéuticos (CLORURO DE
SODIO/SOLUCIÓN SALINA, PARACETAMOL/ACETAMINOFÉN), un empate real entre dos
tornillos y un renglón que no está en el export. Llenarlas exigiría una tabla
de equivalencias que debe aportar el hospital, no el motor.

10 pruebas nuevas en `tests/test_tools/test_cruce_dgh.py` con los casos reales
del lote.
## Sesión 14-sep-2026 (8) — El trámite de DGH del ADRES se diligencia completo, sin renglones vacíos

El auditor devolvió la entrega anterior del RADICADO 31078: 113 renglones sin
respuesta y 261 sin observación. *«No me sirven datos vacíos, todo debe ir
diligenciado según lo que se trabajó sin saltarse nada.»* Un renglón sin las
cuatro columnas hace que DGH rechace el cargue y esa glosa se queda sin responder.

- **`tools/respuesta_tramites_dgh_adres.py` (nuevo).** Llena `FECHA DE CARGUE`,
  `CODIGO RESPUESTA`, `VALOR ACEPTADO` y `OBSERVACION` del export de seguimiento
  de DGH para el ciclo ADRES/FURIPS, en **todos** los renglones. Es el hermano de
  `respuesta_tramites_dgh.py` (COOSALUD), que responde por extemporaneidad y no
  se debe mezclar con este.
- **La fuente que faltaba.** Antes solo se cruzaba contra los PDF radicados
  (965 respuestas para 2.109 renglones). Ahora se cruza además contra el export
  del propio motor (*Glosas ADRES → Exportar Excel*), que trae la respuesta
  renglón por renglón con su servicio. Los PDF siguen mandando cuando existen:
  son lo que se firmó y se radicó.
- **El amarre va por el texto de la glosa, no por el código.** DGH usa su código
  interno (`FMQ0114`) y el ADRES el del INVIMA o el CUPS (`2016DM-0000215-R2`)
  para el mismo catéter. Lo que sí viaja igual es la causal + anotación que el
  auditor pegó en «Observaciones» al objetar. Se puntea cada pareja (texto +100,
  causal +40, valor +30, servicio +25, código +15) y se casan de mayor a menor,
  exigiendo siempre una prueba fuerte: coincidir solo en plata no prueba nada,
  hay cientos de renglones de $5.100.
- **Una aceptación se aplica una sola vez.** Una glosa del ADRES puede venir
  partida en varios renglones de la cuenta por cobrar (el ADRES glosa $209.100 de
  radiografías y DGH los tiene en tres líneas de $69.700). El valor aceptado se
  reparte con saldo: cuando se agota, los demás renglones van en cero con la nota
  que lo explica. Sin eso se regalaría plata que nadie aceptó.
- **Lo que no tiene respuesta de un solo renglón se dice, no se deja en blanco.**
  En 10 facturas el ADRES glosó la reclamación completa por el formulario FURIPS
  (causales 2102, 2103, 2010, 3122): 1.275 renglones de DGH sin respuesta
  servicio por servicio. Revisados los 81 PDF y el detalle del motor no hay ni un
  peso reconocido, así que van en `RE9901` con la observación que dice el porqué.
- **`tools/leer_evidencias_adres.py` (nuevo).** El camino de vuelta de los PDF
  que arma `app/services/evidencia_adres_pdf.py`. Pega las filas que `splitInRow`
  parte entre páginas; sin eso media respuesta se perdería.
- **No sale «[Reparado]».** El export de DGH trae `mc:Ignorable` y su tabla de
  textos compartidos, y openpyxl pierde las dos cosas al guardar. La hoja se
  reescribe como texto por dentro del zip: eso también garantiza que las columnas
  `A..AH` no se muevan ni un byte, que es lo que verifica `--revisar`.
- **28 pruebas nuevas** con los casos borde: trámite vacío, factura en cero, la
  misma aceptación en dos renglones, aceptar más de lo objetado, fecha al revés,
  volver a correr el bot sobre un archivo ya diligenciado y texto con caracteres
  de control.

Resultado en el RADICADO 31078: **2.109 de 2.109 renglones diligenciados**, cero
celdas vacías, $22.051.435 aceptados de $297.117.244 objetados.

## Sesión 14-sep-2026 (7) — El tercer sitio que escribía el veredicto a medias

Al completar los 30 veredictos pendientes sobre la base real, **ninguno** tenía
rastro en la bitácora de auditoría. La causa: no los marcó una persona.

**`texto_fijo_detector.py:270`** — cuando llega el documento de la EPS, el
detector lo clasifica, aplica el texto canónico y pone
`glosa.estado = clase["estado_sugerido"]`. Unas líneas más abajo pone también
`fecha_decision_eps`… **pero no `decision_eps`**. Es el mismo defecto que se
arregló esta mañana en el PATCH de una glosa y en el cambio masivo, en un
tercer sitio que no se había mirado: 30 glosas RATIFICADAS por **$88.177.921**
que la plata recuperada, el tablero de gerencia, el ranking de gestores y
`ml_ratificacion` no veían.

Ahora llama a `sellar_veredicto_eps()`, que sella solo los cuatro veredictos
finales — `EXTEMPORANEA` pasa de largo, que es lo correcto: es una etapa del
trámite, no una decisión de la entidad.

**Y una corrección en el reporte del saneador.** Contaba «con rastro en la
bitácora» y «sin rastro», pero le decía al auditor que las segundas *«quedan
sin fecha»* — cuando muchas ya la traían puesta por este mismo detector.
Contar una cosa y reportar otra es exactamente lo que pasó con la columna de
tarifas. Ahora son tres cuentas separadas: fecha de la bitácora, fecha que ya
traían, y sin fecha de ninguna parte.

**Pruebas:** 3 en `test_texto_fijo_detector.py` (sella RATIFICADA; no sella
EXTEMPORANEA; no pisa una glosa ya decidida) — verificadas quitando el sello:
**falla**. Y 2 en `test_sanear_veredictos.py` para las tres cuentas de la fecha.

## Sesión 14-sep-2026 (6) — La unificación iba en la dirección equivocada

**El error.** Se preguntó «¿cuál nombre deja?» como si fuera una elección
libre. No lo era: el código ya tenía la respuesta en dos lugares, y ninguno se
miró antes de mover 311 glosas.

1. **`recepcion_service.py:462`** — `("FAMISANAR", "FAMISANAR EPS")`. El
   importador renombra a **«FAMISANAR EPS»** todo lo que llega del portal. El
   comentario de arriba lo dice: la clave canónica es la de `CONTRATOS_HUS`
   «para que la IA use los mismos nombres que conocen sus bloques de contexto
   contractual».
2. **`main.py:115`** — el motor **siembra** en cada arranque un
   `ContratoRecord` por cada llave de `CONTRATOS_DEFAULT` que no encuentre, y
   `"FAMISANAR EPS"` es una de ellas. El motor arranca cada ~5 minutos con el
   auto-despliegue.

Juntas: unificar hacia «FAMISANAR» se deshacía solo con el próximo lote, y
además dejaba un contrato cascarón bajo el nombre canónico — o sea, la división
volvía **con un contrato de menos**.

**La guardia.** `nombres_canonicos()` lee las dos fuentes y `unificar()` se
niega cuando el ORIGEN es canónico y el DESTINO no, diciendo el comando al
revés. Cuando ninguno lo es —el caso de ADRES— no estorba.

**El cascarón del sembrador.** `_es_contrato_recien_sembrado()` reconoce el
contrato que crea `main.py:115`: texto igual al de `CONTRATOS_DEFAULT`, sin
`pdf_path` y sin cláusulas. Ese no bloquea la unificación (se reemplaza por el
del origen, que es el real); uno con PDF sí la bloquea, porque lo cargó el
coordinador.

**Pruebas:** el bloque de unificación se rehízo entero en la dirección
correcta (43 en el archivo). Nuevas: la guardia rechaza la dirección mala y
propone la buena; dos nombres no canónicos se unifican en cualquier sentido
(ADRES); el cascarón no bloquea; uno con PDF sí.

## Sesión 14-sep-2026 (5) — La columna «tarifa pactada» estaba mintiendo

**El error.** `mesa_de_pruebas._tiene_tarifa` reimplementaba la búsqueda de
tarifa con **la mitad** de la lógica del motor: solo el
`TarifaContratadaRecord.eps.ilike('%eps%')`. El buscador real
(`tarifa_lookup_service._buscar`) hace **dos pasadas**: esa, y una segunda por
palabras significativas (`dictamen_stale._matchea_eps`), que es la que hace que
una glosa de «FAMISANAR EPS» alcance las tarifas cargadas como «FAMISANAR».

Comprobado ejecutando el matcher del motor: `_matchea_eps("FAMISANAR EPS",
"FAMISANAR")` → **True**.

**Qué produjo.** La mesa reportó «TARIFA PACTADA: NO» en cinco glosas de
FAMISANAR donde el motor sí encuentra tarifa, y el plan de `--unificar` mostró
«0 tarifas» para «FAMISANAR EPS» frente a 6.655 de «FAMISANAR» — una cifra que
habría llevado a decidir la unificación por una razón que no existe.

**El arreglo.** Ninguna de las dos herramientas calcula ya nada: preguntan.
`_tiene_tarifa` delega en `tarifa_lookup_service._buscar`, y la columna TARIFAS
del saneador cuenta con `_matchea_eps` sobre los nombres distintos de la tabla.
Es la misma regla del repo que ya vale para los pesos (`tools/_dinero.py`): una
sola implementación, no una copia a medias en cada herramienta.

**Lo que sí sigue en pie para unificar**, y que no depende de las tarifas: el
precedente interno (`confidence_scorer.py:82` → `GlosaRecord.eps == eps`), el
banco de argumentos ganadores (`few_shot_gold.py:167`, `ilike` sin comodines =
exacto) y **el contrato y las cláusulas** (`glosa_service.py:906`,
`glosa_ia_prompts.py:343` → `== eps.upper()`). Los tres comparan el nombre
exacto.

**Pruebas:** 4 nuevas. La de la mesa reinyecta la mitad de la lógica y **falla**.

## Sesión 14-sep-2026 (4) — Unificar el nombre de una EPS sin dejarla sin contrato

El auditor decidió los nombres: `FAMISANAR` y `ADRES`. `sanear_veredictos.py`
gana `--unificar "ORIGEN=>DESTINO"` (repetible), que **solo muestra el plan**
hasta que se le pasa `--aplicar`.

**La trampa que esto evita.** El contrato y las cláusulas se buscan por el
nombre EXACTO de la entidad — `glosa_service.py:916` hace
`ClausulaContrato.eps == eps.upper()`, y lo mismo `glosa_ia_prompts.py:343`.
Renombrarle la EPS a 303 glosas sin llevarles el contrato las deja sin cláusula
y sin tarifa pactada: justo lo que el motor necesita para argumentar, y justo
lo que se le viene reclamando a los dictámenes. Por eso el comando mueve las
dos cosas o no mueve ninguna, y se niega cuando los dos nombres tienen contrato
o cláusulas propias.

**El orden importa, y está probado.** `contratos.eps` es **llave primaria** y
`clausulas_contrato.eps` es una **llave foránea que la base sí hace cumplir**
(`PRAGMA foreign_keys=ON` en `database.py:25`). Renombrar el contrato en sitio
falla con *FOREIGN KEY constraint failed*. El comando crea la fila nueva
copiando **todas** las columnas (PDF y metadatos incluidos), mueve las
cláusulas a ella y recién entonces borra la vieja.

Las tarifas NO se mueven: se buscan por coincidencia parcial
(`tarifa.eps ILIKE '%<eps>%'`), así que un nombre más corto alcanza más
tarifas, nunca menos.

**Una prueba que no probaba nada, corregida.** El fixture de
`test_sanear_veredictos.py` creaba el SQLite en memoria sin los PRAGMAs del
motor. Con el renombrado en sitio reinyectado, las 35 pruebas pasaban —
mientras la base del hospital lo rechazaba. Ahora el fixture llama a
`registrar_pragmas_sqlite()`, la misma función que usa producción (extraída en
su día precisamente para poder probarla), y con el defecto reinyectado **falla**.

**Pruebas:** 10 nuevas (35 en el archivo), la mayoría sobre lo que el comando
debe **negarse** a hacer: unir cuando los dos lados tienen contrato, cuando los
dos tienen cláusulas, o copiar el contrato a medias perdiendo el PDF.

## Sesión 14-sep-2026 (3) — Los 62 veredictos que media plataforma no veía

**Segunda corrección de la mesa (misma tarde, corrida real).** Faltaba una
tercera familia sin analizar: `detector_pre_ia` — la regla del coordinador
aparta las glosas de más de $2M para verificación manual antes de pasarlas por
IA, y su dictamen dice «pendiente de análisis con IA». Tres de las cinco
primeras eran de esas. Ahora se filtra por `MODELOS_SIN_ANALIZAR` **y** por
`AVISOS_SIN_ANALIZAR` sobre el texto, para que un cuarto marcador con otro
nombre de modelo siga quedando fuera.

**Corrección de criterio en `sanear_veredictos.py`.** `SUBSIDIADO` y
`CONTRIBUTIVO` estaban en `_RUIDO`, o sea que la herramienta proponía unificar
«ALIANZA … SUBSIDIADO» con «ALIANZA … CONTRIBUTIVO». Son contratos distintos,
con tarifas que pueden diferir y plata que no se mezcla. Ahora el informe tiene
dos secciones: los nombres a unificar (mismo contrato escrito distinto) y, por
separado y sin proponer nada, el mismo pagador en dos regímenes.


**Corrección de la propia mesa, encontrada en su primera corrida real.** El
filtro era «que tenga dictamen», y el aviso de importación (*«Glosa importada
desde recepción · Pendiente de análisis»*) también vive en ese campo. Resultado:
de las 3.028 glosas, las cinco de mayor valor que trajo eran tres sin analizar
(`modelo_ia='importacion_recepcion'`) y dos de plantilla (`texto_fijo`).
Ahora se excluyen ambas por defecto, con `--incluir-sin-analizar` y
`--incluir-texto-fijo` para pedirlas a propósito. Además el texto sale sin el
HTML de presentación (`sin_html`) y los renglones que el portal repite por
unidad del servicio se colapsan indicando cuántas veces venían
(`sin_repeticiones`) — presentación, el dato guardado no se toca.


El diagnóstico sobre la base real del hospital (3.028 glosas) dejó ver dos
cosas que el arreglo del veredicto no cubría.

**1. Los veredictos de antes.** Hay 62 glosas con veredicto final de la EPS
(32 LEVANTADA, 30 RATIFICADA) marcadas cuando el motor lo anotaba en un solo
campo. El arreglo de la sesión anterior vale de ahí en adelante; esas 62
siguen invisibles para `plata_recuperada`, `dashboard_ejecutivo`, `usuarios`,
`rag_service`, `ml_ratificacion` y `detector_anomalias`.

`tools/sanear_veredictos.py` (nuevo) las completa. La fecha sale de la
**bitácora de auditoría** (`AuditLogRecord` con `campo='estado'` y
`valor_nuevo` igual al estado actual, la más reciente): no es cuándo decidió
la EPS, es cuándo se registró, que es lo más cerca de la verdad sin
inventarla. Donde no hay rastro, la fecha **queda en blanco a propósito** —
ponerle la de hoy diría que la EPS decidió hoy, y la de creación que decidió
antes de que le contestáramos. Por eso el saneo no usa la fecha que pone
`sellar_veredicto_eps` (correcta al marcar hoy, mentira al completar lo de
antes): llama al sello por la decisión de qué estados cuentan, y la fecha la
pone él.

**2. La misma entidad con dos nombres.** `FAMISANAR EPS` (303 glosas) y
`FAMISANAR` (83); `ADRES-ACCIDENTES DE TRANSITO` (72) y `ADRES ACCIDENTES DE
TRANSITO` (9), que difieren en un guion. No es cosmético:
`confidence_scorer.py:82` compara `GlosaRecord.eps == eps` —exacto— y
`few_shot_gold.py:167` usa `ilike` sin comodines, que es lo mismo. Una glosa
escrita de una forma **no encuentra los casos ganados escritos de la otra**. Y
la búsqueda de tarifa pactada hace `tarifa.eps ILIKE '%<eps de la glosa>%'`,
así que una glosa de «FAMISANAR EPS» tampoco alcanza una tarifa cargada como
«FAMISANAR».

La herramienta lo **informa y no lo toca**: agrupa por nombre normalizado (sin
tildes, sin signos, sin las palabras de razón social ni las letras sueltas de
«E.P.S.»/«S.A.S.», sin el régimen) y dice cuántos casos ganados quedan fuera
del alcance del nombre principal. Cuál nombre es el bueno lo decide el área.

**Pruebas:** 24 en `tests/test_tools/test_sanear_veredictos.py`, la mayoría
sobre lo que la herramienta NO debe hacer: inventarse una fecha, robarle la de
otra glosa, sellar estados que no son veredicto (EXTEMPORANEA,
REQUIERE_SOPORTES), suponer la plata recuperada, o juntar dos pagadores
distintos (AXA SOAT UVB y AXA SOAT UVT siguen separados).

## Sesión 14-sep-2026 (2) — Mesa de pruebas, y el veredicto que se guardaba a medias

**El defecto, encontrado al ir a empezar.** Marcar el veredicto de la EPS
escribía `GlosaRecord.estado` y nada más. Pero el motor está partido en dos
mitades que preguntan lo mismo de distinta forma:

| Leen `estado` | Leen `decision_eps` / `fecha_decision_eps` |
|---|---|
| `confidence_scorer` (precedente interno) | `plata_recuperada` |
| `few_shot_gold` (argumentos ganadores) | `dashboard_ejecutivo` (ranking y % ratificación) |
| `conciliador_ia`, `ia_tools`, `asistente_maestro` | `usuarios` (productividad de gestores) |
| | `rag_service` (búsqueda de precedentes) |
| | `ml_ratificacion`, `detector_anomalias` |

O sea: marcar cien glosas como LEVANTADAS dejaba la plata recuperada en cero,
el tablero de gerencia en 0 % de éxito y el ranking de gestores vacío, **sin
que nada avisara**. Síntoma silencioso: todo «funciona», los números no se
mueven.

**El arreglo.** `sellar_veredicto_eps()` en `app/repositories/glosa_repository.py`
escribe los dos campos cuando el estado es uno de los cuatro veredictos
finales (`LEVANTADA`, `RATIFICADA`, `ACEPTADA`, `CONCILIADA` — la misma
constante que ya usaban los dos diagnósticos de calidad). Lo llaman
`GlosaRepository.actualizar_estado` (el PATCH de una glosa) y
`/glosas/bulk-actualizar-estado` (el de a muchas), que son las dos puertas.
`fecha_decision_eps` solo se pone si no había: si alguien anotó la fecha real
de la EPS, no se le pisa. `valor_recuperado` **no** se toca — `plata_recuperada`
ya avisa cuando falta, y suponer que es el objetado sería inventarse plata.

**`tools/mesa_de_pruebas.py` (nuevo).** El ciclo de trabajo: `--siguientes N`
trae las glosas sin veredicto que más valen, con lo que dijo la EPS, lo que
contestó el motor, la confianza, el modelo que la redactó y si el servicio
tiene tarifa pactada; `--levantar` / `--ratificar` marcan el veredicto con
constancia en la bitácora de auditoría; `--tarifas [--excel]` dice qué tarifas
faltan y saca los archivos para cargarlas.

**Dos trampas del archivo de tarifas, encontradas probándolo contra el lector
real del motor (`parsear_excel_tarifas`), no suponiéndolo:**

1. El cargue le pone **una sola EPS a todo el archivo**. Con las entidades
   mezcladas, la tarifa de MUTUAL quedaba guardada bajo COOSALUD. → Un archivo
   por entidad.
2. Una segunda hoja con el valor **glosado** también la lee el cargue, y la
   toma por el valor **pactado**. → Una sola hoja; lo que pesa cada código se
   muestra en pantalla, no dentro del archivo que se sube.

**Pruebas:** 17 en `tests/test_api/test_el_veredicto_queda_en_los_dos_campos.py`
(verificadas reinyectando el defecto: **10 fallan**) y 25 en
`tests/test_tools/test_mesa_de_pruebas.py`, incluida una que llena el archivo
generado y lo pasa por el lector de verdad del motor.

## Sesión 14-sep-2026 — El texto de COBERTURA que dictó el área

El área entregó el texto definitivo para las glosas **CO4601**. Reemplaza al
provisional en `tools/consolidar_coosalud.py` (`OBS_POR_TIPO["COBERTURA"]`),
que es la única copia: `tools/respuesta_tramites_dgh.py` importa ese mismo
diccionario, así que el portal de COOSALUD y el archivo de TRÁMITES de DGH
salen con el mismo escrito.

**Qué cambió en el argumento:** el provisional atacaba la glosa alegando que
se apoyaba en la Resolución 3047 de 2008, derogada. El del área no discute la
norma: se para en el **contrato** (objeto, alcance y condiciones de los
contratos 68001S00060339-24 y 68001C00060340-24) y en la **liquidación**
(tarifa SOAT vigente SMLV − 20 % y/o tarifa institucional por resolución
interna). Conserva el cierre de aceptación tácita del art. 57 de la Ley
1438/2011 con el Decreto 441 de 2022.

**Transcrito sin retoques y verificado carácter por carácter** (879) contra lo
que dictó el área — el escrito lo firma el hospital y lo lee la EPS.

**Anotado en el código, no corregido:** el texto de TARIFAS dice «SMLV menos
el 15 %» y este dice «SMLV − 20 %». Así los entregó el área; emparejarlos por
cuenta propia sería inventar. Hay una prueba que deja constancia de que la
diferencia es deliberada, para que nadie la «arregle» a ojo.

**Pruebas:** 4 nuevas en `tests/test_tools/test_coosalud_copago_sin_base_dgh.py`
(el texto dice lo que dictó el área; ya no discute sobre la resolución
derogada; COBERTURA no se queda sin texto en el bot de trámites —si se
quedara, la factura entera saldría del cargue como si la respondieran las
doctoras—; y la diferencia de descuento es a propósito). Verificadas
reinyectando el texto viejo: **3 de las 4 fallan**.

## Sesión 11-sep-2026 (7) — La contraseña inicial deja de servir para todo

Auditoría externa recibida y **verificada contra el código antes de actuar**.
Los hallazgos de seguridad se confirmaron uno por uno; el titular de «596
rutas muertas» no (7 de 8 muestreadas sí se referencian; su método excluyó
`tests/`), y la afirmación de que el login vive en `/auth/login` es falsa
(está en `/token`, `auth_router.py:21`). El parche adjunto **no se aplicó**:
en un sistema con datos clínicos cada cambio se escribe y se prueba acá.

**La cadena de tres eslabones, verificada:**
1. `scripts/generar_excel_usuarios.py:136` con la clave derivada del correo.
2. `docs/usuarios_motor_glosas.xlsx` (29 usuarios + la regla en la hoja) en el
   repositorio desde la PR #303.
3. `app/api/deps.py` **no mencionaba** `must_change_password` (22 menciones en
   `app/`, ninguna en el punto donde se autoriza).

- **`app/api/deps.py`** — `get_usuario_actual()` recibe el `Request` y llama a
  `_con_clave_temporal_solo_puede_cambiarla()`: con la marca puesta, todo
  responde **428 Precondition Required** salvo `RUTAS_CON_CLAVE_TEMPORAL`
  (cambiar-password, logout, `/usuarios/yo`, `/sistema/version`, `/health`).
  `request=None` (llamadas internas y tests legacy) no corta nada.
- **`scripts/generar_excel_usuarios.py`** — `_clave_inicial_al_azar()` con
  `secrets`, 14 caracteres, garantía de letra+número+símbolo y sin
  `l/I/1/O/0` (estas claves se dictan por teléfono). Corregido también el
  texto de la hoja, que enseñaba la regla vieja.
- **`.gitignore` + `git rm --cached`** — el Excel sale del control de
  versiones; queda la regla y un comodín `*credenciales*.xlsx`.
- **`tools/revisar_claves_iniciales.py`** (nuevo) — el arreglo no cubre a los
  usuarios que YA existían y perdieron la marca. Compara con
  `verify_password` la clave de la regla vieja contra el hash guardado y
  reporta quién sigue en riesgo. Sin `--marcar` **no escribe nada**; con
  `--marcar` solo pone `must_change_password=1` (nunca toca `password_hash`).
- **Pruebas** — `tests/test_api/test_la_clave_inicial_no_sirve_para_todo.py`
  (14, contra la app real con `TestClient`: 5 rutas bloqueadas, el que ya
  cambió no se entera, y **nadie queda encerrado** —puede cambiar, salir y
  verse—) y `tests/test_tools/test_revisar_claves_iniciales.py` (6, una lee
  el AST y falla si la herramienta llegara a escribir `password_hash`).
  Verificado reinyectando el defecto: 6 pruebas caen.
  Suite completa: **12.845 en verde**.

**Pendiente, NO hecho, requiere decisión:** reescribir el historial de git
para borrar el Excel de los commits viejos (rompe los clones de todos), CSP
con nonce (obliga a sacar 523 `onclick=` inline), cookie HttpOnly en vez de
`localStorage`, bloqueo por intentos fallidos, y la actualización de las
dependencias con CVE.


## Sesión 11-sep-2026 (6) — Los pings de IA de Diagnóstico, de 25 s a 6 s

Tercera medición con el cronómetro, una hora de uso real (3.348 peticiones):
**39 sobre 2 s (1,2 %, venía de 2,9 %)** y `GET /health` en **31 ms**. Con la
tabla ordenada, la fila peor ya no era del índice:
`GET /admin/diagnostico` con **2.200 ms de promedio y 15,3 s de pico**.

- **Causa** — `diagnostico_completo()` hace un ping real (no un HEAD: un
  `POST` de 4 tokens) a Anthropic y a Gemini, en serie. Los timeouts eran
  `httpx.Timeout(connect=8, read=15)` y `Client(timeout=10.0)`: **hasta 25 s**
  de espera. Los dos proveedores estaban caídos (`WinError 10054` /
  `HTTP 503`), así que era espera pura.
- **`app/api/routers/diagnostico.py`** — `_PING_TIMEOUT_S = 3.0` aplicado a
  los dos. Techo de 6 s en el peor caso, y el resultado —incluido el fallo—
  se cachea `_PING_TTL_S` (15 min), así que no se repaga en cada apertura.
- **Pruebas** — `tests/test_api/test_el_diagnostico_no_hace_esperar.py` (6):
  el tope existe y es ≤5 s, se aplica a los dos pings, no queda ningún
  `timeout=` largo escrito a mano (la forma en que estos números vuelven a
  crecer sin que nadie mire), el techo del peor caso es ≤10 s, y el fallo
  también se cachea. Verificado reinyectando el 15.0.
  Suite completa: 12.825 en verde.
- **Nota de método** — la medición se tomó con el motor aún en `6371f71`
  (arranque 11:04), o sea **sin** el `gc.freeze()` de la #708 fusionada a las
  11:40. Los picos de 14,9 s / 13,5 s de la tabla son de ese arranque y no
  se repitieron en la hora. Hay que remedir cuando el motor levante con
  ambos arreglos.


## Sesión 11-sep-2026 (5) — `gc.freeze()` sobre el índice: 455 ms de pausa global a cero

Segunda vuelta de la medición, ya con el arreglo del arranque en producción:
**24 de 826 peticiones sobre 2 s (2,9 %, venía de 34,5 %)** y `GET /health`
—`SELECT 1`— en **93 ms de promedio**.

- **Diagnóstico** — 93 ms en `/health` no es lentitud de ese endpoint: es una
  pausa global que le cae encima a ~1 de cada 5 peticiones. El índice son
  **811.598 objetos** que el recolector de ciclos recorre en cada pasada de
  generación 2. Medido con el `SoporteEntry` real: **455 ms por pasada**
  contra 2,2 ms sin el índice; `0,2 × 455 ≈ 91 ms`, que es el promedio
  observado. El cálculo se hizo antes de tocar el código.
- **`app/services/soportes_autodiscovery_service.py`** —
  `_sacar_el_indice_del_camino_del_recolector()`: `gc.collect()` seguido de
  `gc.freeze()`, llamado en las dos puertas por donde el índice entra a
  memoria (`_cargar_de_disco()` y el cambiazo final de `rebuild()`).
  Comprobado sobre el indexador real: **99 ms → 0 ms** con 300.000 archivos,
  y el `lookup()` sigue devolviendo lo mismo.
- **Seguridad** — `freeze()` solo excluye del recolector de CICLOS; el
  refcounting sigue liberando. `SoporteEntry` es un dataclass plano sin
  ciclos, así que el índice viejo muere al ser reemplazado.
  `test_el_indice_viejo_SI_se_libera_al_reconstruir` lo demuestra con
  `weakref`, no lo afirma.
- **Pruebas** — 4 nuevas (19 en el archivo). Suite completa: 12.819 en verde.
- **Pendiente propuesto, NO hecho** — quedan los picos de 13-15 s del
  arranque: los **14,6 s** de abrir 358 MB de JSON y rearmar 811.598 objetos.
  Ya no bloquean el event loop (van en hilo) pero sí compiten por el GIL. El
  arreglo de fondo es mover el índice a SQLite —`lookup()` pasa a ser una
  consulta indexada, sin carga inicial ni 1,5 GB de RAM—. Es un cambio
  grande: queda propuesto, no metido de sorpresa.


## Sesión 11-sep-2026 (4) — Abrir el índice de soportes congelaba el sitio entero

Primer hallazgo del cronómetro instalado una hora antes. Medido en producción,
un minuto después de un reinicio: **47 de 136 peticiones sobre 2 s**, y
`GET /health` —un `SELECT 1`— en **330 ms de promedio y 3,1 s la peor**. Seis
peticiones distintas terminando en el mismo segundo: cola, no lentitud
individual.

- **Causa** — `_ejecutar_safe()` llamaba `get_indexer()` **dentro de la
  corrutina**. Esa llamada construye el singleton, y `__init__` hace
  `_cargar_de_disco()`: hoy **358 MB de JSON y 811.598 `SoporteEntry`** que
  rearmar. Medido en un árbol del tamaño real: `json.load` 10,4 s +
  reconstrucción de objetos 4,2 s = **14,6 s de GIL tomado**, con el event
  loop bloqueado y el sitio sin atender nada. En cada reinicio del
  autodespliegue.
  La ronda 30 ya había movido `rebuild()` a `asyncio.to_thread` con el
  comentario «bloqueaba el event loop —congelando TODO el sitio—», pero dejó
  `get_indexer()` fuera del hilo: `asyncio.to_thread(get_indexer().rebuild)`
  evalúa `get_indexer()` en el loop antes de lanzar el hilo.
- **`app/services/soportes_reindex_scheduler.py`** —
  `indexador = await asyncio.to_thread(get_indexer)` y después
  `await asyncio.to_thread(indexador.rebuild)`.
- **Pruebas** — 4 nuevas en `test_el_indexador_no_machaca_el_servidor.py`
  (15 en total): que abrir y recorrer van los dos al hilo, que no queda
  ningún `get_indexer().algo` suelto en la corrutina, y una que mide el
  **atraso real del event loop** con un indexador lento simulado y exige que
  el sitio siga respondiendo. Verificado reinyectando el defecto.
  Suite completa: 12.815 en verde.
- **Pendiente de medir** — los números vienen del primer minuto tras un
  reinicio, el peor momento posible. Hay que volver a medir en régimen
  normal antes de concluir que no queda nada más.


## Sesión 11-sep-2026 (2) — Cronómetro de peticiones: saber QUÉ está lento

Al diagnosticar «la plataforma está lentísima» se pudo medir RAM (1,1 GB de
16, con 3,5 libres), CPU (9 %), el share (17 ms) y el motor local (13 ms
contra 130 ms por el túnel) — pero no había registro de cuánto tarda cada
endpoint. La pregunta que importaba era la única sin instrumentar.

- **`app/services/tiempos_peticiones.py`** (nuevo) — cronómetro en memoria,
  acotado a propósito: `agrupar_ruta()` normaliza `/glosas/{n}`,
  `/soportes-auto/factura/{factura}` y UUIDs para que mil glosas abiertas no
  sean mil filas; tope de `MAX_RUTAS` (400) y `deque(maxlen=MAX_RECIENTES)`
  (50) para las lentas. Ordena por `promedio × veces` —lo que se lleva el día
  del auditor— y no por el pico. Sobre `SEGUNDOS_PARA_AVISAR` (2 s) escribe
  `[LENTITUD]` en el log. Medido: **1,53 µs por petición** (0,012 % de una
  petición real).
- **`app/main.py`** — `_cronometro_middleware`, declarado **de último** a
  propósito: Starlette monta los middlewares al revés, así que el último
  declarado es el que envuelve a todos y mide lo que de verdad esperó el
  usuario. El `finally` garantiza que también se anoten las que fallan, y el
  `except` interno impide que medir tumbe una petición.
- **`app/api/routers/diagnostico.py`** — `GET /admin/diagnostico/lentitud` y
  `POST /admin/diagnostico/lentitud/reiniciar` (solo admin).
- **`static/index.html`** — botón «⏱️ ¿Qué está lento?» en Diagnóstico,
  `cargarLentitud()` / `renderLentitud()` / `reiniciarLentitud()`. Tabla por
  pantalla + últimas lentas con hora, y la aclaración de que esto NO mide el
  viaje por internet.
- **Pruebas** — `tests/test_services/test_saber_que_esta_lento.py` (20):
  agrupado de rutas, orden por peso real, topes de memoria, tolerancia a
  valores raros, y que el cronómetro siga siendo el **último** middleware
  declarado (si deja de serlo, mide de menos). Suite: 12.781 en verde.


## Sesión 11-sep-2026 — El indexador de soportes deja de machacar el servidor

Diagnóstico de «la plataforma está lentísima» a las 8:35 a.m. El indexador
recorría `\\Prime\radicacion_2026` (101.991 facturas / 426.405 archivos) en
horario laboral, disparado por el reinicio del autodespliegue de las 8:16.

- **`app/services/soportes_reindex_scheduler.py`** — el build de arranque pasa
  a `_ejecutar_safe(solo_si_hace_falta=True)`: si el índice tiene menos de
  `_HORAS_PARA_NO_REPETIR` (20 h) no se recorre nada. El motor se reinicia
  varias veces al día por el autodespliegue y cada reinicio disparaba un walk
  completo que no aportaba nada sobre el de las 2 AM. El turno diario y el
  botón «Reindexar ahora» (que llama sin la bandera) no cambian.
- **`app/services/soportes_autodiscovery_service.py`** — nuevo
  `_recorrer_con_contenido()`: un `scandir` por carpeta que devuelve
  `(carpeta, archivos, firma)`. Antes había 3 `scandir` + 1 `stat` por
  carpeta (os.walk descartaba su propia lista de archivos, `_firma_de`
  relistaba para contar, y el cuerpo del bucle relistaba para leer) más un
  `Path.stat()` por archivo. `_construir_entry()` acepta ahora el
  `os.stat_result` que el listado ya trajo (en Windows viene en la misma
  respuesta del directorio, sin viaje extra), y los compartidos de lote se
  guardan como `(Path, stat)` para que la pasada 2 tampoco re-pregunte.
  Nuevo método público `construido_hace()`. `_recorrer_carpetas()` y
  `_firma_de()` se conservan para compatibilidad.
  - **Cambio de semántica de la huella**: era `(mtime de la carpeta, nº de
    entradas)`; ahora es `(mtime del archivo más nuevo, nº de entradas)`,
    que se arma con el listado que de todos modos hay que pedir. La primera
    corrida tras el despliegue re-lee todo una vez (las firmas viejas no
    casan) y a partir de ahí el diferencial vuelve a saltar carpetas.
- **Medido** con un contador de `scandir`/`stat` sobre un árbol de 3.000
  facturas / 12.000 archivos con la estructura real: **23.712 → 3.910 viajes**
  (6×), indexando idéntico.
- **Pruebas** — `tests/test_services/test_el_indexador_no_machaca_el_servidor.py`
  (11): tope de viajes por carpeta, el diferencial ve archivo nuevo / factura
  nueva / archivo borrado, tamaño y fecha correctos, y las cuatro rutas del
  arranque (fresco no recorre, viejo sí, sin índice sí, botón siempre). El
  tope de viajes falla si se reinyecta el `stat` por archivo (verificado).
  Suite completa: 12.761 en verde.


## Sesión 10-sep-2026 (6) — Naturaleza contradicha, y Gemini con cupo propio

- **`app/services/quality_gate/post_validator.py`** — nuevo
  `check_no_contradice_la_naturaleza_del_servicio()` (ERROR, check 13). El
  dictamen radicado decía «EL MEDICAMENTO IOBITRIDOL NO ES UN MEDIO DE
  CONTRASTE, SINO UN SOLUCIÓN ANTISEPTICA» sobre una glosa que lo objeta
  llamándolo medio de contraste, y sobre una factura que dice «equivalente a
  30%P/V de yodo». El check es estrecho a propósito: salta solo cuando el
  dictamen niega (`NO ES / NO SE TRATA DE / NO CORRESPONDE A / NO CONSTITUYE`)
  una de las 11 naturalezas de `_NATURALEZAS_QUE_NO_SE_REDEFINEN` **y** esa
  misma naturaleza está en lo que la entidad mandó. `_sin_tildes()` normaliza
  los dos lados (en mayúscula sostenida casi nadie pone tildes, y sin eso el
  caso real se escapaba). Las negaciones jurídicas —«no es extemporánea», «no
  procede»— no se tocan.
- **`app/core/config.py`, `app/services/glosa_service.py`, `.env.example`** —
  `GEMINI_API_KEY_DICTAMEN` opcional: con una segunda llave gratis, los
  dictámenes usan `self.gemini_dictamen` y el OCR se queda con `self.gemini`.
  Vacía (lo de hoy) apunta al mismo cliente y no cambia nada.
- **`app/services/glosa_service.py`** — `_es_falta_de_cuota()` y salida
  inmediata del bucle de reintentos de Gemini ante un 429 / quota /
  RESOURCE_EXHAUSTED, como Groq hace desde junio. Antes se quemaban 7 s y dos
  peticiones más contra un cupo agotado.
- **Pruebas** — `test_no_le_lleve_la_contraria_al_papel.py` (13) y
  `test_gemini_con_su_propio_cupo.py` (19). Los 4 dictámenes reales de
  producción pasan los dos checks nuevos. Suite completa: 12.750 en verde.
- **Verificado sobre el papel:** el dictamen que se radicó ese día, pasado
  hoy por el post-validador, queda en score 0 y **no aprobado**, con
  `[medidas_fabricadas]` y `[naturaleza_contradicha]` nombrando las dos
  mentiras.


## Sesión 10-sep-2026 (5) — CI: reparto por duración medida, cuatro máquinas

Las tres máquinas del reparto por nombre tardaban 2m34 / 3m51 / **4m46**: dos
terminaban y esperaban a la tercera, y el reloj lo marca la más lenta. El
reparto era por nombre de archivo (impares/pares) y los archivos no duran lo
mismo — `tests/test_api/test_preauditoria.py` se lleva 96 s él solo.

- **`scripts/repartir_pruebas.py`** (nuevo) — reparto goloso LPT por duración
  medida: el archivo más pesado a la máquina más liviana. Determinista
  (desempate por ruta, y a igual carga gana el grupo de menor número). Los
  archivos sin medir valen la **mediana**, así que una prueba nueva entra
  igual y nunca se queda por fuera. Sin tabla de duraciones reparte por
  cantidad, que es exactamente lo que había antes. Subcomandos: `--grupos/
  --grupo` (lo que consume el CI), `--resumen` y `--medir junit.xml [...]`
  para rehacer las mediciones desde los artefactos del propio CI.
- **`tests/duraciones_pruebas.json`** (nuevo, 60 KB) — 1.071 archivos medidos.
- **`.github/workflows/ci.yml`** — matriz `grupo: [1, 2, 3, 4]`, nombre
  «Tests (pytest · grupo N de 4)», y el paso de pruebas pasó del `case` de
  bash a `mapfile -t OBJETIVO < <(python scripts/repartir_pruebas.py …)`. El
  agregador `test-ok` no cambia: `needs.test.result` resume la matriz entera,
  así que agregar o quitar grupos no toca nada más.
- **Pruebas** — `tests/test_tools/test_repartir_pruebas.py` (19) y
  `test_el_ci_no_deja_pruebas_afuera.py` reescrito sobre el nuevo reparto
  (26): cobertura archivo por archivo, sin repetidos, sin grupos vacíos,
  determinismo, balance ≤1,25×, degradación sin tabla, y avisos de tabla
  vieja (cobertura ≥50 %, fantasmas ≤20 %).
- **Medido en el CI de verdad** (PR #700, corrida 34545040058), job completo
  con instalación incluida: **2m53 / 2m59 / 3m03 / 3m10**, contra los
  2m34 / 3m51 / **4m46** del reparto por nombre. El *spread* pasó de 2m12 a
  **17 s**. En local (2 núcleos, `taskset -c 0,1`): 141 / 133 / 127 / 128 s
  contra 286 s. Suite completa 12.718 pruebas en verde.


## Sesión 10-sep-2026 (4) — La cláusula citada sin retoques, y la rúbrica del comparador con dientes

- **`app/services/glosa_service.py`** — `_neutralizar_valores_inventados()`
  pisaba las cifras de las cláusulas del contrato inyectadas por el propio
  motor (`_clausulas_contrato`, clave `texto_literal`), porque no venían en
  la glosa. Resultado radicado: «TRES MIL DOSCIENTOS TREINTA Y CINCO MILLONES
  CINCUENTA MIL PESOS MCTE (el valor objetado consignado en el expediente)».
  Ahora `_extras_legitimos` incluye `_texto_clausulas`, `_val_fact_str` y
  `_val_pact_str`. Y `_RE_PARENTESIS_NEUTRALIZADO` borra el paréntesis entero
  cuando la cifra sí era inventada, en vez de dejar la frase neutra donde
  debía ir un número; limpieza de dobles espacios y espacio-antes-de-coma.
- **`tools/comparar_proveedores_ia.py`** — la rúbrica dejó de ser word
  matching puro. Nuevos `Veredicto`, `CapturaDeAvisos` (handler sobre el
  logger `motor_glosas`, nivel WARNING) y `_veredicto_del_motor()`, que leen
  `score`, `confianza`, `bloqueado_para_radicar`, `motivos_bloqueo` y las 10
  marcas de `AVISOS_QUE_DESCALIFICAN` (verificadas contra el código del
  motor, no supuestas). `_correr()` devuelve el veredicto, `_tabla()` marca
  LIMPIO / CON PEGAS y lista los reproches. Décima comprobación: el letrero
  rojo de conceptos sin responder.
- **Pruebas** — `tests/test_services/test_clausula_citada_sin_retoques.py`
  (10) y 8 casos nuevos en `tests/test_tools/test_comparar_proveedores_ia.py`,
  incluido uno que falla si alguien renombra una marca del motor y la rúbrica
  se queda escuchando marcas muertas (verificado reinyectando el defecto).
  8.470 pruebas de servicios, tools, utils y frontend en verde.


## Sesión 10-sep-2026 (3) — `check_medidas_no_fabricadas`: dosis, unidades y números de ítem inventados

Mismo caso (objeción 189801, causal FA0701 del IOBITRIDOL). El dictamen
radicado afirmaba «EL ÍTEM 13 DE LA FACTURA INDICA LA ADQUISICIÓN DE CINCO
UNIDADES DE 100 ML CADA UNA, TOTALIZANDO 500 ML» sobre un medicamento de
50 ML. `check_valores_no_fabricados` no lo veía: solo mira cifras con `$` y
separador de miles.

- **`app/services/quality_gate/post_validator.py`** — nuevo
  `check_medidas_no_fabricadas()` (severidad ERROR, check 12 del post-gate).
  Extrae del dictamen y de la fuente todas las parejas *(número, unidad)*
  —`_PAT_MEDIDA` con unidades canonizadas (CC≡ML, GR≡G≡GRS, UG≡MCG)—, los
  `ÍTEM/RENGLÓN/FOLIO n` (`_PAT_ITEM`) y los conteos de envase
  (`_PAT_CONTEO`), y marca lo que está en el dictamen y no en la fuente.
  `_ANTES_QUE_NO_ES_MEDIDA` evita leer «ANEXO 3 G» como gramos;
  `UN`/`UNA`/`UNO` quedan fuera de `_NUMERO_EN_LETRAS` a propósito (en
  español son artículo, no cuenta) porque un ERROR falso cuesta una
  regeneración de IA y una escalada a humano.
- **`post_validar_dictamen()`, `ejecutar_quality_gate()`** — parámetro nuevo
  `fuentes_adicionales: list[str] | None`.
- **`app/services/quality_gate_adapter.py`** — pasa `[user_prompt]`, que es la
  lista fiel de lo que la IA vio (glosa + contexto contractual + texto de los
  soportes leídos). Así el check solo acusa lo que nadie le entregó.
- **Pruebas** — `tests/test_services/test_medidas_que_nadie_conto.py` (18),
  incluida una que corre los 4 dictámenes reales de `tests/benchmark/casos.json`
  y dos que fallan si alguien desconecta el check del gate (verificado
  reinyectando el defecto). 8.754 pruebas de servicios y API en verde.


## Sesión 10-sep-2026 (2) — Cada causal con su valor, y el panel de soportes que dejó de mentir

Los dos defectos salieron de la objeción real N° 189801 (factura
HUS0000541440): ocho renglones, siete SO4201 por $55.882.100 y uno FA0701 por
$103.000.

- **`app/services/multi_codigo.py`** — `valores_por_codigo()` reescrita. Antes
  abortaba (`{}`) al ver cualquier monto antes del primer código, y en la
  objeción real ese monto es el VALOR FACTURA del encabezado: el reparto no se
  intentaba nunca y los dos bloques del dictamen salían con el total global.
  Ahora acumula **todas** las apariciones de cada código (SO4201 aparece
  siete veces) atribuyendo el primer monto de cada tramo, y **cuadra la suma
  contra el `TOTAL OBJETADO` declarado en el propio texto** (±1 peso). Si
  cuadra, el reparto está probado contra el papel de la entidad; si no, se
  devuelve `{}` en vez de adivinar. Sin total declarado se conserva la regla
  estrecha anterior. Helpers `_a_numero()` / `_formatear()` para los formatos
  colombianos (`$ 6.898.700,00`).
- **`app/services/catalogo_glosas.py`** — `SOPORTE_QUE_EL_MOTOR_NO_VE` y
  `soporte_que_el_motor_no_ve()`. SO4201 exige lista de precios pactada,
  factura de compra y cotización avalada — documentos que no están en el
  índice de radicación ni en los PDF del análisis. `soportes_que_pide()`
  devuelve `()` para esos códigos en vez de caer al patrón de la familia SO
  (historia clínica/epicrisis), que es lo que ponía el panel en verde.
- **`app/api/routers/analizar.py`** — `_evidencia_de_los_soportes()` agrega
  `pide_y_no_lo_veo`.
- **`static/index.html`** — `renderEvidenciaSoportes()` nombra esos documentos
  en la columna de exigidos y `hayDuda` impide que el panel se pinte en verde.
- **Pruebas** — `tests/test_services/test_cada_causal_con_su_valor.py` (15) y
  `tests/test_frontend/test_lo_que_el_motor_no_puede_ver.py` (8). Los 12 casos
  de `test_gl206_valor_por_codigo.py` siguen pasando.


## Sesión 09-sep-2026 (tarde, 8) — `evidencia_soportes`: la mitad que faltaba del panel de análisis

El pedido original («que vean qué van a auditar, o también si es por tarifas
que aparezca el Excel de la tarifa pactada») tenía dos partes. Se entregó la
tarifaria en la sesión anterior; esta es la de soportes.

Mismo patrón que `evidencia_tarifa`: los tres datos existían y se
concatenaban como HTML dentro del dictamen (`_soportes_reales`,
`_documentos_adjuntos`, `catalogo_glosas.soportes_que_pide`), fuera del
alcance de la pantalla.

- **`app/models/schemas.py`** — `GlosaResult.evidencia_soportes`.
- **`app/api/routers/analizar.py`** — `_evidencia_de_los_soportes()` cruza las
  tres fuentes: lo que la causal exige (Res. 2284), lo que el índice del
  servidor de radicación reporta, y los PDF de este análisis. Deriva `faltan`
  con la regla de que **basta uno** de los soportes válidos para la causal.
  `None` sin número de factura.
- **`static/index.html`** — `renderEvidenciaSoportes()` en tres columnas, con
  remate accionable según el caso. Se pinta junto a `renderEvidenciaTarifa`,
  antes del riesgo y de la recomendación.

**`no_se_pudo_consultar`**: cuando el índice está reconstruyéndose (o revienta),
`faltan` queda vacío y el panel dice «todavía no se sabe». Es el defecto que
ya se pagó una vez — expedientes completos reportados como ausentes durante
una reindexación, con bloqueo de radicación incluido.

### Pruebas (35, todas comprobadas contra el código anterior)

- `tests/test_api/test_la_evidencia_de_los_soportes.py` (18) — las tres
  fuentes por separado, la regla de «basta uno», y los cuatro estados del
  índice (con datos / vacío al día / reconstruyéndose / caído).
- `tests/test_frontend/test_el_auditor_ve_que_soporte_le_falta.py` (17) —
  ejecuta el pintor con Node contra las tres formas reales.


## Sesión 09-sep-2026 (tarde, 7) — `_detectar_pagador_en_texto` no conocía los regímenes especiales

Detectado en la prueba del auditor. Glosa «DISPENSARIO MEDICO · FA0801
$275.000…» con `eps_dropdown="FAMISANAR EPS"`: `resolver_eps_efectiva`
devolvió `("FAMISANAR EPS", False, "")` y el dictamen salió con el contrato
S-13-1-03-1-04958 y la tarifa SOAT UVB −5 % de FAMISANAR sobre una factura de
sanidad militar.

`_TOKENS_PAGADOR_EN_TEXTO` tenía `DMBUG` y `DISPENSARIO MEDICO BUCARAMANGA`,
pero no la forma corta ni DIGSA / SANIDAD EJÉRCITO / SANIDAD MILITAR, y no
tenía la Policía Nacional ni FIDUPREVISORA.

- **`app/services/glosa_ia_prompts.py`** — entradas nuevas en
  `_TOKENS_PAGADOR_EN_TEXTO`, todas con **el canónico que ya existía**
  (`DMBUG`, `FOMAG`): devolver uno distinto haría que `get_contrato()` buscara
  con un nombre que la malla no conoce. En `_RE_EPS_SOLA`, CAJACOPI, SAVIA
  SALUD, COMFENALCO y SUMIMEDICAL.

### Pruebas (21, con 10 que fallan sin el arreglo)

- `tests/test_services/test_el_dictamen_no_sale_con_el_contrato_de_otra_entidad.py`
  — el caso exacto, las siete formas de nombrar la sanidad militar, y la
  comprobación de que tres regímenes distintos resuelven a **tres contratos
  distintos** y ninguno al de FAMISANAR. Más una clase entera de no-regresión
  para las EPS del contributivo.


## Sesión 09-sep-2026 (tarde, 6) — `_facturado_linea_cups` leía el pactado como facturado

Detectado en la prueba del auditor. Sobre «VALOR FACTURADO $185.000 SUPERIOR AL
PACTADO $157.250» con `cups="890201"`, `_extraer_valores_glosa` devolvía
`facturado: 157250.0`. La recomendación resultante fue aceptar $105.350 en vez
de $133.100 — y se aplicó.

`_facturado_linea_cups` toma `valores[-1]` de la ventana posterior al CUPS,
correcto para una fila de factura (`CANT VR_UNIT VR_PAC VR_ENT`) e incorrecto
para prosa etiquetada. La guarda existente (`len(todos_montos) < 2 → 0.0`) no
lo cubría: aquí hay dos montos.

- **`app/utils/parsers_glosa.py`** — `_las_cifras_vienen_con_nombre(chunk)`
  detecta las etiquetas que asignan significado a un monto (PACTADO,
  CONTRATADO, RECONOCIDO, OBJETADO, GLOSADO, ACEPTA(DO), TARIFA
  PACTADA/CONTRATADA/VIGENTE, DIFERENCIA). Cuando aparecen,
  `_facturado_linea_cups` devuelve `0.0` y `_extraer_valores_glosa` cae a
  `patrones_fact`, que lee por etiqueta. La regla estricta del CUPS (incidente
  27-abr-2026) queda intacta para columnas mudas. Se añadió también
  `\bFACTUR(?:Ó|O)\b` a `patrones_fact` («SE FACTURÓ $90.000»).

### Pruebas (20, con 7 que fallan sin el arreglo)

- `tests/test_services/test_no_confundir_lo_facturado_con_lo_pactado.py` —
  el caso exacto del auditor, cuatro variantes de redacción, y la verificación
  de que las filas de factura no se marcan como prosa. Las 8 de
  `test_parser_facturado_cups.py` (incidente de abril) siguen pasando.


## Sesión 09-sep-2026 (tarde, 5) — La evidencia de la tarifa, como dato y no como texto

Pedido del área: al analizar una glosa de TARIFAS, ver el renglón del catálogo
pactado y las cifras, para poder auditarlo. El cruce contra las 19.051 filas de
`tarifas_contratadas` ya existía (`_pre_lookup_tarifa` → `evaluar_glosa_tarifa`),
pero su salida se **prepend-eaba como HTML al `dictamen`**: no renderizable como
tabla, y contaminando el escrito radicable.

- **`app/models/schemas.py`** — `GlosaResult.evidencia_tarifa: Optional[dict]`.
- **`app/api/routers/analizar.py`** — `_evidencia_de_la_tarifa(info_tarifa)`
  estructura la fila del catálogo (CUPS, `codigo_ips`, descripción,
  `valor_pactado`, `tipo_tarifa`/`factor_ajuste`, modalidad, contrato, vigencia
  y `fuente_archivo`) más las cifras del caso. **La diferencia solo se calcula
  con las dos cifras presentes** — en este motor `0` significa «no se pudo
  leer», y restar contra él produciría un sobrecosto ficticio del tamaño de la
  tarifa; los ceros se entregan como `None` y se enumeran en `no_se_pudo_leer`.
  Devuelve `None` cuando no hay fila que mostrar. Se asigna al resultado tras
  `service.analizar`.
- **`static/index.html`** — `renderEvidenciaTarifa()` pinta las tres cifras, la
  diferencia explicada en castellano (tres desenlaces: por encima, exacta, por
  debajo), el aviso de homologación cuando `aplicada`, y un `<details>` con el
  renglón del contrato. Se invoca **antes** de `renderRiesgoRatificacion` y
  `renderAccionIA`: leído después del veredicto, nadie revisa la evidencia.

### Pruebas (38, todas comprobadas contra el código anterior)

- `tests/test_api/test_la_evidencia_de_la_tarifa.py` (21) — incluye los casos
  de cifra ausente, diferencia cero legítima vs. incalculable, y homologación.
- `tests/test_frontend/test_el_auditor_ve_la_tarifa_pactada.py` (17) — ejecuta
  el pintor con Node contra las formas reales; comprueba sobre el texto plano
  que no aparezca `$0` donde falta el dato, y que el orden en pantalla ponga la
  evidencia antes del veredicto.


## Sesión 09-sep-2026 (tarde, 4) — La Confianza se guarda; el panel dejó de confundir dos métricas

El diagnóstico corrió contra la base real (397 glosas) y devolvió
«Confianza promedio por modelo: 77%» — mientras el auditor ve 51% al pie de
sus dictámenes. Los dos números eran ciertos y medían cosas distintas:

- `historial.score` (77%) = `_calcular_score()`, fórmula fija por tipo de
  glosa (99 extemporánea / 92 ratificación / 90 urgencia / 75 tarifa / 85
  resto, +5 con PDF). No lee el escrito.
- La Confianza (51%) = `confidence_scorer.calcular_confianza()`, siete
  factores ponderados — **y no se persistía en ninguna parte**.

Con lo cual la pregunta que motivó el diagnóstico («¿qué modelo de IA da
mejor Confianza?») era incontestable, no por falta de volumen sino porque el
número nunca se escribía.

### Persistencia de la Confianza

- **`app/models/db.py`** — `GlosaRecord.confianza_score` (Float, 0-100 para
  que se lea igual que en pantalla) y `confianza_nivel` (String(10)). Sin
  default: las 397 filas previas quedan en NULL, que es la verdad.
- **`app/main.py`** — migración en caliente (`ADD COLUMN` para ambas), en el
  patrón de las demás de `historial`.
- **`app/repositories/glosa_repository.py`** — `crear()` las acepta.
- **`app/api/routers/analizar.py`** — `_confianza_para_guardar(resultado)`
  convierte `{score: 0.51}` → `(51.0, "medio")` y devuelve `(None, None)`
  ante cualquier forma inesperada: **nunca 0**, que hundiría el promedio del
  modelo sin explicación. Se escribe en las dos ramas (crear y re-analizar);
  al re-analizar solo pisa si este análisis sí la calculó.

### El panel deja de llamar Confianza a lo que no lo es

- **`app/api/routers/diagnostico_calidad.py`** — `probabilidad_exito_por_modelo`
  (la fórmula vieja, con su nombre) y `confianza_por_modelo` como objeto con
  `glosas_con_confianza_guardada`, `detalle` (promedio + peor + mejor por
  modelo) y `diagnostico`.
- **`static/index.html`** — `_diagTabla()` como helper compartido. «Confianza
  real por modelo» va **primero**; «Probabilidad de éxito (fórmula antigua)»
  después, con la fórmula escrita y la advertencia de que no sirve para
  comparar modelos. Sin datos aún, el recuadro dice qué hacer en vez de
  mostrar un 0% que se leería como «el motor saca cero».

### `TypeError` real en la consola del auditor

`sinac-ux.js:216 Cannot read properties of undefined (reading 'toLowerCase')`,
dos veces al entrar al portal: el gestor de contraseñas del navegador emite
eventos `keydown` sin `e.key` al autocompletar (uno por campo). No tumbaba la
página pero apagaba todos los atajos en ese evento.

- **`static/sinac-ux.js`** — `const tecla = typeof e.key === 'string' ?
  e.key.toLowerCase() : ''` con salida temprana; las dos llamadas (⌘K y el
  `switch`) usan la variable. Las comparaciones `e.key === 'Escape'` se dejan:
  con `undefined` dan `false`, no revientan.

### Pruebas (33, todas comprobadas contra el código anterior)

- `tests/test_api/test_la_confianza_se_guarda.py` (19) — conversión, los seis
  casos que deben quedar en blanco, las columnas, la migración y las dos ramas
  de guardado.
- `tests/test_frontend/test_no_se_confunde_la_confianza_con_la_formula_vieja.py`
  (9) — ejecuta el panel con Node contra la respuesta real de hoy (0 con
  Confianza) y contra una futura con dos modelos. Compara sobre el **texto
  plano**, no el HTML: buscar «0%» en el marcado encuentra `width:100%`.
- `tests/test_frontend/test_el_autocompletado_no_revienta_los_atajos.py` (5) —
  dispara el evento sin `key` contra el manejador real.


## Sesión 09-sep-2026 (tarde, 3) — El diagnóstico en pantalla, y dos afirmaciones sin respaldo

Las tres del mismo tipo: el motor decía algo que no le constaba.

### 1. El diagnóstico de calidad, dentro del motor

`GET /admin/diagnostico-calidad` se publicó por la mañana y resultó
inalcanzable: escrita en la barra del navegador, la ruta responde
`{"detail":"Token de autenticación requerido"}` — correctamente, porque el
navegador no manda el Bearer. La ruta existía y nadie podía usarla.

- **`static/index.html`** — panel `#admin-diagnostico-card` en la pantalla de
  Usuarios, visible solo con rol `SUPER_ADMIN` (nace con `display:none` y lo
  destapa `loadUsuarios()`, igual que los otros dos paneles de administrador).
  `cargarDiagnosticoCalidad()` pide la ruta con `authH()` y `_diagPintar()`
  la renderiza en español —cada cifra con la frase que dice qué significa—
  en vez del JSON crudo. Falla visible en pantalla tanto por red caída como
  por respuesta de error (`r.ok`), nunca solo en consola.

### 2. La ratificación no afirma una respuesta previa que no consta

`TEXTO_RATIFICADA` abre con «SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE LA
GLOSA INICIAL». En el caso 4 de la prueba salió sobre una factura sin
ninguna respuesta anterior en el historial.

- **`app/services/glosa_service.py`** — `_hay_respuesta_inicial_registrada()`
  consulta `historial` por número de factura y devuelve `True` / `False` /
  `None`. `None` («no se sabe»: factura ausente del historial, sin número, o
  base no disponible) **no** dispara nada, igual que el aviso de soportes con
  el índice a medio construir. Solo `False` agrega el aviso `⛔ NO RADICAR
  TODAVÍA: NO HAY RESPUESTA INICIAL REGISTRADA`, y la marca entra en
  `_MARCAS_DE_BLOQUEO` para que `bloqueado_para_radicar` lo impida — un
  hallazgo grave bloquea, no aconseja. La propia ratificación no se cuenta a
  sí misma como la respuesta que mantiene.

### 3. No se le atribuye a la IA lo que la IA no hizo

Con `modelo_ia = "texto_fijo"` la IA nunca corrió y `accion_ia` sale de
`_mapa_accion` (Python), pero el recuadro decía «💡 La IA recomienda
DEFENDER 100%»: una segunda opinión inexistente, con autoridad prestada.

- **`static/index.html`** — `renderAccionIA()` deriva la atribución de
  `d.modelo_ia`: «📋 Regla fija del área» para `texto_fijo`, `plantilla`,
  `abstencion` y `directo_auditor`; «💡 La IA recomienda» solo cuando la IA
  analizó. Las cuatro frases del panel también salen de esa variable.

### 4. Un CUM no se rotula CUPS en la ficha del prompt

La regla 4 del system prompt ya prohibía escribir «CUPS» sobre un CUM. Pero
el BLOQUE 1 —declarado AUTORITATIVO— rotulaba `• CUPS : 20123-1` y remataba
con «USA ESTE CUPS». Entre una regla general y un dato concreto con una orden
al lado, gana el dato: salió «el código homologado del CUPS facturado» sobre
acetaminofén.

- **`app/services/glosa_ia_prompts.py`** — `_es_codigo_cum()` (forma
  `\d{4,9}-\d{1,3}`, la misma de `citation_verifier._FORMA_CUM`, duplicada
  adrede porque este módulo arma el prompt y no puede depender del que revisa
  el resultado). La fila usa la etiqueta real y, con un CUM, `_nota_cups`
  prohíbe explícitamente «CUPS X», «el CUPS facturado» y «código homologado
  del CUPS», más el Manual Tarifario SOAT (no rige precios de medicamentos).
  Un CUPS con anexo (`39147B-18`) sigue siendo CUPS.

### 5. Una corrección automática ya no deja una cita rota

Salió publicado «…LEY 1438 DE 2011 ART. EL DECRETO 780…». Perseguir cuál de
las decenas de redes cortó mal es interminable; se valida el resultado.

- **`app/services/glosa_service.py`** — `_quitar_articulo_huerfano()` exige
  las dos orillas: a la izquierda el final de una cita completa (`(?<=\d)`), a
  la derecha el arranque de otra norma (`EL|DEL|LA|…` + `DECRETO|LEY|
  RESOLUCIÓN|…`). Corre después de todas las redes que reescriben citas y
  registra la corrección en `_correcciones` — el artículo perdido puede
  hacerle falta al gestor. La prosa vaga pero correcta («el artículo del
  decreto») no la dispara.

### 6. El riesgo de ratificación no contradice al sello de bloqueo

Salía «riesgo BAJO — alta probabilidad de levantamiento» junto a «⛔ NO
RADICAR». Ambos los calcula el motor.

- **`app/services/riesgo_ratificacion.py`** — `elevar_por_bloqueo(riesgo,
  motivos)`: con bloqueo, piso en 61 (ALTO), color/icono/etiqueta coherentes y
  cada motivo añadido a `factores`. No muta el dict original y sin bloqueo
  devuelve el mismo objeto — `calcular_riesgo` sigue mandando.
- **`app/services/glosa_service.py`** — se aplica justo después de calcular
  `_motivos_bloqueo`, antes de armar el `GlosaResult`.

No se tocó «DEFENDER 100%» junto a «riesgo ALTO»: no es contradicción — uno
dice qué responde el hospital, el otro qué se espera de la entidad.

### Pruebas (75, todas comprobadas contra el código anterior)

- `tests/test_frontend/test_el_diagnostico_de_calidad_se_ve_en_pantalla.py` (4)
- `tests/test_frontend/test_el_diagnostico_pinta_los_numeros_de_verdad.py` (11),
  que EJECUTA el pintor con Node contra la forma real de la respuesta: las
  otras leen el HTML como texto y no verían un «undefined» en pantalla.
- `tests/test_frontend/test_no_dice_que_la_ia_recomienda_si_la_ia_no_corrio.py` (5)
- `tests/test_services/test_no_se_mantiene_una_respuesta_que_no_existe.py` (15),
  con SQLite en memoria, los tres desenlaces del helper y tres de extremo a
  extremo por `GlosaService.analizar` (probadas contra el cableado desactivado).
- `tests/test_services/test_un_medicamento_no_se_llama_cups.py` (17)
- `tests/test_services/test_una_correccion_no_puede_dejar_una_cita_rota.py` (14)
- `tests/test_services/test_el_riesgo_no_contradice_al_sello.py` (9)

## Sesión 09-sep-2026 (tarde, 2) — `GET /admin/diagnostico-calidad`

Los números detrás de la confianza baja solo se ven en la base real del
hospital. Pedirle al auditor que corriera un script por consola era pasarle
trabajo manual; esto lo vuelve un enlace que abre y copia.

- **`app/api/routers/diagnostico_calidad.py`** (nuevo) — solo lectura, solo
  SUPER_ADMIN. Devuelve: % de glosas con EPS genérica y el detalle de las
  que sí tienen nombre; filas en `tarifas_contratadas` (con el diagnóstico
  escrito cuando está vacía); cobertura de `clausulas_contrato`; % de glosas
  con veredicto final de la EPS —de ahí se alimentan el precedente interno y
  `few_shot_gold`, y por debajo del 30% lo dice explícitamente—; confianza
  promedio **por `modelo_ia`** (la comparación Groq vs. Claude con datos
  propios); y costo real por proveedor leído de `ai_calls`, con proyección
  mensual al volumen actual.

Complementa `scripts/diagnostico_calidad_ia.py` (misma información por
consola, para quien tenga acceso al servidor).

9 pruebas nuevas. Verificado contra un servidor real con datos sembrados.


## Sesión 09-sep-2026 (tarde) — El desplegable de EPS no puede depender de tener contrato

SURA, SALUD TOTAL, EMSSANAR, SAVIA y MUTUAL SER —entidades reales, con bot de
portal propio y lógica propia en el resto del motor desde hace meses—
nunca aparecían en «EPS / Entidad Pagadora» del botón Analizar: el
desplegable se llenaba solo con `GET /contratos/`, o sea con las EPS que
tienen `ContratoRecord`. El auditor solo podía elegir «OTRA / SIN DEFINIR»,
y todo dictamen de esas cinco entidades salía genérico.

- **`app/services/catalogo_eps.py`** (nuevo) — el catálogo fijo de entidades
  reales, y `eps_seleccionables()` para unir varias fuentes sin repetidos.
  Cada entidad agregada ya estaba en uso en otra parte del motor (bot de
  portal, rama de lógica de negocio); no se inventó ninguna.
- **`GET /contratos/eps-seleccionables`** — une tres fuentes: el catálogo
  fijo, las EPS con `ContratoRecord`, y las que ya aparecen en
  `GlosaRecord.eps` sin tenerlo. `/eps-sin-contrato` (ya existía) no bastaba
  sola: solo lista EPS que YA están en el historial, y una EPS que nunca se
  pudo seleccionar tampoco pudo quedar guardada con su nombre real — un
  candado que se cierra solo.
- **`loadContratos()`** — el `<select id="eps-sel">` del botón Analizar ahora
  se llena también desde la ruta nueva. La grilla de la pantalla Contratos
  sigue mostrando solo contratos reales (no se infla con entidades sin
  contrato). El fallo de esa llamada avisa con `avisarNoCargo`, no se traga
  en la consola (regla del `MASTER_IMPROVEMENT_PLAN.md`, 1.3).
- **`extractor_factura.py`** — su lista propia de EPS conocidas (que se había
  quedado atrás, sin MUTUAL SER/EMSSANAR/SAVIA) ahora importa del catálogo
  nuevo: una sola fuente, no dos copias que se desincronizan.
- **`scripts/diagnostico_calidad_ia.py`** (nuevo) — reporte de solo lectura
  para correr en el servidor del hospital: EPS genéricas vs. con nombre,
  filas en `tarifas_contratadas` (tarifa pactada por CUPS), cobertura de
  `clausulas_contrato`, qué fracción de las glosas tiene ya el veredicto
  final de la EPS registrado (de ahí se alimentan el precedente interno y el
  banco de argumentos ganadores), el promedio de confianza real por
  `modelo_ia`, y el **costo real** de Anthropic leído de `ai_calls` —esa
  tabla ya existe y ya calcula el costo en dólares por llamada; no hay que
  estimarlo, solo leerlo.

39 pruebas nuevas. Comprobado en navegador: con la base vacía, las cinco
entidades ya aparecen en el desplegable. El script de diagnóstico se probó
con datos sembrados (65 glosas, dos modelos, EPS mixtas) y se limpiaron
después.


## Sesión 09-sep-2026 — Todo 401 va al manejador de sesión vencida

El auditor abrió el motor a las 8:15 con la sesión de la noche anterior (el
token dura 8 h) y en Usuarios le salió el `detail` crudo de FastAPI:
«Error · Credenciales inválidas o token expirado».

- **El envoltorio global de `fetch`** —el que ya existía para los 403— atrapa
  ahora también el **401** y llama a `manejarSesionExpirada()`, que ya decía
  «Tu sesión venció — vuelve a iniciar sesión» y devuelve al login
  conservando el formulario. Va ahí porque es el único punto por el que pasan
  las 173 llamadas: arreglarlo sitio por sitio dejaría el siguiente afuera.
- **`/token` queda excluido**: el login contesta 401 con la contraseña mala y
  eso no es una sesión vencida; su pantalla ya lo explica. Se compara la ruta
  sin los parámetros.
- `manejarSesionExpirada()` ya traía sus dos guardas y se conservan: no avisa
  si no hay token guardado, y avisa **una sola vez** aunque varios sondeos de
  fondo reciban 401 a la vez.

8 pruebas nuevas. Comprobado en navegador con las rutas interceptadas: un 401
en `/usuarios/`, `/2fa/estado` y `/notificaciones/badge` avisa una vez cada
uno; en `/token`, ninguna.


## Sesión 08-sep-2026 (noche, 4) — Lo que destapó la segunda corrida

Los cinco casos, vueltos a correr tras los arreglos. Lo anterior quedó bien;
salieron cuatro cosas nuevas.

- **Un hallazgo de severidad ALTA bloquea.** `_bloqueos_para_radicar()` ahora
  recibe `verificacion_citas`: una cita ALTA es bloqueo aunque no haya dejado
  marca en el texto. En la pantalla, el pie del recuadro deja de decir «solo
  orientativo» cuando hay graves. Caso 2: el verificador marcó
  AFIRMACION_SIN_SOPORTE en ALTA y el dictamen salió sin sello verde pero sin
  bloquear.
- **`_cifra_del_escrito_no_es_la_de_la_glosa()`** — caso 1: la glosa objetaba
  $19.500 y el texto radicable decía «POR UN VALOR OBJETADO DE $ 19.». Compara
  solo las cifras que el escrito PRESENTA como valor objetado (topes, UVB y
  valores de contrato tienen sus propias redes) con tolerancia del 1 %.
  Bloquea.
- **`_RE_NORMA_DEL_VACIO_TARIFARIO`** — la contradicción con la ficha, en otra
  forma: invocar el art. 87 del Decreto 2423/1996 (servicios SIN tarifa
  asignada) teniendo pacto. Sin pacto esa norma es legítima y no se marca.
- **Telemetría**: `float(re.sub(r"[^\d.]", ...))` leía el punto de miles como
  decimal — «$ 19.500» → 19.5 — y con dos puntos lanzaba `ValueError` y caía al
  `except` con 0.0. Toda glosa ≥ $1M iba al bucket «<100K». Ahora usa
  `parse_valor_cop`, que existe justo para esto.
- **`_MARCAS_DE_BLOQUEO`** += «AFIRMA SIN PROBAR» (el escrito enumera los
  soportes con los que se radicó sin señalar un folio).

32 pruebas nuevas + 4 de pantalla. Comprobado en navegador: con ALTA, sello
rojo y pie «no es opcional»; con MEDIA, sello verde y pie orientativo.


## Sesión 08-sep-2026 (noche, 3) — El escrito no puede contradecir la ficha del motor

Caso 1 de la prueba del botón Analizar (TA0701, COOSALUD). El motor tiene el
contrato cargado y lo imprime en el recuadro del dictamen; la argumentación del
mismo documento decía «EL VALOR LIQUIDADO COINCIDE CON LA TARIFA SOAT PLENO» y
«COOSALUD NO HA APORTADO ELEMENTOS DE PRUEBA QUE DEMUESTREN LA EXISTENCIA DE
UNA TARIFA PACTADA DISTINTA O INFERIOR».

- **`_contradice_la_ficha_contractual(argumento, ficha)`** — cruza el texto del
  argumento contra la ficha de `get_contrato`. Detecta tres cosas: decir «SOAT
  PLENO» con descuento pactado, negar el contrato que el motor tiene, y
  exigirle a la entidad probar una tarifa pactada que el hospital ya tiene.
  Devuelve las frases con ambos valores nombrados, para que el gestor lea qué
  contradice a qué.
- **`_hay_tarifa_pactada_de_verdad(ficha)`** — las tres puertas que evitan el
  falso positivo: sin contrato, con `_vigencia_vencida` o con
  `_tarifa_indeterminada` no se marca, porque ahí decir «SOAT pleno» es
  correcto. Y un pacto A SOAT pleno (factor 1.0) tampoco contradice.
- **Bloquea, no avisa.** Nueva marca en `_MARCAS_DE_BLOQUEO`, así que el sello
  sale rojo por la vía de la PR anterior. El aviso de `[PLATA-INVENTADA]` ya
  existía y solo avisaba: el caso 1 salió sellado en verde encima de la
  contradicción.
- **No reescribe el argumento.** Redactarle la defensa jurídica al modelo es
  peor que marcarlo.

La red anterior (`_vigencia_vencida`) solo cubría el contrato vencido; con uno
vigente nadie cruzaba el texto contra la ficha.

28 pruebas nuevas, incluido el párrafo del caso real palabra por palabra.


## Sesión 08-sep-2026 (noche, 2) — Cuatro señales del dictamen que se contradecían

Prueba de cinco casos desde `/analizar` (TA0701, SO3401, CL0101, FA1605,
CO4601). La IA no fallaba de fondo; fallaba lo que el motor decía de sí mismo.

- **`GlosaResult.bloqueado_para_radicar` + `motivos_bloqueo`** — el motor ya
  escribía «⛔ NO RADICAR TODAVÍA» en el texto pero no se lo decía a la
  pantalla, que estampaba «✓ VALIDADO POR QUALITY GATE» encima.
  `_bloqueos_para_radicar()` lee las marcas que el propio motor deja
  (falta de soporte de la causal, entidad sin identificar, afirmar contenido
  de documentos no aportados). En `renderResult`, si viene bloqueado el sello
  es rojo (`.qg-bloqueado`, «⛔ NO LISTO PARA RADICAR») con los motivos en el
  `title`; el verde solo cuando no. Respuestas sin el campo (caminos de
  salida temprana, historial viejo) se comportan como antes.
- **`_neutralizar_eps_generica_en_dictamen()`** — con la EPS en «OTRA / SIN
  DEFINIR», el escrito radicable decía «INTERPUESTA POR OTRA / SIN DEFINIR» y
  «SE SOLICITA A OTRA / SIN DEFINIR PRECISAR». Se sustituye por «LA ENTIDAD
  RESPONSABLE DE PAGO» **solo la forma suelta**: la del aviso al gestor
  («quedó como «OTRA / SIN DEFINIR»») se conserva. `_parrafo_cobertura_soat`
  deja de usar el marcador como nombre. En los dos impresos (`imprimirDictamen`
  e `imprimirLoteConsolidado`) el marcador sale como «ENTIDAD PAGADORA SIN
  IDENTIFICAR».
- **`_paciente_honesto()`** — el prompt daba por defecto «PACIENTE
  IDENTIFICADO EN EXPEDIENTE» y la cabecera lo mostraba sobre facturas sin
  expediente. Ahora el prompt, `dictamen_directo` y el post-proceso dicen
  «PACIENTE NO IDENTIFICADO EN LOS SOPORTES» cuando no hay nombre.
- **`_avisos_de_soportes_no_leidos()`** — los avisos «no se adjuntó ningún
  soporte» y «sí se adjuntaron, pero ninguno de ese tipo» salían juntos con
  cero PDF: el segundo se calculaba contra un texto vacío y todo le parecía
  faltante. Ahora la decisión se toma una vez: sin soportes va el de cero; con
  soportes, la revisión por tipo.

63 pruebas nuevas (51 de servicio, 10 de pantalla, 2 actualizadas). Chequeo
en navegador de `renderResult` con resultado simulado en los tres estados.


## Sesión 08-sep-2026 (noche) — Los soportes de mesa van a disco, en flujo

El auditor reportó que sus escaneos pesan **25–40 MB**. El tope era de 15 MB
—un número escogido sin dato— y los dejaba a todos afuera. Pero subir el
número a secas habría tumbado el motor.

### Lo que había mal, y no era el tope

- El archivo se guardaba como base64 en SQLite: +33% de tamaño.
- `soportes_subidos()` hacía `query(SoporteMesaRecord).all()`, así que
  SQLAlchemy traía **todas** las columnas, `contenido_b64` incluida. Listar
  diez soportes de 40 MB eran ~500 MB de texto en memoria.
- `docker-compose.yml` fija `mem_limit: 640m` y su propio comentario
  documenta que el OOM killer ya mató procesos al azar antes.

### Cómo queda

- **`guardar_soporte_en_disco()`** — escribe en pedazos de 1 MB. La memoria
  usada no depende del tamaño del archivo. El tope se comprueba **mientras**
  se escribe: 500 MB se cortan a los 50, no se sostienen para después
  rechazarlos. Lo escrito a medias se borra.
- **`carpeta_de_soportes()`** — deriva de `SOPORTES_ROOT`, así que en el
  hospital cae en `/data/soportes_mesa`: el volumen persistente, junto a la
  base. El motor se autoactualiza cada 5 minutos; fuera del volumen, la
  evidencia de una audiencia duraría minutos.
- **Nombre en disco propio** (`AAAAMM/<uuid>.<ext>`) — el nombre que pone el
  usuario puede traer `../` y escribir fuera de la carpeta.
- **`sha256`** por soporte — un archivo alterado no sirve de evidencia.
- **`soportes_subidos()`** pide solo las columnas que muestra.
- **Descarga con `FileResponse`** — por pedazos, no entera en memoria.
- **`MAX_BYTES_SOPORTE = 50 MB`**, y el mismo tope en el frontend.
- Aviso en pantalla cuando el archivo pasa de 8 MB: «puede tardar, no cierre
  la ventana». Sin eso, el auditor cree que se colgó y le da otra vez.

### Compatibilidad

`contenido_b64` pasa a ser opcional y se sigue leyendo: los soportes subidos
esta tarde, antes del cambio, se bajan igual. Migración en `app/main.py` para
`ruta_relativa` y `sha256`.

15 pruebas nuevas, incluidas: que un escaneo de 30 MB entra, que el
contenido NO queda en la base, que listar no lee los archivos, que lo
rechazado no deja basura en disco, que un nombre con `../` no escribe fuera
de la carpeta, y que la carpeta cae en el volumen persistente.


## Sesión 08-sep-2026 — Suite en cero fallas, gates de verdad y subida de soportes

### La suite ya no arrastra doce fallas

- **`office_tools.modulos_libreoffice_faltantes()` / `libreoffice_puede_convertir()`** —
  la causa real de las doce fallas: `libreoffice-core` instalado sin Writer,
  Calc ni Draw. `hay_libreoffice()` solo miraba el ejecutable, así que
  `soffice` «existía» y la conversión moría con «source file could not be
  loaded» — un mensaje que manda a buscar un archivo dañado que no existe.
  Ahora `a_pdf()` comprueba el módulo del tipo de archivo ANTES de intentar y
  nombra el paquete a instalar.
- **`scripts/preparar_entorno_pruebas.sh`** — instala LibreOffice completo y
  `extract-msg` (con `--no-deps`: su dependencia `red-black-tree-mod` ya no
  compila, y solo hace falta para re-escribir `.msg`, no para leerlos). Lo usa
  el CI y sirve igual en un contenedor de desarrollo.
- **`tests/test_tools/_entorno.py`** — en un PC sin las herramientas las
  pruebas se saltan diciendo qué falta; en el CI,
  `EXIGIR_HERRAMIENTAS_DE_PRUEBA=1` hace que la ausencia reviente al importar.
  Un `skipif` ahí dejaría el CI verde con doce pruebas saltadas.

### Gates que de verdad bloquean

- **`scripts/revisar_vulnerabilidades.py`** — el paso de seguridad terminaba
  en `|| true`: encontraba 22 vulnerabilidades y decía que todo estaba bien.
  Ahora falla ante cualquier vulnerabilidad **nueva**; las conocidas están en
  `seguridad/vulnerabilidades_conocidas.txt`, a la vista. Poner el gate en
  cero de una vez dejaría el CI rojo permanentemente y bloquearía los propios
  arreglos.
- **Job `CI OK`** — una sola casilla que exige los tres pasos, para que el día
  que se agregue un cuarto no quede fuera del gate.
- **`.github/rulesets/motor-glosas-protegida.json`** — la protección lista
  para importar. Aplicarla requiere permisos de dueño del repositorio.

### El indexador ya no puede pintar en blanco

- **`app/services/soportes_contrato.py`** — modelos Pydantic
  (`SoporteDeFactura`, `RespuestaSoportes`) y `leer_soportes()`, el único
  camino que deben usar las pantallas. Cinco estados explícitos:
  `CON_SOPORTES`, `SIN_SOPORTES`, `INDEXANDO`, `SIN_INDICE` y
  `DATOS_INVALIDOS`. Un registro malo se descarta y se **cuenta**; no tumba a
  los buenos ni se cuela como fila vacía. Nunca lanza: un índice caído es un
  estado que se pinta, no una excepción que tumba la mesa.
- **`mesaPintarSoportes()`** en el frontend — una sola función pinta los cinco
  estados. Los errores en rojo (`.mesa-sop-err`), lo que aún no se sabe en
  ámbar (`.mesa-sop-duda`). «Dice que hay 3 y no se pudo leer ninguno» ya no
  es una caja vacía.

### Subir soportes en la mesa

- **`SoporteMesaRecord`** — guardado en la base y no en el share: el índice
  del hospital se reconstruye cada tantas horas y un archivo puesto a mano
  desaparecería. Por factura, no por renglón.
- **`validar_soporte()`** — peso (15 MB), tipo (PDF e imágenes) y **firma
  real** del archivo: el `content-type` lo manda el navegador y un ejecutable
  renombrado a `.pdf` llega diciendo «application/pdf».
- **Cuatro rutas** bajo `/conciliaciones/mesa/{id}/soportes-subidos`. Una mesa
  cerrada devuelve 409. La descarga filtra por mesa —cambiar el número en la
  dirección no abre los soportes de otra audiencia— y sanea el nombre para
  que no inyecte cabeceras.
- **Frontend** — el peso se comprueba antes de mandar, el botón se bloquea
  mientras sube (un doble clic no sube dos veces) y se desbloquea en
  `finally`, con spinner que respeta `prefers-reduced-motion`.

93 pruebas nuevas.


## Sesión 07-sep-2026 (noche, 2) — La mesa muestra por qué se glosó y con qué refutar

La tabla cortaba el motivo de la glosa a media línea y no decía si la factura
tenía soportes. Con la EPS al frente, eso obligaba a abrir el Excel aparte.

- **`glosa_del_motor()`** (`mesa_conciliacion.py`) — enlaza el renglón con la
  glosa del historial por factura **y** código. Solo por factura traería la
  primera de doce y se mostraría el dictamen de otra. Se guarda en
  `MesaLineaRecord.glosa_id` al abrir la mesa (migración en `app/main.py`).
- **`detalle_linea()`** — devuelve el dictamen del motor, los soportes y los
  comentarios del equipo. Cuando la glosa no está en el motor (vino solo en el
  archivo de la EPS) lo dice explícitamente en vez de responder vacío.
- **`_soportes_de()`** — **tres** estados, no dos: `CON_SOPORTES`,
  `SIN_SOPORTES` y `INDEXANDO`/`SIN_INDICE`. Decir «no tiene» mientras el
  índice se construye induce a aceptar una glosa soportada.
- **`soportes_de_la_mesa()`** — consulta por factura, no por renglón: doce
  glosas de la misma factura comparten soportes y recorrer el índice doce
  veces daría la misma respuesta.
- **Pantalla** (`static/index.html`) — flecha que despliega el motivo completo
  con `white-space:pre-wrap` (+ `title` para verlo al pasar el mouse), columna
  de soportes con insignia, botón «Gestionar» que abre un cajón lateral con
  cuatro secciones, y limpieza de la tabla (renglones alternados, hover,
  `tabular-nums`).
- **`.mesa-drawer[hidden]{display:none}`** — sin esta regla el `display:flex`
  ganaba sobre `hidden` y el fondo invisible del cajón se comía todos los
  clics de la página.

Corregido en el camino:

- `lookup()` del indexador devuelve **diccionarios**, no objetos: se leían con
  `getattr` y el cajón mostraba «3 soportes» con tres nombres en blanco. Va
  con prueba que falla contra el código anterior.
- El ayudante `_funcion()` de `test_mesa_conciliacion_pantalla.py` cortaba el
  cuerpo a 2.600 caracteres: agregarle una línea a la función dejaba el resto
  fuera y las pruebas de «esto no aparece» (`toLocaleString`) pasaban sin
  haber mirado. Ahora corta en la función siguiente.

30 pruebas nuevas (11 de API, 18 de pantalla, 1 de regresión de soportes).


## Sesión 07-sep-2026 (noche) — La mesa de conciliación vive en el motor

El acta se arma, se guarda y se trabaja en pantalla; el Excel sale al final.

- **`MesaConciliacionRecord` + `MesaLineaRecord`** — el acta en curso y sus
  renglones. Tres dueños por renglón que no se mezclan: lo que trajo la EPS
  (solo lectura), lo que decide la mesa y lo contable.
- **`app/services/mesa_conciliacion.py`** — `abrir()`, `guardar_linea()`,
  `resumen()`, `cerrar()`, `reabrir()` y `a_excel()`. Solo los campos de
  `CAMPOS_EDITABLES` se tocan: el valor objetado y el código son de la EPS.
  Guardar NO impide repartir de más —en una mesa se tantea— pero devuelve el
  pendiente al instante y el `revisar()` lo atrapa al cerrar.
- **`app/services/conceptos_nota_hus.py`** — el catálogo de contabilidad, 234
  combinaciones. El centro de costo sale de `conceptos_glosa` (DGH) y se
  consulta con vía ACTAS. Sin centro en el catálogo devuelve None: no se
  aproxima una cuenta contable.
- **Siete rutas** bajo `/conciliaciones/mesa`. Reabrir exige coordinador.
- **Pantalla**: tabla con encabezado fijo, guardado automático, botones
  «todo A/L/R» por renglón, renglones en ámbar cuando falta decidir, y la
  tabla ancha recorriéndose en su propia caja.
- **58 pruebas nuevas** (20 de ruta, 19 de pantalla, 19 de servicio y
  catálogo).

## Sesión 07-sep-2026 (hotfix) — El acta generada abría «[Reparado]»

- **`_reponer_lo_que_openpyxl_se_lleva()`** — openpyxl no edita el `.xlsm`, lo
  reconstruye, y descarta 3 de los 5 `definedNames` del modelo (los
  `_FilterDatabase` de ACTA, GLOSAS y TRAMITES), dejando el superviviente
  reasignado a `Hoja3`. También pierde `printerSettings` y las rels de una
  hoja. Se repone todo desde el original tras guardar. `calcChain.xml` y
  `sharedStrings.xml` se dejan fuera a propósito: son cachés, y un calcChain
  previo a la escritura es en sí mismo un disparador de reparación.
- **`_borrar_renglones_sobrantes()`** — el modelo trae 260 filas prebordeadas;
  un acta de 3 líneas salía con 257 de cuadrícula vacía. Se les quita borde y
  relleno en vez de borrar las filas: `delete_rows` correría el pie del acta
  (bloque de observaciones y firmas, en celdas combinadas) y lo rompería. El
  fin de la banda de datos se detecta por la primera combinación bajo el
  encabezado, no por un número fijo.
- **11 pruebas nuevas**: los 5 nombres sobreviven y cada autofiltro sigue en
  su hoja, no falta ninguna parte salvo las dos cachés, las líneas reales
  conservan su formato y el pie no se movió.

## Sesión 07-sep-2026 (tarde) — Armar el ACTA SINAC desde la lista y el archivo de la EPS

Faltaba el paso de **aguas arriba** del módulo de conciliación: ya se sabía
leer, revisar y optimizar un acta llena, pero no armarla. Se hacía a mano.

- **`app/services/acta_conciliacion_armar.py`** — cruza la lista de facturas
  con el consolidado de la EPS y produce `Acta` + `LineaActa`, las mismas
  estructuras de `acta_conciliacion_excel`, así que lo generado pasa tal cual
  por el `revisar()` que ya existía: el acta sale llena **y cuadrada**.
  - Llave del cruce tolerante a los tres formatos del número de factura.
  - Encabezados de la EPS buscados **por nombre**, no por posición (cada EPS
    manda el consolidado en otro orden), con emparejado exacto para que
    «VALOR FACTURA» no le robe la columna a «FACTURA».
  - Tipificación deducida del código (CL/FA/SO/TA), verificada contra las 257
    líneas del acta 709 del Dispensario.
  - `escribir_en_modelo()` vuelca sobre el `.xlsm` oficial con `keep_vba`,
    resolviendo las celdas combinadas del encabezado (openpyxl solo deja
    escribir en la superior izquierda del grupo).
- **`ConciliacionTipificacionRecord`** — memoria por factura + código de lo
  que decidió una persona. Lo que el código no puede deducir (pertinencia
  mixta vs. médica) se pregunta una vez y queda guardado.
- **`POST /conciliaciones/acta-excel/armar`** — con `solo_revisar` devuelve el
  parte; si no, el `.xlsm` con el parte en la cabecera `X-Acta-Parte`.
  **`POST /conciliaciones/acta-excel/aprender`** alimenta la memoria desde el
  acta ya trabajada.
- **Pantalla** en Conciliación: dos zonas de arrastre, las casillas del
  encabezado, «Ver qué sale» y «Armar y descargar acta».
- **`plantillas/ACTA_SINAC_modelo.xlsm`** — el formato oficial en blanco.
- **58 pruebas nuevas** (39 de servicio, 19 de ruta y pantalla).

Lo que NO se rellena solo: el tipo de las glosas de pertinencia (decisión
clínica) y los valores de aceptar/levantar/ratificar, que se escriben en la
audiencia.

## Sesión 07-sep-2026 — Pre-Auditoría: tres defectos de producción

Hallados auditando el código, no por una prueba fallida: los tres se
manifiestan solo con volumen o con el paso del tiempo.

- **HTTP 500 en facturas de más de 2.000 renglones.** `traducir()` corría
  fuera del `try/except` del router, así que el tope de `items` del
  `PayloadFactura` salía como `ValidationError` crudo — y el docstring del
  endpoint promete que lo único que devuelve error es un cuerpo ilegible
  (422). Además los modelos del RIPS no tenían tope, de modo que el cuerpo
  entero se convertía en objetos Pydantic antes de que nada lo revisara: un
  RIPS de cápita podía agotar la memoria del proceso, que es uno solo para
  todo el hospital. Se sube `items` a 20.000, se agregan `MAX_POR_FAMILIA` y
  `MAX_USUARIOS` en `preauditoria_rips.py` (cortan antes de construir), y se
  envuelve `traducir()` con un 422 que explica la salida. Verificado: 2.001 y
  5.000 ítems → 200; 20.001 → 422. No se trunca: descartar renglones en
  silencio en una auditoría financiera es peor que rechazar.
- **~265 MB por consulta en el tablero.** `db.query(PreAuditoriaEventoRecord)`
  cargaba la entidad completa, incluido `payload_base` (531 KB en HUS559077),
  para pintar una tabla que no lo muestra. Se pasa a `load_only` con las trece
  columnas que la vista usa; `/eventos/{id}` sigue leyendo el payload entero,
  que es una sola fila.
- **`dinero_salvado` congelado a los 5.000 eventos.** El `limit(5000)` iba
  sobre `order_by(id.asc())`, o sea que conservaba los más viejos: al mes de
  uso la cifra dejaba de crecer, en silencio y a la baja. Se reemplaza por una
  ventana de 90 días (`creado_en >= ahora - 90d`), sin tope de filas, y el
  resumen devuelve `dias`. El orden ascendente se conserva: la lógica de
  «bloqueada y después pasó» solo se lee hacia adelante en el tiempo.
- **12 pruebas nuevas** en `tests/test_api/test_preauditoria_limites_y_metrica.py`,
  cuatro de ellas candados contra el propio arreglo.

## Sesión 04-sep-2026 (hotfix) — Falsos positivos de la Pre-Auditoría

Primera prueba contra una factura real del share (`Rips_HUS559077.json`,
531 KB, $141.720.044): respondió en **32 ms** pero con 63 alertas, dos
fuentes de ruido propias.

- **`regla_topes_tarifarios` calla sin EPS.** El RIPS de la Res. 2275 no trae
  pagador; sin él `tarifa_pactada_de` caía al catálogo oficial del HUS y
  comparaba contra el precio propio del hospital — 48 BLOQUEOS irresolubles,
  mientras `omisiones` afirmaba que la tarifa no se había cruzado. Ahora la
  guarda es `ctx.db is None or not payload.eps.strip()`, y el mensaje de
  omisión dice la verdad. Con EPS la regla opera sin cambios.
- **`regla_cruce_edad` ignora DISPOSITIVO y MEDICAMENTO.** En un artículo,
  «neonatal / pediátrico / adulto» es talla o dosis, no paciente: el insumo
  `FMQ0098` salía BLOQUEADO como servicio pediátrico en adulto. La regla
  sigue firme en estancias, consultas y procedimientos.
- **9 pruebas nuevas** (`tests/test_services/test_preauditoria_falsos_positivos.py`),
  la mitad de ellas comprobando que el arreglo NO debilitó las reglas: UCI
  pediátrica en adulto y procedimiento neonatal en adulto siguen bloqueando,
  y con EPS los topes siguen disparando con el mismo valor en riesgo.

## Sesión 04-sep-2026 — V3 Pilar 2: mapeo RIPS real + tablero

Con el primer archivo real del HIS (`Rips_HUS558039.json`) se ajusta el
endpoint al formato normativo y se construye la pantalla.

- **`app/services/preauditoria_rips.py`** — modelos Pydantic del RIPS
  (Res. 2275/2023) y traductor a `PayloadFactura`. Se traduce en vez de
  reescribir las reglas: las nueve duras y sus 108 pruebas no se tocaron.
  Lee las siete familias de servicios (`consultas`, `procedimientos`,
  `urgencias`, `hospitalizacion`, `recienNacidos`, `medicamentos`,
  `otrosServicios`) con `extra="ignore"` y arreglos en `null` tolerados.
- **`POST /pre-auditoria/evaluar`** acepta el RIPS (se reconoce por
  `usuarios`) o la forma interna; 422 explícito si no es ninguna.
- **Tres huecos del RIPS, dichos en voz alta** en el campo `omisiones` de la
  respuesta, no como alertas: sin EPS (no se cruza tarifa ni contrato), sin
  notas clínicas (nuevo estado `OMITIDO_SIN_NOTAS`, la IA no corre y no
  aborta) y sin total de factura. `eps` deja de ser obligatoria en
  `PayloadFactura`.
- **Con varios usuarios en una factura no se cruzan sexo ni edad**: el RIPS
  no dice de quién es cada servicio cuando se leen juntos. La plata sí se
  suma toda.
- **`GET /pre-auditoria/resumen`** y `preauditoria_concurrente.resumen()` —
  dinero salvado = facturas BLOQUEADAS que después volvieron a pasar; las que
  nunca volvieron van aparte en `riesgo_sin_resolver`. Una sola consulta.
- **Pantalla Pre-Auditoría** en `static/index.html` (panel `p-pre-auditoria`,
  entrada de menú, prefijo `preAud*` porque `pa*` ya estaba tomado):
  tarjetas, tabla con filtros por dictamen y factura, y modal de reparos.
  Verificada en Chromium a 1280/900/480/360 px.
- **70 pruebas nuevas**: 21 del traductor sobre el archivo real, 20 del
  endpoint y el tablero, 29 de la pantalla.

## Sesión 04-sep-2026 (hotfix) — Rescate de filas RECLAMADAS

Tapa una fuga del Pilar 1: `reclamar_una` marcaba la fila `RECLAMADA` y, si el
bot moría en el paso siguiente (playwright ausente, navegador que no arranca,
portal que no abre), la fila quedaba invisible para todos — los demás equipos
solo ven `PENDIENTE` y las personas miran las atoradas.

- **`radicacion_eps.rescatar_reclamada()`** — devuelve la fila a `PENDIENTE`,
  escribe el diagnóstico en `ultimo_error` y limpia el sello del equipo. Solo
  actúa sobre `RECLAMADA`: cualquier otro estado responde `no_rescatable`, y en
  particular `EN_PORTAL_SIN_CONFIRMAR` no se trae de vuelta jamás.
- **Cortacircuito** — a `MAX_INTENTOS_RESCATE` (3) muta a `HUMANO_REQUERIDO` en
  vez de seguir rebotando. El contador NO se incrementa en el rescate:
  `reclamar_una` ya lo sumó al entregar la fila, y volver a sumarlo haría
  saltar el corte a las dos vueltas en vez de a las tres.
- **`POST /radicacion/{id}/rescatar`** — puerta del agente (token de máquina).
- **`radicador_comun`** — `ColaMotor.rescatar()` (se traga los fallos de red:
  se llama cuando el bot ya se está muriendo) y perímetro de rescate en
  `correr()` alrededor del import de playwright, del arranque del navegador y
  de `abrir_sesion`. `SesionNoDisponible` sigue yendo a `humano_requerido`, no
  a la cola: un portal con captcha no es un equipo enfermo.
- **27 pruebas nuevas** (`tests/test_api/test_rescate_fila_reclamada.py`),
  incluida la caída del worker con la fila en la mano y el ciclo completo de
  tres intentos hasta el cortacircuito.
- Máquina de estados actualizada en `docs/ARQUITECTURA_V3_PILAR1_RPA.md`.

## Sesión 04-sep-2026 — V3 Pilar 2: Pre-Auditoría Concurrente (backend)

El HIS del hospital consulta el motor **antes de timbrar** una factura y recibe
un dictamen en menos de 10 segundos. Solo backend y pruebas; la pantalla queda
para después.

- **`POST /pre-auditoria/evaluar`** — sincrónico, dos puertas: el HIS con
  `X-Agente-Token` (comparado con `compare_digest`) y el auditor con su sesión.
  Contrato rígido de salida: `status`, `alertas`, `valor_en_riesgo`,
  `recomendacion_accion`, más trazabilidad.
- **Cadena de validación (Chain of Responsibility)** en
  `app/services/preauditoria_reglas_duras.py`: aritmética, topes tarifarios,
  cruce de género y de edad, vías quirúrgicas excluyentes, coherencia de fechas
  y estancia, doble facturación, contrato vigente y UCI sin criterio escrito.
  Todas deterministas; ninguna inventa (sin tarifa cargada, la regla calla).
- **Cruce clínico con Groq** (`preauditoria_cruce_clinico.py`) al final de la
  cadena, con reloj propio: tope de 6 s y corte por `asyncio.wait_for`. Sus
  hallazgos son siempre ADVERTENCIA — la IA nunca bloquea una factura. Modelo
  dedicado (`preauditoria_modelo`, por defecto `llama-3.3-70b-versatile`): el
  `groq_model` general es un razonador y no cabe en el presupuesto de tiempo.
- **Presupuesto de latencia** en `preauditoria_concurrente.py`: techo duro de
  10 s (reglas + IA + escritura), con degradación elegante si la IA falla.
- **Tabla `pre_auditoria_eventos`** — un evento por evaluación, con el payload
  tal como llegó, el dictamen, la plata en riesgo y los tiempos por tramo.
- **Códigos de glosa oficiales** del Manual Único (`catalogo_glosas.py`)
  proyectados por tipo de servicio; una prueba impide que se cuele un código
  inventado.
- `tarifa_lookup_service.tarifa_pactada_de()` y
  `reglas_casos_fno.sexo_exigido_por_el_procedimiento()`: dos accesos públicos
  a lógica que ya existía, para no duplicarla.
- **108 pruebas nuevas** (64 de reglas, 44 de la ruta), con los casos que pidió
  el auditor: múltiples cirugías por vías excluyentes y estancia en UCI
  injustificada.
- Arquitectura: `docs/ARQUITECTURA_V3_PILAR2_PREAUDITORIA.md`.

## Sesión 04-sep-2026 — «El CSV son solo datos, no dice nada de velas»

Duda razonable del usuario, y merecía una respuesta demostrable en vez de una
explicación: **una vela japonesa ES esos cuatro números**. El cuerpo va de la
apertura al cierre, hueca o llena según cuál quedó arriba, y las mechas hasta
el máximo y el mínimo. TradingView pinta exactamente eso; el gráfico no añade
ni un dato que no esté en el archivo.

- **`mercados/dibujo.py` + `python -m mercados vela`**: dibuja una sesión en la
  consola con cada precio señalado donde le corresponde, las cuentas del libro
  ya hechas («mecha inferior 2,3 veces el cuerpo») y qué patrones encajan ahí.
- Se guarda el **índice** de la sesión, no la vela: dos sesiones con los mismos
  cuatro precios son iguales entre sí, y buscarlas por valor habría devuelto la
  primera en vez de la pedida.
- **11 pruebas nuevas** (130 en `tests/test_mercados`, 599 en total).

## Sesión 31-ago-2026 (cierre) — Análisis de velas japonesas (`mercados/`)

Módulo independiente que detecta los 28 patrones del libro de Luis M. González
sobre un histórico en CSV y **mide si cumplen lo que el libro promete**. No
predice precios ni genera señales de compra o venta: nada en el libro ni en la
evidencia pública lo sostiene, y construirlo habría sido inventar.

### Lo que trae
- **28 detectores** (12 individuales, 16 combinados), cada uno con la
  definición textual del libro y su caso de prueba construido a mano.
- **Catálogo en JSON** con el texto del libro y la página de cada patrón,
  validado contra los detectores por `python -m mercados revisar`.
- **Lector de CSV** tolerante: cabecera ES/EN, separador `,`/`;`/tab, decimales
  con coma o punto, orden ascendente o descendente. Columna faltante = mensaje
  con nombre propio.
- **Medición** con tasa base, intervalo de Wilson y veredicto en una línea.
- **Aplicación web** instalable, sin internet, con cuatro pantallas.

### Los tres cuidados que la hacen creíble
- **Tasa base.** Cuántas veces el precio fue en esa dirección en TODAS las
  sesiones. Sin esa comparación, en un mercado alcista todo patrón alcista
  «funciona».
- **Muestra mínima de 30 casos**, dicha explícitamente en cada veredicto.
- **Corrección por comparaciones múltiples (Bonferroni).** Se hacen 112
  preguntas (28 patrones × 4 horizontes): al 95 % de siempre, ~6 salen
  «significativas» por azar. Comprobado con datos aleatorios: sin corregir
  aparecía un patrón con +19 puntos sobre su base en 37 casos; con la
  corrección, ninguno.

### Accesibilidad de las gráficas
El validador de la guía de visualización da **ΔE 4,1 (deutan)** entre el verde
y el rojo: por debajo del mínimo de 8. El color no lleva significado — la vela
que sube va **hueca** y la que baja **llena** (la forma original japonesa), y
toda etiqueta de dirección lleva ▲/▼ junto a la palabra. Las barras de medición
usan una sola serie con la base como marca de referencia; lo que no llega a 30
casos sale rayado.

### Honestidad de fuente
Las etiquetas de fiabilidad del libro se muestran **atribuidas al autor** y sin
respaldo declarado. La «Cubierta de la Nube Oscura» queda marcada con
`"revisar"`: el libro no exige el cierre bajo la mitad del cuerpo que sí pide
la literatura clásica, y se implementó lo que dice el libro.

Pruebas: **112** (`tests/test_mercados`), 586 con las del ICFES y noruego.
Comprobado además en Chromium a 390 px: cuatro pantallas, 28 fichas, 120 velas,
sin errores de JavaScript ni desbordes.

## Sesión 31-ago-2026 (noche 6) — Todos los botones 🔊 estaban mudos

La causa de fondo de todo el enredo de la voz.

- **El navegador cortaba el manejador a la mitad.** Los botones se armaban con
  `onclick="decir(${JSON.stringify(texto)})"`. `JSON.stringify` devuelve el
  texto entre comillas **dobles**, y el atributo HTML también va entre comillas
  dobles: el navegador leía `onclick="decir("gå")"`, lo cortaba en la primera
  comilla, y el atributo quedaba en `decir(` — con su «Unexpected end of input»
  en la consola. **Los 12 botones de audio de la aplicación no hacían nada**:
  «Toca para oír», «🐢 Más despacio», «🔊 Oír» y «🐢 Despacio» del veredicto, y
  los 🔊 del diccionario, la gramática y las conversaciones.
- **Por qué costó tanto verlo.** Lo único que sí hablaba era lo que no pasa por
  un atributo: el audio al acertar (se llama desde JavaScript) y, desde el
  arreglo anterior, el automático al aparecer (va por un atributo de datos).
- **Una sola puerta: `alPulsarDecir()`.** Escapa el JavaScript para HTML (`esc`
  convierte la comilla en `&quot;`) y todos los botones que hablan salen de
  ahí. De paso, el 🔊 de los errores recientes dejó de borrar los apóstrofos
  del texto, que era lo que hacía para esquivar el problema.
- **3 pruebas nuevas** (208): que ningún `onclick` lleve un `JSON.stringify` sin
  escapar, que todos los botones salgan del ayudante y que el ayudante escape.

Comprobado en Chromium con voz simulada: hablan los cinco sitios probados
—automático, «Toca para oír», «Más despacio», «Oír» del veredicto y el 🔊 del
diccionario— y el `onclick` ya llega entero (`decir("øl")`), sin errores.

## Sesión 31-ago-2026 (noche 5) — «Escucha y elige» no sonaba al aparecer

Fallo real reportado desde el uso: en los ejercicios de escucha la palabra
**no se oía al aparecer el ejercicio**, solo al pulsar «Comprobar».

- **Era código muerto.** `tras()` buscaba un elemento con `data-autoaudio` para
  decirlo al pintar la pantalla… y **ningún ejercicio ponía ese atributo**. Lo
  único que hablaba solo era `comprobar()`, que dice la palabra al acertar.
  Resultado: «escucha y elige» funcionaba como «lee y elige».
- **`audioGrande()` ahora sí lo marca**, y con ello quedan cubiertos los tres
  ejercicios de oído que lo usan: `escuchar_opcion`, `escuchar_escribir` y
  `pronunciar` (este último dice «escúchalo y repítelo», así que también debe
  sonar solo).
- **Dos condiciones para no molestar:**
  - `data-audio-clave` (sesión + número de ejercicio) impide que la palabra se
    repita **en cada toque de opción** — tocar una opción vuelve a pintar la
    pantalla entera.
  - No suena con la respuesta ya revelada: ahí ya habla `comprobar()`, y sonaría
    dos veces encima.
- **4 pruebas nuevas** (205) y comprobación en Chromium con una voz noruega
  simulada: al aparecer el ejercicio dice `['øl']`, tras tocar dos opciones
  sigue en `['øl']`, y al pasar al siguiente ejercicio de oído vuelve a hablar.

## Sesión 31-ago-2026 (noche 4) — Windows no deja instalar la voz en el PC del hospital

El usuario llegó al sitio correcto (Hora e idioma → Voz → Agregar voces) y
Windows respondió **«No se pudo instalar el paquete de voz»**. Los dos paquetes
listados —el noruego y el español— aparecían con **0 MB**: ese equipo no está
descargando contenido de idioma en absoluto.

- **La causa no es la aplicación ni el usuario.** Es un equipo de dominio
  (`esehus.loc`): las actualizaciones pasan por el servidor de Sistemas, que
  normalmente bloquea las *características a petición* (paquetes de voz e
  idioma). Se habilita con la directiva «Especificar la configuración para la
  instalación y la reparación de componentes opcionales», permitiendo bajar de
  Windows Update en vez de WSUS. Eso lo hace Sistemas, no el usuario.
- **El aviso de la app lo dice ahora.** En Windows, después de los pasos,
  advierte del error exacto y ofrece la salida que sí funciona: el celular,
  donde Android e iPhone traen la voz noruega.
- **1 prueba nueva** (201): que el tramo de Windows nombre el error literal y
  ofrezca el celular.

La aplicación sigue siendo usable sin voz: los ejercicios de escuchar muestran
la palabra escrita y la pronunciación aproximada sigue debajo de cada palabra.

## Sesión 31-ago-2026 (noche 3) — La casilla de la voz en Windows no se llama así

Corrección de una instrucción equivocada que se entregó al usuario.

- **El nombre estaba mal.** La app decía «marcando **Voz** entre las funciones
  opcionales». En esa pantalla de Windows la casilla se llama **«Texto a voz»**
  — «Voz» a secas no existe ahí, y «Reconocimiento de voz» es otra cosa
  (dictado).
- **Y ese camino es peligroso.** En la misma pantalla de *Idioma y región →
  Agregar idioma* está **«Establecer como mi idioma de presentación de
  Windows»**: marcarla por error deja **todo el PC del hospital en noruego**.
- **Se cambió al camino corto:** *Configuración → Hora e idioma → **Voz** →
  Administrar voces → Agregar voces → «Noruego (Bokmål)»*. Instala solo la voz
  y no toca el idioma del sistema.
- La guía documenta los dos caminos y advierte del riesgo del primero.

Comprobado en Chromium con user-agent de Windows: el aviso muestra el camino
nuevo y ya no nombra el de «Idioma y región».

## Sesión 31-ago-2026 (noche 2) — La voz noruega: aviso sin salida y voces tardías

En la prueba real la app dijo «este dispositivo no tiene voz noruega» y ahí
quedó: el usuario no tenía cómo saber que eso se instala.

- **Fallo real: las voces llegan tarde y la pantalla no se redibujaba.** Chrome
  entrega `speechSynthesis.getVoices()` de forma asíncrona; la primera llamada
  casi siempre devuelve una lista vacía. Como el aviso se cocina al dibujar,
  un aparato **que sí tiene** la voz veía «no hay voz» hasta cambiar de
  pantalla. Ahora `onvoiceschanged` vuelve a dibujar cuando el resultado
  cambia, y se abstiene si el usuario está escribiendo en un campo.
- **`comoInstalarVoz()`: instrucciones según el aparato.** Los avisos nombraban
  solo Android e iPhone. Se agregaron **Windows** (Configuración → Hora e
  idioma → Agregar idioma → Norsk bokmål, marcando «Voz», y cerrar el navegador
  por completo) y **macOS**, más un texto genérico. Los tres avisos de audio
  apagado —inicio, ejercicio de escucha y perfil— dicen ahora cómo arreglarlo.
- **4 pruebas nuevas** (200): que la búsqueda acepte las tres etiquetas del
  noruego (`nb`, `no`, `nn`), que la pantalla se redibuje al llegar las voces
  sin borrar lo escrito, que estén los cuatro sistemas y que ningún aviso quede
  sin salida.

## Sesión 31-ago-2026 (noche) — La guía hacía copiar una dirección que no era

Segunda vuelta del mismo problema, en la prueba real.

- **Se quitó toda dirección de ejemplo** de la guía y del bot. La guía traía
  `http://192.168.1.15:8000/...` como muestra, con la advertencia de no
  copiarla; se copió igual (la máquina real era `172.17.80.25`). Antes había
  pasado lo mismo con `LA-IP-DE-ARRIBA` y con `ESE-NUMERO`. La conclusión: una
  dirección impresa como ejemplo termina escrita en el navegador, así que no
  puede haber ninguna — la instrucción ahora es «copie **la línea que muestra
  su ventana**».
- **El bot explica el `ERR_CONNECTION_TIMED_OUT`.** Ese error no es del enlace
  sino de la red: firewall de Windows (con el `New-NetFirewallRule` listo para
  pegar), celular en otra red, o wifi y cable separados en el hospital.
- **Salida por el túnel.** Como `app/` monta `/static` desde el disco, el
  servidor que ya se ve desde fuera del hospital sirve también la aplicación:
  la dirección de siempre con `/static/noruego/index.html` al final. Sin
  firewall, sin wifi y sin reiniciar nada.
- **3 pruebas nuevas** (196): un `re` rechaza cualquier `http://n.n.n.n:puerto/`
  en la guía y en el bot, y se exige que el bot traiga la regla de firewall.

## Sesión 31-ago-2026 (tarde) — El bot de noruego no mostraba la dirección

Arreglo de la primera prueba real en el PC de cartera.

- **`tools/NORUEGO.cmd` imprimía la ayuda de `ipconfig` en vez de la IP.** La
  línea era `ipconfig ^| findstr /C:"IPv4"`: el `^|` solo va escapado dentro de
  un `for /f`; suelto, el `|` le llega a `ipconfig` como argumento. Como no
  salía la dirección, el bot igual mostraba el texto de relleno
  `http://LA-IP-DE-ARRIBA:8000/...` — y eso fue literalmente lo que se escribió
  en Chrome (`DNS_PROBE_FINISHED_NXDOMAIN`).
- **Nuevo `noruego/red.py` + `python -m noruego direccion`.** La IP se averigua
  abriendo un socket UDP hacia `8.8.8.8` sin enviar ningún byte (en UDP,
  `connect()` solo fija la ruta local): funciona sin internet, no genera tráfico
  y no depende del idioma de Windows ni de cuántos adaptadores tenga el equipo.
  El comando imprime el **enlace completo**, listo para copiar; sin red no
  imprime nada y devuelve 1.
- **El bot y `exportar` ya no muestran texto de relleno** cuando pueden mostrar
  el enlace real. El relleno que queda (`ESE-NUMERO`) solo aparece si de verdad
  no hubo IP, y va acompañado de cómo conseguirla.
- **Se explica dónde está «Agregar a la pantalla de inicio»:** Android (Chrome)
  en los tres puntos, iPhone (Safari) en el botón de compartir. En el computador
  no aplica — se abre `static\noruego\index.html` con doble clic. Se buscó esa
  opción en el Chrome de escritorio, donde no existe con ese nombre.
- **26 pruebas nuevas** (193 en `tests/test_noruego`): `test_red.py` comprueba
  que no salga tráfico, que sin red no reviente y que nunca se ofrezca una IP de
  loopback; `test_bots_windows.py` rechaza el `^|` fuera de un `for /f`, el
  texto de relleno viejo, los finales de línea LF y los subcomandos inexistentes.

## Sesión 31-ago-2026 — Curso de noruego (`noruego/`)

Aplicación web para aprender noruego bokmål desde cero, para hispanohablantes,
instalable en el celular (PWA) y funcional sin internet. Módulo independiente:
no importa nada de `app/` ni de `tools/` y solo usa la librería estándar.

### Contenido
- **423 elementos de léxico** en JSON: 133 sustantivos con género y las cuatro
  formas, 69 verbos con sus cuatro tiempos y su grupo, 40 adjetivos con las tres
  formas, 85 frases de uso real, 42 números, 13 guías de pronunciación, 29
  reglas de gramática (con ejemplo, error típico y comparación con el español) y
  12 conversaciones de situaciones reales.
- **18 módulos y 73 lecciones**, de nivel cero a B2, con la estructura definida
  hasta C2.

### Motor
- Los ejercicios **se generan a partir de los datos**, no se escriben a mano:
  de «bil es masculino y su definido es bilen» salen solos el ejercicio de
  género, el de forma, el de traducción, el de escucha y el de parejas. 875
  ejercicios por variante, 3 variantes por lección (2.625 en total).
- 15 tipos de ejercicio: opción, completar, ordenar, traducir en las dos
  direcciones, escuchar y elegir, escuchar y escribir, parejas, conjugar,
  género, forma nominal, encontrar el error, diálogo, lectura y pronunciación.

### Aplicación
- Mobile first: barra inferior, botones de 52 px, zona segura del iPhone,
  vibración, atajos de teclado.
- Repetición espaciada que decide sola qué repasar, con detección de palabras
  difíciles.
- XP, niveles de jugador, racha, objetivo diario, corazones, estrellas, 10
  logros y desbloqueo progresivo.
- Audio con la voz del propio dispositivo (`nb-NO`). **Si no hay voz noruega,
  muestra el texto y lo dice**, en vez de leer con acento español.
- Diccionario buscable, gramática explicada, conversaciones, estadísticas con
  calendario de constancia, copia de seguridad y panel para agregar contenido
  sin tocar código.
- PWA: manifest, service worker con caché e iconos generados.

### Correcciones encontradas durante el desarrollo
- `fuentes=("frases")` era una cadena, no una tupla: al recorrerla daba letras
  sueltas y dejaba lecciones sin material.
- El tipo de ejercicio rotaba con los ejercicios ya generados, así que un tipo
  imposible de construir con ese material **bloqueaba el ciclo entero**: 27
  lecciones quedaban casi vacías. Ahora rota con los intentos.
- Sin voz noruega instalada, los ejercicios de escucha eran imposibles de
  responder. Ahora muestran el texto como respaldo.

### Pruebas
167 pruebas en `tests/test_noruego/`; `ruff` limpio. Recorrido completo
verificado en Chromium emulando un celular: alta de usuario, tres lecciones
completas, XP, logros, diccionario, gramática, conversaciones, perfil, panel de
contenido y **persistencia tras recargar**, sin errores de JavaScript y sin
desbordamiento horizontal.

## Sesión 26-ago-2026 (cierre 7) — un solo vocabulario de color

Idea #12, decidida por el área. **Corrige lo que la propuesta afirmaba:** que
`sinac-ds.css` «se carga y nadie usa» y que no había defecto visible. Al medir,
las dos afirmaciones resultaron falsas.

- **16 reglas de color de ese archivo aplican hoy**, todas sobre `#p-analizar`:
  `.res-dictamen-body`, `.pa-cite.verified`, `.pa-cite.unverified`,
  `.sidebar input/select/textarea`, `.sidebar .btn-primary`, `.res-actions button`.
- Las paletas eran **colores distintos**, no alias: `--sds-success` `#16a34a`
  contra `--c-green` `#2E7D32` (distancia RGB 51); `--sds-amber` `#d97706`
  contra `--c-amber` `#E65100` (41); `--sds-rose` `#e11d48` contra `--c-red`
  `#C62828` (43).

**Arreglo: 13 líneas, no 2.072.** Los trece tokens de color de `--sds-*` pasan
a `var(--sinac-*, #hex)`. El nombre que se escribe sigue siendo `--sds-*` —como
pide CLAUDE.md— y el valor que devuelve es el corporativo. Ningún uso se tocó.

**El fallback es obligatorio:** de las 6 páginas que cargan el archivo, 4 no
definen `--sinac-*` (preauditoria, importar-masiva, presentacion-ia,
terapia-fisica). Un alias sin fallback las dejaría con `var()` vacío → elemento
transparente. El fallback es el hex corporativo, no el viejo, para unificarlas
también.

**Pruebas:** `test_un_solo_vocabulario_de_color.py`, 8 casos — ningún token de
color se declara solo, ninguno queda sin fallback, ningún fallback conserva el
hex viejo, y un guardia de ≥10 tokens para que no pase por vacía. 262 en
`tests/test_frontend`.



## Sesión 26-ago-2026 (cierre 6) — la ruta de «Mi día» pisaba una que ya existía

Defecto que entró con el PR #506 y lo cazó el CI.

`GET /mi-dia` ya existía en `health.py` (resumen personal del gestor: tareas,
saludo, alertas). El router del tablero nuevo registró la misma ruta y, como se
incluye antes que el de health, FastAPI se quedó con la nueva y la vieja quedó
muerta en silencio — el modo de falla de «Salud Total».

- El tablero se muda a `GET /mi-dia/tablero`; la pantalla llama la nueva.
- `tests/test_api/test_ninguna_ruta_pisa_a_otra.py`: recorre `app.routes` y
  falla si dos comparten (método, camino), nombrándolas. Más un guardia que
  exige >100 rutas para que la prueba no pase por estar vacía.

Ninguna pantalla del portal consumía la ruta vieja, así que no se rompió nada
de cara al auditor. `tests/test_api/`: 2.783 en verde.



## Sesión 26-ago-2026 (cierre 5) — las once ideas para el motor

Se implementaron once de las doce ideas propuestas. La #12 (unificar los dos
vocabularios de color) queda sin hacer: son 2.072 cambios sobre algo que
funciona y sin defecto visible; está escrita en la bitácora para constancia y
solo se hace si el área lo pide.

**Antes de radicar**

- **No radicar sin el soporte de la causal.** `catalogo_glosas.py` gana el mapa
  `SOPORTE_QUE_PIDE_LA_CAUSAL` y `soportes_que_pide(codigo)`; el dictamen avisa
  cuando falta.
- **`agente_auditor_eps()`** en `multi_agente.py`: seis flancos sacados de
  fallas reales de agosto. Se dispara **cuando `citation_verifier` no encuentra
  nada** — el caso que quemó esta semana. Lee `verif_citas` (la revisión que sí
  llevó evidencia) en vez de volver a revisar; volver a revisar ahí sería sin
  evidencia y un folio inventado pasaría de largo. Tres pruebas fijan ese
  cableado.
- **El sello dice contra qué se verificó** — `_estado_del_corpus()`.
- **`_cups_desde_dgh()`**: cuando el texto no trae CUPS, se lee el que DGH ya
  registró para esa factura en `ConceptoRecord`.

**Aprendizaje**

- Las plantillas gold se escogen por `valor_recuperado` y no por `usos`
  (tres sitios de selección en `plantillas_gold.py`).
- `_notas_de_la_promocion()` guarda con la plantilla lo que el gestor contestó
  a «¿cuál argumento la levantó?». Si no contestó, no se inventa nada.

**Pantallas nuevas**

- `app/services/plata_recuperada.py` + `GET /dashboard-ejecutivo/plata-recuperada`
  + panel `p-plata`. Una sola consulta para todo el periodo. Lo que no tiene
  dato va a `sin_dato` y sale avisado en pantalla; no se rellena con supuestos.
- `app/services/mi_dia.py` + `GET /mi-dia` + panel `p-mi-dia`. Tres columnas,
  cada glosa en una sola. **`dias_restantes` vale 0 por defecto**, así que un 0
  sin `fecha_vencimiento` es ambiguo entre «vencida» y «nadie la calculó»: se
  devuelve `None` y esa glosa va al final, no al principio.

**Pruebas:** 87 nuevas en cinco archivos. `tests/test_services` +
`tests/test_api`: 6.601 en verde. `tests/test_frontend`: 264 en verde — la
prueba de tokens fantasma atajó cuatro colores inexistentes en la pantalla
nueva antes del commit.



## Sesión 26-ago-2026 (cierre 4) — el orden del folio de la factura, y sin índice

Tres cosas que pidió el área al revisar el resultado:

**1. El folio de la FACTURA no lleva índice.** Solo el clínico. Ya está.

**2. El detallado tiene que ir de SEGUNDO, y quedaba de tercero.** El
`..._FACTURA.pdf` que viene con el XML trae la factura y la representación
gráfica **pegadas**; si el detallado llega aparte y solo se le pone detrás,
queda después de las dos. Ahora `partes_de_la_factura()` mira página por página
qué es cada pedazo y el bot **parte** el PDF para meter el detallado en la
mitad:

```
antes:  factura(1-4) → representación gráfica(5-10) → detallado
ahora:  factura(1-4) → detallado(5-8) → representación gráfica(9-14)
```

Si el PDF ya trae todo en orden —como la HUS311736, que trae los cuatro
renglones— **se deja entero**: partirlo y volverlo a pegar no aporta y sí puede
dañar algo.

**3. La basura visual.** `sanar_temporales()` barre ahora los `.tmp` que deja
una corrida caída, y el armado por pedazos limpia los suyos aunque falle.

Comprobado con los dos archivos reales del paquete. 170 pruebas en el archivo,
1784 en `tests/test_tools`.


## Sesión 26-ago-2026 (cierre 3) — el aviso decía un nombre que no existe

Armando el paquete completo (223 folios), CLAUDIA avisó de 11 archivos «que no
se reconocieron», listándolos como «3 OTROS.pdf», «4 OTROS.pdf»… Pero
`3 OTROS.pdf` SÍ se reconoce: ese es el nombre que el bot les acababa de poner.
El nombre de verdad —el único que le diría al auditor qué archivo es— ya no
estaba en el disco.

O sea: los 11 archivos que hay que revisar salían avisados con un nombre
inservible. Ahora el `Soporte` guarda con qué nombre llegó, y el aviso dice
«3 OTROS.pdf (llegó como «FACOSTE.pdf»)». El reporte CSV lleva además una
columna **LLEGO COMO**.

Es el mismo defecto de la pantalla que mostraba dos veces «2 HISTORIA
CLINICA.pdf»: el bot contaba lo que iba a hacer, no lo que hizo.

1778 pruebas en `tests/test_tools`.


## Sesión 26-ago-2026 (cierre 2) — el detallado convertido no se pierde de vista

Al ir a repartir los 317 detallados del paquete —que salen del bot hermano con
el número por todo nombre, `HUS388262.xlsx`— apareció que al pasarlos a PDF
quedaban como `HUS388262.pdf`, y **con ese nombre el bot ya no sabe qué son**:
en la corrida siguiente se iban a OTROS del folio CLÍNICO, cuando su sitio es el
renglón 2 del folio de la FACTURA. (Peor: `HUS<num>.pdf` es también el nombre
con que sale una nota crédito del CRRP, así que el nombre es genuinamente
ambiguo.)

Ahora la conversión los deja como `HUS388262 DETALLADO.pdf`. Si el nombre ya
dice qué es, no se le agrega nada.

Comprobado de punta a punta con un detallado real del paquete: se convierte,
entra al folio de la factura como «2 DETALLADO.pdf», la carátula dice
«2.DETALLADO → 13», y la segunda corrida deja exactamente lo mismo.

1775 pruebas en `tests/test_tools`.


## Sesión 26-ago-2026 (cierre) — la carátula del folio

El área mandó la carátula que necesita: un índice de una página que abre el
folio, con el renglón y la página donde empieza.

```
1.RESPUESTA A GLOSA ______________________________________  2
2.HISTORIA CLINICA _______________________________________ 70
3.AYUDAS DIAGNOSTICAS ___________________________________ 237
```

Una línea por **renglón**, no por archivo — que era lo que quería decir con
«en la carátula solo quedaría 1. RESPUESTA — 2. HISTORIA CLINICA». Las dos
historias clínicas son una sola línea y apunta a donde empieza la primera.

Lo que se cuidó, porque un índice que miente es peor que no tener índice:

- El número es la página **exacta** del folio ya armado, contando la carátula.
- Un soporte que NO entró (un PDF dañado) no figura: si figurara, todas las
  páginas de abajo quedarían corridas. Por eso la carátula se arma con las
  páginas que de verdad escribió `unir_pdfs`, no con las que se esperaban.
- Sin `reportlab` el folio se arma igual, sin índice, y se avisa.
- No quedan archivos temporales en la carpeta.

`unir_pdfs` acepta un parámetro `detalle` opcional que devuelve cuántas páginas
puso cada archivo; los demás bots que lo usan no cambian. `UNIR_PDFS.cmd`
regenerado (su prueba del motor embebido volvió a detectar el desfase).

`--sin-caratula` la desactiva. 158 pruebas en el archivo, 1772 en `tests/test_tools`.


## Sesión 26-ago-2026 (piloto) — el número es del renglón, y las copias de Windows en su sitio

Dos cosas que salieron al correr el piloto sobre la HUS311371 de CAROLINA, que
trae `HC.pdf` y `HC (2).pdf`:

**1. El número es del RENGLÓN, no del archivo.** El área lo dijo claro: dos
historias clínicas son las dos el renglón 2, y en la carátula del folio va un
solo «2. HISTORIA CLINICA». Antes salían «2 HISTORIA CLINICA.pdf» y
«3 HISTORIA CLINICA.pdf», que en la carátula se leían como dos renglones
distintos. Ahora la segunda queda «2 HISTORIA CLINICA (2).pdf».

**2. El original quedaba de último.** Windows nombra los repetidos `HC.pdf`,
`HC (2).pdf`, `HC (3).pdf`, pero con el orden natural a secas «HC (2)» va antes
que «HC.» —el espacio pesa menos que el punto— así que el orden salía
`HC (2) → HC (3) → HC (10) → HC`. `clave_orden()` lo pone en su sitio.

Las dos comprobadas con el caso real y estables en tres corridas seguidas.

**3. La pantalla mentía sobre el nombre repetido.** En el piloto real, las dos
historias clínicas salían listadas las dos como «2 HISTORIA CLINICA.pdf», como
si la segunda hubiera pisado a la primera. En disco quedaban bien —
«2 HISTORIA CLINICA.pdf» y «2 HISTORIA CLINICA (2).pdf»— porque el «(2)» lo
resolvía `nombre_libre` al momento de renombrar, después de imprimir el
listado. Ahora `nombres_en_orden()` calcula el nombre definitivo ANTES, así que
la pantalla y el reporte muestran exactamente lo que va a quedar en la carpeta.

153 pruebas en el archivo.


## Sesión 26-ago-2026 (tarde) — la revisión adversarial: pérdida de datos y cuatro defectos más

Se pasó el bot de folios por una revisión con cinco lentes distintas —colisiones
de nombres, idempotencia, pérdida de archivos, Windows/SMB, contratos—, y cada
hallazgo se puso a dos escépticos que tenían que reproducirlo contra el código
real. Salieron 31; estos son los que se confirmaron y se arreglaron.

**1. PÉRDIDA DE DATOS: el folio pisaba la epicrisis de verdad.** El folio se
llama igual que el archivo del que sale (`..._EPICRIS.pdf`). Para distinguirlos
el bot miraba si la carpeta traía archivos numerados; en una carpeta donde el
auditor ya había numerado algo a mano —que es lo que pide la hoja del área— la
epicrisis DE VERDAD se tomaba por folio viejo, se dejaba fuera del folio y se
pisaba. Comprobado: epicrisis de 5 páginas → tras UNA corrida, esa ruta tenía un
folio de 4 páginas sin la epicrisis y la epicrisis no existía. Sin respaldo.

La heurística se reemplaza por un hecho: el bot **firma** los PDF que escribe
(`/Producer`) y reconoce los suyos por esa firma. Lo que no la lleva es un
soporte y se trata como tal — que era lo correcto: la epicrisis entra al folio y
se renombra, y con eso queda libre el nombre. Se quitan `_RE_NUMERADO`,
`_grupos_ya_numerados` y `folios_dudosos`. Candado extra: si en la ruta del
folio hay algo sin firma, no se arma ese folio y se avisa.

**2. Las notas crédito no se reconocían con el nombre del hospital.** Vienen
como `NC_263272_HUS352904.pdf`; caían en OTROS del folio CLÍNICO y el reporte
seguía diciendo que faltaban. Se agregan `NC` y `NOTA ELECTRONICA`, comprobando
que no disparan falsos positivos (`HC`, `RESONANCIA`, `INCAPACIDAD`, `NTE-C`).

**3. El folio cambiaba de orden entre corridas.** El nombre que escribe el
propio bot, `3 HISTORIA CLINICA - TERAPIAS.pdf`, se releía como HISTORIA a
secas, porque «HISTORIA CLINICA» es más larga que «TERAPIAS» y ganaba. El
soporte cambiaba de grupo y se renumeraba. Ahora HISTORIA CLINICA es un grupo
**genérico**: cualquier grupo más preciso le gana. Igual para curaciones,
evoluciones y procedimientos.

**4. El detallado del bot hermano no se reconocía.**
`dividir_detallado_por_factura.py` lo deja como `HUS352904.xlsx`, el número y
nada más: nunca se pasaba a PDF y no entraba al folio.

**5. Un soporte dañado desaparecía del folio en silencio.** Se omitía, el folio
se armaba sin él y en pantalla decía «armado». Ahora sale avisado: «OJO, N
soporte(s) NO entraron al folio».

Y dos candados más de robustez: una copia fallida de la factura, o un archivo
bloqueado al renombrar con `--renombrar`, ya no tumban las otras 323 facturas.

### Y seis más, de la misma revisión

**6. Una FECHA pasaba por NIT.** `prefijo_del_nombre` solo pedía «números al
principio y esta factura después», así que `20240913_HUS352904 EVOLUCION.pdf`
daba NIT `20240913` y el folio salía llamándose `20240913_HUS352904_EPICRIS.pdf`.
Ahora se exige el nombre completo del ADRES (`<NIT>_<FACTURA>_<TIPO>`) y nada
más; un número de ingreso o una fecha ya no cuelan.

**7. `--mapa-nombres` dependía del orden del JSON.** Con
`{"TAC": …, "TAC DE TORAX": …}` ganaba la primera línea escrita, no la palabra
más larga. Ahora gana la más larga, como en el diccionario de siempre.

**8. El reporte abierto en Excel tumbaba la corrida.** En Windows el CSV no se
deja escribir si está abierto; el traceback llegaba **después** de armar todos
los folios. Ahora se avisa y el trabajo no se pierde.

**9. `--renombrar` dejaba a medias la carpeta.** Numeraba el folio clínico pero
no el de la factura, y el CSV prometía renglones que nadie armaba.

**10. Las banderas que no hacen nada sin `--folio`** (`--carpeta-facturas`,
`--prefijo`, `--convertir-detallado`) se ignoraban en silencio: el auditor creía
que había traído las facturas. Ahora avisan.

**11. Los archivos que no son PDF desaparecían sin avisar.** Una epicrisis en
Word o una radiografía en JPG no entran al folio, pero tampoco pueden
esfumarse: salen listadas en pantalla y en el reporte. La basura de Windows
(`Thumbs.db`, `desktop.ini`) no se reporta.

### Y el último grupo: lo que deja una corrida que se cae a mitad

El renombrado va en dos vueltas —primero a un nombre de paso `~renombrando~…`,
porque el nombre que le toca a un archivo puede ser el que todavía tiene otro—.
Si la corrida se caía en medio, eso dejaba dos destrozos:

**12. Un `~renombrando~HC.pdf` colgado se PERDÍA en la corrida siguiente.** El
nombre de paso se armaba con `ruta.with_name(...)` a secas, así que al renombrar
`HC.pdf` se pisaba el huérfano. Comprobado: un huérfano de 7 páginas
desaparecía y la carpeta quedaba con un `~renombrando~~renombrando~HC.pdf` y sin
folio. Ahora el nombre de paso se pide libre (`nombre_libre`), y
`sanar_temporales()` le devuelve su nombre a lo que quedó colgado antes de
empezar: el huérfano de 7 páginas se recupera y entra al folio.

**13. No había vuelta atrás.** Si la segunda vuelta fallaba, los archivos
quedaban como `~renombrando~…` para siempre y la factura sin folio. Ahora se
deshace: cada uno vuelve al nombre que tenía, y la corrida siguiente arma el
folio sin ayuda.

**14. `--renombrar` borraba el NIT sin decirlo.** Al numerar, el nombre que lo
traía (`680010079201_HUS######_EPICRIS.pdf`) desaparece, y después no hay de
dónde sacarlo: los folios salían como `HUS######_EPICRIS.pdf`. Ahora avisa con
el NIT que encontró, para pasarlo con `--prefijo`.

En simulación los huérfanos no entran al folio pero sí salen en el reporte.

149 pruebas en el archivo. Se comprobó además que quedaron cerrados los otros
dos confirmados: `--renombrar` y después `--folio` ya no destruye el PDF de la
factura (19 páginas intactas), y una carpeta con punto y espacios
(`HUS379477_PEND. CARTA CORONEL`) da el mismo folio en tres corridas seguidas.


## Sesión 26-ago-2026 — los DOS folios de cada factura (`--folio`)

El área aclaró cómo es el folio completo, y son **dos PDF por factura**, no uno:

- **`<NIT>_<FACTURA>_EPICRIS.pdf`** — el nombre que queda **después** de unir
  los soportes numerados (`1 RESPUESTA A GLOSA`, `2 EPICRISIS`,
  `3 HISTORIA CLINICA`, `4 AYUDAS DIAGNOSTICAS`, `5 OTROS`).
- **`<NIT>_<FACTURA>_FACTURA.pdf`** — la factura sí entra al folio, con su
  propio orden adentro: **1 FACTURA · 2 DETALLADO (el Excel pasado a PDF) ·
  3 REPRESENTACIÓN GRÁFICA DIAN · 4 NOTAS CRÉDITO**.

Lo que se agregó a `unir_soportes_adres.py`:

- **`--folio`**: numera los soportes y arma los dos PDF. Numerar primero no es
  adorno — es lo que **deja libre el nombre del folio**, porque ese nombre es
  justo el que traían la epicrisis y la factura antes de renombrarlas.
- **Cuatro renglones nuevos** (`GRUPOS_FACTURA`) con sus palabras: FACTURA,
  DETALLADO, REPRESENTACIÓN GRÁFICA DIAN y NOTAS CRÉDITO. Los trece grupos
  clínicos quedaron igual.
- **`--carpeta-facturas`**: trae a cada carpeta su
  `680010079201_HUS######_FACTURA.pdf` desde `4.FACTURAS CON XML\XML`. No pisa
  la que ya estuviera.
- **`--convertir-detallado`**: pasa a PDF el detallado que esté en Excel,
  reusando el motor de `excel_a_pdf.py`. Si el equipo no tiene ni Excel ni
  LibreOffice, lo deja anotado y sigue.
- **`--prefijo`**: el NIT del nombre. **No se inventa**: sale del nombre de los
  propios archivos; esta opción solo llena las carpetas donde ninguno lo trae.
- **Las notas crédito quedan PENDIENTES a propósito** — todavía no las han
  sacado, así que no se cuentan como falta. Cuando lleguen, se dejan en la
  carpeta y se vuelve a correr: entran solas de cuartas.
- **La simulación muestra el folio como va a quedar de verdad**, con la factura
  y el detallado ya adentro, aunque todavía no los haya copiado ni convertido.

Un defecto que apareció en la prueba de tres corridas seguidas y quedó cerrado:
en una factura **sin epicrisis**, el `..._EPICRIS.pdf` de la primera corrida se
colaba como si fuera una epicrisis y en la segunda el folio crecía metido dentro
de sí mismo (10 → 13 páginas). Ahora el bot mira la carpeta, no el renglón: si
ya hay archivos numerados, lo que quede con el nombre original es el folio
viejo. El caso que no se puede distinguir (un `..._EPICRIS.pdf` suelto en una
carpeta ya armada) no se adivina: se avisa para que el auditor lo mire.

45 pruebas nuevas (104 en el archivo).

### Revisión posterior: dos defectos más, encontrados antes del cargue real

**1. Una factura bloqueada dejaba sin folio a las otras 323.** `aplicar_folios`
llamaba a `renombrar_lista` sin candado, al contrario de `unir()`. Un PDF
abierto en Acrobat —o el share cayéndose un momento— tumbaba la corrida entera.
Ahora esa factura se salta con `ERROR` y su motivo, y las demás siguen.

**2. El folio de la factura habría llevado el detallado dos veces.** Al abrir el
`680010079201_HUS311736_FACTURA.pdf` que viene con el XML, resultó **no ser solo
la factura**: son 19 páginas con los cuatro renglones ya pegados —factura con
CUFE (1–7), detallado (8–9), representación gráfica DIAN (10–18) y nota crédito
(19)—. El bot le habría agregado encima el detallado del Excel. Ahora
`renglones_que_trae()` mira dentro del PDF antes de tocarlo: lo que ya viene
pegado no se duplica ni se cuenta como faltante, y se avisa en pantalla.
Comprobado sobre una sola factura; en las que vengan solo con la factura, el bot
arma el folio con las partes sin configurar nada.

Con esto: 111 pruebas en el archivo.


## Sesión 25-ago-2026 (noche, 2) — `--renombrar`: el folio como lo nombra el área

El PDF unido de la HUS352904 no se parecía a lo que pide la hoja del área. Al
mirarlo con el auditor salieron dos cosas distintas:

- **La hoja no pide un PDF pegado, pide los soportes numerados dentro del
  folio**: `1 RESPUESTA A GLOSA.pdf`, `2 HISTORIA CLINICA.pdf`, `3 OTRO.pdf`.
  Eso es `--renombrar`, nuevo. `nombre_numerado()` arma el nombre y
  `renombrar_en_orden()` lo aplica **en dos vueltas** —primero a un nombre
  temporal—: el nombre que le toca a un archivo puede ser el que todavía tiene
  otro, y renombrando de una uno pisaría al otro. Idempotente.
- **El contenido era corto porque la carpeta solo tenía dos soportes.** No es
  defecto del bot: faltan la epicrisis y los demás.

La unión en un solo PDF sigue como estaba, por defecto. Se pueden usar las dos.

7 pruebas nuevas (59 en el archivo), incluida la del renombrado que se pisaría a
sí mismo y la de correrlo dos veces.


## Sesión 25-ago-2026 (noche) — repartir la respuesta a glosa por carpeta de factura

`organizar_soportes_por_factura.py`:

- **`carpetas_por_factura()`**: mapea el número de factura a la carpeta que ya
  existe, aunque traiga una nota detrás (`HUS379477_PEND. CARTA CORONEL`,
  `HUS367368 ACEPTADO`, `HUS378523_MAOS`). Antes se buscaba `carpeta / factura`
  literal, así que a esas no las encontraba y **creaba una carpeta gemela
  vacía**. Con dos carpetas para la misma factura gana la primera alfabética,
  para que el resultado no dependa del orden del sistema de archivos.
- **`--solo-carpetas-existentes`**: mueve solo lo que ya tiene carpeta, sin
  crear ninguna. Hace falta al repartir un lote que abarca varios gestores: las
  324 respuestas se sueltan en cada carpeta y solo caen las que corresponden;
  las demás quedan listadas con el estado `SIN CARPETA PARA ESA FACTURA`.

`unir_soportes_adres.py`: `_factura_de_carpeta` pasa a delegar en
`factura_del_nombre` — la regla de cómo se saca el número de un nombre queda en
un solo sitio.

8 pruebas nuevas (54 en el archivo), y ensayo de punta a punta con el ZIP real.


## Sesión 25-ago-2026 — `unir_soportes_adres.py` + arreglo del desglose huérfano

### `unir_soportes_adres.py` (nuevo)
Une los soportes de cada carpeta de factura en un solo `<FACTURA>_SOPORTES.pdf`,
en el orden de la lista del área (13 grupos, de RESPUESTA A GLOSA a OTROS). El
detallado queda fuera del PDF: la lista lo pide en Excel.

Clasifica por nombre de archivo con dos reglas que evitan los falsos positivos:
gana la **palabra más larga** («NOTAS DE ENFERMERIA» sobre «NOTAS»), y las
abreviaturas cortas se buscan como **palabra completa** (`INS` no casa dentro de
`INSTITUCIONAL`). Lo no reconocido va a OTROS y sale marcado en el reporte.
`--mapa-nombres` agrega palabras sin tocar el código.

Reusa `unir_pdfs` / `clave_natural` de `unir_pdfs_carpetas.py` — la unión y el
orden natural ya estaban resueltos; aquí solo se agrega la capa de orden.

Simula por defecto (`--aplicar` para escribir), se excluye a sí mismo de la
entrada (idempotente) y un PDF ilegible se omite sin tumbar el lote. Avisa las
facturas sin RESPUESTA A GLOSA o sin EPICRISIS.

Incluye `UNIR_SOPORTES_ADRES.cmd` (CRLF), guía en español y 42 pruebas.

### `ajustar_detallado_glosas.py` — desglose huérfano
**Defecto:** cada ítem se decidía por separado. Cuando la entidad aprobaba el
procedimiento (CUPS, que no aparece en el reporte del ADRES porque este glosa
con códigos SOAT) pero seguía glosando sus componentes, el principal se quitaba
y los componentes quedaban huérfanos: el detallado mostraba honorarios y
derechos de sala sin decir de qué cirugía eran. El auditor tuvo que rehacer a
mano la HUS383283.

**Arreglo:** una pasada previa marca los principales cuyo desglose sobrevive y
los conserva con la acción nueva `ACCION_ENCABEZADO` — se ven, pero no suman al
subtotal, porque su valor ya está en los renglones de desglose. La condición de
"no suma" de los hijos se corrigió en consecuencia (`id(padre) not in
rescatados`), para que el valor no se pierda ni se cuente dos veces.

2 pruebas nuevas: el principal se queda como encabezado y no suma; y si su
desglose también se fue, se va como siempre.

## Sesión 25-ago-2026 (noche) — 2.ª auditoría del lote: el Decreto 4747 tenía tres artículos inventados

Un segundo auditor revisó las mismas 117 respuestas con otro método: contrastó
las citas contra el texto publicado de las leyes y cruzó, código por código, el
motivo real del pagador contra lo contestado. Encontró lo que la primera pasada
no vio.

### 1. `DECRETO 4747 DE 2007` — corpus corregido contra la fuente oficial

Las 28 respuestas de ratificación (100 %) citaban el **Art. 20** como el del
trámite de glosas. Verificado contra el texto de MinSalud: el Art. 20 es el del
**RIPS**; el trámite está en el **23**. Y de los tres artículos que el corpus
tenía cargados, **los tres** estaban mal, con epígrafe y texto fabricados:

| Corpus decía | Texto oficial |
|---|---|
| Art. 11 — «Atención de urgencias» | «Verificación de derechos de los usuarios» |
| Art. 20 — «Trámite de glosas — conciliación» | «Registro Individual de Prestaciones — RIPS» |
| Art. 21 — «Pago durante trámite de glosas» | «Soportes de las facturas» |

**El defecto estructural, no la cita:** `citation_verifier` contrasta contra ese
mismo corpus, así que la cita fabricada **se autocertificaba** — el dictamen
salía «citas verificadas · 0 hallazgos» con una norma que dice otra cosa. Misma
clase de defecto que la jurisprudencia del 24-08.

Se cargaron los cinco artículos con texto literal (11, 20, 21, 22, 23) y se
repasaron las **17 citas** al decreto repartidas por `glosa_ia_prompts`,
`multi_agente`, `conciliador_ia`, `validador_dictamen`, `memoria_gestor`,
`contexto_contractual_enriquecido`, `salud_total_service` y `routers/glosas`.

`TEXTO_RATIFICADA` ahora cita el Art. 23. `_corregir_articulo_mal_citado` es la
malla: corrige «Art. 20 del Decreto 4747» → 23 **solo** cuando el contexto habla
de glosas (el Art. 20 existe y citarlo para RIPS es correcto).

Efecto colateral bueno: el Art. 11 real —verificación de derechos— es
exactamente el fundamento de las glosas FA1605/FA1606. Estaba inutilizable
porque el corpus lo tenía mal.

### 2. Cita literal fabricada — se detecta sola al corregir el corpus

Varias respuestas AU0202 atribuían al Art. 11 un texto entrecomillado sobre
urgencias sin autorización previa. No está en el decreto. Corregido el corpus,
`verificar_citas` la marca `CITA_LITERAL_FALSA` (ALTA) y
`_descomillar_citas_falsas` la desactiva. No hizo falta regla nueva.

### 3. `_avisar_si_contesta_la_forma` — responder la glosa que es

De 79 códigos, **74 abordaban el motivo real**. Los 5 que no ($3.564.600)
fallaban igual: contestaban validez de factura electrónica ante la DIAN cuando
la glosa era de fondo.

- **FA1606** (3, $2.571.800) — el pagador alega régimen del afiliado distinto al
  del contrato. Lo resuelve la BDUA a la fecha de atención, no la DIAN.
- **FA0703** (2, $992.800) — «insumo no facturable» con código del ítem. Lo
  resuelve el anexo del paquete.

`catalogo_glosas` gana la defensa central de ambos códigos (patrón ya usado en
FA0202/FA0802). La red no reescribe el argumento: añade **«⚠ REVISAR ANTES DE
RADICAR»** cuando el dictamen argumenta forma y no entró en el fondo. No dispara
si el texto ya menciona BDUA/régimen/verificación de derechos (FA1606) o
paquete/anexo (FA0703), ni en códigos que sí son de forma.

### 4. Dos defectos de forma

- **Etiqueta contradictoria** (HUS0000538289): «Contrato: SIN CONTRATO PACTADO»
  junto a «Tarifa **pactada**: SOAT PLENO». Sin contrato no hay pacto — el SOAT
  pleno es lo que se aplica *a falta* de pacto. La etiqueta pasa a «Tarifa
  aplicada» cuando no hay contrato.
- **Pseudo-norma en el cuerpo del argumento**:
  `_neutralizar_art_168_fuera_de_contexto` sustituía la cita inaplicable por «LA
  NORMATIVA DE CONTINUIDAD Y COBERTURA DEL SISTEMA GENERAL DE SALUD», que se lee
  como el título de un documento inexistente. Ahora: «las reglas generales del
  Sistema General de Seguridad Social en Salud». `_solo_normas_citables` sigue
  de malla para la lista de FUNDAMENTO.

### Nota de despliegue

El filtro `_solo_normas_citables` (24-08) **sí estaba** en el commit desplegado
y aun así la pseudo-norma salió en el FUNDAMENTO de las 117: se generaron antes
de reiniciar el motor. Lo corregido no tiene efecto hasta el reinicio.

### Lo que no se tocó

Las 21 respuestas de ratificación usan una plantilla que no entra en el motivo
concreto de la ratificación (0/44 códigos). El texto lo pidió el área y se
sostiene jurídicamente; cambiarlo es decisión del auditor. Queda anotado en
BITACORA con la mejora disponible: el Art. 23 prohíbe glosas nuevas sobre la
misma factura salvo por hechos nuevos.

### Pruebas

`test_decreto_4747_articulos_reales.py` (16) ·
`test_contestar_el_tema_de_la_glosa.py` (13). Reescritas para fijar la intención
en vez de la redacción: `test_ronda13_fixes` (pseudo-norma) y `test_multi_agente`
(anclaje de urgencias — tercer anclaje equivocado para lo mismo).

## Sesión 25-ago-2026 (tarde) — Auditoría de las 117 respuestas del primer lote productivo

Se pasaron por el revisor de citas las 117 respuestas que el motor generó con
el archivo de recepción del día. Cinco defectos, cinco correcciones con prueba.

### 1. CUPS que el motor nunca tuvo a la vista (12 respuestas)
El archivo de recepción **no trae columna de CUPS**. La IA rellenaba el hueco
con un número de seis cifras. La prueba de que era invento: el mismo `734101`
nombró «radiografía de maxilar inferior» en un dictamen y «radiografía de
pierna» en otro; el `730102`, «urgencias adultos» e «internación adultos
complejidad alta».

`_neutralizar_cups_sin_respaldo(texto, evidencia)` — misma regla que ya se
aplicaba a los folios: si el código no está en lo que la IA leyó, no lo leyó.
Se exige **además** que no se pueda verificar en el catálogo, para que un
código real nunca se borre (lección de la Res. 2641 de 2024). Se retira solo el
número; la descripción del servicio se conserva.

### 2. El texto fijo del Dispensario declaraba vigente un contrato vencido (14)
`TEXTO_DMBUG_TARIFAS` afirmaba «SE ENCUENTRA SUSCRITO Y **VIGENTE** EL CONTRATO
440-DIGSA/DMBUG-2025 … CON PLAZO HASTA **30/07/2026**» — el 25 de agosto, 26
días después del plazo. Frase autocontradictoria en un documento radicado.

- El texto ancla la vigencia **a la fecha de prestación**, que es lo verificable
  y además defiende mejor.
- `_dmbug_cubierto_por_el_contrato(fecha_hecho)` lee el plazo de
  `malla_contractual` (fuente única) y, si el servicio quedó fuera, el texto
  canónico no se usa: la glosa va por el camino normal. Sin fecha se deja pasar
  — una glosa siempre es de un servicio pasado.

### 3. `LEY 1164 DE 2007` cargada al corpus (3 respuestas)
El revisor la marcaba `NORMA_INEXISTENTE` (ALTA). Existe: Talento Humano en
Salud, 3 de octubre de 2007. Se verificó contra el texto oficial de MinSalud y
se cargaron sus artículos 26 («el acto profesional se caracteriza por la
autonomía profesional») y 35.

### 4. `_corregir_anio_de_norma` — la norma es real, el año no (2 respuestas)
«Resolución 3100 de 2020» → es de **2019**. La resolución ya estaba en el
corpus con el año correcto; faltaba corregir la cita. Tabla estrecha: solo
pares número+año verificados contra la fuente.

### 5. `_reponer_preposicion_comida` — el «de» que se come el modelo (11)
«levantamiento **la** glosa», «artículo 17 **la** ley», y —dentro de comillas
que citan textualmente el Art. 17— «los profesionales **la** salud». Se probó
cada patrón del módulo contra la frase correcta: ninguna malla la toca, lo
escribe así el modelo. Lista de tres fórmulas verificadas, no un corrector
gramatical general.

### Además
- **Amenazas al pagador**: la regla 8.decies las prohibía por instrucción y el
  modelo amenazaba igual (GL-118/GL-119). Ahora hay malla. Lo legítimo se
  conserva: Art. 126 Ley 1438 (SuperSalud), Art. 57 (levantamiento por falta de
  respuesta) y negarle a la EPS la facultad sancionatoria.
- **`_completar_norma_derogada`** (Res. 2275/2023, 21 respuestas): no se
  reemplaza — para un servicio anterior al 14-05-2026 esa ES la norma
  aplicable. Se **completa** con la regla de fecha. `citation_verifier` deja de
  avisar cuando el documento ya nombra la sucesora
  (`_norma_sucesora_ya_nombrada`).

### Resultado sobre el mismo lote de 117

| Hallazgo | Antes | Después |
|---|---|---|
| `CUPS_INEXISTENTE` (ALTA) | 7 | **0** |
| `CODIGO_NO_ES_CUPS` (ALTA) | 5 | **0** |
| `NORMA_INEXISTENTE` (ALTA) | 2 | **0** |
| `NORMA_DEROGADA` (MEDIA) | 21 | **2** |
| Preposición comida | 11 | **0** |

Pruebas nuevas: `test_cups_inventado_no_sale_en_el_dictamen.py` (17),
`test_dmbug_no_dice_vigente_lo_vencido.py` (8),
`test_el_dictamen_no_amenaza_al_pagador.py` (13),
`test_normas_reales_que_faltaban.py` (14),
`test_el_de_que_se_come_el_modelo.py` (11),
`test_norma_derogada_dice_desde_cuando.py` (14).

## Sesión 24-ago-2026 — `organizar_objeciones_adres.py`: cuadre contra el reporte del ADRES

### El defecto que corrige
El detalle del ADRES cuenta la misma plata varias veces, y la conversión la
sumaba tal cual: el paquete 31068 salía en **$1.032.239.679** contra los
**$646.908.552** que el ADRES reporta glosados. Cargado a DGH habría objetado
hasta tres veces el mismo dinero.

Dos fuentes de repetición, ambas del archivo del ADRES:
- Filas de causal de reclamación (2102, 2103…) con el valor **completo** de la
  reclamación, además del detalle por servicio.
- El mismo servicio (mismo código, cantidad y valores) repetido por cada causal.

### `--reporte-reclamaciones`
Lee el `ReporteReclamPAQUETE_*.xlsx` (encabezado en la 2ª fila: encima va la de
totales) y deja cada factura sumando **exactamente** su `Valor Glosado`:
1. `conciliar_factura` quita las filas que repiten el total de la reclamación.
2. Quita las repeticiones, mayor primero, **sin bajarse del valor reportado**.
3. `cuadrar_con_reporte` corre **al final**, sobre los valores ya topados por el
   guardián de DGH, y reparte el residuo desde el renglón mayor hacia abajo sin
   dejar valores negativos. También reescribe el `$<valor>` del `CRDOBSERV`.

Resultado 31068: **324/324 facturas cuadradas**, $646.908.553 (Δ $1 por redondeo
a pesos enteros), 169 renglones quitados, 65 facturas ajustadas.

### `--completar-servicios`
Ningún `SLNSERPRO` queda vacío: se usa el candidato del cruce y, si no hay,
`servicio_principal` (el servicio de más peso de la factura en DGH). No es
homologación — cada fila así queda en `REVISAR` con `CODIGO DE SERVICIO
ASIGNADO` y su procedencia. En el 31068: 1.856 vacíos → **0**, con 1.768 filas
marcadas.

### Otros
- `_hoja_con` acepta `max_filas` para encabezados que no están en la 1ª fila.
- Motivos nuevos en REVISAR: `REV_REPITE_TOTAL`, `REV_DUPLICADO`,
  `REV_AJUSTE_REPORTE`, `REV_FACTURA_SIN_REPORTE`, `REV_SERVICIO_ASIGNADO`.
- El resumen del CLI imprime el cuadre contra el reporte y las facturas que no
  cuadren.

### Pruebas
16 nuevas (65 en total en el archivo): que se quite el renglón que repite el
total, que las repeticiones se quiten de mayor a menor, que **nunca se baje del
valor reportado**, que el cuadre mande sobre el tope de DGH, que el ajuste se
reparta si no cabe en un renglón, que ningún valor quede negativo, y que el
lector tolere el encabezado en la 2ª fila.


## Sesión 21-ago-2026 — `organizar_objeciones_adres.py`: glosas del ADRES → OBJECIONES de DGH

Bot nuevo (`tools/organizar_objeciones_adres.py` + `OBJECIONES_ADRES.cmd` +
`README_organizar_objeciones_adres.md`) que convierte el Excel de glosas del
ADRES al layout de 16 columnas que recibe Dinámica Gerencial.

### Homologación del código de servicio (`SLNSERPRO`)
Seis pasos, siempre dentro de la misma factura, parando en el primero que
acierta: código directo (igualando ceros de relleno), SOAT→CUPS con el
Homologador Gold Standard, descripción igual, descripción por prefijo, valor
exacto + ≥50 % de palabras en común, y similitud ≥0,85. Lo que no se resuelve
sale con la casilla **vacía** y con su mejor candidato listado en `REVISAR` —
nunca se escribe un código deducido.

En el paquete 31068: 2.763 de 3.262 renglones con servicio (84,7 %).

### Reglas del formato
- `CDCONSEC` y `GENUSUARIO4` como TEXTO, `CROCLAOBJ=0`, `GENUSUARIO4=999`.
- `CRNCXC` en formato largo (`HUS311371` → `HUS0000311371`).
- `CROTIPOBJ` por factura: administrativas `0`, pertinencia `1`, mezcla `2`.
- **Guardián de valores** (el mismo de `cruces_dgh.generar_objeciones`): la
  objeción no supera el valor del servicio en DGH ni el saldo de la factura.
- **Lotes de 300 facturas** (tope de DGH), sin partir ninguna factura.

### Detalles que costaron
- El libro del ADRES trae una tabla dinámica con las mismas columnas pero los
  valores sumados (`Suma de Valor Glosado`); detectar la hoja de glosas por dos
  columnas dejaba todas las objeciones en cero. Ahora se exigen cuatro.
- El texto de la causal viene repetido detrás de su código en la misma celda;
  se corta en la última aparición de `<código>-`.
- `CRNCONOBJ`: el ADRES usa códigos numéricos de 4 dígitos y DGH los de 6 del
  Manual Único, y **no existe tabla oficial que los equipare**. Se escribe el
  del ADRES tal cual y se entrega la hoja `CODIGOS` + `--mapa-codigos` para que
  el auditor defina la equivalencia.

### Pruebas
`tests/test_tools/test_organizar_objeciones_adres.py` — 49 pruebas, incluida
una de punta a punta que arma los tres libros de entrada y verifica el archivo
de salida celda por celda.

## Sesión 20-ago-2026 (noche) — Rediseño de la aplicación web del ICFES

De cuatro pantallas planas a un panel con el plan de estudio adentro.

### Funcionalidad nueva
- **El plan de estudio ahora vive en la aplicación**: Inicio abre en «qué te
  toca hoy» con los bloques del día y un botón para empezar cada uno; la
  pantalla **Plan** muestra las cuatro fases y el detalle de cualquier semana.
- **Estudiar** (pantalla nueva): repaso del día, cuaderno de errores, las
  competencias más flojas con botón para practicarlas, y práctica libre con
  filtros de área, competencia, dificultad y procedencia.
- **Progreso**: proyección al día del examen, línea del año, una mini gráfica
  por área, competencias ordenadas, causas de error con su remedio, calendario
  de constancia y preguntas reincidentes.
- **Durante las preguntas**: cronómetro con el ritmo real del examen y semáforo
  de ritmo, atajos de teclado (A-D y Enter), marcar preguntas para revisar y
  lecturas largas en serif.
- Barra lateral en pantallas grandes; barra inferior en celular.

### Una sola fuente de verdad
- La política del plan (fases, mezclas, piso por área, minutos por bloque) y las
  escalas de puntaje se **exportan** desde `icfes/plan.py` y `icfes/puntaje.py`
  en vez de reescribirse en JavaScript.
- **`tests/test_icfes/test_nucleo_web.py`** extrae el núcleo de cálculo de la
  plantilla, lo corre con node y lo compara contra Python: metas por área,
  reparto de horas, puntaje, repaso espaciado y el plan completo **bloque por
  bloque** en tres escenarios. Se salta si node no está instalado.

### Color y accesibilidad
- Paleta de gráficas validada con el script de la guía de visualización: rampa
  secuencial monótona en claro y oscuro, y contraste ≥ 3:1 en las dos
  superficies.
- La primera versión coloreaba cada barra por estado; el validador la rechazó
  (verde y rojo se confunden para daltonismo, ΔE 4,1). Se corrigió por diseño:
  una sola serie, un solo tono, y el estado en una etiqueta con texto.
- Tres estados de tema (claro, oscuro por sistema, oscuro elegido) con una
  prueba que verifica que ningún color viva solo dentro de un bloque de tema.

### Correcciones encontradas probando en navegador
- Dos simulacros el mismo día se superponían en la gráfica de línea y sus zonas
  de hover se tapaban. Ahora la serie deja un punto por día (el último) y el
  ancho de la zona sensible se calcula desde la separación real entre puntos.
- El calendario de constancia solo miraba hacia atrás desde hoy: con avance
  importado decía «199 días con estudio» y salía vacío.
- En práctica el cronómetro estaba congelado y el semáforo de ritmo siempre en
  verde.

### Pruebas
266 en total (27 nuevas). `ruff check` y `ruff format` limpios sobre 1.229
archivos. Recorrido completo verificado en Chromium: escritorio y celular, tema
claro y oscuro, sin errores de JavaScript y sin desbordamiento horizontal.

## Sesión 20-ago-2026 (cierre) — Bot de doble clic del ICFES y guías corregidas

**Falla del primer uso real:** los comandos de la guía se corrieron desde
`C:\Users\cartera` y Python respondió `No module named icfes`. `python -m icfes`
requiere que la consola esté dentro de la carpeta del repositorio, y ninguna de
las tres guías lo decía.

### Cambios
- **`tools/ICFES.cmd`** (nuevo): bot de doble clic con menú completo — hoy,
  practicar, repasar, simulacro, progreso, plan, configurar y exportar la app.
  Hace `cd /d "%~dp0.."` antes de llamar a Python, así que el error no puede
  ocurrir; y verifica que Python esté instalado antes de intentar nada.
- **`docs/GUIA_SISTEMA_ICFES.md`**, **`docs/ESTRATEGIA_ICFES_400.md`** y
  **`README.md`**: el doble clic va primero, el `cd` aparece como paso cero y se
  explica qué significa `No module named icfes`.

### Pruebas (`tests/test_icfes/test_bots_windows.py`, 12 nuevas)
- Los bots del ICFES se paran en la carpeta del repositorio y avisan si falta
  Python.
- El menú no llama a ningún subcomando que no exista en el CLI (se valida
  contra el parser real).
- Los bots no traen credenciales.
- **Todos los `.cmd` del repositorio conservan finales de línea CRLF.** Esta
  regla estaba en `.gitattributes` y en CLAUDE.md pero no tenía prueba; con LF
  la ventana se cierra en Windows sin ejecutar nada.

Total del módulo: 251 pruebas.

## Sesión 20-ago-2026 — Sistema de preparación para el ICFES Saber 11 (`icfes/`)

Módulo **independiente** del Motor de Glosas: no importa nada de `app/` ni de
`tools/`, y solo usa la librería estándar de Python 3.11, así que la carpeta
`icfes/` se puede copiar a cualquier computador y funciona.

### Qué trae
- **`icfes/dominio.py`** — el examen modelado con datos oficiales: 254 preguntas
  calificables (41/50/50/58/55), 24 de pilotaje, pesos 3-3-3-3-1, dos sesiones
  de 4 h 30, y las 17 competencias de las cinco áreas.
- **`icfes/puntaje.py`** — puntaje global 0-500 con la fórmula oficial
  (`(3·LC+3·MAT+3·SOC+3·CN+1·ING)/13 × 5`); estimación de área 0-100 con curva
  declarada y editable (`CURVA_PUNTAJE`), siempre rotulada como estimación;
  reparto de una meta global en metas por área; corrección por azar.
- **`icfes/banco/`** — 110 preguntas de práctica en JSON (una por área), todas
  con explicación y con el distractor principal identificado. Cubre las 17
  competencias. Textos de Lectura Crítica en dominio público.
- **`icfes/plan.py`** — plan de 50 semanas en cuatro fases, con reparto de horas
  por peso oficial × brecha, piso del 8 % por área, día de descanso semanal,
  última semana aliviada y 11 simulacros completos.
- **`icfes/repaso.py`** — SM-2 adaptado; nunca programa un repaso posterior al
  examen; deduce la calidad del repaso de acierto, tiempo y causa del error.
- **`icfes/simulacro.py`** — simulacros con la estructura y los segundos por
  pregunta reales; a escala cuando el banco no alcanza, avisándolo.
- **`icfes/progreso.py`** — dominio ponderado por recencia, cuaderno de errores
  por causa con su remedio, racha y proyección por mínimos cuadrados que declara
  cuándo no es confiable.
- **`icfes/almacen.py`** — SQLite local (`~/.icfes/progreso.db`).
- **`icfes/cli.py`** — `python -m icfes iniciar|hoy|plan|practicar|simulacro|
  repaso|progreso|banco|exportar-web`.
- **`icfes/exportar_web.py`** + **`plantilla_web.html`** — aplicación web de un
  solo archivo, sin red, adaptable a celular, con tema claro/oscuro y avance en
  `localStorage`.
- **`tools/ICFES_APP.cmd`** — bot de doble clic para Windows (CRLF).

### Correcciones hechas durante el desarrollo
- **Simulacro**: reconstruía las respuestas desde la base de datos, así que una
  pregunta acertada en una práctica del mismo día contaba como acertada en el
  simulacro. La ronda ahora devuelve las respuestas reales, traducidas del orden
  barajado al orden original de la pregunta.
- **Exportación web**: la plantilla dejaba su objeto por defecto pegado al JSON
  inyectado (`const DATOS = {…}{…};`) y la página no cargaba. Se detectó abriendo
  la app en Chromium. Corregido con marcas de apertura/cierre y cubierto por
  prueba.
- **Banco**: la primera versión concentraba el 65 % de las respuestas correctas
  en la letra B. Como las opciones se barajan en cada práctica, el validador
  ahora exige que ninguna explicación nombre letras y verifica el reparto.

### Pruebas
239 pruebas en `tests/test_icfes/`; `ruff check` y `ruff format` limpios.
Recorrido completo de la app web verificado en Chromium (práctica, explicación,
cronómetro, resultado, progreso, persistencia tras recargar) sin errores de
JavaScript.

### Documentación
`docs/GUIA_SISTEMA_ICFES.md` y `docs/ESTRATEGIA_ICFES_400.md`.

## Sesión 10-jul-2026 — Suite Cartera HUS: herramienta multifuncional (GUI + CLI)

Integra en `tools/suite_cartera_hus/` la Suite de Cartera/Auditoría (menú
único de radicación, glosas y cruces masivos: reemplaza Power Query +
BUSCARV) con correcciones de fondo, endurecimiento y pruebas.

### Correcciones (verificadas con pruebas)
- **`a_numero`**: `'50.000'` se leía como `50` y no `50000` — corrompía
  TODOS los importes (glosado/servicio/saldo/copago y el guardián de
  valores). Ahora resuelve miles/decimales en formato colombiano, UE y US.
- **`generar_objeciones`**: `KeyError` si el Excel elegido no traía
  `valor_servicio/saldo/copago`; ahora da un error claro o tolera la falta.
- **`consolidar`**: renglones sin factura (celda vacía y sin factura en el
  nombre) se perdían en silencio en el `groupby`; ahora sobreviven visibles.
- **`consolidar`**: si no hay columna propia de código de servicio ya no se
  confunde con la de glosa (evita agrupar/sumar por la clave equivocada);
  además depura renglones byte-idénticos (duplicados de exportación).
- **`extraer_factura`**: reconoce facturas numéricas pegadas a `_` y da
  prioridad al formato HUS aunque una fecha aparezca antes en el nombre.
- **`leer_tabla`**: acepta listas de una sola columna (facturas ya
  objetadas) y CSV en latin-1 (Windows), que antes reventaban.
- **`extraer_zip_recursivo`**: los ZIP anidados ya no se pisan entre sí, y
  una entrada insegura (`../`) se omite sin abortar todo el ZIP.

### Seguridad
- Las contraseñas de los portales salen de `entidades.json` a un archivo
  **local no versionado** (`entidades.credenciales.json`, en `.gitignore`).
  La Suite las vuelve a unir en memoria al abrir. Incluye
  `herramientas/separar_credenciales.py` y una plantilla `.example`.

### Nuevo
- **`suite_cli.py`**: la misma Suite por línea de comandos (`entidades`,
  `organizar`, `consolidar`, `objeciones`, `evidencias`, `todo`) para
  automatizar sin ventana.
- **`tests/test_tools/test_suite_cartera_hus.py`**: 40 pruebas del núcleo
  (las que requieren pandas se saltan si no está, como el resto de tools).

## Sesión 1–2-jul-2026 — El expediente: contratos + soportes + precedentes

Diagnóstico que disparó la sesión (del usuario): *"la IA se rehúsa a
refutar... es como pegar el concepto en una IA normal"*. Causa raíz
confirmada: el motor argumentaba **a ciegas** — tres conexiones de datos
existían como código pero estaban desenchufadas de la generación del
dictamen. Esta sesión las enchufó (rondas 23–25).

### Fase 1 — Contratos (ronda 23)
- `get_contrato` ahora lee la BD (`ContratoRecord` + `ClausulaContrato`),
  no solo el catálogo estático: fin del falso "SIN CONTRATO PACTADO"
  cuando sí hay contrato cargado.
- Emparejamiento flexible de EPS ("AURORA" encuentra "SEGUROS DE VIDA
  AURORA S.A.").
- **26 cláusulas LITERALES de 11 pagadores reales** cargables con
  `scripts/seed_clausulas_contrato.py` (idempotente): AURORA (8),
  COMPENSAR, COOSALUD, SUMIMEDICAL, SALUD MÍA (3), POSITIVA (2), PPL (2),
  FAMISANAR 2026, DISPENSARIO MÉDICO/DMBUG (3), POLICÍA oncología (2),
  FOMAG (2 — incl. Circular 004/2025: sin autorización previa a docentes).
  Tarifas verificadas contra los Excel (SOAT−3/10/15/20%, UVB−5/8%,
  SMDLV−20%).
- Correcciones de catálogo: FOMAG a SOAT SMDLV −20% (Acta 012), POLICÍA
  oncología a UVB−8% + institucionales (Anexo 2 de la minuta), PRECIMED
  eliminado (era contrato de suministro con PRECIMEC SAS, no un pagador).

### Fase 2 — Soportes (ronda 24)
- **Tope de OCR 2000 → 12000 chars** en el caso simple (la IA por fin ve
  la HC adjunta); tunable por env (`GLOSA_SOPORTES_MAX_CHARS_*`).
- **Multimodal automático** (`GLOSA_MULTIMODAL_AUTO=1`): los casos que ya
  escalan a Claude mandan los PDFs nativos completos; los simples siguen
  en Groq con texto (no es "siempre Claude").
- **Gate interactivo de expediente**: el detector determinista avisa en el
  prompt qué soportes faltan y prohíbe inventar evidencia; fallback
  sin-soportes reescrito de "el registro clínico respalda la atención"
  (invitación a alucinar) a reglas anti-invención siempre-verdaderas.
- **Auditor Forense conectado al dictamen** (opt-in,
  `GLOSA_AUDITOR_FORENSE_PREPASS=1`): pre-pass que lee los PDFs y antepone
  un mapa de folios (folio + fecha + hallazgo + faltantes) al contexto.
- Review adversarial del propio diff cazó y corrigió 6 bugs antes de
  mergear (el peor: Opus degradándose a Sonnet en casos ≥$10M por la vía
  multimodal; backstop nuevo en el validador contra fuga del andamiaje
  del prompt al dictamen).

### Fase 3 — RAG/banco (ronda 25)
- **Few-shots por SIMILITUD BM25** (`GLOSA_FEWSHOT_BM25=1`): cuando el
  match exacto (eps+código) no llena los ejemplos, se completa con el
  precedente GANADO más parecido al texto de la glosa (RAGService, antes
  desconectado de la generación). Sin tokens extra.
- Filtro de contrato ajeno sobre los precedentes + instrucción anti-copia
  reforzada (estilo sí, datos del otro expediente no).

Suite: **4069 tests verdes**. Todo reversible por env var sin redeploy.

---

## Sesión 30-jun-2026 — De "a ciegas" a "medido"

Resultado medible de la sesión, con el **tablero de calidad** (0–10) sobre
los 4 casos difíciles reales:

| Caso | Antes | Después |
|---|---|---|
| MEDIMÁS da Vinci $273M | 0.5 | **10** |
| ECOOPSOS coclear $389M | 4.5 | **10** |
| SALUD TOTAL TMS $98M | 5.0 | **10** |
| Hemofilia + sanción $156M | 0.0 | 6 → escala a Claude (subiendo) |
| **Promedio** | **2.5/10** | **~9/10** |

El cambio de fondo: dejamos de parchear a ciegas. Ahora cada cambio se
**mide** contra una rúbrica experta y el que **regresa** se detecta solo.

---

### Operación / producción (incidentes resueltos)
- **Cloudflare Error 1033** (app caída): causa raíz `net.ipv4.ip_forward=0`
  → NAT de Docker rota → los contenedores no salían a internet y el túnel
  no conectaba. Fix: `ip_forward=1` + reinicio de Docker (+ persistencia en
  `/etc/sysctl.d/`).
- **502 Bad Gateway**: contenedor `motor` con referencia stale tras un
  `up --build`. Fix: `docker compose down && up -d`.

### Limpieza de imports (PR #152, mergeado)
- Eliminados **~100 lazy imports redundantes** en `glosas_stats.py` y
  `sistema.py` (símbolos ya disponibles a nivel de módulo).
- Agregado `app/utils/__init__.py` faltante.

### Mejora #3 — Salida estructurada incremental (flag OFF por defecto)
- Flag `GLOSA_CAMPOS_ESTRUCTURADOS` (config + docker-compose + .env.example).
- La IA confirma 6 campos críticos (EPS, servicio, contrato, cláusulas,
  sanción, sub-conceptos) en un bloque JSON que el motor cruza contra los
  valores **deterministas** (verdad = determinista) y registra divergencias.
- Parser tolerante + validación + degradación elegante + tests (31).
- Runbook de activación: `docs/RUNBOOK_CAMPOS_ESTRUCTURADOS.md`.

### Ronda 21 — Auditoría del dictamen MEDIMÁS da Vinci (9 fixes)
- **#1 (crítico)** Contrato negado en el cuerpo ("al no existir contrato
  pactado") pese a que la glosa lo cita → regex ampliado a la forma verbal.
- **#2 (crítico)** Tarifa: ya no afirma "SOAT pleno / sin contrato" cuando
  la glosa cita un contrato; defiende dentro del contrato (Pacta Sunt S.).
- **#5** Pertinencia: rebate la GPC citada con T-121/2015 + evidencia 1A.
- **#6** Rebate por nombre las normas que cita la EPS (+ regex de extracción
  que ahora captura "Res. 0112/2012", "Decreto 4747/2007 Art. 20").
- **#8** Banner + penalización cuando se evade una cláusula citada.
- **#9** Vocabulario de cobertura (evento adverso, liquidación).
- **#10** Defensa de liquidación anclada (Auto 116/2024).
- **#11** Recorte de coda procesal unida por conjunción.
- **#12** "Art. 177 Ley 100" pelado en debate tarifario → fundamento correcto.

### Defensa clínica (PR #151, mergeado + integrado)
- Banco de evidencia nivel 1A (da Vinci, coclear, TMS, hemofilia, etc.) que
  nunca se había integrado a producción. Ahora se inyecta al prompt y se
  audita la literatura citada.

### Ronda 22 — Defectos del tablero (capa de generación)
- Reglas de prompt: sanción → atacar la legalidad (NO "Pacta Sunt Servanda"
  ante una multa); prohibido tono amenazante; prohibido el falso "silencio
  positivo"; prohibido inventar el texto de cláusulas/normas; no confundir
  normas por tema (Ley 1388/2010 es de cáncer, no auditiva).
- Red de seguridad: `_corregir_norma_mal_aplicada` (Ley 1388→1618).

### Tablero de calidad (lo nuevo de fondo)
- `tests/benchmark/scorer.py`: rúbrica experta determinista (0–10, sin LLM).
- `tools/scoreboard.py`: mide el texto guardado + **memoria** (historial) +
  detección de **regresión** + modo `--rescore-live`.
- `tools/scoreboard_live.py`: corre las 4 glosas por el **motor real** y las
  puntúa (mide el efecto real de cada cambio). Progreso visible + timeout.
- `docs/EJEMPLOS_DICTAMENES_ESPERADOS.md`: 4 casos con el dictamen esperado
  y checklist de criterios.
- Regla del proyecto: la IA es BUENA solo si **los 4 casos sacan ≥ 7**.

### Routing
- Hemofilia con inhibidores ("factor VII / eptacog") ahora escala a Claude
  (palabra-clave + valor), no se queda en Groq.

---

_Total sesión: 18 commits en la rama + PR #151 y #152 mergeados._
