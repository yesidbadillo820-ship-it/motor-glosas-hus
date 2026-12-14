### Auditoría, Fase 2b, parte 2: el pedido a la IA, partido por dentro (11-12)

Sigue las órdenes de Yesid del 10-12 («sigue y no te detengas, completa todo el plan»;
«completame todo a mas tarde el sabado a las 6: pm»). Sale de la rama de la parte 1.

Lo que se hizo:

- **El pedido a la IA, en diez tramos.** `build_user_prompt` arma lo que recibe la IA para cada
  glosa. Después de la parte 1 era la función más grande de `app/`: 1.999 renglones. Quedó como
  coordinador, igual que `analizar`, en 133 renglones, con diez tramos de 135 a 263. Cada tramo
  tiene, tal cual, los renglones que estaban en la función.
- **Lo común de los tramos, en su propio archivo** (`app/services/tramos.py`). Vivía en
  `glosa_service.py`, y el pedido no lo podía usar de ahí. Pasó tal cual, y `glosa_service.py`
  lo usa con los mismos nombres.
- **No cambia nada.** La función, con sus tramos puestos donde se los llama, quedó idéntica a
  la de antes, sentencia por sentencia. Otro programa comparó el coordinador con las llamadas
  escritas. Las 147 pruebas que tocan el pedido pasan.
- **Las pruebas:**
  - una nueva mira que la función llame sus tramos en orden y que cada uno reciba lo que pide;
  - la del tope de 300 mide ahora también el archivo del pedido;
  - una que leía el pedido como texto ahora lo lee entero, con cada tramo en su sitio.
- **La batería completa:** VERDE: 39.720 pruebas pasan y 112 se saltan, en 22 min 39 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,60 % (el piso de la Fase 1.3 sigue en 88,30 %)

#### PENDIENTE

- La revisión del escrito de la IA (1.006 renglones) y su función anidada (524), en
  `glosa_service.py`.
- 27 funciones de más de 300 renglones en el resto de `app/`. La más grande es el arranque del
  motor (`lifespan`, 1.869), que pide su propio análisis: tiene un `yield` entre el arranque y
  el apagado, y los `ALTER` congelados de la Fase 4.1.
- Fusionar, en orden, los PR de las etapas 4 a 14 y después los de la Fase 2b (los fusiona
  Yesid).

#### LO QUE SIGUE

- La parte 3 de la Fase 2b: las funciones grandes que siguen en `app/`.

#### CHANGELOG

- `app/services/tramos.py`: nuevo, con `_NO_EXISTE`, `_Entradas`, `_tomar`, `_guardar`,
  `_guardar_campos` y `_con_lo_que_alcance`, movidos tal cual de `glosa_service.py`.
- `app/services/glosa_service.py`: los importa de `tramos.py`.
- `app/services/glosa_ia_prompts.py`: `build_user_prompt` como coordinador de diez tramos
  (`_el_pedido_…`), con sus tablas y sus tuplas de salidas.
- `tests/el_analisis.py`: `fuente_con_sus_tramos` y `TRAMOS_DE_LAS_FUNCIONES`.
- `tests/test_services/test_las_funciones_del_modulo_partidas_en_tramos.py`: nueva.
- `tests/test_services/test_las_funciones_del_motor_no_pasan_de_300.py`: mide también el pedido.
- `tests/test_services/test_lo_que_mostro_la_bateria_b5dd_contrato_revision.py`: lee el pedido
  entero.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3v.
- `PROYECTO.md`: la Fase 2b.
