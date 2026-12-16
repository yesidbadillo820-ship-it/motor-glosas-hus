### Fotos de la entrada y robot Nueva EPS: cuatro pruebas que fallaban con el equipo cargado (14-12)

**14-12-2026, noche.** Yesid encargó arreglar cuatro de las seis fallas de la
verificación completa del 14-12, la que corrió para el
[PR #1526](https://github.com/yesidbadillo820-ship-it/motor-glosas-hus/pull/1526). Las
otras dos son de la prueba del aviso de versión nueva y se arreglan en otro chat. Las
cuatro pasaban solas y fallaron en un mismo tramo de unos 3 minutos, con el equipo muy
cargado.

**1. Las fotos de la entrada (dos pruebas).**
- **Qué pasaba.** En la primera medida, la página ya mostraba la foto 2 y no la 1.
- **La causa (comprobada).** La página cambia de foto cada 7 segundos. La prueba le pone
  a la página un reloj de mentiras, pero lo dejaba andando con la hora de verdad mientras
  la página cargaba y mientras se medía. Si eso tardaba más de 7 segundos, la foto 1 ya
  había pasado.
- **Cómo se comprobó.** Se hizo que las dos primeras fotos llegaran 8 segundos tarde.
  Con la prueba de antes falla siempre, con el mismo dato de la verificación: la foto 2
  activa y la 1 escondida. Con el arreglo pasa.
- **El arreglo.** El reloj de la página queda quieto desde antes de abrirla y solo
  avanza cuando la prueba lo adelanta. La página no se tocó: el defecto era de la prueba.

**2. El robot de Nueva EPS (dos pruebas: el simulacro y el masivo rápido).**
- **Qué pasaba.** El robot oprimió «Buscar» y el navegador no confirmó el clic en 10
  segundos. El robot se rendía ahí mismo («Timeout … performing click action») y se caía
  todo el simulacro, o todo el masivo.
- **Qué no era.** No era el portal lento. Con la copia del portal de las pruebas
  respondiendo hasta 2 segundos más lenta, las pruebas pasaron y ningún clic tardó más de
  0,3 segundos.
- **Cómo se reprodujo.** En la copia del portal, la página se queda ocupada 12 segundos
  justo cuando se oprime «Buscar». Con el robot de antes sale el mismo error de la
  verificación, palabra por palabra y en el mismo renglón del robot (1949). Y se vio lo
  importante: el clic no se pierde. La búsqueda corre apenas la página se desocupa, pero
  para entonces el robot ya se había caído.
- **La causa real.** El robot daba por perdido un clic que solo estaba demorado, sin
  mirar si la búsqueda había corrido.
- **El arreglo.** Si el clic en «Buscar» no se confirma a tiempo, el robot mira si la
  tabla cambió, como ya hacía después de cada búsqueda. Si cambió, sigue. Si no, oprime
  «Buscar» otra vez, hasta 3 veces. Si ni así cambia, se detiene con un mensaje claro:
  «El portal no atendió el botón «Buscar» …: vuelva a correr el mismo comando y sigue
  donde iba». El tiempo de espera del clic no se subió.
- Sirve también en el PC: si el computador se pone lento (antivirus, Excel, la red), el
  robot ya no se cae en la búsqueda. La guía del robot (`tools/LEEME_robot_nueva_eps.txt`,
  «SI ALGO FALLA») lo explica.

**Ensayo con el equipo cargado.** Se corrió la batería completa con el código de antes,
4 procesos, como la verificación. Al lado se repetían una y otra vez las dos pruebas de
Nueva EPS y las de las fotos.
- **Lo que dio.** 37 vueltas en 30 minutos, y ninguna falló. De 1.184 clics medidos, el
  más lento tardó 0,07 segundos. La memoria libre bajó hasta 0,8 GB, pero el sistema
  operativo no tuvo que matar ningún proceso.
- **Lo que no se pudo saber.** Con esta carga el equipo nunca se quedó quieto como el
  14-12. Por qué se quedó quieto ese día no quedó demostrado. Puede haber sido otro trabajo
  pesado al mismo tiempo, o la máquina de la nube detenida unos segundos, pero eso no se
  comprobó.
- **Otra falla, que no es de este encargo.** La batería de ese ensayo dio 4 fallas en
  otra prueba: `TestElUltimoDiaPedidoAparte`, en `test_certificados_nueva_eps.py`, la del
  robot de los certificados. La causa está comprobada: esa prueba lee la fecha de «hoy»
  (`HOY = date.today()`) cuando se carga el archivo, y el robot vuelve a leerla cuando la
  prueba corre. La batería cargó las pruebas el 14-12 a las 23:47 y esta corrió a las
  00:00:03 del 15-12, ya con la fecha cambiada (hora del equipo, UTC). Para el robot, el
  14-12 ya era un día pasado, y le quedó una duda que la prueba no esperaba. A las 00:18,
  sola, pasa: 10 de 10. No se tocó aquí. Queda en PENDIENTE.

**Verificación completa: VERDE.** Se corrió `bash scripts/verificar.sh` sola, sin nada
más al mismo tiempo, sobre el código del commit `131f60ef`. El commit siguiente solo
cambia esta nota.
- Formato y errores: bien.
- Juego dorado: 347 de 347.
- Batería: 40.651 pruebas pasan, 40 se saltan y ninguna falla, en 28 min 12 s. Pasaron
  también las del aviso de versión nueva, que arregla otro chat.
- Cobertura de `glosa_service.py`: 88,62 %, con el piso en 88,30 %.

**Lo que Yesid dijo de cómo se trabajan estas pruebas** quedó como G-74 en
`docs/DECISIONES_DEL_AUDITOR.md`, con sus frases. En su mensaje dijo «ver CLAUDE.md»,
pero esa regla no estaba escrita en ninguna parte del repositorio.

#### PENDIENTE

- **Yesid:** fusionar el PR de este arreglo cuando la verificación salga VERDE.
- **Sin probar en el portal real de FACTRAMED.** El cambio del robot solo actúa cuando el
  clic en «Buscar» no se confirma a tiempo. En la próxima corrida se mira el registro:
  si aparece «El navegador no confirmó a tiempo el clic en «Buscar»», debe seguir con
  «La búsqueda sí corrió: sigo».
- **Claude:** el robot de Nueva EPS hace otros cuatro clics con el mismo plazo duro, sin
  mirar después qué pasó: «Ingresar», la casilla y el «Aceptar» del aviso «Confirmo
  lectura», y el «Guardar» del modo ventana. Ninguno ha fallado. El de «Guardar» no se
  puede volver a oprimir a ciegas, porque guardaría dos veces: primero hay que mirar si
  guardó. Se arregla cada uno cuando haya con qué probarlo.
- **Claude:** la prueba `TestElUltimoDiaPedidoAparte` (certificados de Nueva EPS) falla
  si la batería cruza la medianoche. En el PC le pasaría a quien corra
  `tools\VERIFICAR.cmd` poco antes de las 12 de la noche. Se arregla haciendo que la prueba
  le fije al robot el día de «hoy», en vez de leer la fecha al cargar el archivo. Antes,
  una prueba que lo reproduzca (G-74). El `HOY` de arriba del mismo archivo, que usan las
  pruebas del robot completo, tiene la misma forma: se revisa en el mismo arreglo.

#### LO QUE SIGUE

- La prueba de los certificados que falla al cruzar la medianoche.
- Los cuatro clics del robot de Nueva EPS que quedaron pendientes, empezando por
  «Guardar», que es el que más pesa si falla.

#### CHANGELOG

- `tests/test_frontend/test_las_fotos_de_la_entrada.py`: `abrir()` hace
  `page.clock.pauseAt` después de `page.clock.install`. Ahora el reloj solo avanza con
  `runFor`. El escenario «inicio» demora 8 s las dos primeras fotos (`lentas`, `demora`
  en `page.route`) y anota cuánto tardó de verdad (`inicio_ms`). Prueba nueva
  `test_aunque_las_fotos_tarden_la_primera_medida_es_de_la_foto_1`: exige que la demora
  pase de `CADA` (7000 ms, leído del JS) y que la foto activa sea la 1. Sin el
  `pauseAt`, fallan 3 de 21, con los mismos datos de la verificación; con él pasan las 21.
- `tools/responder_glosas_nueva_eps.py`: función nueva `_oprimir_buscar` y constante
  `INTENTOS_BUSCAR = 3`. `buscar` la usa en vez de `boton.click()`. Ante un
  `PlaywrightTimeout` del clic, llama a `_esperar_cambio` (tabla o aviso nuevo, hasta
  `ESPERA_TABLA_S`). Si hubo cambio, sigue. Si no, vuelve a oprimir. Al último intento
  lanza `ErrorPortal`. El plazo del clic sigue siendo el de la página (30 s en el robot,
  10 s en las pruebas).
- `tests/test_tools/test_responder_glosas_nueva_eps.py`:
  - `PortalDeMentiras(buscar_ocupado_ms=…)`: la primera vez que se abre el buscador,
    un `mousedown` en «Buscar» deja la página ocupada esos milisegundos;
  - `self.buscador` pasó a ser el método `_buscador()`;
  - pruebas nuevas `test_simulacro_sigue_aunque_el_navegador_tarde_en_atender_buscar` y
    `test_masivo_sigue_aunque_el_navegador_tarde_en_atender_buscar`, con 12 s de
    ocupación. Con el robot de antes fallan las dos con «Locator.click: Timeout 10000ms
    exceeded … performing click action», en `buscar`. Con el arreglo pasan;
  - prueba nueva sin navegador `test_buscar_sin_confirmar_mira_antes_de_oprimir_otra_vez`:
    los tres caminos de `_oprimir_buscar`;
  - el archivo completo: 124 pruebas pasan.
- `tools/LEEME_robot_nueva_eps.txt`: renglón nuevo en «SI ALGO FALLA».
- `docs/DECISIONES_DEL_AUDITOR.md`: G-74.
