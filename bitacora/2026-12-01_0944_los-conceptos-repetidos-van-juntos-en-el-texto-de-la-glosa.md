### Los conceptos repetidos van juntos en el texto de la glosa (01-12)

**El pedido.** Yesid: «HAZ LO DE JUNTAR LOS CONCEPTOS REPETIDOS». Había quedado anotado al
revisar las glosas de Mundial (`bitacora/2026-12-01_0846_mundial-…`). El texto de la glosa
que arma la importación del Excel de recepción se cortaba en 30.000 letras: la GL-7063 de
MUNDIAL tiene 129 conceptos, la GL-7071 tiene 50 y la GL-8045 de AXA, 84.

**Por qué importaba.** Con el texto cortado:

- la IA no veía los últimos conceptos;
- el motor dejaba de leer el texto por bloques (`multi_codigo`): no repartía el valor ni la
  sección de cada causal, y volvía a la lectura que el 03-11 hizo contestar un TA0301 de
  $1.779 como una osteosíntesis de $507.420.

Y se encontró un error más. El motor recibe el texto en MAYÚSCULAS, y la marca de corte
«[... truncado]» se buscaba en minúsculas. Por eso, con una glosa cortada, repartía la plata
por causal como si estuviera completa.

**Lo que se cambió.**

- **Los renglones con la misma glosa van en un solo bloque.** Es la regla de «⚡ Analizar
  todos» que Yesid decidió en MG-24, la misma función (`llave_del_grupo`):
  - el mismo código y la misma observación;
  - en las de tarifa, también el mismo servicio;
  - el renglón sin servicio, sin valor o sin observación va solo.

  El bloque dice «Renglones con esta misma glosa: N», trae cada servicio con su propio
  valor, el total y la observación una sola vez. Un concepto solo queda exactamente como
  antes.
- **Si aun así no cabe**, se corta entre bloques (ya no a la mitad de una observación) y
  dice cuántos conceptos faltan. La marca de corte se reconoce también en MAYÚSCULAS.
- **Los que leen el texto siguen viendo cada renglón con su valor:**
  - la factura de compra (`factura_de_compra.renglones_del_lote`);
  - el aviso de «objeta más de lo facturado» (`glosa_service`): mide cada renglón, no el
    total del bloque;
  - el servicio del renglón (`parsers_glosa`), sin el valor pegado al nombre. Varios
    renglones del mismo servicio (los días de una estancia) son ese servicio.
- **Un cambio que se nota en las glosas de un solo bloque:** cuando todos sus conceptos
  tienen la misma glosa, el motor ahora reconoce la observación como lo que objeta la
  entidad, igual que en «Analizar todos». Se la muestra a la IA para que la conteste, y el
  freno de «no contesta lo que la entidad objeta» la revisa.
- **Comando nuevo: `tools/recomponer_texto_de_conceptos.py`.** Rehace el texto de las
  glosas que ya estaban en la base. Sin `--aplicar` solo lee. Solo toca el texto que armó
  la importación, nunca el escrito a mano, y no cambia el escrito: para eso la glosa se
  vuelve a analizar.

**Cómo se probó.**

- `tests/test_services/test_los_conceptos_repetidos_van_juntos.py`, con 18 casos: el
  bloque, la regla de MG-24, cada lector, la glosa grande y el corte.
- `tests/test_tools/test_recomponer_texto_de_conceptos.py`, con 5 casos.
- Una glosa armada con la forma de la GL-7063 (129 conceptos, datos inventados), con el
  código de antes y el de ahora:

  | | Letras | ¿Cortada? | Bloques |
  |---|---|---|---|
  | Antes | 30.015 | sí, faltaban 19 conceptos | 110 |
  | Ahora | 16.993 | no | 33 |

  Con el código de antes, el reparto por causal salía igual, aunque la glosa estaba
  cortada.
- Las 5.560 pruebas de los archivos que usan esos lectores pasan.
- El resultado del semáforo queda en el PR.

**Fusionado el 01-12 en el PR #1345.**

**La lista del PC, en modo de solo lectura (01-12).** Yesid corrió
`recomponer_texto_de_conceptos.py` sin `--aplicar` y pegó el final de la lista:

- 707 glosas tenían el texto cortado;
- con los conceptos juntos quedaban enteras 338. Las de ADRES, AXA y SEGUROS DEL ESTADO
  bajaban de 30.015 letras a entre 5.000 y 13.000;
- seguían cortadas 369, las que traen muchas observaciones distintas (FAMISANAR, MUTUAL
  SER, POSITIVA, MUNDIAL).

Y destapó un defecto del cambio. La GL-9455 de SALUD TOTAL (HUS0000566818: 1.328
conceptos, casi todos con la misma SO3601) quedaba con 224 letras: solo el encabezado y la
marca de corte, sin un solo concepto. Ese único bloque no cabía en 30.000 letras y el
motor no escribía nada; antes, al menos, tenía 30.000 letras de texto. También la GL-10113
pasaba del tope por la línea de la marca (30.033 letras). Se le dijo que no corriera
`--aplicar`, y no se aplicó nada.

**El arreglo (PR #1350, fusionado el 01-12).**

- Si la glosa no cabe entera, los bloques que juntan muchos renglones llevan los primeros
  40 servicios y una línea «… y N renglones más con esta misma glosa, por $X». Ese bloque
  ya no se lee renglón por renglón (no se adivina), pero el total, la causal y la
  observación siguen ahí, y el reparto por causal sale con el total.
- Si aun así ni el primer bloque cabe, va cortado, nunca vacío.
- La marca de corte cuenta dentro del tope: el texto ya no pasa de 30.000 letras.
- Pruebas nuevas, en `test_los_conceptos_repetidos_van_juntos.py`:
  - un bloque de 1.140 renglones con la misma glosa, como el de SALUD TOTAL;
  - que nunca pasa del tope;
  - que el primer bloque que no cabe va cortado y no vacío.

  Las dos primeras fallaban con el código fusionado, y se vio.
- Antes de fusionar: el semáforo completo (`bash scripts/verificar.sh`) en VERDE, con
  34.793 pruebas, y los 8 chequeos de GitHub en verde.

**La lectura en el PC (03-12).** Yesid actualizó el motor y corrió
`recomponer_texto_de_conceptos.py` solo para leer:
- la **GL-9455** de SALUD TOTAL (HUS0000566818) ya no queda vacía: sus 1.328 conceptos
  van en 7 bloques y el texto queda entero, en 25.408 letras;
- se rehacen **707 de 707** glosas, y **365** siguen cortadas después;
- unas 500 de las 707 son de COOSALUD (contadas a mano en la lista). Eso abrió el frente
  `bitacora/2026-12-03_0847_coosalud-en-el-motor-…` (P-300).

**El piloto en el PC (03-12).** Yesid corrió el paso 3, `--glosa 9455 --aplicar`, y pegó la
salida: «Se rehacen 1 de 1 … Listo: 1 glosa(s) con el texto nuevo.» Salió bien.

**El `--aplicar` en el PC (03-12, tarde).** Yesid lo corrió con todas y pegó la lista:
«Se rehacen 706 de 706. Siguen cortadas después: 365». La lista se pasó a un archivo y se
contó por entidad. La copia cuadró con los dos totales del comando.

| | Glosas | Quedaron enteras | Siguen cortadas |
|---|---|---|---|
| COOSALUD | 500 | 221 | 279 |
| Las demás entidades | 206 | 120 | 86 |
| **Total** | **706** | **341** | **365** |

Las demás son: FAMISANAR 76, MUTUAL SER 34, ADRES 28, AXA 18, MUNDIAL 10, «DIRECCION DE
SANIDAD E…» 8 (así sale, cortado, en la lista) y 32 de otras entidades. En 13 la marca de corte salía con mucho sitio libre. La
peor fue la **GL-1734** del ADRES: 62 conceptos en 5 bloques y solo 4.133 letras de
30.000.

**Lo que se arregló (03-12, tarde).** Dos cosas:

- **La causa de las 13.** El primer bloque que no cabía se llevaba por delante todos los
  de después. Con un bloque gigante de primero, la IA no habría visto ninguna otra
  causal. Ahora el bloque que no cabe entero va resumido: un servicio, cuántos renglones
  más hay y por cuánto, el total y el comienzo de la observación (1.500 letras), que
  avisa que sigue. El que ni así cabe se salta, y la marca cuenta solo esos conceptos.
  Los demás siguen, en su orden. Cuatro pruebas nuevas lo comprueban, y las cuatro
  fallaban con el código de antes.
- **El robot para volver a analizar** (`tools/reanalizar_glosas.py`). El motor solo tenía
  el botón, de una en una. Este robot hace lo del botón con una lista de glosas, con las
  piezas del robot de las aseguradoras (MG-30).
  - Sin `--piloto` ni `--aplicar`, solo lee.
  - No toca:
    - las radicadas, con decisión o con nota crédito;
    - las que tienen el escrito cambiado por una persona («Corregir a mano» o
      «Refinar»);
    - las que se contestaron concepto por concepto en «Analizar» (PN-82). Se agregó el
      03-12 por la tarde, antes del `--aplicar` de las 55: su escrito es el de sus
      conceptos, que no salieron del texto cortado, y volver a analizar la glosa entera se
      lo cambiaría. La regla es la del motor (`manda_lo_de_los_conceptos`);
    - las que no tienen escrito;
    - las copias ocultas;
    - las que ya tienen un escrito de después de `--desde`. Así, si se corta, no repite.
  - Deja la lista en Excel en Documentos.
  - Para solo si la IA falla 3 veces seguidas.

**Fusionado el 03-12 en el PR #1407**, con la batería en VERDE (36.741 pruebas bien,
sobre la rama ya unida con el #1404 y el #1405). Dos tropiezos en el camino:
- la primera vuelta salió ROJO por una sola regla de calidad: un `except` del robot no
  decía por qué no avisa;
- la pregunta del tope se anotó primero como P-306, que OpenCode tomó antes en el #1405;
  quedó como P-307.

Los chequeos de GitHub no corrieron, por la facturación de la cuenta.

**La lectura del robot en el PC (03-12, 16:06).** Yesid lo corrió solo para leer, con la
lista de las 206, y mandó su Excel (`REANALIZAR_GLOSAS_03122026_1606.xlsx`):

| Qué hace el robot | Glosas | Valor objetado |
|---|---|---|
| Las vuelve a analizar (pendientes) | 55 | $803.375.427 |
| No las toca: sin escrito todavía | 117 | $1.682.566.933 |
| No las toca: con decisión de la entidad | 32 | $742.335.114 |
| No las toca: ya radicadas | 2 | $1.618.909 |

- **Las 22 facturas que salían dos veces.** En todas, una de las dos glosas ya tiene la
  decisión de la entidad: 14 con la otra sin escrito y 8 con la otra pendiente. Ninguna
  tiene las dos pendientes, así que no se paga doble.
- **Las cortadas.** De las 55, 26 seguían cortadas en el primer `--aplicar`, entre ellas
  la GL-1734. Por eso el `--aplicar` del texto va antes del robot.
- **El piloto.** La GL-7071 de MUNDIAL está pendiente y sirve de piloto.
- **Lo que falta.** No llegó la salida de `recomponer_texto_de_conceptos.py` sin
  `--aplicar`.

**La lectura de las 17:02 (03-12).** Ya con el #1409 fusionado, Yesid volvió a correr el
robot solo para leer, con las 55. Mandó el Excel (`REANALIZAR_GLOSAS_03122026_1702.xlsx`):
las 55 salen «YA TIENE UN ESCRITO NUEVO», con un escrito de después de las 14:30, y ninguna
pendiente.
- **Lo más probable, sin confirmar:** corrió el `--aplicar` de las 55 que se le pasó a las
  4:15 p. m., antes del aviso de no correrlo (4:35 p. m.). Ese `--aplicar` fue con el robot
  de antes del #1409, que todavía no respetaba las glosas contestadas concepto por concepto.
- **Lo que falta saber:**
  - el Excel de esa corrida («LO QUE HIZO»: cuáles quedaron LISTO o NO LISTO);
  - si alguna de las 55 tenía respuestas por concepto. Si las tenía, el escrito de antes
    está en sus versiones, y Yesid decide si lo restaura.

**Las respuestas por concepto (03-12, tarde).** Yesid corrió en el PC una consulta de solo
lectura sobre las 55:
- **La corrida:** confirma que el `--aplicar` de las 55 sí corrió. La GL-1855 tiene escrito
  nuevo de las 4:19 p. m. y la GL-7193 de las 4:45 p. m.
- **Cuántas tenían respuestas por concepto: 2 de 55**, las dos de FAMISANAR y a medias:
  - GL-1855: 17 de 33 conceptos, la última respuesta del 10-09;
  - GL-7193: 6 de 43 conceptos, la última del 12-11.
- **Lo que falta saber:** el robot solo les cambió lo de los conceptos si su escrito de antes
  era más viejo que esas respuestas. Se mira en sus versiones: el re-análisis guarda el
  escrito nuevo como versión «REANALIZAR», y el de antes queda debajo, con su fecha.

**Las versiones de las dos (03-12, tarde).** Otra consulta de solo lectura en el PC. Las
horas van en hora de Colombia:
- **GL-7193:** su escrito anterior es una versión «REANALIZAR» del 12-11 a las 3:36 p. m.,
  nueve minutos después de su última respuesta por concepto (3:27 p. m.). Ya mandaba su
  escrito propio, así que el robot con el #1409 también la habría vuelto a analizar. El
  escrito anterior sigue en sus versiones.
- **GL-1855:** no tiene versión anterior a la del robot (4:19 p. m.). Su escrito de antes
  nunca quedó como versión, así que no se sabe si mostraba lo de los conceptos.
  - Sus 17 respuestas por concepto siguen en los conceptos.
  - El escrito nuevo cubre los 33 conceptos, con el texto ya entero.
  - Si Yesid prefiere lo de los conceptos, basta contestar en «Analizar» los que faltan:
    lo más reciente vuelve a mandar (PN-82).
- **Conclusión:** no se perdió nada que haya que restaurar.

**El caso real del texto (03-12, tarde).** En el PC, `recomponer_texto_de_conceptos.py
--glosa 1734` dice: «62 conceptos en 10 bloques · 10.658 → 10.658 letras · entero → entero ·
YA ESTÁ IGUAL».
- **La GL-1734 quedó entera.** Antes del #1407 tenía 4.133 letras, solo 5 bloques y la marca
  de corte. Es el caso real que pide el mandamiento 12.
- **El orden se respetó.** El `--aplicar` del texto corrió antes que el de las 55, así que
  las 26 que estaban cortadas se analizaron con el texto nuevo.

**La cuenta de las que siguen cortadas (PR #1411, fusionado el 04-12).**
- **Qué cambió:** `recomponer_texto_de_conceptos.py` cuenta todas las glosas que siguen con
  el texto cortado, también las que ya estaban iguales, y dice cuántas son de cada entidad.
  Antes, después de un `--aplicar`, decía «Siguen cortadas después: 0» aunque quedaran
  cortadas.
- **Cómo se probó:** batería en VERDE, 37.016 pruebas sobre `f7c40184`. Las revisiones de
  GitHub no arrancaron por la facturación de la cuenta, y así quedó dicho en el PR.

**La lectura del PC para P-307 (04-12).** Yesid corrió `recomponer_texto_de_conceptos.py`
sin opciones, ya con el #1411. Las últimas líneas:
- «Se rehacen 0 de 362. Siguen cortadas después: 362.»
- Por entidad: COOSALUD 277, FAMISANAR EPS 31, MUTUAL SER EPS 21,
  «ADRES-ACCIDENTES DE TR» 9 y «ADRES ACCIDENTES DE TR» 7, DIRECCION DE SANIDAD 4,
  POSITIVA 4, EPS FAMILIAR 2 y otras 7. Sin COOSALUD son 85.
- **Lo que quiere decir:** en cada una de las 362 la IA no lee algunos conceptos: la marca
  de corte solo sale cuando falta alguno. El registro decía, en P-307, que desde el 03-12
  «ninguna causal queda por fuera». No era cierto, y se corrigió.
- **Otras dos cosas, comprobadas en el código:**
  - el escrito no le avisaba al auditor que faltaban conceptos;
  - en el camino normal la IA lee el texto entero, y no hay otro corte después. El campo
    que lo recibe admite hasta 50.000 letras.
- **Se ve en la lista:** el ADRES sale con dos nombres en la base, con guion y sin él.

**El reparto nuevo del texto (04-12, lo propuso Claude; se hizo por G-68).**
- **Cada glosa distinta entra primero, con lo mínimo:** el código, cuántos renglones
  trae, el total y 400 letras de la observación. Con lo que sobra, todas pasan a resumidas
  (1.500 letras) y después a enteras (40 servicios), en su orden.
  - Si ni con lo mínimo caben todas, entran primero las más cortas. Así la IA lee el mayor
    número de glosas distintas, y no se saltan dos pequeñas por una grande.
  - Antes, los primeros bloques entraban con sus 40 servicios y se gastaban el sitio, y
    los de atrás se quedaban por fuera aunque cupieran resumidos.
  - En un caso armado con 3.000 letras, el reparto de antes dejaba por fuera 3 de 6
    causales, y el nuevo las mete todas.
- **El aviso:** si aun así faltan conceptos, el análisis lo dice en «antes de radicar,
  complete»: «Falta revisar N concepto(s) de la glosa que la IA no leyó…». Sale en la
  pantalla y en el Excel de los robots, y el piloto no la radica solo. No toca el escrito
  ni lo vuelve NO LISTO.
  - Después de abrir el #1413 se vio un hueco: la corrección a mano, el «Refinar» y la
    calificación sin IA vuelven a sacar esa lista desde el escrito, y el aviso se perdía.
  - Ahora los tres caminos usan el mismo aviso (`avisos_del_texto_de_la_glosa`).
- **La lectura en el PC:**
  - `recomponer_texto_de_conceptos.py` dice cuántos conceptos le faltan a cada glosa
    cortada y cuántos en total.
  - Con `--tope 45000` muestra cómo quedarían con otro tope, sin guardar nada.
  - Con `--aplicar` deja en Documentos la lista de las que cambiaron, sin las de COOSALUD,
    y el comando del robot con `--archivo` y `--desde`.
- **Fusionado el 04-12 en el PR #1413**, con la batería en VERDE: 37.159 pruebas sobre
  `5f2f0707`. Las revisiones de GitHub no arrancaron por la facturación de la cuenta.

#### PENDIENTE

- **El Excel del `--aplicar` de las 55**, del 03-12 hacia las 4:15 p. m. Está en Documentos
  del PC, con nombre `REANALIZAR_GLOSAS_03122026_16…`. Con él se ve cuáles quedaron LISTO y
  cuáles NO LISTO, con su motivo, para seguir con las NO LISTO. Se le pidió a Yesid y no ha
  llegado.
- **GL-1855, decide Yesid:** si se queda con el escrito nuevo, que cubre los 33 conceptos, o
  sigue por concepto contestando los 16 que faltan.
- **P-307, decide Yesid:** si se sube el tope de 30.000 letras.
  - El dato del 04-12: 362 siguen cortadas, 85 sin COOSALUD.
  - Falta la lectura con el reparto nuevo (#1413, fusionado el 04-12): sin opciones y con
    `--tope 45000`. Así se ve cuántas siguen cortadas y cuántas se arreglarían subiendo el
    tope. Se le pidió a Yesid que la corra y pegue las últimas 3 líneas de cada una; no ha
    llegado.
  - Con más de 45.000 habría que subir también el límite de 50.000 del campo que lee la IA.
- **El `--aplicar` del reparto nuevo y volver a analizar:** después de esa lectura.
  - El `--aplicar` deja la lista sin COOSALUD y el comando del robot.
  - Antes del robot, el piloto de 1 (G-31). Cada glosa es una llamada a la IA.
- **Las de COOSALUD (500) no se vuelven a analizar:** se contestan en VCO (P-300).

#### LO QUE SIGUE

- Con el Excel de las 55, revisar las NO LISTO y decirle a Yesid qué falta en cada una.
- Con la lectura del reparto nuevo (sin opciones y con `--tope 45000`), cerrar P-307 con
  Yesid y pasar al `--aplicar` y al robot.

#### CHANGELOG

- `app/services/recepcion_service.py`: `componer_texto_desde_conceptos` junta los
  renglones con la misma glosa (`_grupos_de_la_misma_glosa`, `_llave_del_bloque`,
  `_bloque_del_texto`) y corta entre bloques. Con el arreglo (#1350): `_con_el_tope` y
  `_SERVICIOS_POR_BLOQUE_SI_NO_CABE`.
- `app/services/respuesta_del_concepto.py`: `observacion_sin_el_valor_del_renglon`.
- `app/utils/parsers_glosa.py`: `RENGLONES_CON_LA_MISMA_GLOSA`, `renglones_del_bloque`,
  `sin_los_valores_de_los_renglones`; `_RENGLON_DEL_LOTE` sin el valor;
  `_servicio_del_renglon_del_concepto` con renglones iguales.
- `app/services/factura_de_compra.py`: `renglones_del_lote` lee los bloques que juntan
  renglones; la marca de corte, en MAYÚSCULAS también.
- `app/services/glosa_service.py`: `_cada_renglon_con_sus_cifras` mide cada renglón del
  bloque.
- `app/services/multi_codigo.py`: la marca de corte, en MAYÚSCULAS también.
- Nuevo: `tools/recomponer_texto_de_conceptos.py`.
- Pruebas nuevas: `tests/test_services/test_los_conceptos_repetidos_van_juntos.py` y
  `tests/test_tools/test_recomponer_texto_de_conceptos.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-35. Se escribió como MG-34 y chocó con el MG-34 de
  «Analizar todos» (#1342), que se fusionó antes.
- 03-12-2026, el bloque resumido:
  - `app/services/recepcion_service.py`: `_con_el_tope` recibe `resumidos`. El bloque que
    no cabe entero va resumido; el que ni así cabe se salta, y los demás siguen.
  - `_bloque_del_texto` recibe `letras_obs`. Nuevos: `_LETRAS_DE_LA_OBSERVACION_SI_NO_CABE`
    y `OBSERVACION_RECORTADA`.
  - Pruebas: `TestElBloqueQueNoCabe`, con cuatro casos, en
    `tests/test_services/test_los_conceptos_repetidos_van_juntos.py`.
- 03-12-2026, el robot:
  - Nuevo `tools/reanalizar_glosas.py`, que usa las piezas de
    `reanalizar_aseguradoras_extemporaneas.py`.
  - Pruebas: `tests/test_tools/test_reanalizar_glosas.py`, con 15.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo propuesto el 03-12 en MG-35 y la pregunta P-307.
  Se anotó primero como P-306, que OpenCode tomó antes en el #1405.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila de novedades y el párrafo en la 3.10.
- 03-12-2026, tarde: `tools/reanalizar_glosas.py` no toca la glosa contestada concepto por
  concepto (`POR_CONCEPTO`, con `respuesta_del_concepto.manda_lo_de_los_conceptos`); los
  conceptos de la lista se leen en una sola consulta (`conceptos_de`). Dos pruebas nuevas
  en `tests/test_tools/test_reanalizar_glosas.py`, que fallaban sin el arreglo.
- 03-12-2026, noche: `tools/recomponer_texto_de_conceptos.py` cuenta todas las que siguen
  cortadas, también las que ya estaban iguales, y dice cuántas de cada entidad
  (`por_entidad`). Dos pruebas nuevas en `tests/test_tools/test_recomponer_texto_de_conceptos.py`,
  que fallaban sin el arreglo.
- 04-12-2026, el reparto nuevo (P-307):
  - `app/services/recepcion_service.py`: `_con_el_tope` recibe `minimos` y reparte por
    pasos: lo mínimo de cada bloque (las más cortas primero, si no caben todas), luego
    resumidos y luego enteros, en su orden. Nuevos: `_LETRAS_DE_LA_OBSERVACION_LO_MINIMO`
    (400), `conceptos_que_no_caben` y `motivo_conceptos_sin_leer`.
  - `app/services/glosa_service.py`, en `analizar`: si el texto trae la marca de corte,
    agrega el aviso a `faltan_datos`.
  - El aviso, en un solo sitio: `recepcion_service.avisos_del_texto_de_la_glosa`. Lo
    usan `glosa_service.analizar`, `escrito_cambiado.revisar` (corregir a mano y refinar)
    y `veredicto_guardado.calificar_sin_ia`.
  - `tools/recomponer_texto_de_conceptos.py`: «faltan N» en cada renglón cortado, el total
    de conceptos sin leer, `--tope` (solo lee) y, con `--aplicar`, la lista sin COOSALUD y
    el comando del robot (`es_de_coosalud`, `ruta_de_la_lista`, `hora_desde`).
    - La primera corrida de la batería salió en ROJO por `test_no_hay_otro_lector_de_pesos`:
      `main()` ponía el punto de los miles y además usaba `int`, y la prueba lo tomó por un
      lector de pesos.
    - El formato pasó a `_miles`, que solo muestra conteos.
  - Pruebas:
    - en `tests/test_services/test_los_conceptos_repetidos_van_juntos.py`, ocho nuevas.
      Un caso de antes cambió de tope (de 800 a 600 letras), porque con 800 ya entra con
      lo mínimo;
    - nueva `tests/test_services/test_el_escrito_avisa_los_conceptos_sin_leer.py`, con
      cuatro: el análisis, sin marca, la corrección a mano y la calificación sin IA;
    - en `tests/test_tools/test_recomponer_texto_de_conceptos.py`, siete nuevas.
    - Se corrieron con el código de antes y fallaron, salvo dos: la que comprueba que sin
      marca no hay aviso y la que comprueba que el robot lee la lista.
  - `docs/DECISIONES_DEL_AUDITOR.md`:
    - MG-35, con lo propuesto el 04-12;
    - P-307, con el dato y la corrección de «ninguna causal queda por fuera».
  - `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila de novedades y el párrafo de la 3.10.
