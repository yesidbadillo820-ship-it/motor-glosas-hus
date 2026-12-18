### El motor no hace fila, y lo que salió en el primer lote real del agente (18-12)

Yesid, el 18-12 a las 10:39, con la página de Inicio caída («El motor no contestó en 30
segundos» en todas las tarjetas): «tengo muy lento el motor y ese es uno de los
problemas mas grandes a la fecha como podriamos que vaya mas rapido?».

**Lo que se midió en el PC antes de tocar nada** (comandos de solo lectura, que Yesid
corrió):

- El PC está sano: 6,4 GB de memoria libres de 15,8 y el procesador al 13 %. El motor ni
  siquiera está entre los diez programas que más memoria usan.
- A la base no le falta ningún índice (`COMPARAR_LA_BASE.cmd`: «IGUAL AL MODELO»). La base
  pesa 1,1 GB (`data\motorglosas.db`).
- El registro del motor (`data\servidor.log`) dijo qué pasó: el motor tenía **15
  conexiones a la base** y atendía hasta **40 cosas a la vez**. A las 9:06, doce de las 15
  conexiones las tenía Pre-auditoría (estadísticas, pendientes de facturación y resumen de
  fuentes, varias copias de cada una). A las 9:21 y a las 10:38 las tenía la campanita de
  notificaciones: cinco o seis a la vez, de 67 a 162 s cada una, más dos «consolidado» de
  Pre-auditoría de 129 s. Con las 15 tomadas, todo lo demás hizo fila: la página misma
  tardó 63 s, la pregunta de la versión 70 s (51 veces ese día) y, a los 30 s de espera, el
  motor devolvió error en todo («QueuePool limit of size 5 overflow 10 reached», de 9:22 a
  9:23 y de 10:38 a 10:39).
- La causa de fondo: lo que cada pantalla abierta pregunta sola, cada 30 o 60 segundos (la
  campanita, la versión), se volvía a preguntar aunque la anterior no hubiera contestado,
  y cada pregunta recorría la base completa. La campanita, aunque solo muestra un número,
  calculaba todas las notificaciones de la persona.
- El lote de SANITAS del Dispensario de las 10:03 tardó 8 min 22 s, por detrás, y terminó a
  las 10:11: no fue la causa de las trabadas de las 9:22 ni de las 10:38.

**Lo que cambia** (rama `opencode/motor-mas-rapido`):

1. **40 conexiones a la base y 100 puestos para atender.** Las conexiones son ahora las
   mismas 40 que el motor atiende a la vez, y hay 60 puestos más para lo que no necesita la
   base (la página, sus archivos, la versión). Se pueden cambiar sin tocar el código
   (`MOTOR_CONEXIONES_BD`, `MOTOR_PUESTOS`).
2. **La campanita cuenta como mucho una vez por minuto por persona.** Si otra pantalla de la
   misma persona pregunta mientras se cuenta, se lleva el número anterior sin esperar. En la
   página de siempre, la campanita ya no se vuelve a preguntar si la anterior no ha
   contestado, ni cuando esa página no se está viendo (dentro de la nueva queda escondida
   cuando se está en otra pantalla).
3. **Pre-auditoría cuenta una vez y guarda.** El resumen de las fuentes queda guardado hasta
   el próximo cargue de una fuente; los pendientes de facturación, las estadísticas y el
   consolidado, hasta el próximo cambio confirmado en Pre-auditoría (o, a lo sumo, uno o dos
   minutos). Si varias pantallas piden lo mismo a la vez, se cuenta una sola vez.
4. **La página y la versión contestan sin hacer fila**: se arman una vez y salen de memoria.
5. **13 rutas pesadas dejan de ocupar al despachador del motor** mientras trabajan (la
   importación masiva y su vista previa, la vista previa de «Analizar glosa», el desglose
   del puntaje, el ingreso y el cambio de clave, la búsqueda en el corpus, el validador del
   ADRES, entre otras). Una prueba impide que vuelva a aparecer una así sin su porqué.
   «Rehacer» y «retomar» la IA de la recepción se quedan como estaban: lanzan su trabajo
   desde el despachador.
6. **El vigía anota toda trabada de 5 segundos o más** con el renglón del motor donde se
   quedó, y cuánto duró. Antes solo hablaba a los 90 s, así que las trabadas de 30 a 90 s,
   las que la gente ve, no dejaban rastro.

**El primer lote real del agente** (Dispensario, 13 glosas, 8 min 22 s): 4 salieron LISTO,
8 con NO LISTO del motor y 1 frenada por el verificador del agente. Yesid: «aca que sigue
con esas que salen 1 por corregir». Dos cosas de la ventana del agente no ayudaban:

- **Decía «NO LISTO (1 motivo)» y no cuál.** Ahora la ventana de aprobación dice el motivo en
  palabras (sin rutas del servidor y sin el nombre del paciente). Lo que guarda el trabajo
  sigue llevando solo la cuenta, como manda la regla A4 de la Fase 0: el texto de un motivo
  puede citar el escrito.
- **La columna «Cuándo» estaba cinco horas corrida** («03:11 p. m.» para un trabajo de las
  10:11 a. m.): la base del PC devuelve la hora sin zona. Ahora sale con su zona, como ya se
  arregló en el veredicto el 01-12.

Los motivos de los 8 NO LISTO (salida del PC): hallazgos graves en la revisión de citas (5),
el quality gate no aprobó ninguna versión (3), «responde a otra cosa» (2), una cifra SOAT
del «−X %» que escribió la IA sin salir de la glosa (2), marcas del prompt sin llenar (2),
un dato que el motor no pudo confirmar (2), un código que no está en la glosa (1) y la fecha
del servicio que falta (1). Son frenos del motor que evitan mandar un escrito malo; a
Yesid se le dejó qué hacer con cada trabajo.

**Los cinco REFUTADO del sello.** Yesid corrió dos comandos de solo lectura: el sello de
cada trabajo y las frases del escrito que lo frenaban. Se revisaron uno por uno:

- **Tres son errores de la IA dentro de una cita.** El art. 4 de la Res. 2284 termina en
  «DISPUESTAS», y los escritos decían «DISPOSADAS» (#1), «DISPOSTAS» (#7) y «DISPOSITAS»
  (#11). En la cita de la Res. 1995, el #11 se saltó «LAS CONDICIONES DE SALUD DEL
  PACIENTE,» sin poner «…». El revisor hizo bien en frenarlos: se probó que acepta esas
  mismas citas copiadas tal cual, incluso con «[…]».
- **Uno es error del motor.** El escrito de la HUS0000571992 decía «(DQX_….PDF, PÁG. 1,
  9/09/2026)», como lo pide el prompt (documento, página y fecha), y el revisor de folios
  tomó el 9 de la fecha como el folio 9. Era lo único que lo frenaba. **Se arregló: las
  fechas y las horas ya no cuentan como folios.** Ese mismo error hacía que el quality gate
  le pidiera otra versión a la IA una y otra vez, porque todas traían la fecha: gasto de IA
  y tiempo de más en cualquier glosa que se defienda con la historia clínica.
- El #7 inventó folios: «FOLIO 9» y «FOLIO 126232». El revisor decía «1262» porque cortaba
  el número en cuatro cifras; ahora va entero.
- El #5 cita «PÁG. 3, FOLIO 369» y «PÁG. 1, FOLIO 362». **No está comprobado contra el
  PDF.** Lo más probable es que sean los folios que imprime la historia del hospital y que
  el revisor no los reconociera por cómo vienen escritos («Folio: 369», «FOLIO N° 362»). En
  lo leído solo se reconocían «FOLIO 369» y «FOLIO NO. 369», aunque en el escrito sí se
  reconocía «N°». Ahora lo leído se reconoce también con dos puntos, «N°», «Nº», «Nro.»,
  «#» y «Fol.».

**El CI de GitHub volvió a correr, y ahora sí manda (18-12, tarde).** Al abrir este PR,
GitHub corrió el CI de verdad: ya no salió el aviso del cobro. Ruff y pip-audit pasaron,
pero las cuatro partes de las pruebas cayeron antes de la primera prueba. El navegador de
las pruebas se bajaba como administrador (`/root/.cache`), y las pruebas lo buscaban en la
carpeta del usuario (`/home/runner/.cache`). Desde septiembre no se veía, porque el CI no
corría.

Ahora además la regla «Proteger motor-glosas» se cumple, y no deja fusionar con esas
revisiones en rojo. Yesid lo vio en el PR («Merging is blocked due to failing merge
requirements»). Las fusiones de la mañana (#1570, #1571) pasaron con todo en rojo por el
cobro.

Arreglado en este mismo PR: con sudo solo se instalan las bibliotecas del sistema, y el
navegador se baja como el usuario que corre las pruebas. Tiene su prueba, que falla con el
script de antes. Es el mismo arreglo que lleva la rama de la Fase 7.

Con el navegador arreglado corrieron en GitHub las pruebas completas, por primera vez
desde septiembre: las tres primeras partes pasaron y en la cuarta cayó UNA sola prueba
(13.342 pasaron). Era la prueba, no el motor. El CSV de adentro de un ZIP era, por
descuido, idéntico byte por byte a otro CSV suelto, y la herramienta lee una sola vez lo
idéntico. Cuál de los dos se leía dependía del orden en que el disco lista los archivos:
aquí el del ZIP, en GitHub el suelto. Se le dio al del ZIP un contenido propio
(`tests/test_tools/test_que_trae_el_origen_auditoria.py`), y ahora se lee siempre por
partes, en cualquier disco.

En la segunda corrida cayó otra prueba de la misma herramienta, y eso mostró la causa de
fondo. El reconocimiento de la auditoría guardaba los archivos en el orden en que el disco
los entrega. NTFS, el del PC, los da por nombre; el ext4 del CI de GitHub, en uno que
cambia de máquina en máquina. De ese orden dependían cuál de dos copias idénticas se lee y
qué «3 primeros» renglones salen en el informe. Ahora el reconocimiento los ordena por
nombre, sin distinguir mayúsculas, como NTFS: en el PC no cambia nada, y el mismo origen da
el mismo informe en cualquier equipo. Con un disco de mentira que entrega todo al revés
pasan las 643 pruebas de las herramientas de auditoría; antes del arreglo, con ese disco,
caía una.

#### PENDIENTE

- Medir en el PC, con el motor ya desplegado, cuánto tardan la campanita, Inicio y
  Pre-auditoría (la misma lectura de `[LENTITUD]` y `[CONEXIONES]` de este día) y confirmar
  que ya no se acaban las conexiones.
- P-342 (reparaciones automáticas del agente): ahora hay evidencia real, 8 de 13 frenadas en
  el primer lote. La decide Yesid, porque cada intento es otra llamada a la IA.
- El #5 (HUS0000568218): mirar en los dos PDF cómo viene escrito el folio 369 y el 362. Si
  con este arreglo el revisor todavía no lo reconoce, traer el renglón del PDF.
- Tres de los cinco REFUTADO fueron una palabra mal escrita por la IA dentro de una cita.
  Cambiar la cita por el texto de la norma sería una red nueva sobre el escrito, y la regla
  de las redes no deja agregarla sin retirar otra: queda para cuando la Fase 1 deje un solo
  generador. Mientras tanto, el revisor la frena y se corrige a mano.

#### LO QUE SIGUE

- La batería de esta rama y su PR cuando salga VERDE (G-77).
- La Fase 7 del agente: el tono configurable, la clave de idempotencia, la ruta
  `/agente/glosas/{id}/analizar`, los tokens por paso y que el redactor reciba lo que el
  agente comprobó.

#### CHANGELOG

- `scripts/preparar_entorno_pruebas.sh`: con sudo, `playwright install-deps chromium`; el
  navegador, `playwright install chromium` como el usuario. Antes,
  `sudo ... install --with-deps chromium` lo dejaba en `/root/.cache`.
  `tests/test_tools/test_preparar_entorno_pruebas.py`: un node, un npm, un id y un sudo
  de mentiras y la clase `TestElNavegadorQuedaParaQuienCorreLasPruebas`.
- `tests/test_tools/test_que_trae_el_origen_auditoria.py`
  (`test_lo_muy_grande_de_adentro_de_un_zip_se_lee_por_partes`): el CSV de adentro del ZIP
  ya no es idéntico al suelto; la prueba no depende del orden del disco.
- `tools/auditoria_documental/reconocimiento.py` (`inventariar_origen`): las entradas de
  cada carpeta, en orden de nombre sin distinguir mayúsculas (como NTFS).
  `tests/test_tools/test_reconocimiento_auditoria.py`: prueba con un disco que entrega los
  archivos al revés. `test_la_descarga_sin_confirmar_que_abre_completa_se_lee_como_un_excel`
  mira lo que dice el renglón en la hoja `En_las_hojas` (todos los renglones), no en «los 3
  primeros» de `Glosadas`.

- `app/core/memoria_corta.py` (nuevo): `Guardado` (vencimiento, un solo cálculo a la vez,
  `servir_viejo`, `soltar` la conexión mientras espera) y oyentes que borran lo guardado al
  confirmarse un cambio en las tablas que vigila.
- `app/core/puestos.py` (nuevo) y `app/arranque/ciclo.py`: 100 hilos de anyio al arrancar.
- `app/database.py`: pool de SQLite en archivo 20 + 20 (`conexiones_para_sqlite`).
- `app/core/estaticos.py` y `app/api/routers/pwa.py`: las páginas, `async` y de memoria.
- `app/api/routers/sistema.py`: `/sistema/version` `async` y leída como mucho cada 30 s
  (`info_version` sigue igual).
- `app/api/routers/notificaciones.py`: la campanita guardada 60 s por persona.
- `app/api/routers/preauditoria.py`: resumen de fuentes, pendientes de facturación,
  consolidado y estadísticas guardados.
- `static/index.html`: la campanita no se amontona y se pausa si no se ve.
- `app/services/vigia_del_bucle.py`: el mirador de las trabadas de 5 s.
- 13 rutas de `async def` a `def` (analizar, auth_router, busqueda_semantica, glosas,
  validador_adres); cinco pruebas que las esperaban con `await` se ajustaron.
- Agente: `verificador.revisar_ahora(con_motivos=...)`, `herramientas._motivos_en_palabras`,
  horas con zona en `consulta`, `lote_por_entidad` y `aprobacion`.
- `app/services/extractor_folios.py`: las fechas y las horas no son folios
  (`_FECHA_U_HORA`, antes de `folios_citados`); el número del folio va entero (`\d+`, no
  cuatro cifras); lo leído (`_PATRON_FOLIO`) reconoce «Folio:», «N°», «Nº», «Nro.», «#» y
  «Fol.». Sirve igual a la revisión de citas, al quality gate (`validador_dictamen`) y al
  sello. Prueba: `tests/test_services/test_el_folio_no_es_la_fecha.py`.
- Pruebas: `tests/test_core/test_el_motor_no_hace_fila.py` y
  `tests/test_services/test_agente_lo_que_salio_en_el_primer_lote.py`; `tests/conftest.py`
  borra lo guardado entre una prueba y otra.
