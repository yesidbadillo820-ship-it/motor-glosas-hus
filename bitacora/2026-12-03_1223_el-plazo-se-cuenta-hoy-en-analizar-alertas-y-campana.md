### El plazo se cuenta hoy: «Analizar», las alertas, la campana y el correo (03-12)

**03-12-2026.** Yesid confirmó que desplegó lo de la mañana (#1399): «ya desplegué y
abre, sigue con lo pendiente». No dijo si miró el disfraz, las letras o la landing.

De lo pendiente se tomó lo que se podía resolver sin el PC. Estaba anotado dos veces
(01-12 y 03-12): la misma factura de POSITIVA (HUS0000573099) decía «2 DÍAS» en la
Bandeja y «Vence en 10 días» en el asistente de «Analizar».

**La causa.** La Bandeja y Vencimientos cuentan los días cada vez que se abren: 15 días
hábiles desde que llegó la glosa (PN-24). El asistente de «Analizar», el panel de
alertas, la cifra «pendientes» de la cabecera, la campana y el correo de alertas leían
un número guardado, que se escribe una vez y no se vuelve a contar. Y ese número no
siempre es el plazo del hospital:
- «Analizar» guarda lo que le quedaba a la **entidad** de sus 20 días cuando glosó;
- la importación guarda los días hasta el VENCE del libro, el día en que se importó.

Lo más serio era el aviso. El motor escogía con ese número las glosas que están contra
el reloj: una glosa guardada con «10» no entraba nunca, aunque ya estuviera vencida. Es
el mismo modo de falla de las tres facturas de junio ($20.054.751, descubiertas 45 días
tarde).

**Lo que se hizo:**
- **Una sola cuenta.** Lo que se le dice a una persona de una glosa sale de un solo
  sitio: los días de hoy mientras la glosa siga en juego, con la regla de Vencimientos.
- **El asistente de «Analizar»** dice lo mismo que la Bandeja. A la glosa que ya no
  corre (radicada en la entidad, levantada, anulada…) le dice «CERRADA · El plazo del
  hospital ya no corre», en vez de «vencida hace 60 días».
- **El aviso de lo que está contra el reloj** escoge con los días de hoy y con la misma
  condición de «Vencidas» de la Bandeja. Ya no trae las copias que el motor escondió
  por repetidas. De ahí salen el panel de alertas, la cifra «pendientes» y el correo.
- **El correo de alertas** escribe los días de hoy. El de Vencimientos escogía bien,
  pero escribía el número guardado: «VENCIDA» con «10 días» al lado.
- **La campana** de la cabecera cuenta con los días de hoy:
  - críticas, de 0 a 3 días hábiles, que es el umbral del área (PN-24);
  - vencidas, por debajo de 0 (PN-23).

  Una glosa en su último día no salía en ninguna de las dos. El rótulo decía «(<48h)»
  fijo; ahora dice el umbral que manda el motor.
- También traen los días de hoy la glosa abierta, el historial, el expediente de la
  factura y la bandeja del piloto automático.
- **El aviso es más liviano:** no trae los textos largos de cada glosa (el dictamen, la
  glosa original), porque solo cuenta días.

**Cómo se probó:**
- 67 pruebas nuevas, con el caso de POSITIVA: guardado «10», y hoy quedan 2.
- Una de ellas compara, con 27 límites distintos, que la consulta de la base escoge las
  mismas glosas que la cuenta glosa por glosa.
- Se deshizo el arreglo pedazo por pedazo (28 veces) y las pruebas lo notaron todas.
- Pasan las 5.524 pruebas de los 215 archivos vecinos.
- **La batería completa, dos veces:**
  - sobre esta rama con la rama principal al día (#1400): **ROJA por una sola prueba**,
    y no es de este cambio. Es la guardia de los errores callados
    (`test_no_hay_except_mudos_nuevos`), por un `except` de
    `tools/consolidar_certificados_nueva_eps.py` que entró con el #1400 del chat de
    NUEVA EPS. En la rama principal sola falla igual. Lo demás pasó: 36.758 pruebas, 67
    omitidas y los 347 casos del juego dorado;
  - sobre esta rama con el arreglo de ese chat encima (su PR #1401, en `dc6926d76`):
    **VERDE**. Pasaron 36.776 pruebas, con 76 omitidas, y los 347 del juego dorado, en
    19 min 2 s.

**Lo que no se tocó.** Quedan 152 sitios en 15 archivos que nombran el número guardado:
tableros y estadísticas de la página de siempre, y rutas que ninguna pantalla llama. Un
candado los cuenta por archivo: pueden bajar, no subir.

#### PENDIENTE
- **El PR se abrió después de fusionado el #1401.** Yesid lo fusionó el 03-12 y dijo
  «sigue con lo de la página». Se trajo la rama principal: lo que quedó es igual a lo
  que ya había pasado la batería en VERDE, salvo tres notas de bitácora (.md). Por eso
  no se repitió la batería entera: se corrieron las pruebas que leen las notas, la
  guardia de los errores callados y las del plazo.
- **En el PC, después de fusionar:** abrir «Analizar» con una glosa de la Bandeja y ver
  que los dos dicen los mismos días. Y mirar la campana.
- **Lo decide Yesid (P-305):** en la campana, «mías» sigue siendo lo de antes: las
  glosas con el correo del gestor y en estado PENDIENTE. La Bandeja usa otra regla
  («Las mías», P-237). Falta que diga si la campana debe usar la de la Bandeja.
- Los 152 sitios que quedan se pasan a la cuenta de hoy, o se apagan, cuando el mapa de
  uso de las rutas (F8) diga cuáles siguen vivas.
- La revisión antes de radicar (`validar_pre_radicacion`) saca los días transcurridos
  del número guardado (20 menos ese número). Con una glosa importada, esa cuenta no es
  la de la entidad. No se tocó: cambia un puntaje, y va con el paso anterior.

#### LO QUE SIGUE
- El 02-01-2027, con el mapa de uso (F8), seguir con los sitios que quedan.

#### CHANGELOG
- `app/services/vencimiento_dinamico.py`: `dias_para_mostrar(glosa)`.
- `app/services/bandeja_glosas.py`: `con_plazo_hasta(dias)`; `_vencidas()` sale de ahí.
- `app/repositories/glosa_repository.py`: `alertas_proximas` con `con_plazo_hasta`, sin
  las duplicadas ocultas y sin traer los textos largos (`_textos_largos`).
- `app/api/routers/glosas.py`: `/glosas/alertas`, el historial (los dos), la glosa
  abierta, el expediente, la exportación de 22 columnas, el playbook y el asistente
  (`asistente_ficha`, con el nivel CERRADA).
- `app/api/routers/alertas.py`: `/alertas/proximas`.
- `app/services/alerta_service.py`: `_con_los_dias_de_hoy`, para el HTML y el texto.
- `app/services/notificaciones_usuario.py`: críticas y vencidas con las condiciones de
  la Bandeja, y `umbral_dias`.
- `app/services/expediente.py` y `app/services/autopilot_service.py`: los días de hoy.
- `static/index.html`: el color del nivel CERRADA y el rótulo de las críticas.
- `tests/test_api/test_el_plazo_vivo.py` (67 pruebas, con el candado).
- `docs/DECISIONES_DEL_AUDITOR.md` (P-305) y `PROYECTO.md`.
