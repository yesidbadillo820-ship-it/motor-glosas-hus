### Recorrido paso a paso: la cadena completa con una factura de prueba (17-11)

**Lo que pidió Yesid el 17-11-2026:** «ya lo fusione, sigamos con el paso 3 y todas
las demas». Es el recorrido de los 11 pasos del 13-11 (nota `2026-11-13_1501_…`).

**Cómo se trabajó.** Cada pantalla ya se había probado sola. Lo que nunca se había
hecho era pasar UNA factura por toda la cadena, para ver lo que no encaja entre un paso
y el siguiente. Se hizo aquí, con un motor de prueba (base vacía, carpetas inventadas y
una IA de mentira que no gasta nada) y un navegador de verdad:

1. se armó el informe de Y: y el paquete de la factura (pasos 1 y 2);
2. se marcó radicada en el paso 3, con su fecha y su número de radicado;
3. se subió el libro con su glosa y se cargó a la bandeja (paso 4);
4. se abrió la glosa en «Analizar glosa» (paso 5);
5. se marcó radicada la respuesta (paso 6);
6. se subió el libro con la ratificación de esa misma factura (paso 8).

Los pasos 7 y 9 (carpetas GI y GR) y 10 y 11 (conciliación) no entraron en esta
corrida: no dependen de lo que guarda el motor de la glosa. De ellos solo se leyó la
pantalla para el guion (ver «Lo que sigue»).

**Lo que salió y se arregló.** Cinco cosas, todas entre un paso y el siguiente:

| Entre | Qué pasaba | Cómo quedó |
|---|---|---|
| Paso 3 y «Radicación y plazos» | La factura ya marcada radicada seguía como «lista para radicar», sin decir nada | La lista dice cuántas marcó ya el radicador, y cada una sale con la fecha y el número |
| Paso 4 y paso 5 | La glosa que el motor contesta sola llegaba «Sin calificar», y la ficha decía que se analizó «antes de que el motor guardara su veredicto» | Llega LISTO o NO LISTO, con el motivo |
| Bandeja y «Analizar» | Al abrir una glosa, «Analizar» avisaba «Esta factura ya fue cargada como glosa», señalando a esa misma glosa | Solo avisa si hay OTRA glosa con esa factura |
| Paso 8, bandeja | Con una sola glosa, y ratificada, «Abiertas» decía «¡Todo al día!» | Dice cuántas ratificadas hay y manda a su pestaña |
| Paso 2 | Una carpeta de paquetes larga y sin espacios se salía de su tarjeta | Se parte donde haga falta |

**La causa de cada una.**
- **La marca del radicador.** «Radicación y plazos» lee el informe de Y:, y el informe
  no ve radicada una factura hasta que el DGH la reciba. La marca del paso 3 vive
  aparte. La cifra del informe no se cambió: se dice cuántas de esas ya están marcadas,
  para que nadie las radique dos veces.
- **El veredicto.** El contestado automático tenía en la mano el veredicto de su
  análisis y no lo guardaba. Por eso desde el 30-10 casi todo salía «sin calificar» y
  había que oprimir «Calificar». Ahora lo guarda: con la IA, el de ese análisis; con un
  texto fijo o el escrito de una glosa gemela, calificado sin IA, y con eso anotado.
- **El aviso de factura ya cargada.** Preguntaba qué glosas hay con esa factura, y la
  que estaba abierta era una de ellas.

**Lo que se arregló y se volvió a quitar: la fecha de radicación de la ratificada.**
Al llegar la ratificación, la glosa pierde la fecha en que se radicó la factura (la
hoja de ratificadas no trae esa columna, y la fila escribe encima todo, también los
vacíos). Se arregló para que la fecha se conservara, y la revisión en contra mostró
que era peor:
- la fecha de recepción de la glosa pasa a ser la de la ratificación;
- «Re-analizar» cuenta los días hábiles entre la radicación y la recepción;
- con la de radicación guardada, esa cuenta pasaba de 20 y el escrito salía con
  **RE9502, «glosa no procede, aceptación tácita»**, en una glosa que había llegado a
  tiempo. Se comprobó por la ruta de verdad: 36 días hábiles y RE9502.

Se dejó como estaba, con un comentario en el código y dos pruebas que cuidan que una
ratificada no salga extemporánea al re-analizarla. Qué fechas debe guardar una
ratificación va con P-93.

**Otra cosa del paso 8, sin tocar.** «Re-analizar» una glosa ratificada le cambia el
texto de ratificada («se mantiene la respuesta… se solicita conciliación») por una
defensa de respuesta inicial: la glosa guarda la etapa «RESPUESTA A GLOSA» aunque su
estado diga RATIFICADA. Se vio con la IA de mentira, por la ruta de verdad. Es lo que
le llega a la entidad: lo decide Yesid (P-221).

**Cómo se comprobó.**
- **En pantalla:** la cadena entera se repitió con los arreglos puestos.
- **37 pruebas nuevas:** 7 de la marca del radicador, 11 del veredicto, 2 de la
  ratificación y 17 de la pantalla. Las del veredicto se corrieron también contra el
  código de antes y fallan 6; las 2 de la ratificación fallan si se vuelve a poner el
  arreglo que se quitó.
- **Una revisión en contra,** hecha a mano. De ahí salió lo de la extemporaneidad.
- **Sin comprobar con lo real:** todo esto se vio con una factura inventada. Falta
  verlo en el PC con un libro de Cartera de verdad.

**Lo que no se tocó y lo decide Yesid.**
- Que una glosa ya contestada pase a RATIFICADA cuando llega en la hoja de ratificadas
  sigue como estaba (P-93). De paso se vio que ahí se borran la **fecha de radicación
  de la factura** y el **número de radicado** de la primera respuesta. Se anotó en P-93.
- «Re-analizar» una ratificada la escribe como respuesta inicial (P-221).
- Que la glosa llegue calificada hace que «Radicar respuestas por entidad» la cuente
  como «calificada LISTO» sin que nadie oprima «Calificar» (P-219).
- Una ratificada no cuenta como abierta: va a conciliación. En el recorrido, la
  ratificada lleva respuesta y carpeta GR (P-220).

**Los flujos de agentes.** Yesid activó «Ultracode» e invocó los flujos dos veces en
este chat. Las dos veces el filtro de permisos negó la herramienta (en el registro
sigue G-38, «trabaja solo, sin agentes ni flujos»). No se rodeó: todo se hizo aquí.

**Lo que mostró la prueba y no es del motor** (para que nadie lo persiga):
- «Analizar» decía «El servidor no tiene soportes de esta factura» y la bandeja
  mostraba dos. Es del motor de prueba, que cambia el índice de soportes en un solo
  sitio. En el PC las dos pantallas leen el mismo índice.
- La fecha de la marca del paso 3 salió rechazada («es de después de hoy»): el motor
  de prueba tiene el día fijo en el 04-11.

#### PENDIENTE

- **En el PC (Yesid):** el paso 3 con el piloto de una entidad; «Actualizar el
  informe» y «Preparar paquete de radicación» con una factura de ASMET SALUD o de
  MUTUAL SER; y los pasos 4 a 11 con lo real del día. El guion quedó en el chat.
- **Los pasos 7 y 9:** el bot de las carpetas GI y GR sigue sin su primer caso real.
  Primero con «Ensayo»; a Z: no se copia nada sin la orden de Yesid.
- **Que Yesid decida:** P-219, P-220, P-221 y lo nuevo de P-93. Siguen abiertas
  P-112, P-207, P-210.2, P-114, P-111, P-113 y P-110, que tocan el recorrido.
- **Mientras decide P-221:** una glosa ratificada no se re-analiza. El texto de
  ratificada ya lo trae la importación; se baja con «PDF radicable».
- **La glosa que la importación contesta con su propio texto fijo** (extemporánea o
  ratificada) todavía entra sin calificar. Calificarla ahí toca el cargue del libro;
  no se hizo en esta ronda.
- El Word de la guía no se regeneró.

#### LO QUE SIGUE

- Lo que mande Yesid del PC, paso por paso.
- La fase 3 de «Radicación y plazos» (reconocer documentos por su contenido).

#### CHANGELOG

- `app/services/asistente_radicacion.py`: `SIN_RADICAR` y `marcadas_por_lista`.
- `app/services/radicar_marcas.py`: `claves_vivas` y `en_claro`.
- `app/api/routers/informe_radicacion_y.py`: `ya_marcadas` en cada hallazgo y `marca`
  en cada fila de la lista y en el detalle de la factura (`MarcaDelRadicadorOut`).
- `app/services/auto_responder_service.py`: `_calificar_el_escrito`, en los tres
  caminos que escriben una respuesta.
- `app/services/recepcion_service.py`: solo un comentario, donde la fila de la
  ratificación pisa las fechas (por qué no se conserva la de radicación).
- `static/index.html`: `paOtrasGlosasDeLaFactura`.
- `static/v2/v2-asistente-radicacion.js`, `static/v2/v2-bandeja.js` y
  `static/v2/v2.css`: la marca del radicador, el letrero de «Sin calificar», el de
  «Abiertas» vacía y la tarjeta del paso.
- Guía (2.3, 3.2 y 3.3) y registro (P-93, P-219, P-220 y P-221).
- Pruebas nuevas: `tests/test_services/test_el_contestado_automatico_llega_calificado.py`
  (11), `tests/test_frontend/test_lo_que_salio_al_recorrer_la_cadena.py` (17), 7 en
  `tests/test_api/test_paquete_radicacion_api.py` y 2 en
  `tests/test_api/test_revision_f_reimportar_recepcion.py`.
