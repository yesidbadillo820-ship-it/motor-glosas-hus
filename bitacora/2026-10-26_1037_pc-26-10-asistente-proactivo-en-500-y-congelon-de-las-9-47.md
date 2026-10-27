### PC 26-10: el asistente proactivo en 500 y el congelón de las 9:47 (26-10)

Después de fusionar el PR #1005, Yesid corrió en el PC los comandos para
revisar el despliegue y el registro del motor. Lo que mostraron:

- **El código nuevo quedó en el PC.** Se aplicó a las 9:09:24 a. m. y el motor
  arrancó a las 9:09:28 (`data\autodeploy.log` y la línea «INICIANDO
  APLICACIÓN» de `data\servidor.log`).
- **«Abrir mesa» todavía no se ha probado con el motor nuevo:** no hay
  ninguna línea «POR DETRÁS» en el registro.
- **Un congelón a las 9:46 y 9:47 a. m.** Varias peticiones terminaron en el
  mismo segundo después de esperar mucho:
  - el diagnóstico (`/inteligencia/diagnostico`), 178 s;
  - el número de notificaciones, 70 s;
  - el resumen, 7,7 s.

  A las 9:46:55, `/analytics/` falló con «QueuePool limit of size 5 overflow 10
  reached»: las 15 conexiones a la base estaban tomadas. A las 9:49,
  «Facturas sin enviar» tardó 4,3 s; en el contenedor tarda 0,2 s. Después de
  las 9:49 no hay más peticiones lentas en el registro.

  No fue el arranque del motor ni la creación de los índices: el motor ya
  llevaba 37 minutos corriendo. Lo más probable, sin comprobar, es que al
  entrar a la página se piden unas quince cosas a la vez, y en el PC, que es
  más lento, se tomaron todas las conexiones.
- **Un error 500 cada 5 minutos desde las 9:47** en
  `/usuarios/yo/asistente-proactivo`: «can't compare offset-naive and
  offset-aware datetimes». Esa ruta no se tocaba desde el 09-10, así que no
  lo trajo el PR #1005.

**Lo que se arregló.** El asistente proactivo comparaba la fecha de la
decisión de la EPS, que SQLite devuelve sin zona, contra el comienzo del mes,
que lleva zona. Fallaba en cuanto el gestor tenía una glosa con decisión de
la EPS de este mes o del anterior. Se buscó el mismo defecto en todo el
motor:
- cuatro sitios ya se protegían;
- dos sitios que comparan las fechas de vacaciones no lo hacían, y fallarían
  el día que alguien tenga vacaciones con delegado: la asignación en bloque y
  la lista «en vacaciones».

Los tres se arreglaron, cada uno con su prueba.

**Lo que se averiguó del congelón (26-10, mediodía).** Yesid mandó el
registro agrupado de las 9:42 a las 9:47 y el conteo de la base:
- **No hubo trabajo de fondo.** Ni lote de IA, ni índice de soportes, ni
  trabajo por detrás. Solo aparecen las consultas que la página repite sola:
  notificaciones, indicadores, alertas y `/health`. Cada vez tardaban más,
  hasta que se acabaron las conexiones.
- **No es el tamaño de la base.** El historial tiene 6.687 glosas. Con eso,
  esas consultas deberían salir en milisegundos aun en el PC. La base pesa
  765 MB; lo más grande son la radicación (223.266 filas), los conceptos
  (120.996) y los renglones de las mesas (50.269).
- **No es el recolector de basura con el índice de soportes.** Eso se arregló
  el 11-09 con `gc.freeze()`.
- **Hasta la página principal tardó 10 s**, y esa no consulta la base. Es el
  proceso entero el que se frenó, no una pantalla.

Como el registro no dice quién tenía tomadas las conexiones, se agregó un
vigía que lo anota cuando quedan 3 libres o menos (`[CONEXIONES]` en
`data\servidor.log`). La próxima vez dirá la causa.

#### PENDIENTE
- **Cuando vuelva a pasar**, buscar en el registro `[CONEXIONES]`: ahí sale
  quién tiene cada conexión y desde hace cuánto.
- **Medir «Abrir mesa en pantalla» en el PC** con la hoja del 22-10: los
  segundos que marca «Lleva N s» y la línea «POR DETRÁS» del registro.
- **Saber qué causó el congelón.** Ya se sabe que no fue un trabajo de
  fondo ni el tamaño de la base. Falta la siguiente vez que pase, con el
  vigía de conexiones encendido.

#### LO QUE SIGUE
- Fusionar el PR de este arreglo. Después, Yesid corre la prueba de la mesa
  y manda la lista de peticiones lentas.

#### CHANGELOG
- `app/core/vigia_conexiones.py`, enganchado en `app/database.py`; la marca
  de la petición la pone `_cronometro_middleware` (`app/main.py`). Pruebas:
  `tests/test_core/test_vigia_conexiones.py`.
- `app/api/routers/usuarios.py` (`yo_asistente_proactivo`,
  `listar_en_vacaciones`) y `app/api/routers/glosas.py`
  (`_resolver_destino_con_vacaciones`): `a_utc()` antes de comparar.
- Pruebas: `tests/test_api/test_yo_asistente_proactivo.py::test_con_decisiones_de_la_eps_no_se_cae`
  y `tests/test_api/test_vacaciones_fechas_sin_zona.py`.
