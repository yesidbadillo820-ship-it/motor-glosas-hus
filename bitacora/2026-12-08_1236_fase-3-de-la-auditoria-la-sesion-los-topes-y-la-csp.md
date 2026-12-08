### La Fase 3 de la auditoría: la sesión, los topes y la CSP (08-12)

**07-12-2026 en la noche y 08-12-2026.** Es del frente del Motor de Glosas: el plan de la
auditoría de Yesid (P-311, `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3c). Después
de la Fase 1 (PR #1445), Yesid escribió: «Sigue implementaciones hasta corregir todo lo
solicitado no pares por la función de los PR que eso lo hago después y si algo sale mal
pues lo corregimos pero por el momento sigue trabajando y no pares». Quedó anotado en G-71
y en P-311. La rama sale de la de la Fase 1, para que las dos no choquen en los documentos.

**Lo que se hizo.**

- **Cerrar sesión y cambiar la clave anulan la sesión de verdad (3.3).** Antes, «Salir» solo
  borraba el token del navegador, y el token seguía sirviendo hasta vencer. Cambiar la clave
  tampoco botaba las sesiones abiertas. Ahora el token de entrada lleva la «vuelta» de
  sesiones de la cuenta. Cerrar sesión, cambiar la clave o que administración la cambie
  suben la vuelta, y los tokens anteriores dejan de servir en todos los equipos. Al cambiar
  la clave, la pantalla sigue con el token nuevo que le manda el motor.
  - No cambia la duración de la sesión (480 minutos): la decide Yesid.
  - No se tocan las llaves de integración de los programas (el que sincroniza los
    soportes): se anulan desactivando la cuenta, como dice su ayuda. Si no, un programa se
    caería cuando alguien cerrara sesión con esa cuenta.
  - Los tokens de antes del cambio siguen sirviendo hasta vencer (8 horas como mucho): nadie
    queda por fuera el día que se despliega.
- **Tope por minuto en las rutas de IA (3.4).** Hoy 13 rutas llaman a la IA. Tres ya tenían
  tope («Analizar», su camino asíncrono y el masivo), y diez lo tienen ahora: «Re-analizar»
  y la fila del lote, 60; «Refinar», el chat de la glosa, el asistente y la búsqueda, 30;
  generar un lote, probar los proveedores y su revisión, 6; el texto de una imagen, 20. Una
  guardia no deja entrar una ruta nueva de IA sin tope.
- **El inventario para la CSP (3.1).** `tools/inventario_en_linea.py` cuenta lo que las
  páginas traen escrito en el HTML. El 08-12: 987 manejadores (`onclick`…, 811 en la página
  de siempre), 2.833 `style="…"`, 14 scripts sin archivo, 19 bloques de estilo, 5 enlaces
  `javascript:` y ningún `eval`.
- **La CSP en modo «solo avisar» (3.2), apagada por defecto.** Encendida, el navegador no
  bloquea nada: le cuenta al motor qué habría bloqueado, y el motor lo cuenta sin guardar
  direcciones completas. Se enciende con `CSP_SOLO_AVISAR=1` para una sesión de prueba. No
  va encendida porque, con lo del inventario, cada uso de la página mandaría cientos de
  avisos al motor, que corre en un solo proceso.
- **De paso: el chequeo de los programadores (P-311, punto 2).** Pedía el del pre-análisis
  con un nombre que no tiene y decía «ok» siempre. Se arregló en los seis lugares. Cuando
  los programadores están apagados a propósito, dice «apagado a propósito» y no cuenta como
  falla. *Lo propuso Claude*; si Yesid quiere otra cosa, se cambia en un solo lugar.
- **De paso: «Cerrar sesión» de la paleta de comandos** iba a una dirección que el motor no
  tiene (error 405). Ahora usa el cierre de la página.

**Lo que salió mal en el camino, y cómo se arregló.**

- Cuatro pruebas del navegador se cayeron en el primer intento. La página de siempre usaba
  `logout()` para dos cosas: cuando la persona pulsa «Salir» y cuando la sesión ya se cayó
  (cada 401). Anular la sesión en el segundo caso botaba también la página nueva, que la
  tenía abierta afuera. Quedaron separadas: «cerrar sesión» (la persona lo pide: anula) y
  «la sesión se cayó» (solo limpia el navegador). Se comprobó que sin el cambio las mismas
  pruebas pasaban (37 de 37), y con el arreglo también.
- Con el tope por minuto, el motor no arrancaba en cinco archivos que escribían las
  anotaciones como texto (`from __future__ import annotations`). Se quitó esa línea, como ya
  decía `credenciales.py` que había que hacer.
- La primera batería completa salió ROJA, con 3 pruebas de 38.289. Ninguna era un daño del
  motor:
  - una prueba llamaba «Refinar» como función, sin la petición que exige el tope, y ahora
    se la pasa (nada del motor llama esas rutas como función);
  - la guardia de las puertas no aceptaba el buzón de la CSP sin sesión: entró como cuarta
    excepción, con su razón, y el buzón ahora solo cuenta mientras la CSP está encendida;
  - la prueba de la columna nueva buscaba la orden del arranque con un texto que el
    formateador había juntado, y ahora la lee con el árbol de Python.

**Cómo se probó.**

- Pruebas nuevas:
  - `tests/test_api/test_la_sesion_se_cierra_de_verdad.py`, con tokens de verdad: 17;
  - `tests/test_api/test_las_rutas_de_ia_tienen_tope.py`: 16;
  - `tests/test_services/test_estado_programadores.py`: 11;
  - `tests/test_api/test_la_csp_solo_avisa.py`: 11;
  - `tests/test_tools/test_inventario_en_linea.py`: 3.
- Se dañó a propósito cada protección: el token anulado que sigue sirviendo, cerrar sesión
  que no anula, «Refinar» sin tope, el apagado que cuenta como detenido, la CSP con
  `unsafe-inline` y el buzón que guarda la dirección completa. Las pruebas lo notaron las seis
  veces.
- Pasaron las pruebas que ya había de entrar, la clave, los usuarios y la pantalla (con las
  del navegador: 3.945), y las del sistema y la salud (2.496).
- Batería completa (`bash scripts/verificar.sh`) en el commit `4981de7b4`, en una copia
  limpia: **VERDE**. Pasaron 38.290 pruebas, con 84 omitidas, y los 347 casos del juego
  dorado, en 38 min. La cobertura de `glosa_service.py` dio 87,70 %, sobre el piso de
  87,3 %. La corrida anterior, en el commit sin los tres arreglos, había salido ROJA con
  esas 3 pruebas.

#### PENDIENTE
- Lo que decide Yesid de P-311: dónde entra el plan frente a F14 (punto 1), qué dice el
  chequeo con los programadores apagados (punto 2; hoy, la propuesta de Claude), la duración
  de la sesión (punto 3), SQLite o PostgreSQL (punto 4) y el piso de cobertura en el PC
  (punto 5).
- Encender la CSP de verdad: primero una sesión de prueba con `CSP_SOLO_AVISAR=1`, para ver
  qué avisa; después, mover los manejadores de la página de siempre, pantalla por pantalla.
- Probarlo en el PC después de fusionar: cerrar sesión en un equipo y ver que el otro pide
  entrar; cambiar la clave y seguir trabajando sin volver a entrar.

#### LO QUE SIGUE
- Fase 4 de la auditoría (Alembic con una prueba que compare los esquemas) y Fase 5
  (contratos de respuesta en las rutas de glosas más usadas), en sus ramas.
- Fase 2 (partir `analizar`), con la red de la Fase 1 corriendo en cada paso.

#### CHANGELOG
- `app/auth.py`: `LLAVE_DE_LA_SESION`, `TIPO_INTEGRACION`, `vuelta_de_sesion`,
  `datos_del_token_de_sesion`, `token_sigue_vigente` y `cerrar_las_sesiones`.
- `app/models/db.py` y `app/arranque/ciclo.py`: la columna `usuarios.version_de_sesion` (0
  para todas), y las claves que se cambian al arrancar cierran sus sesiones.
- `app/api/deps.py`: `get_usuario_actual` rechaza el token anulado (`SESION_CERRADA`).
- `app/api/routers/auth_router.py`: el login y la renovación llevan la vuelta; cerrar sesión
  y cambiar la clave la suben; cambiar la clave devuelve el token nuevo; la llave de
  integración lleva `tipo: integracion` y no la vuelta.
- `app/api/routers/usuarios.py`: la clave que pone administración cierra las sesiones.
- `app/core/por_detras.py`: un token anulado no aparta cupo.
- Topes por minuto en `glosas.py` (4), `chat_glosa.py`, `asistente_maestro.py`,
  `busqueda_semantica.py`, `vida.py`, `gobierno_ia.py` e `ia_status.py`. Todos menos
  `glosas.py` y `busqueda_semantica.py` dejaron `from __future__ import annotations`.
- `app/services/estado_programadores.py` (nuevo) y `app/api/routers/sistema.py`: el nombre
  de verdad del programador del pre-análisis y el estado «apagado a propósito».
- `tools/inventario_en_linea.py` (nuevo).
- `app/services/csp_reportes.py` y `app/api/routers/csp_reportes.py` (nuevos; el buzón
  solo cuenta con la CSP encendida), `app/arranque/rutas.py` y
  `app/core/cabeceras_seguridad.py` (`CSP_SOLO_AVISAR`).
- `tests/test_frontend/test_puertas_conectadas.py`: el buzón de la CSP, cuarta excepción de
  las rutas sin sesión (eran tres como mucho; ahora cuatro, cada una con su razón).
- La pantalla: `cerrarSesion()` en `static/index.html`, `V2.cerrarSesion` en
  `static/v2/v2-base.js`, la paleta de `static/sinac-ux.js`, `static/preauditoria.html` y
  `static/importar-masiva.html`. Al cambiar la clave, las dos páginas guardan el token nuevo.
- `tests/test_frontend/test_una_sola_pagina.py`: el botón «Salir» ahora es `cerrarSesion()`.
- Documentos: `docs/AUDITORIA_DEL_MOTOR_07122026.md` (sección 3c), `PROYECTO.md` (Fase 3)
  y `docs/DECISIONES_DEL_AUDITOR.md` (P-311 y G-71).
