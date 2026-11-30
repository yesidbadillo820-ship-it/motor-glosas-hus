### Plan del fin de semana: los errores que se callaban, las puertas, los avisos, la prueba rápida, un solo tablero y el boceto de DAN azul noche (27-11) (Claude Code)

Yesid mandó el 27-11-2026 el plan del fin de semana, para hacer «de corrido, tarea por
tarea, sin parar a preguntar». Se mide contra la rama motor-glosas del commit 3be6b9b5.
La rama del tema es `opencode/errores-tragados`, sacada de `origin/motor-glosas`.

**Las casillas del plan:** A1 ✔ · A2 ✔ · A3 ✔ · A4 ✔ · A5 ✔ · B1 ✔ · B2 ✔ y B3 ✔ (no
se reprodujo; queda escrito por qué) · B4 ✔ · C1 ✔ (el archivo de proceso viejo no
existe) · C2 ✔ · C3 ✔ · D1 ✔ · D2 ✔ · E1 ✔ · E2 ✔ · E3 ✔ · **F1 APLAZADA** (abajo, por
qué).

**Hecho:**

- **A1 · El medidor de errores tragados** (`tools/radiografia_errores.py`). Lista cada
  sitio donde el código atrapa un error y no hace nada que se vea, con su archivo, su
  línea y su clase (radicación, estado, plata o adorno). Tarda unos 4 segundos y deja
  `artifacts/revisar/errores_tragados.csv`, que no se sube al repositorio.
  - En la base medida da 296 en `app/` (el número del diagnóstico) y 569 contando
    `tools/`. Hoy daba 593 antes de A2.
  - Las cifras por archivo del plan no salen con ninguna forma de contar: se usa la
    del medidor.
- **A2 · Los cuatro robots de respuesta ya no dan por enviada una factura que el portal
  no confirmó.** Son FOMAG (ratificadas), SIMED, COOSALUD y DGH. Lo que el portal no
  confirma queda **NO_CONFIRMADA**, con la línea «[RADICACION] factura X: no se pudo
  <paso>» en el registro, y el resumen del lote cuenta cuántas quedaron así.
  - **SIMED.** «OK_SIN_DIALOGO» (el portal no dijo nada después del botón verde)
    ahora es NO_CONFIRMADA. El radicador del SIMED la daba por RADICADA porque el
    estado llevaba la palabra «OK»; ahora solo cuenta el «OK» de verdad.
  - **SIMED, los soportes.** Si «Iniciar subida» no se deja oprimir, ya no se calla:
    la factura sale NO_CONFIRMADA y dice qué objeción quedó sin soportes. Le pasó a la
    HUS564583 el 19-10.
  - **COOSALUD.** «TERMINADA_SIN_CARTEL» (no salió el cartel de cierre) ahora es
    NO_CONFIRMADA. El motor la contaba como éxito del lote, y `--saltar-csv` la
    saltaba como si estuviera cerrada; ahora se vuelve a mirar.
  - **SIMED y COOSALUD, el lote cortado.** Si la sesión no volvía, el lote se cortaba
    callado: la factura que iba y las que faltaban desaparecían del reporte. Ahora
    quedan en el reporte, las que faltaban como **SIN_INTENTAR**, para volver a
    correrlas.
  - **FOMAG (ratificadas).** Un renglón sin su ✓ ya no cuenta como hecho, y después
    de GUARDAR RESPUESTA se mira que Horus vuelva a la lista. Antes daba OK sin mirar.
  - **DGH.** «GRABADO_SIN_DIALOGO» ahora es NO_CONFIRMADA, con el aviso de la factura.
  - **Los errores callados que quedan** en los cuatro robots (93) son de adorno, y
    cada uno lleva escrita su razón (`# adorno: …`).
  - **Pruebas.** 31 pruebas nuevas con el portal simulado caído; antes del arreglo,
    19 fallaban y 5 no arrancaban. En el área de los robots pasan 957. Ningún robot se
    corrió contra un portal.
- **El boceto de DAN azul noche.** A mitad de A2, Yesid preguntó si se podían poner
  temas como los de unas imágenes y pidió mejorar a DAN: «cambiarlo de color hacerlo
  mas bonito no como si fuera echo por powerpaint y de color azul oscuro blanco y
  negro». Se le hizo un boceto, sin tocar el motor: https://claude.ai/artifact/3Dg1qQRcubLUUp3uvewjpg.
  Trae los seis estados, el antes y el ahora, la barra, la caja de Analizar, el
  ingreso, el gorro de Navidad y ocho temas de muestra. Queda como P-265 en el
  registro.
- **A3 · El dictamen ya no sale LISTO si una revisión del motor se cayó.** Si la
  revisión de las citas fallaba a mitad del análisis, el error quedaba en un renglón
  que en el PC no se ve, y el escrito salía LISTO sin que se revisara una sola cita
  (la prueba nueva lo mostró con el código de antes). Ahora sale **NO LISTO**, con
  el motivo «Una revisión del motor no se pudo hacer: el escrito no está
  comprobado. Vuelva a analizarla». El motivo queda guardado con la glosa, así que
  la Bandeja también lo dice.
  - Con varios códigos en una glosa, si fallaba la nota de los que quedaban sin
    contestar, el escrito salía como si los contestara todos. Ahora va una nota que
    no puede fallar, y deja el escrito NO LISTO.
  - Otros 15 errores que el dictamen callaba ahora avisan en el registro: la malla,
    el catálogo de contratos o las instrucciones del gestor que no llegaron a la IA,
    entre otros. Los 32 restantes son de adorno, con su razón escrita.
  - No se agregó ninguna «red» de texto: el motivo es un dato, en la lista que ya
    existía (la regla de las redes de CLAUDE.md se cumple).
- **A4 · El arranque dice qué no cargó.** Si al prender el motor no cargan el banco
  HUS, las cláusulas literales o las plantillas, el registro lo dice con su
  etiqueta, y al final del arranque un aviso las nombra todas. Tres piezas que
  corren en cada petición (la que le dice al autodespliegue si hay alguien
  trabajando, la de la entidad y el cronómetro) ya no callan su error: avisan una
  vez cada una.
- **A5 · La guardia.** Una prueba nueva falla si alguien agrega un error callado
  sin aviso y sin escribir por qué (`# adorno: …`). Los que ya había quedan en una
  lista que solo puede bajar. Hoy hay 565 en `app/` y `tools/`: 172 revisados, con
  su razón escrita, y 393 sin revisar, en la lista. Se probó como pedía el plan:
  con uno de prueba falló, y al quitarlo pasó.
- **La batería del bloque A dio VERDE:** 33.726 pruebas pasan, 59 se saltan.
- **B1 · Las puertas conectadas.** Cada cosa que la página le pide al motor tiene
  quién la atienda, ahora en todos los archivos del navegador, incluidos siete que
  no se revisaban. Además, toda ruta que cambia datos pide saber quién es (el
  usuario o la llave de los robots). Hoy son 275, y solo dos no lo piden, cada una
  con su razón: la entrada (`/token`) y la pre-auditoría, que revisa por su cuenta.
- **B2 y B3 · Los botones.** **No se reprodujo** lo del diagnóstico (17 botones sin
  manejador y 34 rotos): los 762 botones de las seis páginas funcionan. La primera
  lectura marcó 15 sin manejador, y los 15 estaban conectados de dos formas que esa
  lectura no veía. Lo más probable es que al diagnóstico le pasara lo mismo. No se
  tocó ningún botón; queda una prueba que falla si aparece uno sin manejador.
- **B4 · Ningún archivo del motor sin su prueba.** Una prueba nueva carga los 379
  archivos de `app/` y mira que cada uno tenga su pieza principal. El que se agregue
  mañana entra solo.
- **C1 · «Dos motores peleando por el puerto», solo cuando de verdad son dos.**
  Cuando el autodespliegue reinicia, el motor viejo sigue vivo unos segundos después
  de soltar el puerto, y el aviso lo contaba como un segundo motor. Ahora solo cuenta
  el que de verdad atiende en el puerto. El plan pedía limpiar «el archivo de proceso
  viejo»: **no existe**, el motor no escribe ninguno. El «viejo» era el que se estaba
  cerrando, y ese ya no cuenta.
- **C2 · El vigía del motor ya no anuncia trabadas viejas.** Al arrancar anunciaba
  como causa de la caída una trabada de días atrás (en el PC salía la del 23-11).
  Ahora solo anuncia las de las últimas 24 horas. Las viejas pasan a
  `data/bucle_trabado_viejos/`, sin borrar nada.
- **C3 · Si falta la clave de IA, Inicio lo dice.** Sin ninguna clave, el motor
  arrancaba normal y fallaba al oprimir «Analizar». Ahora Inicio (página nueva)
  muestra «Hoy el motor no puede generar dictámenes: falta la clave de IA», con el
  nombre de la variable que falta. Nunca muestra la clave ni un pedazo de ella; el
  motor solo mira si está.
- **D1 · La prueba rápida.** `tools\PRUEBA_RAPIDA.cmd` (doble clic, sesión normal)
  corre en menos de 3 minutos «lo que cubre el cambio que se está haciendo», como
  pedía el plan. Son dos partes:
  - **una lista fija** (`tests/prueba_rapida.txt`, con su razón): el juego dorado, las
    guardias, las rutas y los botones de la página, los robots, el NO LISTO y el
    arranque;
  - **las pruebas que nombran lo que la rama cambió** frente a motor-glosas, con tope.
    Un archivo que nombran cientos de pruebas (`app/main.py`, `glosa_service.py`) se
    deja al gate, y la ventana lo dice.

  Dice la hora de inicio y la de fin, y termina en VERDE o ROJO. Con los 54 archivos
  que cambió esta rama: **1.649 pruebas en 1 min 55 s**. En la copia del motor del PC
  (`C:\motor-glosas\repo`) no pregunta a git (AGENTS.md): allá corre solo la lista
  fija. **No reemplaza al gate:** antes de fusionar se corre `VERIFICAR.cmd`.
  - **De paso, la batería entera quedó más rápida.** Al medir salió que dos pruebas
    (las rutas que llama `static/index.html`) tardaban 94 y 91 segundos cada una, por
    cómo buscaban las llamadas en la página. Ahora tardan 3 segundos entre las dos, y
    encuentran exactamente las mismas llamadas en las 29 páginas (comparado una por
    una).
- **D2 · Cuánto tarda la batería entera.** 27-11-2026, en el contenedor de Claude
  Code en la nube (Linux, 4 núcleos): 33.726 pruebas en **17 min 45 s**; el gate
  completo (formato, errores, juego dorado y batería) en **17 min 52 s**. Mientras
  tanto corrían otras pruebas cortas, así que el número limpio puede ser un poco
  menor.
  - **No cuadra:** `VERIFICAR.cmd` y CLAUDE.md todavía dicen «más de 13.800
    pruebas» y «menos de cuatro minutos». Ese número es de septiembre, y quizás del
    PC, que tiene más núcleos. El plan citaba «24 minutos», que venía de un comentario
    del CI. El tiempo del PC no se ha medido.
- **E1 · Un solo tablero: `PROYECTO.md`.** Los tres planes viejos
  (`MASTER_IMPROVEMENT_PLAN.md`, `PLAN_TRANSFORMACION_2026.md` y
  `PLAN_MOTOR_OCTUBRE_2026.md`, con su copia en Word) pasaron a `docs/historico/` con
  `git mv`, sin borrar nada, y esa carpeta tiene un README que dice qué fue cada uno.
  - `PROYECTO.md` dice arriba que es el único tablero y trae una sección nueva, «Qué
    falta y qué está bloqueado (27-11-2026)», con la fuente de cada punto, para que
    abrirlo alcance (así lo pedía el plan).
  - Las secciones viejas quedan, marcadas «13-08-2026, sin revisar».
  - CLAUDE.md decía que el tablero era `MASTER_IMPROVEMENT_PLAN.md`; ahora dice
    `PROYECTO.md`. El registro de decisiones cita el plan de octubre con su ruta
    nueva.
- **E2 · Todos los pendientes en un solo archivo.** `python tools/juntar_pendientes.py`
  lee la bitácora y junta cada «PENDIENTE» con su fecha, su hora y su tema, del más
  nuevo al más viejo.
  - Lo deja **fuera del repositorio**: en el PC, en
    `D:\USUARIO CARTERA\Documents\PENDIENTES DEL MOTOR\`. Si se le pide guardarlo
    adentro, no escribe y lo dice.
  - Con la bitácora de hoy: **480 pendientes, en 478 archivos**. Cuadra con el conteo
    a mano: hay 482 títulos «PENDIENTE», de los que 2 están vacíos.
  - Recoge también los que llevan algo más en el título, como «PENDIENTE (segundo
    piloto)» del acta 910 (09-11).
  - Un archivo que no se deje leer va al principio del reporte, con su razón.
  - Solo lee: no cambia la bitácora ni decide qué ya se hizo.
- **F1 · Partir `app/main.py`: APLAZADA.** El plan la dejaba «solo si sobra tiempo», y
  era lo primero que se cortaba si se hacía tarde. No sobró: la revisión contra el
  texto original del plan obligó a rehacer D1, E1 y E2. Nada de `app/main.py` se
  partió ni se movió.
- **E3 · El cierre.** La batería final (`scripts/verificar.sh`, el gate) dio **VERDE**
  sobre `b14b332f`: 34.145 pruebas pasan, 59 se saltan y ninguna falla. El formato,
  los errores y el juego dorado también pasan. Tardó 17 min 54 s (de 23:36 a 23:54,
  en el contenedor de 4 núcleos). Después se agregó G-64 al registro (abajo), y
  sus 952 pruebas, las que leen el registro, pasan. La rama se subió sin forzar, y el
  PR en borrador va contra motor-glosas.
- **G-64 en el registro: un solo tablero.** La frase de Yesid en el plan («PROYECTO.md
  (se queda como el único)») quedó como decisión en `docs/DECISIONES_DEL_AUDITOR.md`,
  para que ningún chat vuelva a abrir un plan aparte.

#### PENDIENTE
- **P-265.** Lo decide Yesid:
  - ¿DAN queda así?
  - ¿Ojos azul hielo o ámbar?
  - ¿Qué temas entran?
  - ¿Va ahora o cuando se cierre el plan? El plan dejaba fuera «rediseñar la
    pantalla, la paleta o el gato de Navidad».

  Hay dos choques con lo que ya estaba decidido. El azul oscuro cambia PN-68, que
  pedía verde y azul del logo. Y el texto que pegó dice que la Navidad no repinte
  toda la aplicación, lo contrario de MP-12: mientras no diga otra cosa, sigue MP-12.
- **Los estados viejos en la lista de éxitos.** «OK_SIN_DIALOGO» y
  «TERMINADA_SIN_CARTEL» siguen en la lista de éxitos del motor
  (`FACTURA_LOTE_ESTADOS_EXITO` y la pantalla de Radicar) solo por los lotes viejos;
  ya nada nuevo los escribe. Quitarlos pintaría en rojo los lotes viejos que no se
  confirmaron. Lo decide Yesid.
- **F1 · Partir `app/main.py` (aplazada).** Qué haría falta: separar el arranque, las
  semillas, los middlewares y la lista de routers en archivos propios, sin cambiar
  una línea de comportamiento, en un commit aparte y con la batería entera como red.
  Si sale ROJO, se revierte ese commit solo.
- **El lector de la bitácora junta de más.** `tools/juntar_bitacora.py` (el que pasa
  la carpeta a BITACORA.md) toma como «pendiente» todo lo que viene después del
  título PENDIENTE hasta LO QUE SIGUE o CHANGELOG, aunque en medio haya otros
  títulos. Hoy pasa en dos archivos: el de MP-13 (27-10) y el de la tanda 2 de la
  batería (10-11). Al juntarlos, esa narración quedaría en «3) PENDIENTE». No se
  tocó, porque cambia cómo se junta la bitácora; el lector nuevo de E2 ya no se
  equivoca.
- **La prueba rápida en el PC** no se ha medido: aquí tarda 1 min 55 s.
- **Mirarlo en el PC cuando se fusione** (aquí no se puede, porque no hay disco D:
  ni portales):
  - **C3:** allá sí hay clave de IA, así que Inicio no debe mostrar el aviso rojo.
    Si lo muestra, el motor no está viendo la clave.
  - **C1:** al reiniciar el autodespliegue ya no debe salir «2 motores peleando por
    el mismo puerto».
  - **C2:** los registros de trabadas viejas deben quedar en
    `data\bucle_trabado_viejos\`, sin aviso al arrancar.
- **Los 393 errores callados sin revisar** siguen en la lista de la guardia. Se
  revisan de a poco, cuando se toque cada archivo; la lista solo puede bajar.
- **El tiempo de la batería en el PC** no se ha medido (ver D2).

#### LO QUE SIGUE
- Yesid revisa y fusiona el PR de la rama `opencode/errores-tragados` (nadie más lo
  fusiona). Después, en el PC, con sesión normal:
  - poner el motor al día con `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
    y mirar lo de C1, C2 y C3 (en PENDIENTE);
  - correr una vez `tools\PRUEBA_RAPIDA.cmd` y anotar cuánto tardó;
  - correr una vez `python tools\juntar_pendientes.py` y abrir el archivo que deja en
    `D:\USUARIO CARTERA\Documents\PENDIENTES DEL MOTOR\`.
- F1 cuando haya tiempo, con la batería como red y en un commit aparte.
- P-265 (DAN azul noche y los temas) cuando Yesid decida.

#### CHANGELOG
- `tools/radiografia_errores.py` y `tests/test_tools/test_radiografia_errores.py`
  (nuevos); `.gitignore` con `artifacts/revisar/`.
- `tools/_sin_confirmar.py` (nuevo): `NO_CONFIRMADA`, `SIN_INTENTAR`,
  `aviso_radicacion()` y `resumen_sin_confirmar()`.
- `tools/responder_glosas_simed.py`:
  - `enviar_finalizar` devuelve NO_CONFIRMADA;
  - `subir_soportes_modal` devuelve el motivo;
  - `procesar_factura` lleva `sin_soportes`;
  - `main` anota la factura que tumba la sesión dos veces y el lote cortado.
- `tools/radicar_glosas_simed.py`: solo `resultado == "OK"` es radicada.
- `tools/responder_glosas_coosalud.py`:
  - `terminar_respuesta` devuelve NO_CONFIRMADA, con `SIN_CARTEL_DE_CIERRE`;
  - `--saltar-csv` sin TERMINADA_SIN_CARTEL;
  - el lote cortado.
- `tools/responder_glosas_fomag.py`:
  - `_guardar_fila` devuelve guardada, sin aviso o vacío;
  - `_horus_volvio_a_la_lista`, con `ESPERA_DEL_GUARDADO_S`;
  - `_set_page_size_max` devuelve el error;
  - `_filas_formulario` acepta `ilegibles`;
  - `_cargar_detalle_en_celda` devuelve False si el Guardar del cuadro no se deja
    oprimir;
  - `_esperar_adjunto` avisa cuando no ve «Adjunto cargado».
- `tools/responder_glosas_dgh.py`: `_responder_modal` devuelve NO_CONFIRMADA, y
  `procesar_factura` avisa con la factura.
- Las guías dicen NO_CONFIRMADA y SIN_INTENTAR:
  - `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`;
  - `docs/CONTEXTO_COOSALUD.md`;
  - `tools/README_responder_glosas_fomag.md`, que además decía SIN_FORMULARIO donde
    el robot escribe NO_EN_PESTANA;
  - `tools/buscar_gi_facturas.py`.
- `tests/test_tools/test_robots_no_confirmada.py` (nuevo, 31 pruebas).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-265, pendiente.
- **A3.** `app/services/marcas_de_bloqueo.py`: `motivo_revision_fallida()`.
  - `app/services/glosa_service.py`: `_revisiones_fallidas` recoge las revisiones
    que se cayeron (citas, redes finales, comilla sin cerrar) y suma el motivo a
    `_motivos_bloqueo`; la nota de los códigos sin contestar tiene su respaldo.
  - `app/api/routers/analizar.py` (`_veredicto_de_la_aceptacion`): lo mismo.
  - Avisos nuevos en `glosa_service.py`, `glosa_ia_prompts.py` y
    `app/api/routers/glosas.py`; los demás llevan `# adorno:`.
  - `tests/test_services/test_el_dictamen_sin_revision_no_sale_listo.py` (4).
- **A4.** `app/main.py`: `_semillas_que_fallaron` y el aviso `[ARRANQUE]`;
  `_avisar_una_vez()` en los middlewares de actividad, entidad y cronómetro.
  `tests/test_api/test_el_arranque_avisa_lo_que_no_cargo.py` (3).
- **A5.** `tests/test_calidad/` (nueva): `test_sin_errores_tragados.py` (6) y
  `errores_tragados_conocidos.json`. `tools/radiografia_errores.py` lee la razón
  (`# adorno:`) y rehace la lista con `--lista-conocida`.
- **B1.** `tests/test_frontend/test_puertas_conectadas.py` (4).
- **B2/B3.** `tools/radiografia_botones.py` (nuevo; deja
  `artifacts/revisar/botones.csv`) y
  `tests/test_frontend/test_cada_boton_tiene_manejador.py`.
- **B4.** `tests/test_calidad/test_cada_archivo_de_app_se_importa.py` (380).
- **C1.** `app/services/motor_proceso.py`: `_escucha_en()`; `motores_vivos` solo
  cuenta a los otros que escuchan en el puerto.
  `tests/test_services/test_motor_duplicado_sin_falsa_alarma.py` (4).
- **C2.** `app/services/vigia_del_bucle.py`: `AVISAR_HASTA_S` (24 h),
  `archivar_volcados_viejos()`, carpeta `bucle_trabado_viejos`.
  `tests/test_services/test_el_vigia_solo_avisa_lo_reciente.py` (4).
- **C3.** `app/services/proveedores_de_ia.py`: `estado_de_la_ia()`.
  `app/api/routers/health.py`: `puede_generar_dictamenes` y `faltan` en `ai`.
  `static/v2/v2-inicio.js`: `avisarSiNoHayIA()`.
  `tests/test_api/test_el_motor_dice_si_le_falta_la_clave_de_ia.py` (5).
- **D1.** `tools/PRUEBA_RAPIDA.cmd`, `tools/prueba_rapida.py` (lista fija y
  `pruebas_del_cambio()`, con `TOPE_POR_EL_CAMBIO` = 40 y `TOPE_POR_ARCHIVO` = 25),
  `tests/prueba_rapida.txt` y `tests/test_tools/test_prueba_rapida.py` (11).
  - `tests/test_frontend/test_el_portal_no_llama_rutas_que_no_existen.py`: `_LLAMADA`
    con `(?![\w$.])` después del nombre de variable (de 94 s a 0,1 s, mismas llamadas).
- **E1.** `git mv` de los tres planes a `docs/historico/` (y el `.docx`);
  `docs/historico/README.md`; `PROYECTO.md` con «Qué falta y qué está bloqueado»;
  CLAUDE.md (el tablero) y `docs/DECISIONES_DEL_AUDITOR.md` (dos rutas).
- **E2.** `tools/juntar_pendientes.py` (`leer_pendientes()`, `bloques_pendientes()`,
  `armar_reporte()`, `carpeta_de_salida()`), `tests/test_tools/test_juntar_pendientes.py`
  (8) y `bitacora/README.md` (cómo se usa).
- **E3.** `docs/DECISIONES_DEL_AUDITOR.md`: G-64 (un solo tablero), después de G-63.
