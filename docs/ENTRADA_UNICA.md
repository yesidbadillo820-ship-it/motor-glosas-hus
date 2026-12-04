# La entrada única y el buzón (06-11-2026)

Yesid, 06-11-2026: «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL BUZÓN
ME ENTREGA LOS PROBLEMAS. YO DECIDO QUÉ REQUIERE AUTORIZACIÓN Y QUÉ MEJORA
IMPLEMENTAR.»

## Qué es

Una pantalla de la página nueva, **«Subir Excel»** (`#/entrada`, en «1 · Recibir» del menú; antes en «Más herramientas»), donde se sube el
libro **GLOSAS_Y_DEVOLUCIONES** que manda Cartera. El motor lo revisa solo y
entrega:

- qué encontró, **una fila por causa raíz**: las 50 FA1305 «no habilitado» de una
  factura son un solo caso;
- por entidad: cuántas facturas y glosas hay, cuánto valen, qué se vence y por
  dónde se contesta (el canal y el robot que le corresponde);
- cómo va cada entidad, contado en el motor al abrir el proceso: sin importar,
  sin analizar, NO LISTO, LISTO, radicadas… (01-12-2026, ver abajo);
- lo que espera una autorización: cargar a la bandeja y responder a cada
  entidad;
- el reporte en Excel, con cada caso, su hoja y su fila;
- el historial del proceso: quién subió qué, qué se hizo y quién autorizó.

Los problemas quedan en el **«Buzón»** (`#/buzon`, en «1 · Recibir», para la coordinación), el mismo
buzón de sugerencias que ya existía. Ahí cada incidencia dice quién la arregla:

| Categoría | Qué quiere decir |
|---|---|
| El archivo | El dato vino mal en el libro: lo corrige Cartera. |
| Una persona | Alguien decide o completa: contestar, defender o aceptar, llenar la ficha. |
| El motor (código) | Hay que cambiar el motor: se puede volver **tarea de mejora**. |

Los avisos de plazo no van al buzón (P-177; Yesid, 10-11-2026: «dale, saque los avisos de
plazo del Buzón»). Son las reglas VENCIDA, VENCE_HOY y POR_VENCER, marcadas con
`al_buzon=False` en `entrada_unica.REGLAS`.
- El resultado y el reporte los siguen contando (hoja CASOS).
- Sus tarjetas llevan a Vencimientos.
- Lo que estaba abierto se cierra al arrancar el motor, con su nota
  (`procesos_entrada.retirar_del_buzon_lo_que_no_va`).

El seguimiento va solo:

- lo resuelto que vuelve a aparecer se reabre;
- lo resuelto que un proceso posterior, con las mismas entidades, ya no
  encuentra, queda **verificado**;
- lo descartado se queda descartado, y un renglón del seguimiento dice cuántas
  veces ha vuelto a salir y en qué proceso fue la última (10-11-2026).

Cada cambio de estado queda en el seguimiento con quién lo hizo y la hora de
Bogotá, también «En revisión», que no lleva nota. La pantalla vieja de
«Sugerencias» (Administración) trabaja la misma fila: su nota se suma al
seguimiento y ya no lo reemplaza (10-11-2026).

## Qué NO hace

Es a propósito (G-47):

- **No carga a la bandeja.** «Importar a la bandeja» es una autorización: usa la
  importación de recepción de siempre, que pone a la IA a responder (cuesta plata)
  y les manda a los gestores su Excel por correo. Queda anotado quién la
  autorizó.
- **No envía nada por su cuenta.** La pantalla dice qué robot le toca a cada
  entidad. Para MUTUAL SER, el robot se lanza desde el mismo proceso (ver abajo):
  la revisión previa solo lee el portal, y el envío es de una factura a la vez,
  con la casilla «Autorizo» marcada por una persona. Las demás entidades se
  envían desde la tarjeta de su robot, en «Automatización».
- **No cambia ninguna cifra.** Si algo no cuadra, lo dice.
- **No revisa todavía las devoluciones** (hoja DEVOLUCIONES y sus conceptos DE):
  las cuenta y lo dice.

## Las reglas

Todas son deterministas, sin IA. Están en `app/services/entrada_unica.py`.

| Regla | Quién la arregla | Qué mira |
|---|---|---|
| VENCIDA, VENCE_HOY, POR_VENCER | Una persona | La columna VENCE, contra hoy y el umbral crítico (PN-24). Lo ya trabajado en el motor no sale. |
| VENCE_FUERA_DE_REGLA | El archivo | Las filas cuyo VENCE no sigue la cuenta del resto de su hoja (10 filas o más, y la cuenta común en el 80 %). |
| SIN_CONCEPTOS_DGH, VALOR_NO_CUADRA, CONCEPTOS_SIN_LISTA | El archivo o una persona | La lista de Cartera contra los conceptos de DGH, por factura y consecutivo. |
| GLOSA_TOTAL, OBJETADO_MAYOR | Una persona / el archivo | La suma de los conceptos contra el valor de la factura. |
| CAUSAL_NO_CONCUERDA | Una persona | La causal y la observación no dicen lo mismo (la FA1305 con «no habilitado», la HUS0000513550). |
| CODIGO_FUERA_DE_CATALOGO, SIN_CODIGO, VALOR_CERO, OID_REPETIDO, FILA_INCOMPLETA | El archivo | Lo que viene mal concepto por concepto. |
| SIN_CANAL | Una persona | La ficha de entidades no dice por dónde se contesta. |
| FICHA_AMBIGUA | El motor | La búsqueda de la ficha empata entre varias filas. El canal queda por confirmar y no se adivina. |

Lo que se aprendió de los dos libros reales (20-10 y 26-10) está en el
encabezado del archivo. Por ejemplo: la columna `ValorObjecion` de DGH viene en
0, así que no sirve para cuadrar.

## MUTUAL SER, factura por factura (entrega 2, 06-11-2026)

Lo pidió Yesid el 06-11-2026, para la tarjeta de MUTUAL: «Cargar archivos.
Seleccionar facturas. Ejecutar la revisión previa. Identificar glosas bloqueadas.
Identificar glosas que sí pueden responderse. Identificar códigos sin texto.
Comparar con DGH. Preparar respuestas. Solicitar autorización. Ejecutar el envío
autorizado. Guardar evidencia. Generar reporte final».

**En la pantalla del proceso**, debajo de «Por entidad», cada factura de MUTUAL del
libro tiene una fila. Cada fila trae:
- las glosas de la lista y los conceptos de DGH;
- el valor y el vence;
- **su estado en el portal**;
- qué pasa;
- el botón «Enviar…».

| Acción | Qué hace | Autorización |
|---|---|---|
| **Revisión previa de las escogidas** (hasta 30) | El robot abre cada factura en Zona Ser y la lee sin llenar ni enviar nada: qué glosas se pueden contestar, cuáles bloquea el portal y con qué aviso, qué códigos no tienen texto y si DGH cuadra en valor. Sin el Excel de los textos, usa el libro del proceso (`--proceso`). | No hace falta: no escribe nada. |
| **Enviar…** (una factura) | El robot llena cada glosa con el texto de su código, sube el PDF de soporte, elige el código (RE9901) y envía. Guarda la foto del aviso del portal en PNG y PDF, y sube el PDF al motor. | La casilla «Autorizo el envío de la HUS… a MUTUAL SER». Queda en el historial con el usuario, la fecha y la hora. «Enviar sin Nota de Ajuste» es otra casilla, solo de esa factura (P-174). |

**Los 9 estados** (`app/services/envios_factura.py`):

| Estado | Cuándo |
|---|---|
| En revisión | La revisión previa está en cola o corriendo; o ya terminó y faltan los textos. |
| Pendiente de autorización | Revisada y lista, o el portal pide la nota de ajuste: falta que una persona decida. |
| En ejecución | El envío autorizado está en cola o corriendo. |
| Preparada | Llena en el portal, sin enviar. |
| Enviada | El robot vio el aviso «Respuesta de glosa enviada» y guardó su foto. |
| Enviada parcialmente | Igual, pero quedaron glosas sin contestar porque el portal no las deja llenar. |
| Bloqueada por el portal | El portal no deja llenar ninguna glosa, o el cortafuegos bloqueó al robot. |
| Error | El robot falló, o los datos no permiten contestarla con seguridad. Va al buzón. |
| Pendiente de comprobación | Se pulsó ENVIAR y no salió el aviso, la factura ya no está pendiente en el portal, o el robot se cayó a mitad del envío: hay que mirarla en Zona Ser. |

**Enviada solo con evidencia (G-48):**
- si al motor le llega «enviada» sin la foto del aviso, la anota como pendiente
  de comprobación;
- una revisión posterior que ya no encuentra la factura pendiente en el portal no
  le quita el «enviada» que tenía con su prueba.

**Cómo le llega al motor lo que hizo el robot:**
- **Al encolar:** la cola marca cada factura En revisión o En ejecución. Si es un
  envío, anota quién lo autorizó y cuándo.
- **Al terminar:** el robot le dice al motor cómo quedó cada factura
  (`POST /entrada-unica/agente/resultados`, con la llave del agente). Además deja
  la línea `RESULTADO_BOT {…}` en el registro, y el motor la lee si la llamada no
  llegó.
- **Si el trabajo termina sin decir nada, o se cancela:**
  - lo que se estaba enviando queda pendiente de comprobación, salvo que se haya
    cancelado cuando seguía en la cola: ahí el robot nunca empezó, y la factura
    vuelve a como estaba;
  - lo que se estaba revisando vuelve a como estaba;
  - lo que se cayó queda en Error y va al buzón como corrección de código.
- **Lo mismo vale si el robot se lanza desde la tarjeta de Bots**, sin proceso.

**El buzón, por factura** (`buzon.registrar_por_factura`): el robot mira unas
pocas facturas por corrida, así que sus incidencias se llevan así:
- no se reemplazan: lo nuevo de una factura se suma a lo que ya había;
- una regla que se miró en una factura y ya no lo encontró le quita el caso;
- una incidencia que se queda sin casos queda verificada;
- una regla que no se miró en esa factura no prueba nada. Por ejemplo, la
  revisión previa no pulsa ENVIAR, así que no dice si el portal sigue pidiendo la
  nota de ajuste.

**Las reglas del robot:**

| Regla | Quién la arregla |
|---|---|
| GLOSAS_BLOQUEADAS, CODIGOS_SIN_TEXTO, PIDE_NOTA_DE_AJUSTE, SIN_CONFIRMACION_DEL_PORTAL, FACTURA_NO_ENCONTRADA, PORTAL_BLOQUEA_AL_ROBOT, CHROME_FUERA_DE_LA_LISTA, SIN_PDF_DE_SOPORTE, ENVIO_NO_SE_HABILITA | Una persona |
| DGH_DISTINTO_DEL_PORTAL, EXCEL_NO_SIRVE_PARA_LA_FACTURA | El archivo |
| ERROR_DEL_ROBOT | El motor (código) |

**DGH contra el portal se compara por valor**, código por código. El número de
renglones no cuenta como diferencia: con la HUS554729 (06-11), el portal traía 49
glosas y DGH 67 renglones por el mismo $7.883.928. *(Lo propuso Claude a partir de
ese caso. Qué hacer cuando no cuadra en valor sigue siendo decisión de Yesid:
pendiente de la sección 7 del registro.)*

**El libro y la evidencia se guardan en el motor**, en `data/entrada_unica/`, fuera
de git:
- el libro, los últimos 50, para que el robot lo baje;
- el PDF del aviso de cada envío, que se baja desde la fila de la factura.

**El reporte en Excel** del proceso gana la hoja ENVIOS, con el estado de cada
factura, su evidencia y quién autorizó.

**Lo que se sugiere y se puede cambiar en la ventana:**
- la carpeta de los PDF de soporte, `D:\USUARIO CARTERA\Downloads`, que es la que
  se usó el 06-11 con la HUS554729;
- el código RE9901;
- el Chrome del robot en `http://127.0.0.1:9222`.

La pantalla recuerda en el equipo la última ruta del Excel de los textos y de la
carpeta.

## Cómo va cada entidad y el Excel de lo enviado (01-12-2026)

Yesid pegó ese día una propuesta: «subir un Excel organizado por EPS y que el
sistema agrupe, arme el plan de trabajo […] y guarde el registro de qué se envió,
cómo y cuándo». Se le mostró que casi todo ya estaba en el motor, y se le dijo qué
faltaba. Contestó: «dale, arranque con la 1 y la 2».

### 1. «Cómo va cada entidad, hoy»

Va debajo de la tabla «Por entidad: qué hay y qué sigue» de cada proceso. El motor
cuenta, al abrir el proceso, en qué va cada glosa del libro. Lo saca de la base, no
de lo que se guardó al subir el libro (`GET /entrada-unica/procesos/{id}/avance`,
`app/services/avance_del_libro.py`).

| Grupo | Qué quiere decir |
|---|---|
| Sin importar | La glosa está en el libro, pero no en el motor: falta «Importar a la bandeja». |
| Sin analizar | Está en el motor, sin escrito. El letrero de «pendiente de análisis» o «requiere soportes» no cuenta como escrito. |
| Sin calificar | Tiene escrito, propio, de sus conceptos o de una versión guardada, pero no tiene LISTO ni NO LISTO. |
| NO LISTO / LISTO | El veredicto guardado, como lo cuentan Inicio y la Bandeja. |
| Respondidas | Alguien la marcó respondida y falta radicarla. |
| Radicadas | Ya se radicó ante la entidad: con «Marcar radicada», el correo, el FTP o el robot del portal. También las facturas que el robot de MUTUAL SER envió completas desde «Subir Excel». |
| Cerradas | Aceptadas, levantadas, conciliadas, archivadas o anuladas. La RATIFICADA no va aquí: todavía falta radicar su respuesta. |

- La glosa del libro se busca por su factura y su consecutivo de DGH, la misma llave
  de «Importar recepción». Si tiene varias en la base, cuenta la más adelantada. Una
  copia cerrada no tapa otra que sigue abierta, y las duplicadas ocultas no cuentan.
- Cada entidad tiene su botón «Bandeja», que abre la Bandeja con solo esa entidad.
  Los números de LISTO y NO LISTO abren esa pestaña. La Bandeja muestra todas las
  glosas de la entidad, no solo las del libro, y la pantalla lo advierte.
- Un grupo sin ninguna glosa en el libro no ocupa columna, y la pantalla dice cuáles
  son.
- No cambia ninguna glosa.
- El proceso guarda sus glosas una por una (`glosas_del_libro`). Los procesos de
  antes del 01-12-2026 no las tenían: se leen una vez del libro guardado y quedan en
  el proceso. Si el libro ya no está (se guardan los últimos 50), la pantalla lo dice
  y pide subirlo otra vez.

### 2. El Excel de lo enviado

Es el botón **«Control de envíos»**, arriba, junto a «Ver el buzón», para la
coordinación (`GET /entrada-unica/control-de-envios.xlsx`,
`app/services/control_de_envios.py`). Junta en un solo libro todo lo enviado a las
entidades. En cada proceso, «Lo enviado de este libro» baja solo lo de sus
facturas (`?proceso=`). La ruta también recibe `desde`, `hasta` y `entidad`; si las
fechas vienen al revés, lo dice.

- **ENVIOS**, un renglón por envío:
  - fecha, entidad, factura, número de la glosa, consecutivo, código y valores;
  - el GI y el canal: el correo, el FTP de Salud Total, el robot del portal o «a
    mano, con Marcar radicada»;
  - el radicado de la entidad y quién lo hizo;
  - la evidencia y si está en el disco, según lo que miró el motor al armar el
    Excel;
  - la observación y de dónde sale el renglón.
- **POR ENTIDAD**: cuántos envíos, facturas y valor, por canal, cuántos sin GI y
  cuántos con evidencia que no está.
- **COMO SE ARMO**: quién lo armó y cuándo, los filtros, de dónde sale cada
  columna y lo que no trae.

El canal sale de la frase con que cada camino del motor empieza la observación
(`FRASES_DEL_MOTOR`). Si alguien cambia una de esas frases, la prueba
`test_cada_frase_sigue_en_su_archivo` falla y dice cuál. El GI es el primero que
aparece en el número o en la observación. El Excel no trae lo que se envió por fuera
del motor y nadie marcó radicado, ni las devoluciones, ni el nombre del paciente. La
descarga queda en la auditoría (`CONTROL_DE_ENVIOS_EXCEL`).

## El MASIVO para el Ing. Nelson (01-12-2026)

Yesid: «RECUERDA LO QUE HEMOS ECHO CUANDO TENEMOS QUE ENVIAR EL MASIVO A EL ING DE
TRAMITE CON LA RESPUESTA AL DIA DE HOY» y «SI SE PODRIA COLOCAR ESE EXPORT CON LOS OID
EN EL MOTOR». Hasta hoy, el masivo se armaba en el chat con
`tools/masivo_tramites_dgh.py`. Ahora sale del motor (`app/services/masivo_del_ing.py`).

**Dónde está.** Son dos botones, los dos para la coordinación:
- **«⬇ MASIVO para el Ing.»**, al pie de «Cómo va cada entidad», en cada libro
  (`POST /entrada-unica/procesos/{id}/masivo-del-ing`). Toma las hojas I y R del libro
  que el motor guardó al subirlo.
- **«MASIVO con un export»**, arriba, para las glosas que no entraron por «Subir
  Excel» (`POST /entrada-unica/masivo-del-ing`). Se sube el export de SEGUIMIENTO de
  DGH.

Los dos piden la FECHA DE CARGUE, que trae hoy por defecto.

**Lo que baja: un ZIP.**
- `MASIVO <ENTIDAD> <ddmmaaaa>.xlsx`, o `… LOTE NN.xlsx`, uno por entidad (CO-26):
  - la hoja `CRRPSEGUIMIENTORECEPCIONOBJECIO`, con los renglones del export tal cual
    (las 34 columnas, con `ListadoConceptos.Oid`);
  - más FECHA DE CARGUE, CODIGO RESPUESTA (RE9901 o RE9502), VALOR ACEPTADO (0) y
    OBSERVACION;
  - máximo 400 facturas por archivo, sin partir ninguna (CO-27).
- El correo para el Ing. Nelson de cada entidad, como el de CO-30.
- `MASIVO <ddmmaaaa> - REVISAR (no se sube).xlsx`, con dos hojas:
  - **REVISAR**: lo que no va, renglón por renglón, con su motivo y la respuesta del
    motor cuando la hay;
  - **NO_VAN_EN_EL_MASIVO**: lo anulado en DGH y lo que ya salió antes.
- Un LEAME, que dice qué es cada archivo, de dónde salió y cómo se comprobó.

**De dónde sale cada respuesta.** Es la que el motor tiene para el Oid del renglón,
la misma del PDF radicable y del robot de los portales
(`respuesta_del_concepto.escritos_de_los_renglones`). Va limpia como en el Formato
DGH (`exportar_dgh.limpiar_dictamen_para_dgh`).

**Qué va.** Una factura va solo si todos sus renglones están listos. Un renglón está
listo cuando cumple todo esto:
- su glosa está radicada o respondida, su escrito está LISTO, o es el texto fijo de
  la ratificada o de la extemporánea;
- su código es RE9901 o RE9502 y no acepta plata. Sin código guardado ni en el
  escrito, va RE9901 (DGH-18), como en el Formato DGH;
- no es calidad (CL) a tiempo: esa queda en el REVISAR, con el texto que tenga el
  motor (MG-26, P-10, DS-28);
- su texto no trae instrucciones del motor y cabe en una celda de Excel.

**Lo que no se repite.** El proceso guarda qué facturas salieron y cuándo
(`masivos_del_ing`), y queda en su historial (`MASIVO_ING`). El siguiente MASIVO del
mismo libro no las lleva otra vez, salvo que se marque «Incluir también las que ya
salieron», por ejemplo si el cargue falló. El export subido aparte no se anota en
ningún proceso: queda en la auditoría.

**Antes de mandarlo.** Se comprueba cada archivo escrito: las columnas del export
no cambian, las cuatro del cargue van llenas, ningún Oid se repite y los renglones
son los que debían. Lo que no se puede comprobar desde el motor son las facturas que
las médicas ya trabajaron en DGH. Esas no van en el masivo (DS-28) y se sacan a mano.

## Las herramientas (punto 7 del pedido del 06-11)

Yesid: «No inventes capacidades ni instales herramientas sin justificación.
Respeta la regla G-38… Los cálculos deben seguir siendo determinísticos».

- **Lo que se usó:** lo que el motor ya tenía.
  - FastAPI y SQLite;
  - openpyxl para leer el libro;
  - la cola de bots y el agente del PC (`tools/agente_bots_hus.py`), que ya corren
    los robots con la llave del agente;
  - Playwright, que el robot de MUTUAL ya usa;
  - la tabla de sugerencias (el buzón) y `audit_log` (el historial).

  No se instaló nada.
- **Sin IA en las reglas ni en los estados:** todo lo que decide un estado o una
  incidencia es una regla escrita, que se prueba sin llamar a nadie.
- **Sin agentes ni flujos de varios agentes (G-38):** el trabajo lo hizo una sola
  sesión.
- **Lo que no se usó, y por qué:**
  - no se agregaron servicios externos ni colas nuevas;
  - el robot no se cambió por otro: se le agregó lo que hacía falta para que el
    motor sepa qué pasó en cada factura.

## Cómo se agrega lo que sigue

- **Otra regla:** se agrega en `REGLAS` y en `analizar_libro`, con su prueba en
  `tests/test_services/test_entrada_unica.py` y un caso real.
- **Otro bot que reporte al buzón:** arma `buzon.Incidencia` (la estructura
  común) y llama `buzon.registrar(...)`, con su propio nombre de bot.
- **Otro tipo de archivo:** se reconoce en `entrada_unica._leer` por sus
  encabezados, nunca por el nombre de la hoja.
- **Otro robot con estado por factura** (por ejemplo, el de COOSALUD):
  - se agrega a `envios_factura.BOTS_CON_ESTADO`;
  - el robot arma su resultado con la forma de `resultado_para_el_motor` (el de
    MUTUAL), lo manda a `/entrada-unica/agente/resultados` y deja la línea
    `RESULTADO_BOT`;
  - sus pruebas van contra una copia falsa del portal, como las de MUTUAL.

## Dónde está

| Pieza | Archivo |
|---|---|
| La revisión | `app/services/entrada_unica.py` |
| El proceso y su historial | `app/services/procesos_entrada.py` (`procesos_entrada`; el historial va en `audit_log`) |
| El buzón | `app/services/buzon.py` (la tabla `sugerencias`, con sus campos nuevos; `registrar_por_factura` para los robots) |
| El estado de cada factura en su portal | `app/services/envios_factura.py` (la tabla `envios_factura`; su historia, en `audit_log`) |
| Encolar un robot | `app/services/cola_bots.py` (lo usan la pantalla de Bots y «Subir Excel») |
| Cómo va cada entidad | `app/services/avance_del_libro.py` (01-12-2026) |
| El Excel de lo enviado | `app/services/control_de_envios.py` (01-12-2026) |
| El MASIVO para el Ing. | `app/services/masivo_del_ing.py` (01-12-2026); la respuesta de cada renglón, `respuesta_del_concepto.escritos_de_los_renglones` |
| El robot de MUTUAL | `tools/responder_glosas_mutual_ser.py` (`resultado_para_el_motor`, `informar_al_motor`, `libro_del_motor`, `subir_evidencia`) |
| Las rutas | `app/api/routers/entrada_unica.py` y `app/api/routers/buzon.py` |
| La pantalla | `static/v2/v2-entrada.js` |
| Las pruebas | `tests/test_services/test_entrada_unica.py`, `test_buzon.py`, `test_envios_factura.py`, `tests/test_api/test_entrada_unica_api.py`, `test_entrada_unica_envios_api.py`, `tests/test_frontend/test_la_entrada_unica_pantalla.py` y `tests/test_tools/test_mutual_ser_resultado_para_el_motor.py` (con la de punta a punta: el robot contra la copia del portal, hablándole por HTTP al motor). Las del 01-12-2026: `tests/test_services/test_avance_del_libro.py`, `test_control_de_envios.py`, `tests/test_api/test_entrada_unica_avance_y_control_api.py` y `tests/test_frontend/test_subir_excel_como_va_cada_entidad.py`; las del MASIVO, `tests/test_services/test_masivo_del_ing.py`, `tests/test_api/test_masivo_del_ing_api.py` y `tests/test_frontend/test_subir_excel_masivo_del_ing.py` |
