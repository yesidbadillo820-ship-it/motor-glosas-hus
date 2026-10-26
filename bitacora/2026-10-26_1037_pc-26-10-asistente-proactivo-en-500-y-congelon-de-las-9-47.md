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

#### PENDIENTE
- **Medir «Abrir mesa en pantalla» en el PC** con la hoja del 22-10: los
  segundos que marca «Lleva N s» y la línea «POR DETRÁS» del registro.
- **Saber qué causó el congelón.** Hace falta la lista completa de
  peticiones lentas de esa mañana, en orden, para ver cuál empezó primero y
  si se repite cada vez que alguien entra a la página.

#### LO QUE SIGUE
- Fusionar el PR de este arreglo. Después, Yesid corre la prueba de la mesa
  y manda la lista de peticiones lentas.

#### CHANGELOG
- `app/api/routers/usuarios.py` (`yo_asistente_proactivo`,
  `listar_en_vacaciones`) y `app/api/routers/glosas.py`
  (`_resolver_destino_con_vacaciones`): `a_utc()` antes de comparar.
- Pruebas: `tests/test_api/test_yo_asistente_proactivo.py::test_con_decisiones_de_la_eps_no_se_cae`
  y `tests/test_api/test_vacaciones_fechas_sin_zona.py`.
