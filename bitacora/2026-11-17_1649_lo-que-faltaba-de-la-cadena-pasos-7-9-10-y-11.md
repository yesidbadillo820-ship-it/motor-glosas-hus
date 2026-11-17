### Lo que faltaba de la cadena: pasos 7, 9, 10 y 11 (17-11)

Yesid, el 17-11-2026, después de fusionar el arreglo de la ratificada: «ya lo
fusione, sigamos con lo que falta». Faltaba pasar por el motor de prueba los pasos
que no entraron en la corrida de la cadena: la carpeta GI y la GR (7 y 9), el
correo de conciliación con su fecha y su enlace (10) y la hoja de trabajo de la
mesa (11). Todo con una factura inventada, la IA de mentira y carpetas inventadas.

**Pasos 7 y 9, el bot de las carpetas GI y GR (`tools/carpeta_gi_gr.py`).** Sirve
como está, con «Ensayo» y de verdad:
- arma la carpeta del GI y la del GR con el nombre de cada trámite;
- si se corre dos veces dice «0 nuevos, 2 ya estaban iguales» y no repite nada;
- usa la subcarpeta «GLOSA RESPUESTA RATIFICADA» si la entidad ya la tiene;
- si el mes no existe, lo dice y no lo crea.

Un cuidado: si en la misma carpeta hay dos trámites distintos de la misma factura,
no escoge («NO SE ESCOGIÓ»). Para el GR conviene dejar los trámites de la
ratificada en una carpeta aparte y dársela con `--buscar-en`.

**Paso 10, la mesa agendada.** «+ Agendar mesa» guarda la fecha, la hora y el
enlace. La mesa sale en el calendario, en Inicio («Mesas de esta semana») y en el
menú. Se arregló:
- el filtro de entidad no encontraba la mesa agendada como «MUTUAL SER» al buscar
  «MUTUAL SER EPS», que es como la traen las glosas.

**Paso 11, la mesa en pantalla.** Se recorrió la hoja de trabajo, «Ver qué sale»,
la mesa, «Gestionar», el acta (Excel, PDF y optimizada) y el cierre. La mesa sí
encuentra las carpetas GI y GR que dejó el bot. Se arregló:
- **La glosa que llega ratificada o extemporánea llega calificada.** Recibe su
  texto fijo al importar, sin IA, y quedaba «Sin calificar», con el aviso «Vuelva a
  analizarlo para saber si está listo». Ahora llega LISTO o NO LISTO.
- **La primera respuesta ya no se pierde.** Al llegar la ratificación, el texto de
  la ratificada se escribía encima de la respuesta inicial. Ahora esa respuesta se
  guarda en el historial de la glosa, con su radicado y sus fechas, y la mesa la
  muestra en «La respuesta que se dio a la glosa inicial».
- **La mesa encuentra la glosa del motor** aunque el código de la glosa esté solo en
  sus conceptos de DGH. Antes el renglón quedaba sin enlazar.
- **Al cerrar la mesa** el aviso dice también cuántos renglones reparten más de lo
  que entró: con uno de esos el acta no cuadra.
- Decía «1 líneas de glosa»; ahora «1 línea de glosa».

Cómo se comprobó: 35 pruebas nuevas y, en el navegador, con el motor de prueba.
Falta un caso real: ninguno de estos pasos se ha corrido todavía en el PC.

#### PENDIENTE

- **P-113:** al cerrar la mesa, la glosa sigue RATIFICADA y con el valor aceptado
  de antes. Lo decide Yesid.
- **P-222 (nueva):** la mesa agendada y la mesa en pantalla no se conocen, y hay
  que unirlas a mano. «Conciliaciones» no llega con la entidad de la glosa.
- **P-93 y P-220** siguen como estaban.
- El primer uso real del bot de las carpetas GI y GR, con «Ensayo», en el PC.

#### LO QUE SIGUE

- Con el PC: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión
  normal, sin bots corriendo) y recorrer los pasos 7 a 11 con una factura real.

#### CHANGELOG

- `app/services/recepcion_service.py`: `_guardar_la_respuesta_inicial`,
  `_guardar_el_texto_de_ratificada` y `_calificar_el_texto_fijo`; la versión
  `ANTES_DE_RATIFICAR` lleva en la nota el radicado y las fechas que se pisan.
- `app/services/mesa_conciliacion.py`: `_respuesta_inicial` en el detalle del
  renglón; `resumen()` cuenta `de_mas`; `glosa_del_motor` busca el código también
  en `conceptos_glosa`, en una sola consulta.
- `app/services/sugerencia_mesa.py`: la sugerencia «desde el trámite» solo cuando
  el código es el de la glosa misma.
- `app/services/agenda_conciliaciones.py`: `es_la_entidad_de_la_mesa` y
  `_de_la_entidad` (el nombre corto de la mesa cabe en el largo que se busca).
- `static/index.html`: `mesaHtmlRespuestaInicial`, `mesaAvisoAlCerrar` y
  `armarCuantasLineas`.
- Pruebas: `tests/test_api/test_lo_que_faltaba_de_la_cadena.py`,
  `tests/test_api/test_mesa_la_primera_respuesta_y_el_cierre.py` y
  `tests/test_frontend/test_lo_que_faltaba_de_la_cadena.py`.
