# La auditoría del motor de Yesid (07-12-2026)

Yesid auditó el motor y mandó los hallazgos al chat el 07-12-2026: «bueno aparte de lo
pendiente le hice una auditoria a el motor y estos son los hallazgos que encontre». Son
diez hallazgos (4.1 a 4.10) y un plan en seis fases. El texto completo, tal como llegó,
está al final (sección 5), para que no se pierda con el chat.

- Claude comprobó cada hallazgo contra el código ese mismo día: sección 1.
- Lo que vio de paso, que la auditoría no trae: sección 2.
- La Fase 0 («esta semana: tapar y medir») se hizo de una vez, por G-71, en la rama
  `opencode/auditoria-fase-0`: sección 3.
- La Fase 1 (la red del dictamen) se hizo esa misma noche, en la rama
  `opencode/auditoria-fase-1`: sección 3b.
- La Fase 3 (la sesión y el navegador), en parte, entre esa noche y el 08-12, en la rama
  `opencode/auditoria-fase-3`: sección 3c.
- La Fase 4.1 (Alembic como única vía del esquema), el 08-12, en la rama
  `opencode/auditoria-fase-4`: sección 3d.
- La Fase 5 (orden), en lo que no necesita el PC, el 08-12, en la rama
  `opencode/auditoria-fase-5`: sección 3e.
- La Fase 2 (partir `analizar`), su primera etapa, el 08-12, en la rama
  `opencode/auditoria-fase-2`: sección 3f.
- La Fase 2, su segunda etapa, el 08-12, en la rama
  `opencode/auditoria-fase-2-etapa-2`: sección 3g.
- La Fase 4.3, segunda parte (conciliación, agenda y radicación), el 08-12, en la rama
  `opencode/auditoria-fase-4-3`: sección 3h.
- La Fase 2, su tercera etapa, el 08-12, en la rama
  `opencode/auditoria-fase-2-etapa-3`: sección 3i.
- La Fase 2, su cuarta etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-4`: sección 3j.
- La Fase 2, su quinta etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-5`: sección 3k.
- La Fase 2, su sexta etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-6`: sección 3l.
- La Fase 2, su séptima etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-7`: sección 3m.
- La Fase 2, su octava etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-8`: sección 3n.
- La Fase 2, su novena etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-9`: sección 3o.
- La Fase 2, su décima etapa, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-10`: sección 3p.
- La Fase 2, su etapa 11, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-11`: sección 3q.
- La Fase 2, su etapa 12, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-12`: sección 3r.
- La Fase 2, su etapa 13, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-13`: sección 3s.
- La Fase 2, su etapa 14, el 10-12, en la rama
  `opencode/auditoria-fase-2-etapa-14`: sección 3t.
- La Fase 2b (ninguna función del motor de más de 300 renglones), su primera parte, entre
  el 10 y el 11-12, en la rama `opencode/auditoria-fase-2b-1`: sección 3u.
- La Fase 2b (ninguna función del motor de más de 300 renglones), su segunda parte, el
  11-12, en la rama `opencode/auditoria-fase-2b-2`: sección 3v.
- La Fase 2b (ninguna función del motor de más de 300 renglones), su tercera parte, el
  11-12, en la rama `opencode/auditoria-fase-2b-3`: sección 3w.
- La Fase 2b (ninguna función del motor de más de 300 renglones), su cuarta parte, el
  11-12, en la rama `opencode/auditoria-fase-2b-4`: sección 3x.
- Lo que decide Yesid quedó en P-311 de `docs/DECISIONES_DEL_AUDITOR.md`: sección 4.
- El plan, con sus casillas, está en `PROYECTO.md`, en «La auditoría del motor».

## 1. Lo que comprobó Claude, hallazgo por hallazgo

Contra el código de `motor-glosas` del 07-12-2026 (commit `008c2e99d`). Los renglones
pueden correrse unos pocos con los cambios que vengan.

| Hallazgo | ¿Cuadra? | Lo que se vio |
|---|---|---|
| 4.1 `analizar` es una sola función gigante | **Sí** | 9.328 renglones (`app/services/glosa_service.py:16925` a `:26252`), en un archivo de 29.112 renglones con 442 funciones. Contado con el árbol de Python, no a ojo |
| 4.2 La sesión vive en el navegador, sin CSP | **Sí** | El token se guarda en `localStorage` (`static/index.html:9326`, `hus_token`) y dura 480 minutos (`app/core/config.py:94`). No hay CSP, y `app/core/cabeceras_seguridad.py:45` dice por qué. **Además:** al cambiar la clave se anota `password_changed_at` (`app/api/routers/auth_router.py:143`), pero nada lo mira al validar el token, así que cambiar la clave no bota las sesiones abiertas |
| 4.3 No se mide la cobertura | **Sí** | No había `pytest-cov` en `requirements-dev.txt`, `pytest.ini` ni el CI. Medida el 07-12 (`docs/COBERTURA_LINEA_BASE_07122026.md`): las pruebas recorren el **89,5 %** de los renglones de `app/`; `glosa_service.py`, el 87,7 %. La señal de la auditoría no se cumplió: `preauditoria_service.py` (en 6 archivos de prueba) queda en 94,0 %, y `paquete_coosalud.py` (en 4), en 89,2 %. Lo menos probado: `extractor_clausulas_contrato.py`, 8,5 % |
| 4.4 Dos rutas públicas cuentan de más | **Sí** | `/sistema/healthcheck-profundo` devolvía el error de la base, y `/sistema/ia-presence`, el largo de cada clave. Arreglado (sección 3) |
| 4.5 El esquema se arma a mano al arrancar | **Sí** | `Base.metadata.create_all` (`app/arranque/ciclo.py:58`) y 38 `ALTER TABLE` en ese archivo. Alembic tiene una sola migración (`alembic/versions/ca03329c3e5b_estado_inicial_esquema.py`). La migración de emergencia era solo de PostgreSQL: en SQLite respondía 200 con el error adentro. Desde el 07-12 responde 409 (sección 3) |
| 4.6 Un solo archivo SQLite y un solo proceso | Sin medir | La base por defecto es SQLite (`app/core/config.py`). Los 911 lugares con consultas dentro de un bucle no se volvieron a contar: eso necesita el guion de la auditoría |
| 4.7 Dos pantallas para lo mismo | **Sí, y ya se sabía** | Desde PN-17 (29-10-2026) la página nueva es la principal, y desde PN-20 (30-10) la de siempre solo se abre dentro de ella (`app/api/routers/pwa.py`). `static/index.html` pesa 2,36 MB (41.501 renglones). Lo que falta es retirar la vieja pantalla por pantalla |
| 4.8 El límite de peticiones cubre poco | **En parte** | Las cuatro rutas de analizar **sí** tienen tope: `app/api/routers/analizar.py:2781` (60 por minuto), `:3292` (el masivo, 6), `:3396` (60) y `:5036` (extraer soportes, 60). Hay 10 topes en total. Sin tope quedan, por ejemplo, «Refinar» y las exportaciones: no se revisaron una por una |
| 4.9 Deuda de higiene | **En `app/`, ya estaba resuelto** | Claude contó 192 `except` cuyo cuerpo es solo `pass` en `app/`: todos llevan un comentario en el renglón del `except`, en el de arriba o en el del `pass`. Y una prueba (`tests/test_calidad/test_sin_errores_tragados.py`, con `tools/radiografia_errores.py`) no deja entrar uno nuevo sin razón. De `open()` de texto sin codificación queda uno en `app/` (`app/services/backup_sqlite.py:73`), y es una prueba de permiso que no escribe nada: no hay qué arreglar |
| 4.10 Los documentos de auditoría quedaron viejos | **Sí** | `AUDITORIA.md`, `ARCHITECTURE.md` y `AUDIT_CHECKLIST.md` son del 20-05-2026 (se tocaron por última vez el 04-06). Desde el 07-12 dicen arriba que son históricos (sección 3) |

**Las cifras de la radiografía (sección 5, punto 2).** Las que se volvieron a medir:

- Rutas: el motor arrancado monta **1.039** (1.037 funciones; dos se montan dos veces, en
  `/conciliaciones`). Las 862 de la auditoría se acercan a las 866 que se cuentan buscando
  `@router.get`, `@router.post`… en `app/`. Ninguna ruta tapa a otra: no hay dos con la
  misma dirección y el mismo método.
- Pruebas: la batería completa corrió **38.111 pruebas, más los 347 casos del juego
  dorado, en 19 minutos** (4 núcleos, 07-12-2026). Las 7.951 de la auditoría son funciones
  de prueba; muchas corren con varios casos cada una.
- Las rutas públicas (23) y lo demás no se volvieron a contar.

## 2. Lo que vio Claude de paso

1. **El chequeo «profundo» nunca miró el programador del pre-análisis.**
   `/sistema/healthcheck-profundo` pide `_task` a `app/services/ia_auditora_proactiva.py`,
   que lo llama `_SCHEDULER_TASK` (`:36`). La pregunta falla siempre, el error se calla y
   la respuesta dice «ok». El mismo nombre equivocado está en otros cuatro lugares de
   `app/api/routers/sistema.py`. Ya lo habían visto `docs/MANUAL_ARQUITECTURA_SINAC_OS.md`
   y `docs/CONTRATO_CONSTRUCCION_SINAC_OS.md`. **No se tocó:** cuando los programadores
   están apagados a propósito (`DISABLE_SCHEDULERS=1`), el chequeo diría «degradado»
   siempre, y qué debe decir entonces lo decide Yesid (P-311).
   **Arreglado después (sección 3c):** los seis lugares piden el nombre de verdad, y el
   apagado a propósito tiene su propio estado, que no es una falla.
2. **El «1.1 casos de oro» del plan ya existe.** El juego dorado
   (`tests/golden/casos_glosas.json`) tiene 347 papeles reales y corre gratis en cada
   batería (`scripts/verificar.sh`, paso «Juego dorado»), desde el 21-09-2026 (CLAUDE.md,
   «Cada caso real se graba»). Lo que sí faltaba de la Fase 1 era 1.2 y 1.3 (hechos esa
   misma noche, sección 3b).
3. **«No se ejecutó la suite completa: tardaría más de lo que permite este espacio».**
   Aquí corre entera en 19 minutos, y en el PC, con `tools\VERIFICAR.cmd`.

## 3. La Fase 0, hecha (rama `opencode/auditoria-fase-0`)

| # | Qué pedía | Qué se hizo | Cómo se comprueba |
|---|---|---|---|
| 0.1 | Que las dos rutas públicas no den detalle técnico | `healthcheck-profundo`: si la base falla, la respuesta dice `{"ok": false}` y el error va al registro del servidor. `ia-presence`: solo dice si cada clave llegó y cuál es el proveedor primario (lo que mira el indicador de la pantalla); ya no el largo de las claves ni la nota interna | `tests/test_api/test_healthcheck_profundo.py` y `tests/test_api/test_ia_presence_no_muestra_las_claves.py` |
| 0.2 | La línea base de cobertura | `pytest-cov` en `requirements-dev.txt`, y la medición de `app/` con la batería completa: 89,5 % (`app/services`, 91,6 %; `app/api`, 84,9 %) | `docs/COBERTURA_LINEA_BASE_07122026.md` y, archivo por archivo, el `.csv` del mismo nombre |
| 0.3 | Los documentos de mayo, marcados como históricos | Los tres dicen arriba que son históricos y dónde está lo vigente; `AUDIT_CHECKLIST.md` trae el estado de sus pendientes, con dónde se ve | Leer el comienzo de los tres |
| 0.4 | Los `except: pass` y los `open()` sin codificación | Medido: en `app/` no quedaba nada por arreglar (sección 1, 4.9) | `tests/test_calidad/test_sin_errores_tragados.py` |
| 0.5 | La migración de emergencia | En SQLite responde 409 antes de tocar la base, con un mensaje que dice por qué | `tests/test_api/test_migracion_emergencia_solo_postgres.py` |

Cada arreglo se deshizo una vez a propósito, y las pruebas lo notaron (4 de 4).

## 3b. La Fase 1, hecha (07-12-2026 en la noche, rama `opencode/auditoria-fase-1`)

Yesid escribió «Sigue» después del informe de esa tarde. Claude lo entendió como seguir con
lo pendiente, sin parar (G-71). Dónde entra el plan frente a F14 sigue siendo de él (P-311,
punto 1): F14 necesita el PC, y esta fase no la estorba.

| # | Qué pedía | Qué se hizo | Cómo se comprueba |
|---|---|---|---|
| 1.1 | 10 a 15 casos reales guardados como «casos de oro» | Ya existía: el juego dorado, con 347 papeles reales (sección 2, punto 2) | `tests/test_golden_set.py`, paso «Juego dorado» del gate |
| 1.2 | Congelar lo que entra y lo que sale de `analizar` | `tools/contrato_de_analizar.py` saca el contrato del código (el formulario de `/analizar` y `/analizar/async`, `GlosaInput`, la firma de `GlosaService.analizar`, `GlosaResult`) y de siete análisis de ensayo con la IA fingida (la forma de la respuesta real, con las llaves de cada recuadro y sin valores). Lo guarda `tests/golden/contrato_de_analizar.json` | `tests/test_api/test_el_contrato_de_analizar.py`: si cambia un campo, dice cuál y cómo regrabar. Comprueba también que cada campo que manda la pantalla lo reciba la ruta |
| 1.3 | Medir la cobertura de `glosa_service.py` y un umbral que no baje | El gate del contenedor (`scripts/verificar.sh`) corre la batería midiendo ese archivo, y `tools/piso_de_cobertura.py` la compara con el piso de `tests/golden/piso_de_cobertura.json` | Si baja del piso, el gate sale ROJO. Medido el 07-12 en la batería de este cambio: 87,70 % (7.129 de 8.129 renglones), igual que la línea base. Piso: 87,3 % |

**Lo que cubre el contrato, y lo que no.**

- Cubre los nombres, los tipos, si son obligatorios, los valores por defecto, los límites
  (como los 50.000 caracteres del texto de la glosa) y las reglas que limpian lo que entra.
  De lo que sale, cubre las llaves de cada recuadro (`confianza`, `auto_pilot`,
  `evidencia_soportes`…), que el código declara como un diccionario suelto.
- No cubre los valores: lo que dice el escrito lo cuida el juego dorado (1.1).
- No entran «Re-analizar» (`/glosas/{id}/reanalizar`) ni el CSV de `/analizar/masivo`.
  Las dos llegan al mismo `GlosaService.analizar`, cuya firma sí está; si se quieren,
  se agregan igual.
- Los análisis de ensayo no tocan nada del equipo: la carpeta de soportes del hospital se
  cambia por una vacía, y el quality gate y los campos estructurados van apagados. Así la
  forma sale igual en el contenedor y en el PC.

**Lo que cuesta el piso.** Medir alarga la batería. En los 313 archivos de pruebas de
servicios que más usan `glosa_service.py` (9.983 pruebas), de 155 s a 191 s (07-12). En la batería completa del gate,
en el mismo contenedor y el mismo commit, de 20 min 46 s sin medir a 24 min 5 s midiendo: 3 min 19 s más (16 %). Por eso el gate del PC no la mide (P-311, punto 5).

**Cómo se probó.** Se dañó a propósito el contrato de cinco maneras: un campo de
`GlosaResult` con otro nombre, el tope del texto de la glosa en 5.000, la ruta asíncrona
sin `concepto_id`, una llave del recuadro de riesgo con otro nombre y una regla de
`GlosaInput` quitada. La prueba lo notó las cinco veces. Con el piso, otras cinco: el gate
sin medir, el gate sin comparar, una baja que no frena, un `--subir` que baja el piso y el
gate del PC sin su nota. También las notaron las pruebas (`tests/test_tools/test_piso_de_cobertura.py`
y `tests/test_tools/test_verificar_prepara_herramientas.py`).

## 3c. La Fase 3, hecha en parte (07-12-2026 en la noche y 08-12-2026, rama `opencode/auditoria-fase-3`)

Después de la Fase 1, Yesid escribió: «Sigue implementaciones hasta corregir todo lo
solicitado no pares por la función de los PR que eso lo hago después y si algo sale mal
pues lo corregimos pero por el momento sigue trabajando y no pares». Esta rama sale de la
de la Fase 1, para que las dos no choquen en los documentos.

| # | Qué pedía | Qué se hizo | Cómo se comprueba |
|---|---|---|---|
| 3.1 | Inventario de los scripts y estilos en línea | `tools/inventario_en_linea.py` los cuenta archivo por archivo (solo lee). El 08-12: 14 scripts sin archivo, 987 manejadores (`onclick`…; 811 en `index.html`), 2.833 `style="…"`, 19 bloques `<style>`, 5 enlaces `javascript:`, ningún `eval`. Los únicos orígenes de afuera: el CDN de Tailwind y la página de venta | `tests/test_tools/test_inventario_en_linea.py` |
| 3.2 | CSP por nonce o hash, primero en modo «solo avisar» | La CSP en modo «solo avisar», sin `unsafe-inline`, con su buzón (`POST /csp-reporte`, público, con tope por minuto) y lo contado para administración (`GET /sistema/csp-reportes`). **Apagada por defecto**: con lo del inventario, cada uso de la página mandaría cientos de avisos al motor, que corre en un solo proceso. Se enciende con `CSP_SOLO_AVISAR=1` para una sesión de prueba | `tests/test_api/test_la_csp_solo_avisa.py`: apagada por defecto, solo en las páginas, sin `unsafe-inline`, el buzón guarda el origen y no la dirección (que puede traer un número de factura), y tiene tope |
| 3.3 | Revocación: «Cerrar sesión invalida el token de verdad; un cambio de clave bota las sesiones viejas» | El token de entrada lleva la vuelta de sesiones de la cuenta (`ses`, `app/auth.py`). Cerrar sesión, cambiar la clave o que administración la cambie suben la vuelta, y los tokens anteriores dejan de servir en todos los equipos. Al cambiar la clave, la pantalla sigue con el token nuevo que manda el motor. **No cambia la duración** (480 minutos, lo decide Yesid) **ni las llaves de integración** de los programas, que se anulan desactivando la cuenta | `tests/test_api/test_la_sesion_se_cierra_de_verdad.py`, con tokens de verdad: 17 pruebas |
| 3.4 | Topes por costo en las rutas de IA | Tope por minuto, por persona, en las 13 rutas que llaman a la IA. «Refinar», el chat, el asistente y la búsqueda: 30; «Re-analizar» y la fila del lote: 60, como «Analizar»; generar un lote, probar los proveedores y su revisión: 6; el texto de una imagen: 20 | `tests/test_api/test_las_rutas_de_ia_tienen_tope.py`: cada una con su tope, una guardia que no deja entrar una ruta nueva de IA sin tope, y la séptima prueba de proveedores en un minuto responde 429 |

**De paso.**

- **El chequeo de los programadores (P-311, punto 2):** los seis lugares de
  `app/api/routers/sistema.py` piden el nombre de verdad (`_SCHEDULER_TASK`). El chequeo
  profundo y las alertas dicen el estado: corriendo, apagado a propósito
  (`DISABLE_SCHEDULERS`, que no es una falla) o detenido, que sí degrada
  (`app/services/estado_programadores.py`). *Lo propuso Claude*; si Yesid quiere otra cosa
  para el apagado, se cambia ahí.
- **«Cerrar sesión» de la paleta de comandos** abría `GET /auth/logout`, que el motor no
  tiene (405), y no cerraba nada. Ahora usa el cierre de la página.
- **En el primer intento se cayeron cuatro pruebas del navegador.** La página de siempre
  usaba `logout()` para dos cosas: cuando la persona pulsa «Salir» y cuando la sesión ya se
  cayó (cada 401). Anular la sesión en el segundo caso botaba también la página que la
  tenía abierta afuera. Quedaron separadas: `cerrarSesion()` (la persona lo pide: anula) y
  `logout()` (la sesión ya se cayó: solo limpia el navegador). Lo mismo en la página nueva
  (`V2.cerrarSesion` y `V2.salir`).
- **La primera batería completa salió ROJA** (3 pruebas de 38.289), y ninguna era un daño
  del motor. Una prueba llamaba «Refinar» sin la petición que exige el tope. La guardia de
  las puertas no aceptaba el buzón de la CSP sin sesión: entró como cuarta excepción, y el
  buzón ahora solo cuenta con la CSP encendida. Y una prueba buscaba la orden de la columna
  nueva con un texto que el formateador había juntado.
- **Cinco archivos dejaron `from __future__ import annotations`**: con las anotaciones como
  texto, FastAPI no las resuelve a través del tope por minuto y el motor no arrancaba. Es lo
  mismo que ya decía `app/api/routers/credenciales.py`.

**Lo que falta de la Fase 3.** Encender la CSP de verdad. Antes hay que mover los
manejadores de `index.html` a archivos (o darles nonce): es trabajo de semanas, pantalla por
pantalla, y los avisos de una sesión de prueba dicen por dónde empezar. Y la renovación
silenciosa del token, que solo hace falta si Yesid decide acortar los 480 minutos.

**16-12-2026: la primera pantalla sin manejadores en línea, «Analizar glosa» (PR #1533).**
Sus botones pasaron de `onclick` a `data-pa-accion`, que atiende `static/csp-analizar.js`.
La batería de ese día encontró tres daños, que ya se arreglaron:
- el menú del gestor dejó de plegarse, y el buscador rápido no abría «Analizar glosa»;
- «Detener» y «Seguir» del lote quedaron a medio cambiar;
- al imprimir salían los botones.

Para las pantallas que siguen:
- el botón del menú se busca con `snBotonDe(<pantalla>)` y su pantalla se lee con
  `snPantallaDe(botón)`, nunca por el texto de su `onclick`;
- `tests/test_frontend/test_la_csp_no_cambia_lo_que_hace_cada_boton.py` comprueba que
  cada `data-pa-accion` de la página tenga quién lo atienda y que los botones de plata
  llamen a lo mismo de antes;
- antes de subir el cambio se corre toda la carpeta `tests/test_frontend`, no solo las
  pruebas que fallaban. Muchas pruebas copian una función de la página y la corren con una
  pantalla de mentira: si la función empieza a llamar a otra, esa pantalla también la
  necesita. El arreglo del 16-12 se fusionó sin eso, y la batería de la rama principal
  salió ROJO con 3 de esas pruebas.

**3.4, lo que faltó: las exportaciones (11-12-2026, rama
`opencode/auditoria-fase-3-4-exportaciones`).** El plan pedía «límites por costo en rutas de
IA y exportación», y la señal de la sección 7, «todas las de IA y exportación». El 07-12 solo
se pusieron las 13 de IA. Lo vio Claude el 11-12, al repasar la sección 7 con la orden de
Yesid «sigue y no te detengas, completa todo el plan». De las 90 rutas que entregan un
archivo, en 27 archivos, solo una tenía tope, y era de IA.

| Qué arma la ruta | Tope por minuto, por persona | Rutas |
|---|---|---|
| El motor entero, o un informe de muchas entidades | 10 | 22 |
| Un paquete de muchos documentos, o una acción que lo arma | 30 | 15 |
| Un documento: el de una glosa, un acta, un oficio | 60, como «Analizar» | 24 |
| Un archivo ya guardado, los avisos en vivo, los archivos fijos de la página | sin tope, cada una con su razón | 28 |

- **Cómo.** `tope_por_minuto` (`app/core/rate_limit.py`) va en la ruta como dependencia, no
  como `@limiter.limit`: con las anotaciones diferidas, que usan 12 de los 21 archivos
  tocados, el decorador no deja arrancar el motor (lo que pasó el 08-12). Cuenta en el
  mismo almacén y con la misma llave que los topes de IA: la persona, o la dirección si no
  hay sesión. Cada ruta lleva su propia cuenta.
- **Los robots no lo alcanzan.** El que más baja, el PDF radicable de cada factura
  (`tools/radicador_comun.py`), pide uno por factura, entre los pasos del portal. El ZIP de
  lo LISTO de la página nueva va de a 50 por pedido, uno tras otro.
- **Lo propuso Claude, y Yesid lo aprobó el 13-12-2026** («Si me sirve los topes, agregalos»): los tres topes y qué
  ruta va en cuál (P-323). Si alguna vez hacen falta otros números, se cambian en la ruta, y
  la prueba dice cuál lleva cuál.
- **La prueba.** `tests/test_api/test_las_exportaciones_tienen_tope.py`: cada ruta con su
  tope, una guardia que no deja entrar una ruta nueva que entregue un archivo sin tope ni
  razón, y la undécima exportación de todas las glosas en un minuto responde 429 con «Espere
  un minuto».

## 3d. La Fase 4.1, hecha (08-12-2026, rama `opencode/auditoria-fase-4`)

Sigue la orden de Yesid del 07-12 en la noche («Sigue implementaciones hasta corregir todo
lo solicitado…»). Esta rama sale de la de la Fase 3, para que no choquen en los documentos.
La estructura de la base (tablas, columnas, índices) la lleva Alembic desde hoy.

| Qué pedía | Qué se hizo | Cómo se comprueba |
|---|---|---|
| «Una migración reproduce la base desde cero» | `alembic/versions/base_08122026_…py`: la foto del modelo del 08-12-2026, 65 tablas y 271 índices. La generó Alembic contra una base vacía. Lo único puesto a mano son los dos índices armados sobre una expresión (`ix_historial_factura_norm`, `ix_glosa_orden_bandeja`), que Alembic no sabe generar en SQLite: la prueba los encontró faltando. La migración de mayo (`ca03329c3e5b`) reventaba en una base vacía; ahora mira antes de quitar | `tests/test_models/test_el_esquema_lo_lleva_alembic.py` |
| «Una prueba compara esquemas» | Dos comparaciones. La de Alembic mira tabla, columna, tipo e índice. La otra compara, sentencia por sentencia, con la base que arma `create_all`: también ve los índices de expresión. Salen 336 objetos iguales; solo cambiaba el orden de dos llaves foráneas en una tabla, y se ordenan antes de comparar | la misma prueba: base vacía → `alembic upgrade head` → igual al modelo |
| «Adoptar Alembic como única vía» | Al arrancar, después de los ALTER de siempre, `app/arranque/esquema_alembic.py` **sella** en `base_08122026` la base que nunca tuvo Alembic. Sellar es anotar el punto en la tabla `alembic_version`: no toca tablas ni datos. Después aplica las migraciones nuevas. Si algo falla, el motor arranca igual, queda `[ESQUEMA]` en el registro y la tarjeta «Estructura de la base (Alembic)» de «Diagnóstico» se pone en rojo. Cómo se hace un cambio desde hoy: `alembic/README` | el arranque de verdad deja una base nueva igual al modelo y sellada |
| «Congelar los ALTER del arranque» | Los ALTER de `app/arranque/ciclo.py` quedan en una lista cerrada de 155 columnas (`tests/golden/alter_del_arranque.json`). Se sacó corriendo el arranque de verdad sobre una base con solo las llaves | la prueba falla si aparece un ALTER nuevo o si uno agrega una columna que el modelo no tiene |

**De paso.**

- **Dos columnas que volvían solas.** El arranque le volvía a poner a `usuarios` dos
  columnas que el modelo quitó (`workload` y `nota_workflow`) y que la migración de mayo
  borra. Cada base nueva quedaba distinta del modelo. Se quitaron esos dos ALTER. Las
  bases que ya tienen las columnas las conservan vacías, y nada las lee (la
  `nota_workflow` que se usa es la de `historial`).
- **`alembic.ini` apuntaba a una base relativa** (`sqlite:///./glosas.db`), que dependía de
  la carpeta desde la que se corriera el comando. Es el mismo error de las dos bases del
  20-08-2026. Ahora `alembic/env.py` usa la conexión del motor (`app/database.py`). El
  arranque llama a Alembic sin `alembic.ini`, porque la sección de registros de ese archivo
  apagaría los del motor.
- **El «deshacer» de la base borraba las 65 tablas**, tal como lo generó Alembic. Ahora se
  niega: un `alembic downgrade` dado por error en el PC no deja al hospital sin base.
- **Una base que se quedó en la migración de mayo.** Si alguien corrió `alembic upgrade` a
  mano cuando solo existía esa migración, la base dice estar en ella aunque tenga todas
  las tablas. Correrle la base encima intentaría crearlas otra vez y fallaría («table
  agenda_conciliaciones already exists»). Esa base se sella igual que una sin Alembic.
- **«Alertas críticas» no la muestra ninguna pantalla.** Se iba a avisar ahí y no se hizo:
  el aviso quedó en «Diagnóstico», que sí se ve.
- `POST /admin/migracion-emergencia` (hallazgo 4.5) ya respondía 409 en SQLite desde la
  Fase 0 (0.5).
- **Ninguna ruta tapa a otra.** Las 1.041 rutas del motor se revisaron: ninguna repetida
  con el mismo método, y ninguna con parámetro (`/{id}`) registrada antes de una fija que
  se tragaría. Va con su prueba en la Fase 5.

**Comprobado.** Se averió el código a propósito de 12 maneras y la prueba notó las 12:

- el ALTER viejo de `usuarios.workload` de vuelta;
- una columna nueva en el modelo sin su migración;
- la base sin los índices de expresión;
- `env.py` sin la conexión prestada;
- la migración de mayo sin mirar antes de quitar;
- la base que se deja deshacer;
- el arranque que se cae si Alembic falla;
- el arranque que no llama a Alembic;
- un ALTER nuevo en el arranque;
- `alembic.ini` con la base relativa;
- el arranque leyendo los registros de `alembic.ini`;
- la base que se quedó en la migración de mayo, sin sellar.

**Lo que falta: el caso real (mandamiento 12).** La base del PC no se ha visto desde aquí.
`tools\COMPARAR_LA_BASE.cmd` la compara con el modelo, en solo lectura, antes y después de
que el motor la selle. Se espera «IGUAL AL MODELO», con `usuarios.workload` y
`usuarios.nota_workflow` entre lo que sobra. Si dice que falta algo, el sello no dice la
verdad: se arregla con una migración antes de escribir la siguiente.

**Lo que sigue de la Fase 4** necesita el PC y lo decide Yesid:

- **4.2, medir con datos reales.** La bandeja ya tiene su medidor
  (`tools/medir_bandeja.py --copiar-de`, sobre una copia). Faltan el tablero y la búsqueda.
  *15-12-2026:* el mismo medidor ya los mide (rama `opencode/medir-4-2-tablero-y-busqueda`):
  el tablero de Inicio, el tablero en vivo, el historial y la búsqueda sobre todas las
  glosas, y cuántas filas tiene cada tabla. Falta correrlo en el PC, con la copia de la base
  real.
- **4.3, los N+1 de los listados más pesados.** Lo que se puede medir sin el PC ya está
  medido: un N+1 es un listado que hace una consulta más por cada fila, y eso se ve
  contando consultas con 10 glosas inventadas y con 40. Se contaron los diez listados que
  más llama la página: la Bandeja y su resumen, las alertas, los dos historiales, vencen en
  24 horas, los dos tableros de estadísticas y los dos informes. **Ninguno crece**: hacen las
  mismas consultas con 10 que con 40. `tests/test_api/test_los_listados_no_preguntan_por_cada_glosa.py`
  lo deja así; con una consulta metida a propósito en el bucle de la Bandeja, dijo «hace 20
  consultas de más con 40 glosas que con 10». Falta lo de otros módulos (las mesas de
  conciliación, la radicación), que necesitan sus propios datos, y cuánto tarda cada
  listado con los datos de verdad (4.2).
- **4.4, SQLite o PostgreSQL** con esos números (P-311, punto 4).

## 3e. La Fase 5, lo que se podía hacer sin el PC (08-12-2026, rama `opencode/auditoria-fase-5`)

La Fase 5 es «orden, sin fecha de cierre». Esta rama sale de la de la Fase 4.

| Qué pedía | Qué se hizo | Cómo se comprueba |
|---|---|---|
| «Añadir response_model a las rutas de glosas más usadas» | La Bandeja ya tenía contrato en sus once rutas de datos, menos «respuestas enviadas», que ahora lo tiene. También lo tienen las tres rutas por glosa que más llama la página de siempre y que no lo tenían: «Refinar», «Corregir a mano» (leer el escrito) y la nota crédito. Cada una contesta exactamente lo mismo que antes, llave por llave | `tests/test_api/test_las_rutas_de_glosas_tienen_contrato.py`: con datos de cada caso, la respuesta es la misma, sin una llave de más ni de menos |
| «Resolver los prefijos repetidos /asistente y /sistema» | Se revisaron las 1.041 rutas. Ninguna está repetida con el mismo método, y ninguna con parámetro (`/{id}`) se traga a una fija registrada después. Los dos prefijos los comparten varios routers sin taparse. No había nada que mover | `tests/test_api/test_ninguna_ruta_pisa_a_otra.py`, que ya miraba las repetidas, ahora también mira la ruta con parámetro que se traga a otra |
| «Convertir los 213 TODO en tareas con dueño o borrarlos» | Revisados uno por uno: casi todos son la palabra «TODO» del español en mayúscula («devuelve TODO lo que…», `acepta == "TODO"`). En `app/` no queda ninguna marca de programador: 0 FIXME, 0 HACK y ningún `# TODO:`. Los «XXX» son ejemplos de formato («CTR-XXXX-XXX-HUS») | `tests/test_tools/test_no_quedan_marcas_de_trabajo_pendiente.py` no deja entrar una en `app/` |
| «Retirar el frontend viejo por pantallas» | No se tocó: qué pantalla queda oficial lo decide Yesid, una por una | — |

**El riesgo de un contrato de respuesta, y cómo se cuidó.** Si el contrato declara menos
llaves de las que manda el servicio, FastAPI bota las demás sin avisar, y la pantalla deja de
recibirlas. Por eso:

- «Respuestas enviadas» y «Refinar» admiten llaves de más, porque el veredicto nuevo de
  «Refinar» las trae de otro servicio;
- «Respuestas enviadas» no le agrega a la pantalla las llaves que el servicio no mandó.

Se dañó a propósito cada cosa: dos llaves quitadas de un contrato, uno que no admitía las de
más, uno que agregaba las que no vinieron y una ruta sin contrato. Las pruebas lo notaron las
cinco veces.

## 3f. La Fase 2, primera etapa (08-12-2026, rama `opencode/auditoria-fase-2`)

El plan dice: «Se extrae por etapas, una por PR, sin tocar reglas… No se reescribe: se muda».
Esta rama sale de la de la Fase 5 y trae la primera etapa. *Lo entendió Claude:* la orden de
Yesid del 07-12 en la noche («Sigue implementaciones hasta corregir todo lo solicitado…»)
incluye la Fase 2, que antes se había dejado esperando su orden (P-311). Va en borrador, como
todo, y él la revisa antes de fusionar.

**Cómo es `analizar` por dentro (medido el 08-12 con el árbol de Python).**

- 9.328 renglones, 184 sentencias de primer nivel, 15 `return` y 13 funciones dentro de la
  función.
- Hay tres bloques gigantes: `if argumento_fijo:` (4.211 renglones, con 11 de los 15
  `return`), un `try` de 1.886 y un `if es_ratificacion` de 178.
- En cada punto entre dos sentencias se contó cuántas variables cruzan el corte. Al principio
  cruzan pocas (1 a 25 en las primeras 32 sentencias). En el medio, alrededor del bloque
  gigante, cruzan entre 60 y 94. Al final vuelven a bajar: 11 en las últimas cuatro. Por eso
  las etapas que salen más limpias son las del principio y las del final, y el bloque del
  medio hay que partirlo por dentro.
- **Una traba para las siguientes etapas:** unas 30 pruebas leen el texto de `analizar` y
  buscan una frase («`_contradice_la_ficha_contractual(`», «`DOBLE-GLOSA-MISMO-ITEM`»…). Si
  esa frase se muda a otra función, la prueba falla aunque el motor haga lo mismo. Antes de
  mudar cada etapa hay que mirar cuáles la nombran y hacer que busquen en `analizar` y sus
  etapas.
- **Otra traba, más peligrosa:** `analizar` lee unas 30 variables por su nombre con
  `locals().get("…")`. Si una etapa no devuelve una de esas variables, la lectura de más
  abajo la encuentra vacía y no da ningún error. En la etapa 1 no hay ninguna: sus dos
  nombres internos (`_e_fs` y el `import` del índice) no se leen después. En la etapa 2 sí
  hay dos (`_primera_soat` y `_rips_del_plan_leido`), y esa etapa tiene que devolverlas.

**La etapa 1: la entrada y la fecha del servicio.** Los primeros 82 renglones de `analizar`
(10 sentencias) se mudaron tal cual a `GlosaService._leer_la_entrada`, con sus comentarios,
en el mismo orden y en el mismo punto: antes de escribir nada en `self`, como pide la nota de
la fecha del servicio para los lotes que analizan varias glosas a la vez. Hace esto:

- lo que no se pudo revisar del análisis (la lista empieza vacía);
- el estilo del gestor, que se suma a los ejemplos;
- el texto de la glosa, limpio del ruido;
- lo que la IA tiene a la vista para los folios;
- el índice de soportes, caliente antes de preguntarle;
- la fecha del servicio, del RIPS o del formulario, y la nota de esa fecha.

`analizar` recibe de vuelta las mismas nueve variables, con los mismos nombres, y lo demás
sigue igual. Ninguna de las 30 pruebas que leen el texto nombraba algo de esta etapa.

**Comprobado.**

- El contrato de `analizar` (Fase 1) y los 347 casos del juego dorado pasan igual.
- Pasan las 4.178 pruebas de los 112 archivos que llaman a `analizar`.
- Se dañó a propósito lo que devuelve la etapa de cinco maneras: los ejemplos sin el estilo
  del gestor, el texto sin limpiar, la fecha cierta sin RIPS, la nota de la fecha vacía y la
  evidencia sin los PDF. La red notó los cinco (5 de 5): cada daño hizo fallar al menos una
  prueba que ya existía, y después el archivo volvió a quedar como estaba.
- La batería completa, VERDE. La cobertura de `glosa_service.py` subió de 87,70 % a 87,73 %
  (los 24 renglones nuevos de la etapa los recorre la batería), y el piso de la Fase 1.3
  subió de 87,30 % a 87,40 %.

**Lo que sigue de la Fase 2:** la etapa 2 (la tarifa del contrato, la base SOAT, las fechas y
las páginas radicadas), en su propio PR. Sigue el orden del código, que no es exactamente el
del plan: en el código, la tarifa del contrato que no regía y la base SOAT van apenas se sabe
la fecha, antes de la entidad. Después, el final de `analizar` (el armado del escrito), y por
último el bloque gigante del medio, por partes.

## 3g. La Fase 2, segunda etapa (08-12-2026, rama `opencode/auditoria-fase-2-etapa-2`)

Sale de la rama de la etapa 1. Los 116 renglones que siguen a la etapa 1 en `analizar` se
mudaron tal cual a `GlosaService._preparar_tarifa_y_fechas`, con sus comentarios, en el
mismo orden y en el mismo punto (todavía antes de escribir nada en `self`). Hace esto:

- la fila del anexo de un contrato que no regía no es «lo pactado»;
- la base SOAT de los contratos «SOAT menos X %»;
- la fecha del servicio para el anexo de la factura de compra;
- el año del servicio para el plan de beneficios;
- las páginas de los PDF radicados de la factura.

`analizar` recibe de vuelta nueve valores con los mismos nombres. Dos de ellos
(`_primera_soat` y `_rips_del_plan_leido`) los lee más abajo por su nombre, con
`locals().get(...)`: la trampa anotada en la sección 3f. Por eso vuelven aunque no se usen
de otra forma, y `_primera_soat` vuelve en None cuando la etapa no la escribió, que es lo
mismo que `locals().get` leía cuando no existía.

Esta vez sí se miraron antes las pruebas que leen el texto de `analizar` (la otra traba de la
sección 3f): ninguna buscaba una frase que se mudara. Las seis que nombran las funciones de
apoyo de la etapa están en la red de la etapa, y pasan.

**Comprobado.**

- Los 116 renglones se compararon con el original, renglón por renglón: idénticos.
- La red de esta etapa: el juego dorado, el contrato de `analizar`, los 112 archivos que
  lo llaman, los 43 que leen su texto y los 77 que tocan los temas de la etapa (la tarifa
  del contrato, la base SOAT, la factura de compra, el plan de beneficios, las páginas
  radicadas): 10.038 pruebas, pasan.
- Se dañó a propósito, uno por uno, cada uno de los nueve valores que devuelve la etapa.
  La red notó seis. La primera fecha SOAT no cambia nada si se pierde: más abajo
  `analizar` la lee junto con el primer día del RIPS (`_primera_soat or _primera_del_rips`), y
  ese ya trae la misma fecha desde la etapa. Los otros dos no tenían una prueba que los cuidara
  a través de `analizar`, y ahora la tienen
  (`tests/test_services/test_la_etapa_2_de_analizar_entrega_sus_fechas.py`):
  - sin RIPS, la radicación del formulario es la fecha límite del anexo: radicada el
    10-03-2026, el anexo de la 1885 no regía y escribe la IA;
  - el RIPS del plan de beneficios se lee una sola vez.

  Con las dos, la red nota 8 de 9; el noveno no cambia nada.
- La batería completa, VERDE. La cobertura de `glosa_service.py` subió de 87,73 % a 87,82 %,
  y el piso subió de 87,40 % a 87,50 %.

**Una lección para las siguientes etapas.** La primera vez, esta etapa se dañó con la red
de la etapa 1, que se había armado buscando las palabras de esa etapa. No notó que se
perdiera la fecha del anexo: las pruebas de la factura de compra no estaban en esa red.
Desde aquí, cada etapa lleva su propia red: los 112 archivos que llaman a `analizar`, los
que leen su texto y los de sus propios temas.

`analizar` queda en 9.160 renglones: eran 9.328 antes de la etapa 1 y 9.259 después.


## 3h. La Fase 4.3, segunda parte: conciliación, agenda y radicación (08-12-2026, rama `opencode/auditoria-fase-4-3`)

La primera parte (sección 3d) contó los diez listados de glosas que más llama la página, y
ninguno crecía. Quedaron pendientes los de los otros módulos. Se contaron igual, con 10 y
con 40 filas inventadas de cada cosa (glosas, conciliaciones, mesas con tres renglones cada
una, citas de la agenda y renglones del libro de radicación):

| Listado | Consultas con 10 | Con 40 |
|---|---|---|
| `GET /conciliaciones/` | 3 | 3 |
| `GET /conciliaciones/estadisticas` | 2 | 2 |
| `GET /conciliaciones/mesa` (la lista de mesas), antes | **12** | **42** |
| `GET /conciliaciones/mesa`, ahora | 3 | 3 |
| `GET /agenda-conciliaciones` | 2 | 2 |
| `GET /agenda-conciliaciones/entidades` | 3 | 3 |
| `GET /radicacion/cola` | 2 | 2 |
| `GET /radicacion/listas` | 4 | 4 |
| `GET /radicacion/asistente` | 9 | 9 |

**El que crecía: la lista de mesas.** Para sacar las cifras de cada mesa (renglones,
facturas, glosado, pendiente…) pedía los renglones de esa mesa por aparte: una consulta más
por mesa. La pantalla de conciliación pide 50 mesas (51 consultas), el calendario 100 (101) y
la lista de las eliminadas 200 (201). Ahora `mesa_conciliacion.resumenes` trae los renglones
de todas las mesas de la lista con una sola consulta, y saca las cifras de cada una con la
misma cuenta de antes: `_cifras_de`, la que también usa `resumen` para la pantalla de una
mesa. La lista contesta lo mismo. Trae solo las columnas que usan las cifras: los textos
largos de cada renglón (la descripción, los datos de la consulta, el texto de la
conciliación) no hacen falta, y con 50 o 200 mesas juntas pesarían en memoria.

**Comprobado.**

- `tests/test_api/test_los_listados_de_conciliacion_no_preguntan_por_cada_fila.py`
  (12 pruebas):
  - los 8 listados hacen las mismas consultas con 10 que con 40 filas;
  - los 5 que traen filas, las traen;
  - las cifras de la lista son las mismas de cada mesa: con una mesa sin renglones, una
    repartida de más, con aviso, sin cuenta contable, con nota crédito y con el orden
    repetido;
  - la lista no trae los textos largos de los renglones.
- Se dañó el arreglo de 6 maneras, y la prueba lo notó las 6:
  - volver a pedir los renglones por mesa;
  - dejar a una mesa sin sus renglones;
  - traer los de mesas que no se pidieron;
  - quitar la mesa vacía;
  - traer los textos largos;
  - dejar por fuera una columna que usan las cifras (el aviso): la lista la pediría
    renglón por renglón.
- Las 852 pruebas de la mesa que ya existían: pasan.

**De la 4.3 no queda nada que se pueda hacer sin el PC.** Cuánto tarda cada listado con los
datos de verdad es la medición 4.2.


## 3i. La Fase 2, tercera etapa (08-12-2026, rama `opencode/auditoria-fase-2-etapa-3`)

Sale de la rama de la Fase 4.3, segunda parte. Los 97 renglones que cuentan los días y la
extemporaneidad se mudaron tal cual a `GlosaService._contar_los_dias`, con sus comentarios y
en el mismo orden. Van después de leer el código y el valor de la glosa, y no siguen a la
etapa 2: entre las dos quedan, en `analizar`, la entidad efectiva, los ejemplos, los
códigos, los subconceptos y el valor. Esos escriben en `self` y uno trae un `import` que se
usa más abajo; se dejan para otra etapa. Esta se escogió porque es la más limpia que sigue:

- entran cuatro cosas (`data`, `self`, el texto y el valor de la glosa) y salen siete;
- no escribe nada en `self`, no espera nada (no lleva `await`) y no termina el análisis;
- ninguna de las siete se lee más abajo con `locals()`;
- ninguna prueba busca en el texto de `analizar` una frase de esta etapa.

Hace esto:

- los días hábiles entre la radicación y la recepción, y el letrero del semáforo;
- lo que va a la IA: solo los días contados con las fechas del formulario (GL-6845);
- a una aseguradora o ARL nunca se le alega extemporaneidad (MG-30);
- sin fechas en el formulario, la extemporaneidad que se lee en el texto (Ronda 32);
- lo que el hospital declara aceptar dentro del propio texto.

`es_extemporanea` no vuelve: `analizar` la calcula otra vez dos renglones más abajo, como
antes de la mudanza, y nada la lee en medio.

**Comprobado.**

- Los 97 renglones se compararon con el original, renglón por renglón: idénticos.
- La red de esta etapa: el juego dorado, el contrato de `analizar`, los 112 archivos que lo
  llaman, los 43 que leen su texto y los que tocan sus temas (los días hábiles, la
  extemporaneidad, las aseguradoras, la aceptación en el texto): 11.215 pruebas, pasan.
- Se dañó a propósito, uno por uno, cada uno de los siete valores que devuelve la etapa. La
  red notó cinco. Los otros dos son avisos que `analizar` pone al final del escrito de la IA,
  y ninguna prueba los cuidaba a través de `analizar`; ahora la tienen
  (`tests/test_services/test_la_etapa_3_de_analizar_entrega_sus_avisos.py`):
  - la extemporaneidad leída en el texto, sin fechas en el formulario;
  - lo que el hospital acepta en el propio texto.

  Con las dos, la red nota 7 de 7.
- La batería completa, VERDE. La cobertura de `glosa_service.py` subió de 87,82 % a 88,03 %,
  y el piso subió de 87,50 % a 87,70 %.

`analizar` queda en 9.074 renglones.


## 3j. La Fase 2, cuarta etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-4`)

Sale de la base del 10-12, con las etapas 1 a 3 ya fusionadas (#1449, #1450 y #1452). Yesid
pidió ese día «sigue y no te detengas, completa todo el plan». Los 260 renglones que la
etapa 3 dejó entre ella y la etapa 2 se mudaron tal cual a
`GlosaService._la_entidad_y_los_codigos`, con sus comentarios y en el mismo orden. Hacen
esto:

- la entidad que dice el texto manda sobre la del desplegable (Ronda 19);
- a una ARL o a un régimen propio no se le sirven los ejemplos del régimen de salud. En
  los del art. 279 de la Ley 100, tampoco los que citan su art. 168;
- la bandera de la salida estructurada;
- los códigos de la glosa, el principal y los subconceptos;
- el valor de cada causal y el pedazo de la glosa que le toca al código principal;
- de dónde sale el CUPS, las unidades de lo facturado y el código SOAT con que liquidó la
  entidad (P-60);
- sin glosa no hay dictamen: termina el análisis con `GlosaSinDatosError`, como antes.

**Las dos trabas que dejó anotadas la etapa 3**, resueltas así:

- **Escribe en `self`** (`_eps_alerta_actual` y `_subconceptos_actuales`) **y corrige
  `data.eps`.** Como método de `GlosaService`, lo hace sobre el mismo objeto y en el mismo
  momento que antes.
- **Los `import` dentro del tramo** (`MAX_CODIGOS_DICTAMEN`, `multi_codigo_habilitado`,
  `detectar_subconceptos`…). En Python, un `import` dentro de una función vuelve local ese
  nombre en toda ella. Se miró con el árbol de Python que ninguno se lea más abajo en
  `analizar` con el valor de este tramo. `detectar_subconceptos` se vuelve a importar justo
  antes de usarse, en el mismo `try`, y los demás no se vuelven a leer. Al revés, tampoco
  hay sorpresas: ningún nombre del módulo que lee el tramo (`_servicio_del_renglon_del_concepto`,
  `_con_las_unidades`, `concepto_sin_glosa`…) está asignado en `analizar`, así que se lee el
  mismo antes y después de la mudanza.

`analizar` recibe de vuelta once valores, con los mismos nombres. Cuatro de ellos los lee
más abajo también con `locals()`: `codigo_det`, `valor_raw`, `valor_de_la_glosa` e
`info_tarifa`, y siguen existiendo en `analizar` con su nombre. `_eps_alerta` no vuelve:
más abajo se vuelve a leer de `self` antes de usarse.

**Comprobado.**

- Los 260 renglones se compararon con el original, renglón por renglón: idénticos.
- La red de esta etapa: el juego dorado, el contrato de `analizar`, los 237 archivos que lo
  llaman (por su nombre o por las rutas de la página: el análisis, el lote, el reanalizar…),
  los 42 que leen su texto y los de los temas de la etapa (la entidad corregida, los ejemplos
  por régimen, los códigos y los subconceptos, el valor de cada causal, el CUPS, las unidades,
  el código SOAT de la entidad y el «sin glosa»): 291 archivos, 9.126 pruebas, pasan.
- **Una lección para las siguientes etapas.** La primera red se armó como la de la etapa 3 y
  se quedó corta: 177 archivos y 6.604 pruebas. Buscaba los archivos que llaman a `analizar`
  por su nombre, y le faltaban 114 que lo llaman a través de las rutas de la página. Desde
  aquí la red de cada etapa lleva también esos.
- **Una prueba ajustada.** `test_subobjeciones_en_todos_los_caminos.py` buscaba la marca
  «[SUBCONCEPTOS]» en el texto de `analizar`, y se mudó con la etapa (es la otra traba de la
  sección 3f). Ahora mira las dos cosas que cuida: que la detección esté en la etapa, y que
  `analizar` llame a la etapa antes de escoger el camino del texto fijo. Si una se rompe,
  falla.
- Se dañó a propósito, uno por uno, cada uno de los once valores que devuelve la etapa. La
  red notó los once (11 de 11): cada daño hizo fallar al menos una prueba que ya existía, y
  después el archivo volvió a quedar como estaba. Esta vez no hizo falta una prueba nueva.
- La batería completa, VERDE: 39.490 pruebas pasan y 112 se saltan, en 27 min 36 s. La
  cobertura de `glosa_service.py` subió de 88,10 % a 88,11 %, y el piso de la Fase 1.3 subió
  de 87,70 % a 87,80 %.

`analizar` queda en 8.961 renglones. Eran 9.197 antes de esta etapa: después de la
etapa 3 quedaron 9.074, y creció 123 con lo que se fusionó después (entre otras cosas,
el código SOAT de la entidad, P-60, que está en este tramo, y el freno del gate sobre el
texto final, del #1493).

**Lo que sigue de la Fase 2:** el final de `analizar` (el armado del escrito) y el bloque
gigante del medio, por partes, una etapa por PR.


## 3k. La Fase 2, quinta etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-5`)

Sale de la rama de la etapa 4 (#1500). Los últimos 233 renglones de `analizar`, los que
siguen a los retoques del texto final, se mudaron tal cual a
`GlosaService._armar_el_resultado`, con sus comentarios y en el mismo orden. Hacen esto:

- lo que deja el escrito NO LISTO y, aparte, lo que falta completar antes de radicar;
- el riesgo, la confianza, el piloto y el porcentaje, que no pueden contradecir al
  bloqueo;
- los avisos del final: el escrito que no dice el valor objetado y el que no dice con qué
  código SOAT liquidó la entidad (P-60);
- la nota de la fecha del RIPS, primero entre lo que corrigió el motor;
- el `GlosaResult` que devuelve `analizar`;
- liberar la memoria que dejó el análisis;
- el registro de uso en PostHog (`glosa_analizada`): solo métricas, nunca texto del
  paciente ni del escrito.

`analizar` termina ahora con `return self._armar_el_resultado(...)`. Antes de esa llamada
quedan los retoques del texto final (del 1 al 5), que cambian el escrito. Esta etapa ya no
lo cambia: solo decide con él.

**Las trampas, revisadas antes de mudar.**

- **Nada sale del tramo:** termina con el `return` de `analizar`. No escribe en `self` ni
  espera nada (no lleva `await`).
- **Entran 38 valores:** `data`, `hint_gestor` y 36 más. Con el árbol de Python se miró
  que cada uno de los 36 existe siempre al llegar ahí:
  - 33 tienen su asignación en el primer nivel de `analizar` antes del tramo, o ya se leían
    sin protección dentro de él; se pasan por su nombre;
  - 3 (`_correcciones`, `_etapa_procesal` y `_campos_finales`) se leían con
    `locals().get`, porque hay caminos que no los crean. `analizar` los pasa también con
    `locals().get`, y adentro se siguen leyendo igual: un parámetro es una variable local, y
    si no venía, llega en None, que es lo que `locals().get` leía. `verif_citas` también se
    leía así, pero aquí siempre existe: va por su nombre, y su `locals().get` de adentro
    encuentra el parámetro.
- **La llamada se revisó con el árbol de Python:** cada argumento es la variable del mismo
  nombre, y ningún parámetro se quedó sin el suyo. Dentro del método no queda ningún nombre
  sin dueño.

**Las pruebas que leen el código del análisis, arregladas de raíz.**

- 26 archivos de pruebas leen el texto de `analizar` para comprobar algo del código: que
  una red se llame, que algo ya no esté, que una cosa vaya antes que otra. Veintidós lo
  leen con `inspect`, y cuatro leen el archivo entero como texto. Con `analizar`
  partida, esas pruebas tenían un defecto que no se veía. Las de «esto sí está» fallaban
  cuando el código se mudaba, y en las etapas 4 y 5 se acomodaron una por una. Las de «esto
  ya no está» no fallaban: pasaban solas, sin mirar nada, porque el código ya no estaba en
  `analizar` sino en la etapa. Si un arreglo viejo se deshacía dentro de una etapa, nadie
  se enteraba.
- Desde esta etapa, las 26 leen el análisis completo con `tests/el_analisis.py`: el código
  de `analizar` con el de cada etapa puesto en el sitio donde se la llama, como si siguiera
  siendo una sola función. Las tres que se habían acomodado en las etapas 4 y 5
  (`test_subobjeciones_en_todos_los_caminos.py`, `test_ronda20_fixes.py` y
  `test_lo_que_salio_en_la_segunda_corrida.py`) volvieron a como estaban antes de la Fase 2.
  La que cuida que cada red vaya dentro de un `try` lee cada función por separado; lo que
  corre en una etapa llamada dentro de un `try` cuenta como protegido. Y pasar el escrito
  de una etapa a otra (`dictamen=dictamen` al llamarla, `dictamen = _etapa6.dictamen` al
  recibirlo) no cuenta como cambiarlo: no lo cambia.
- **Una la cogió la batería.** `test_la_cita_que_no_era_una_cita.py` lee el archivo como
  texto, no con `inspect`, y la búsqueda de la primera vez no la vio: buscaba el armado del
  resultado después de la red de comillas, y el resultado ahora se arma en la etapa 5. Se
  buscaron entonces todas las pruebas que leen el archivo del motor, de una u otra forma:
  son 94.
- **Comprobado con un daño:** se volvió a meter, dentro de esta etapa, un
  `locals().get("tabla_excel")` que se había retirado. Con el arreglo, `test_ya_no_esta` lo
  notó. Leyendo solo `analizar`, habría pasado.
- Cada etapa que siga agrega su función a `ETAPAS_DE_ANALIZAR`, y nada más. Se probó con
  las etapas 6 a 14, que ya estaban mudadas en ramas locales: con cada una, las 94 pruebas
  que leen el texto del motor pasan (3.490), sin acomodar ninguna otra. Antes del arreglo
  fallaban hasta 13, que se habrían tenido que acomodar a mano, una por una.

**Dos cosas que ninguna prueba cuidaba, y ahora sí.**
`tests/test_services/test_la_etapa_5_de_analizar_registra_su_uso.py` (6 pruebas, a través
de `analizar` y sin la IA):

- **El registro de uso en PostHog.** Si `analizar` registraba mal si la glosa era
  extemporánea, si era una ratificación, si traía soportes o el modo de la respuesta, nadie
  lo notaba. Ahora se mira lo que decidió el análisis (entidad, códigos, tipo, modelo y
  porcentaje), el gestor y los soportes, que no lleve el nombre del paciente ni el escrito,
  la glosa extemporánea y la ratificación.
- **El porcentaje que ve el auditor.** Lo destapó un daño a propósito: con el porcentaje en
  0 al llegar a la etapa, ninguna de las 12.645 pruebas de la red falló. Ahora una prueba
  mira que el porcentaje del resultado sea el último que calculó el análisis (el del ajuste
  por la evidencia), y con ella ese daño se nota.

**Comprobado.**

- Los 233 renglones se compararon con el original, renglón por renglón: idénticos.
- La red de esta etapa (el juego dorado, el contrato de `analizar`, los archivos que lo
  llaman por su nombre o por las rutas de la página, los que leen su texto y los de los
  temas del tramo): 459 archivos, 12.644 pruebas, pasan. La única que cayó era la nueva,
  con un valor por llenar.
- Se dañó a propósito, uno por uno, 14 de los 36 valores que `analizar` le pasa a la etapa: los 10 primeros de la lista y los 4 más arriesgados (los tres que algún camino no crea y el tipo de glosa), cambiados por lo que llegaría si se perdieran en el camino. La red notó 13. El que no notó, el porcentaje en 0, destapó un hueco: ninguna prueba cuidaba el porcentaje que ve el auditor. Se agregó la prueba (arriba), y con ella ese daño se nota. Los otros 22 no se corrieron: cada uno tarda hasta 12 minutos, y se le dio prioridad a la cadena de etapas.
- La batería completa, VERDE: 39.496 pruebas pasan y 112 se saltan, en 28 min 41 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,12 % (el piso de la Fase 1.3 sigue en 87,80 %).

`analizar` queda en 8.771 renglones (8.961 después de la etapa 4).

**Lo que sigue de la Fase 2:** las etapas 6 a 14, ya mudadas y comprobadas en ramas
locales, una por PR. La 14 deja a `analizar` como coordinador.

## 3l. La Fase 2, sexta etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-6`)

Sale de la rama de la etapa 5 (#1502). Los 1.310 renglones que van entre el letrero de la entidad
corregida y la etapa 5 se mudaron tal cual a `GlosaService._las_redes_del_final`, con sus
comentarios y en el mismo orden. Son las redes del final, las que trabajan sobre el escrito
ya escrito:

- los post-validadores que le ponen sus avisos al escrito: conceptos sin responder,
  cláusulas citadas por la entidad, la glosa que supera lo facturado, la contradictoria, la
  anterior a la factura, la doble glosa del mismo ítem, la tarifa, el plan de beneficios,
  la dosis, la cifra SOAT cambiada, la devolución, entre otros (45 sentencias, casi todas
  un `try` con su aviso);
- y, al final, los retoques del texto final, del (1) al (5): la EPS genérica, la comilla
  sin pareja, la segunda revisión de las citas y el freno del gate sobre el texto final.

`analizar` llama a la etapa con `await` y recibe de vuelta ocho valores con sus nombres
(`_LasRedesDelFinal`): el escrito, el reporte de citas, lo que corrigió el motor, la dosis
en duda, la acción, los dos valores y el porcentaje.

**Las trampas, revisadas antes de mudar.**

- **Lleva un `await`** (leer el plan de beneficios en otro hilo): la etapa es `async`, como
  `analizar`. No lleva `return` en el medio, no escribe en `self` ni define funciones
  adentro.
- **Lo que el tramo leía con `locals().get`: 23 nombres.** Se miró con el árbol de Python
  de dónde sale cada uno: los 23 se crean antes del tramo (tres también adentro). Así que
  todos llegan como parámetros:
  - los que siempre existen al llegar ahí, por su nombre;
  - los 12 que algún camino no crea (`_correcciones`, `_vc`, `_primer_dia`, el aviso de que
    la entidad pide menos, la dosis, la cifra SOAT, la cuenta de la tarifa, el documento
    precisado y el texto de la IA), con `locals().get`, como los leía el tramo. Adentro,
    `locals().get` encuentra el parámetro, o lee None si no venía, igual que antes.
- **Los que el tramo lee por su nombre y algún camino no crea**, mirados uno por uno:
  - `_es_del_catalogo_oficial`, `_frase_168`, `_frase_pf` y `argumentacion_html` se crean
    dentro del tramo antes de leerse;
  - `_vc` (el revisor de citas) solo se usa cuando la revisión de citas ya corrió, y
    entonces existe: se pasa con `locals().get`.
- **Lo que sale:** los ocho que `analizar` lee después, devueltos con su nombre. Siete
  entran también como parámetros, y `_dosis_duda` se asigna en el primer nivel del tramo:
  los ocho existen al final aunque el tramo no los toque. `_correcciones` sale con
  `locals().get`, como lo leía después la etapa 5.
- **La llamada se revisó con el árbol de Python:** cada argumento es la variable del mismo
  nombre, ningún parámetro se quedó sin el suyo y dentro del método no queda ningún nombre
  sin dueño.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó. La etapa se agregó a
  `ETAPAS_DE_ANALIZAR` (`tests/el_analisis.py`, sección 3k), y las 47 que leen el texto
  del motor pasan (1.937 pruebas).

**Comprobado.**

- Los 1.310 renglones se compararon con el original, renglón por renglón: idénticos.
- Se dañó a propósito, uno por uno, una muestra de 8 de los 46 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 6 de 8. No notó `_primer_dia`, `texto_ia`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- La batería completa, VERDE: 39.496 pruebas pasan y 112 se saltan, en 30 min 20 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,14 % (el piso de la Fase 1.3 sigue en 87,80 %).

`analizar` queda en 7.521 renglones (8.771 después de la etapa 5).

**Lo que sigue de la Fase 2:** la etapa 7, el `try` de la revisión de citas (sección 3m).
## 3m. La Fase 2, séptima etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-7`)

Sale de la rama de la etapa 6 (#1503). El `try` de la revisión de las citas, un
solo bloque de 1.891 renglones, se mudó tal cual a `GlosaService._la_revision_de_las_citas`,
con sus comentarios y en el mismo orden. Es lo que revisa cada cita del escrito contra el
corpus del motor y lo que corrige o quita cuando no tiene respaldo: la cláusula sin
respaldo, el contrato inventado o ajeno, el periodo inventado, los signos vacíos, lo que
contradice la ficha del contrato y la cifra SOAT cambiada. (Los frenos del servicio y de la
tarifa sin respaldo corren antes, en el camino de la IA: etapa 8.)

`analizar` la llama con `await` en el mismo punto y recibe de vuelta nueve valores con sus
nombres (`_LaRevisionDeLasCitas`): el escrito, el reporte de citas, el texto revisado, lo que
corrigió el motor, el primer día, el revisor de citas y las tres cuentas de la cifra SOAT.

**Las trampas, revisadas antes de mudar.**

- **Entran 50 valores.** 32 existen siempre al llegar ahí y van por su nombre. 15 los leía
  el tramo con `locals().get`, porque hay caminos que no los crean, y van igual, con
  `locals().get`.
- **Tres que algún camino no crea, y el tramo no los leía con `locals().get`**:
  `_clausulas_contrato`, `_val_fact_str` y `_val_pact_str`. En el camino del texto fijo no
  existen, y la red del valor inventado se salta por su `except` al no encontrarlos. Para
  que eso siga igual, `analizar` los pasa como `_NO_EXISTE` cuando no existen, y la etapa
  los borra antes de empezar: leerlos falla igual que antes, y la red se salta igual. Ahí
  nació `_NO_EXISTE`.
- **No sale a mitad de camino:** el único `return` es el del final, el que devuelve los
  nueve valores.
- **La llamada se revisó con el árbol de Python:** cada argumento es la variable del mismo
  nombre, ningún parámetro se quedó sin el suyo y dentro del método no queda ningún nombre
  sin dueño.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas).

**Comprobado.**

- El bloque se comparó con el original, sentencia por sentencia y comentario por
  comentario (597): idéntico.
- Se dañó a propósito, uno por uno, una muestra de 8 de los 50 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 5 de 8. No notó `_val_fact_str`, `_val_pact_str`, `_texto_revisado`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- La batería completa, VERDE: 39.496 pruebas pasan y 112 se saltan, en 27 min 58 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,19 % (el piso de la Fase 1.3 sigue en 87,80 %).

`analizar` queda en 5.695 renglones (7.521 después de la etapa 6).

**Lo que sigue de la Fase 2:** la etapa 8, el camino de la IA (sección 3n).

## 3n. La Fase 2, octava etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-8`)

Sale de la rama de la etapa 7 (#1505). El camino de la IA, la rama `else` del
`if argumento_fijo:` (4.076 renglones), se mudó tal cual a `GlosaService._el_camino_de_la_ia`,
con sus comentarios y en el mismo orden. Solo se le quitó un nivel de sangría, porque deja de
estar dentro del `else`. Es todo lo que pasa cuando el escrito lo escribe la IA: arma lo que
se le manda (la ficha del contrato, las cláusulas, los ejemplos, el plan de beneficios, la
dosis, la tarifa…), la llama, revisa lo que devuelve y lo corrige.

**Las trampas, revisadas antes de mudar.**

- **Entran 64 valores.** 48 existen siempre al llegar ahí y van por su nombre. 16 los crea
  algún camino y otro no, y van como `_NO_EXISTE` cuando no existen; la etapa los borra
  antes de empezar, como en la etapa 7.
- **Salen 47.** 33 existen siempre al terminar, y 14 solo en algunos caminos: vuelven como
  `_NO_EXISTE` cuando no existen, y `analizar` solo guarda los que existen. Lo que no se
  creó sigue sin existir, igual que antes. La lista está en `_SALIDAS_DE_LA_IA`.
- **Lo que leen de afuera sus 12 funciones internas y sus comprensiones (35 en total)** es
  lo mismo que antes, comparado uno por uno.
- **Ningún `return` de `analizar` adentro:** los 11 que hay son de esas funciones internas.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas).

**Un arreglo de la etapa 6, que viaja en esta (11-12-2026).** Al partir las etapas por
dentro (Fase 2b, sección 3u) se vio un cambio que la etapa 6 metió sin querer. La red del
soporte que el anexo sí exige pregunta `"_documento_precisado" in locals()` para saber si
escribió la IA. Desde la etapa 6, ese nombre le llegaba como None cuando no existía, y
entonces la pregunta daba siempre que sí. Con una glosa SO, en defensa, y el escrito de la
plantilla o de la abstención, la red corría, y antes no. En el PC no cambió ningún
resultado, y se comprobó con el motor completo: la plantilla no corre (`PLANTILLAS_CODIGO`
está vacío), y con la abstención el escrito sale igual con y sin el arreglo, porque su texto
fijo no trae las frases que busca esa red. La etapa 6 ya se fusionó (#1503), así que el
arreglo viaja aquí. Ahora le llega como `_NO_EXISTE` y la etapa lo borra al empezar, como
las demás entradas que algún camino no crea: la pregunta vuelve a dar lo de antes. Una
prueba nueva, `tests/test_services/test_lo_que_se_pregunta_si_existe.py`, mira todo el motor
y no deja que vuelva a pasar. Falla con el código de la etapa 6 y pasa con este.

**Comprobado.**

- Las 178 sentencias y los 1.197 comentarios se compararon con el original, uno por uno:
  idénticos.
- Se dañó a propósito, uno por uno, una muestra de 8 de los 64 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 4 de 8. No notó `_ficha_vig`, `_parr_tar`, `ctx_oficial`, `documentos_a_la_vista`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 26 min 4 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,32 %, y el piso de la Fase 1.3 subió de 87,80 % a 88,00 %.

`analizar` queda en 1.750 renglones (5.695 después de la etapa 7).

**Lo que sigue de la Fase 2:** la etapa 9, elegir el camino (sección 3o).

## 3o. La Fase 2, novena etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-9`)

Sale de la rama de la etapa 8 (#1509). Los 708 renglones que deciden el camino del
escrito se mudaron tal cual a `GlosaService._elegir_el_camino`, con sus comentarios y en el
mismo orden: el texto fijo de cada caso (ratificación, cobertura, compra, FOMAG, quemados,
tarifa sin contrato, devolución…), la plantilla o la IA, y lo que cada camino necesita: el
CUPS verificado, si se abstiene, el párrafo de citas, las ubicaciones y las correcciones
previas.

**Las trampas, revisadas antes de mudar.**

- **Entran 23 valores**, todos existen al llegar ahí y van por su nombre.
- **Salen 31.** 24 existen siempre al terminar, y 7 solo en algunos caminos: vuelven como
  `_NO_EXISTE` cuando no existen, y `analizar` solo guarda los que existen. `tipo_glosa` es
  uno de esos 7: si el camino no lo cambia, se queda el que ya traía.
- **No escribe en `self` ni espera nada**, y no sale a mitad de camino.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas). Antes del
  arreglo de la sección 3k, aquí fallaban cinco: las de la abstención con el CUPS y la de
  pertinencia contra tarifa.

**Comprobado.**

- Las 46 sentencias y los 238 comentarios se compararon con el original, uno por uno:
  idénticos.
- Se dañó a propósito, uno por uno, una muestra de 4 de los 23 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 4 de 4: cada daño hizo fallar al menos una prueba que ya existía, y después el archivo volvió a quedar como estaba.
- La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 28 min 49 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,35 % (el piso de la Fase 1.3 sigue en 88,00 %).

`analizar` queda en 1.109 renglones (1.750 después de la etapa 8).

**Lo que sigue de la Fase 2:** la etapa 10, escribir el escrito (sección 3p).

## 3p. La Fase 2, décima etapa (10-12-2026, rama `opencode/auditoria-fase-2-etapa-10`)

Sale de la rama de la etapa 9 (#1510). La cadena `if argumento_fijo: … elif
usa_plantilla: … else:` (274 renglones), con la llamada al camino de la IA adentro, se mudó
tal cual a `GlosaService._escribir_el_escrito`, con sus comentarios y en el mismo orden. Es
donde se escribe el escrito por el camino que eligió la etapa 9: el texto fijo, la
plantilla o la IA (etapa 8).

**Las trampas, revisadas antes de mudar.**

- **Entran 59 valores.** 55 existen siempre al llegar ahí y van por su nombre. 4
  (`cada_codigo_con_su_seccion`, `cod_res`, `desc_res` y `rec`) solo existen en algunos
  caminos: van como `_NO_EXISTE` cuando no existen, y la etapa los borra antes de empezar.
- **Salen 48.** 16 existen siempre al terminar, y 32 solo en algunos caminos (casi todos
  los del camino de la IA): `analizar` solo guarda los que existen.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas).

**Comprobado.**

- La cadena y sus 39 comentarios se compararon con el original: idénticos.
- Se dañó a propósito, uno por uno, una muestra de 4 de los 59 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 2 de 4. No notó `cada_codigo_con_su_seccion`, `rec`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 23 min 5 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,45 %, y el piso de la Fase 1.3 subió de 88,00 % a 88,10 %.

`analizar` queda en 979 renglones (1.109 después de la etapa 9).

**Lo que sigue de la Fase 2:** la etapa 11, lo de después de escribir (sección 3q).

## 3q. La Fase 2, etapa 11 (10-12-2026, rama `opencode/auditoria-fase-2-etapa-11`)

Sale de la rama de la etapa 10 (#1511). Lo que pasa justo después de escribir el
escrito (328 renglones) se mudó tal cual a `GlosaService._despues_de_escribir`, con sus
comentarios y en el mismo orden: el porcentaje, la auditoría previa, la respuesta de varios
códigos y los documentos que el hospital dice haber recibido.

**Las trampas, revisadas antes de mudar.**

- **Entran 39 valores.** 29 existen siempre y van por su nombre. 10 los crea solo el camino
  de la IA (el argumento, la tarifa, el servicio, el contrato, el texto del prompt…): van
  como `_NO_EXISTE` cuando no existen, y la etapa los borra antes de empezar.
- **Salen 10.** 6 existen siempre al terminar, y 4 solo en algunos caminos: `analizar` solo
  guarda los que existen.
- **Lleva `await`**, como `analizar`. Lo que leen de afuera sus dos comprensiones es lo
  mismo que antes.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas).

**Comprobado.**

- Las 14 sentencias y los 93 comentarios se compararon con el original, uno por uno:
  idénticos.
- Se dañó a propósito, uno por uno, una muestra de 4 de los 39 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 3 de 4. No notó `servicio_ia`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 23 min 40 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,42 % (el piso de la Fase 1.3 sigue en 88,10 %).

`analizar` queda en 709 renglones (979 después de la etapa 10).

**Lo que sigue de la Fase 2:** la etapa 12, la confianza y el piloto (sección 3r).

## 3r. La Fase 2, etapa 12 (10-12-2026, rama `opencode/auditoria-fase-2-etapa-12`)

Sale de la rama de la etapa 11 (#1512). Los 128 renglones que van entre la revisión
de las citas y las redes del final se mudaron tal cual a
`GlosaService._la_confianza_y_el_piloto`, con sus comentarios y en el mismo orden: la
confianza del dictamen, el piloto automático, el ajuste del porcentaje por la evidencia y el
letrero de la entidad pagadora corregida.

**Las trampas, revisadas antes de mudar.**

- **Entran 17 valores.** 11 existen siempre y van por su nombre. 6 (`_e`, `_val_fact_str`,
  `_val_pact_str`, `_vf`, `_vp` y `c`) solo existen en algunos caminos: van como
  `_NO_EXISTE` cuando no existen, y la etapa los borra antes de empezar.
- **Salen 4**, que existen siempre: el escrito, el porcentaje, la confianza y el piloto.
- **El orden se mantiene:** el letrero de la entidad corregida va después del ajuste del
  porcentaje y antes del resultado (lo cuida `test_ronda20_fixes.py`, que lee el análisis
  completo).
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas).

**Comprobado.**

- Las 7 sentencias y los 38 comentarios se compararon con el original, uno por uno:
  idénticos. Lo que leen de afuera su función interna y sus comprensiones (3 en total) es
  lo mismo que antes.
- Se dañó a propósito, uno por uno, una muestra de 4 de los 17 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 0 de 4. No notó `_e`, `_val_fact_str`, `_val_pact_str`, `_vf`: ninguna prueba recorre un camino donde ese valor cambie el escrito. La mudanza lo pasa igual (comprobado con el árbol de Python), pero queda dicho que ninguna prueba lo cuida.
- La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 24 min 5 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,45 % (el piso de la Fase 1.3 sigue en 88,10 %).

`analizar` queda en 607 renglones (709 después de la etapa 11).

**Lo que sigue de la Fase 2:** la etapa 13, lo que se sabe de la glosa (sección 3s).

## 3s. La Fase 2, etapa 13 (10-12-2026, rama `opencode/auditoria-fase-2-etapa-13`)

Sale de la rama de la etapa 12 (#1513). Los 64 renglones entre la etapa 3 y la
etapa 9 se mudaron tal cual a `GlosaService._lo_que_se_sabe_de_la_glosa`, con sus
comentarios y en el mismo orden: el tipo de glosa, si es extemporánea, la etapa procesal y
si es una ratificación, si hay soportes (y el aviso cuando no hay ninguno), si es una
urgencia, si es de tarifa, la entidad y si hay contrato.

**Las trampas, revisadas antes de mudar.**

- **Entran 7 valores y salen 10**, que existen siempre.
- **El `import` de adentro** (`el_servidor_tiene_soportes`) no se lee más abajo en
  `analizar`: se miró con el árbol de Python.
- **Las pruebas que leen el texto de `analizar`:** ninguna se tocó; la etapa se agregó a
  `ETAPAS_DE_ANALIZAR`, y las 47 que leen el texto del motor pasan (1.937 pruebas).

**Comprobado.**

- Las 10 sentencias y los 40 comentarios se compararon con el original, uno por uno:
  idénticos.
- Se dañó a propósito, uno por uno, una muestra de 4 de los 7 valores que recibe la etapa: los que algún camino no crea y algunos de los que van por su nombre (cambiados por lo que llegaría si se perdieran en el camino). La red notó 4 de 4: cada daño hizo fallar al menos una prueba que ya existía, y después el archivo volvió a quedar como estaba.
- La batería completa, VERDE: 39.497 pruebas pasan y 112 se saltan, en 22 min 35 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,47 % (el piso de la Fase 1.3 sigue en 88,10 %).

`analizar` queda en 565 renglones (607 después de la etapa 12). Ya no le queda ni una regla:
solo las llamadas a las etapas y lo que se hace con lo que devuelven.

**Lo que sigue de la Fase 2:** la etapa 14, que deja a `analizar` como coordinador (sección
3t).

## 3t. La Fase 2, etapa 14: `analizar` queda como coordinador (10-12-2026, rama `opencode/auditoria-fase-2-etapa-14`)

Sale de la rama de la etapa 13 (#1515). Después de la etapa 13, a `analizar` no le
quedaba ni una regla: solo llamaba a las doce etapas y pasaba de una a otra, nombre por
nombre, lo que cada una devolvía. Eran 565 renglones, casi todos de eso. Ahora:

- todo lo que se va sabiendo vive en un dict, `sabido`, con el nombre que cada cosa tenía
  adentro de `analizar`;
- cada etapa declara lo que toma en su `_ENTRADAS_DE_LA_ETAPA_N`, de una de tres maneras:
  - «por nombre», lo que siempre existe;
  - «si existe», que llega en None cuando ese camino no lo creó, como `locals().get`;
  - «centinela», que llega como `_NO_EXISTE`, y la etapa lo borra antes de empezar;
- lo que devuelve cada etapa se guarda en `sabido`:
  - los dict de las etapas 9 a 13, sin lo que vuelve como `_NO_EXISTE` (`_guardar`);
  - los de las etapas 1, 2, 3, 4, 6 y 7, campo por campo, con el nombre que tenía en
    `analizar` (`_guardar_campos`);
- la explicación de `analizar` (su docstring) dice las doce etapas en el orden en que
  corren.

`analizar` queda en **102 renglones**. Eran 565 después de la etapa 13 y 9.327 cuando
empezó la auditoría. La meta de la sección 5 es menos de 300.

**Por qué no cambia nada.**

- **Cada etapa recibe lo mismo que antes.** Se comprobó con el árbol de Python contra el
  `analizar` de la etapa 13, etapa por etapa: los mismos nombres, y cada uno de la misma
  manera (por nombre, con `locals().get` o como centinela). Lo que devuelve se guarda con
  los mismos nombres, y los dict de salida coinciden con sus tuplas `_SALIDAS`.
- **Lo que antes no existía sigue sin existir:** no entra en `sabido`. Así, «si existe» da
  None y «centinela» da `_NO_EXISTE`, igual que antes.
- **Si una etapa pidiera por nombre algo que no existe, revienta igual que antes:**
  `_tomar` da el mismo error que daba Python (`UnboundLocalError`).
- **Fuera de `analizar` y del bloque de las tablas, el archivo no cambió.** Se comparó
  renglón por renglón; lo único más es el `import` de `NamedTuple`.
- **Ninguna función interna cruza el borde de una etapa.** Ninguna etapa recibe una
  función definida fuera de ella, y ninguna devuelve una de las suyas. Así, cada función
  interna sigue leyendo de afuera exactamente lo mismo que antes. Se miró con el árbol de
  Python, de la etapa 5 a la 13.
- **Una advertencia que ya existía, y sigue igual:** la etapa 7 pide por nombre `dictamen`,
  y la 5, `riesgo`, `cod_res` y `pac_ia`. En el árbol de Python, esos cuatro solo salen en
  algunos caminos. En los casos de la batería siempre existen. Si algún día faltaran,
  `analizar` reventaría igual que antes.

**Una prueba nueva:** `tests/test_services/test_analizar_es_un_coordinador.py`, con 52
pruebas, cuida esto:

- `analizar` tiene menos de 300 renglones y ni un `if`, `for` ni `try`: solo el orden;
- llama las doce etapas en su orden;
- la tabla de entradas de cada etapa es exactamente su firma;
- lo que llega como centinela es justo lo que la etapa borra, y al revés;
- nadie pide por nombre lo que todavía no existe;
- cada campo de los dataclass se guarda;
- las tres ayudas se portan como `analizar` con sus variables.

Se dañó a propósito de cuatro maneras: quitar una entrada, pasar una centinela a «por
nombre», quitar un campo y guardar lo que no existe. La prueba notó los cuatro daños.

**Comprobado.**

- Las 47 pruebas que leen el texto del motor pasan, leyendo el análisis completo
  (`tests/el_analisis.py`).
- La batería completa, VERDE: 39.549 pruebas pasan y 112 se saltan, en 22 min 43 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,28 % (el piso de la Fase 1.3 sigue en 88,10 %).

**Lo que queda, dicho claro.** La meta de la Fase 2 se cumple: la sección 5 dice
«analizar debería quedar como un coordinador de menos de 300 líneas». La señal de la
sección 7, «Función más grande: menos de 300», todavía no. Ahora la más grande es
`_el_camino_de_la_ia`, con 4.152 renglones, y le siguen `_la_revision_de_las_citas`, con
1.984, y `_las_redes_del_final`, con 1.390. Partirlas es el mismo trabajo, por dentro de
cada etapa, y se puede seguir igual: una parte por PR.

## 3u. La Fase 2b, primera parte: siete etapas partidas por dentro y dos funciones más (10 y 11-12-2026, rama `opencode/auditoria-fase-2b-1`)

Con la etapa 14, `analizar` quedó en 102 renglones: la meta de la Fase 2 («un coordinador de
menos de 300 líneas»). La sección 7 mide algo más: «Función más grande: 9.327 líneas → Menos de
300». Como las etapas se mudaron enteras, después de la Fase 2 seguían pasando de 300 diez
funciones de `glosa_service.py`, y la más grande tenía 4.152 renglones. *Lo entendió Claude:*
las órdenes de Yesid («sigue y no te detengas, completa todo el plan»; «completame todo a mas
tarde el sabado a las 6: pm») incluyen esa señal. Antes de empezar se le avisó el costo en el
chat, el 10-12 a las 21:40 UTC: cerca de una hora de batería por PR, y las funciones de los
demás archivos de `app/` (28) no alcanzan todas para el sábado. Si prefiere que espere, estos
PR se quedan en borrador.

Esta primera parte parte por dentro siete etapas, en 49 tramos con nombre. Se usó el método de
la Fase 2: cada tramo tiene, tal cual y en el mismo orden, los renglones que estaban en la
etapa, con sus comentarios.

| Etapa | Antes | Ahora | Sus tramos (renglones) |
|---|---|---|---|
| 4 · `_la_entidad_y_los_codigos` | 305 | 241 | la entidad efectiva y la ARL (94) |
| 6 · `_las_redes_del_final` | 1.394 | 252 | lo que la glosa pide (207); lo que no cuadra (229); el cobro doble y la historia (236); lo que se afirma sin respaldo (282); las fechas, el plan y las cuentas (238); la tarifa y la dosis (205); la devolución y los retoques del final (132) |
| 7 · `_la_revision_de_las_citas` | 1.984 | 181 | 11 tramos del `try`, de 156 a 262 renglones; el del `except` (20) y el del `return` (43) |
| 8 · `_el_camino_de_la_ia` | 4.152 | 267 | 21 tramos, de 132 a 247 renglones, menos uno: la revisión del escrito de la IA (1.006) |
| 9 · `_elegir_el_camino` | 753 | 189 | los escritos fijos del motor (250); la ratificación (231); lo que pidió el auditor y la tarifa (226); la plantilla y la abstención (96) |
| 10 · `_escribir_el_escrito` | 362 | 283 | el escrito fijo (135) |
| 11 · `_despues_de_escribir` | 409 | 205 | las marcas, la tarifa y la envoltura (165); un dictamen por código (198) |

El paso de datos es el de las etapas:

- lo que un tramo lee le llega con su mismo nombre;
- lo que algún camino no crea le llega como «no existe» (`_NO_EXISTE`), y el tramo lo borra al
  empezar;
- lo que crea y se lee después vuelve en un dict, y la etapa lo toma.

En seis de las siete etapas ningún tramo está dentro de un `try` de su etapa, así que si algo
falla a la mitad pasa lo mismo que antes: el error sale de la etapa. La séptima, la revisión de
las citas, se explica abajo.

**El camino de la IA, como coordinador.** Con 21 tramos, las llamadas escritas una por una
dejaban la etapa en 694 renglones. Quedó como `analizar` en la etapa 14: lo que se va sabiendo
vive en un dict (`sabido`), cada tramo toma de ahí lo que pide (`_ENTRADAS_DE_LA_IA_1` a
`_21`), y lo que devuelve se guarda ahí. Su explicación nombra los 21 tramos en el orden en que
corren: el pedido a la IA (del 1 al 10), el dictamen directo y la llamada (11 y 12), la
revisión de lo que devolvió (13 a 16), las limpiezas del argumento (17 y 18), la autocrítica
(19) y las redes del final del camino (20 y 21).

**La revisión de las citas, un solo `try`.** Su cuerpo era un `try` de 1.891 renglones con un
`except` que avisa, pone `verif_citas` en None y anota la revisión fallida, y después el `return`
del resultado. Si una red falla a la mitad, el `except` y el `return` tienen que ver lo que ya
alcanzó a cambiar, igual que antes. Por eso:

- cada uno de los 11 tramos corre su parte dentro de un `try/finally`, y en el `finally` deja lo
  que alcanzó a crear (`_lo_alcanzado`);
- el ayudante `_con_lo_que_alcance` lo guarda en lo sabido aunque el tramo falle, y deja que el
  error siga su camino hasta el `except` de la etapa;
- el `except` y el `return` van en sus propios tramos, tal cual
  (`_si_falla_la_revision_de_las_citas` y `_lo_que_devuelve_la_revision_de_las_citas`).

Tres pruebas con tramos de juguete lo comprueban:

- lo que alcanzó a crearse queda y el error sigue;
- un tramo `async` que termina deja todo, y lo que no existía sigue sin existir;
- si falta algo que se pide por su nombre, revienta igual que antes.

**Dos funciones chicas, con tres textos fijos al módulo.** La llamada a Groq
(`_llamar_groq_con_retry`, 325 renglones) armaba en cada llamada el mismo encabezado contra la
copia, un texto fijo de 75 renglones (`_ANTI_COPIA_PREFIX`). La del art. 168
(`_neutralizar_art_168_fuera_de_contexto`, 316) compilaba en cada llamada las mismas dos
expresiones regulares fijas (`pat_art168` y `pat_art168_con_su_texto`). Las tres pasaron al
módulo, con su mismo nombre y su mismo valor. Ninguna funciona por tramos, porque las dos tienen
`return` a mitad de camino. Las funciones quedaron en 250 y 271 renglones.

Un programa lo comprobó antes de tocar nada:

- cada valor lee solo literales, el módulo `re` o la otra constante que también se pasa;
- cada nombre se asigna una sola vez y no existía en el módulo;
- ninguna de las dos funciones usa `locals()`;
- cada función, sin esas asignaciones, quedó igual árbol contra árbol, y el valor que vive en
  el módulo es el mismo.

Dos pruebas tuvieron que cambiar: `test_la_autocritica_no_mete_citas.py` y
`test_bateria_b5dd_hecho_sin_hc.py` buscaban frases del encabezado de Groq en el texto de la
función o de la clase. Ahora las buscan en la constante, y miran que la función la use.

**Uno sigue pasando de 300: la revisión del escrito de la IA** (`_la_revision_del_escrito_de_la_ia`,
1.006 renglones, R-CEREBRO #1). Es un solo `if` con un `try` adentro, y su función anidada
`_defectos_que_bloquean` tiene 524 renglones. Ese `try` tiene ocho funciones anidadas que leen
variables de afuera, y tres se vuelven a llamar con el escrito reescrito (`res_retry`). Partirla
pide revisar, función por función, que cada una siga viendo lo mismo. Va en la parte siguiente.

**Cómo se comprobó, sin llamar a la IA:**

1. **Rearmándolas.** A cada etapa se le volvió a poner el cuerpo de sus tramos donde los
   llama, y quedó idéntica a la de antes, árbol contra árbol (`ast.dump`), sentencia por
   sentencia. Lo mismo para la de escribir, cuyo tramo está dentro de un `if`, y para la
   revisión de las citas: su `try` rearmado tiene las mismas 87 sentencias, el mismo `except` y
   el mismo `return`. No se perdió
   ningún comentario, las firmas no cambiaron y el resto del archivo quedó igual.
2. **El paso de datos, leído del código:**
   - ningún tramo lee algo que la etapa tenía y que no le llega;
   - todo lo que crea y se lee después, vuelve;
   - cada parámetro se le pasa con su mismo nombre.
3. **Ningún tramo se lleva un `locals()` suelto.** Dentro de un tramo, `locals()` ve solo lo
   del tramo, no lo de la etapa. Rearmar no lo ve, porque el texto es el mismo. Así se atajó
   un error del propio partidor antes de cualquier commit: el último tramo del camino de la IA
   se había llevado el `_lo_que_queda = locals()` de la cola.
4. **El coordinador, contra las llamadas escritas.** Un programa comparó las dos versiones del
   camino de la IA:
   - los mismos 21 tramos, en el mismo orden y con los mismos `await`;
   - cada tabla, igual a lo que se pasaba nombre por nombre;
   - lo sabido al empezar es la lista de parámetros, y la cola es la misma;
   - ningún tramo pide por su nombre algo que todavía puede no existir;
   - el resto del archivo, igual.
5. **Las funciones de adentro.** Las funciones anidadas de los tramos se usan solo dentro de la
   sentencia donde nacen, y los generadores se consumen en el mismo renglón: ninguno sale de su
   tramo.
6. **Las pruebas que leen el texto del motor** leen también los tramos: los 49 quedaron en
   `ETAPAS_DE_ANALIZAR` (`tests/el_analisis.py`), y cada uno se pone donde lo llama su etapa.
   `tests/el_analisis.py` reconoce además el tramo que se pasa para que otro lo corra
   (`_con_lo_que_alcance(sabido, self._tramo, …)`).
   Dos pruebas tuvieron que cambiar:
   - `test_la_cita_que_no_era_una_cita.py` no contaba como «tocar el escrito» pasarlo de una
     etapa a `analizar` (`dictamen = _etapa6.dictamen`). Ahora tampoco cuenta pasarlo de un
     tramo a su etapa (`dictamen = _las_redes_7["dictamen"]`).
   - `test_analizar_es_un_coordinador.py` buscaba en la etapa 7 el borrado de lo que llega como
     `_NO_EXISTE`. En una etapa que es a su vez coordinador ese borrado lo hace `_guardar`, que
     no lo guarda, y cada tramo lo borra al empezar. Ahora la prueba lo reconoce, y mira que lo
     que entra así sea justo lo que la firma recibe como `_NO_EXISTE`.
7. **Dos pruebas nuevas:**
   - `tests/test_services/test_las_etapas_partidas_en_tramos.py`. Mira el código, porque un
     nombre que no se pasa solo revienta el día en que corre ese camino:
     - cada etapa llama sus tramos en orden y una sola vez;
     - cada tramo recibe lo que pide, con su mismo nombre (o en la tabla del coordinador);
     - lo que llega como «no existe» se borra al empezar;
     - lo que el tramo devuelve lo toma su etapa;
     - el tramo de un `try` deja lo que alcanzó a crear, y el `try` de la etapa tiene sus
       tramos, su `except` y su `return`;
     - en el coordinador, nadie pide por su nombre lo que todavía no existe (para el `except`
       y el `return`, solo cuenta lo que la etapa recibió).
   - `tests/test_services/test_las_funciones_del_motor_no_pasan_de_300.py`. Ninguna otra
     función de `glosa_service.py` pasa de 300 renglones, y las que todavía pasan no pueden
     crecer: si una de verdad tiene que crecer, se sube su número en el mismo cambio, con la
     razón. *Lo propuso Claude.*
8. **La batería completa:** VERDE: 39.715 pruebas pasan y 112 se saltan, en 22 min 52 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,63 %, y el piso de la Fase 1.3 subió de 88,10 % a 88,30 %.

**Lo que se vio de paso, y ya va arreglado en la etapa 8 (sección 3n).** Al partir las redes del
final apareció un cambio que la etapa 6 metió sin querer. La red del soporte que el anexo sí
exige pregunta `"_documento_precisado" in locals()` para saber si escribió la IA. Con el nombre
llegando como None, la pregunta daba siempre que sí. Desde la etapa 8, el nombre llega como
`_NO_EXISTE` y se borra al empezar. Aquí ese nombre pasa igual al tramo 4 de las redes del final.
Una prueba, `test_lo_que_se_pregunta_si_existe.py`, revisa todo el motor para que no vuelva a
pasar.

**Sin daños a propósito esta vez.** En la Fase 2 se dañaban entradas de las etapas para ver si
las pruebas lo notaban. Aquí la prueba fuerte es el rearmado del punto 1, que demuestra que el
código es el mismo. Las averías del paso de datos las miran las pruebas nuevas del punto 7. Así
se ahorró cerca de una hora de procesador.

**Lo que queda en `glosa_service.py`:** solo `_la_revision_del_escrito_de_la_ia` (1.006
renglones, un `if` con un `try`) y su función anidada `_defectos_que_bloquean` (524).

En el resto de `app/` hay otras 28 funciones de más de 300 renglones.

## 3v. La Fase 2b, segunda parte: el pedido a la IA, partido por dentro (11-12-2026, rama `opencode/auditoria-fase-2b-2`)

Después de la primera parte, la función más grande de `app/` era `build_user_prompt`
(`app/services/glosa_ia_prompts.py`, 1.999 renglones). Arma el pedido que recibe la IA para
cada glosa: la entidad, los conceptos, los datos del caso, la norma, las cláusulas, lo
clínico, la complejidad, el tono, las cifras y el pedido final. Siguen las órdenes de Yesid que
cita la sección 3u. Sale de la rama de la primera parte.

**Lo común de los tramos, en su propio módulo.** `_NO_EXISTE`, `_Entradas`, `_tomar`,
`_guardar`, `_guardar_campos` y `_con_lo_que_alcance` vivían en `glosa_service.py`. El pedido no
los podía importar de ahí, porque `glosa_service.py` ya importa el pedido y quedaría un círculo.
Pasaron, tal cual, a `app/services/tramos.py`, y `glosa_service.py` los importa con los mismos
nombres. Así es un solo `_NO_EXISTE` para todos, y no hay que copiar nada. Un programa comprobó
dos cosas: que las seis definiciones son las mismas, árbol contra árbol, y que el resto de
`glosa_service.py` quedó igual. El único cambio aparte es el import de `NamedTuple`, que solo
usaba `_Entradas`.

**El pedido, en diez tramos.** `build_user_prompt` quedó como coordinador, igual que `analizar`:
lo sabido en un dict y cada tramo con su tabla (`_ENTRADAS_DE_EL_PEDIDO_1` a `_10`). Los tramos,
en el orden en que corren:

| # | Tramo | Renglones |
|---|---|---|
| 1 | la entidad y los conceptos | 237 |
| 2 | las objeciones y los vicios | 263 |
| 3 | los datos del caso | 210 |
| 4 | la norma y la causal | 253 |
| 5 | las cláusulas | 248 |
| 6 | lo clínico y la cuenta | 235 |
| 7 | la complejidad y el expediente | 220 |
| 8 | la longitud, el tono y el excedente | 204 |
| 9 | el contrato y las cifras | 252 |
| 10 | el pedido armado (el `return`) | 135 |

`build_user_prompt` pasa de 1.999 a 133 renglones.

**Cómo se comprobó, sin llamar a la IA:**

1. **Rearmándola.** Con el cuerpo de cada tramo puesto donde se lo llama, la función quedó
   idéntica a la de antes, árbol contra árbol, en sus 152 sentencias. Las versiones para
   funciones del módulo de las mismas revisiones de la primera parte también pasaron: ningún
   tramo lee algo de la función que no le llegue, y el resto del archivo quedó igual.
2. **El coordinador, contra las llamadas escritas:** los mismos diez tramos, en el mismo orden;
   cada tabla igual a lo que se pasaba nombre por nombre; lo sabido al empezar son los 26
   parámetros; nadie pide por su nombre algo que todavía puede no existir.
3. **Las pruebas que tocan el pedido:** 147 archivos, que pasan. Una tuvo que cambiar:
   `test_lo_que_mostro_la_bateria_b5dd_contrato_revision.py` leía `build_user_prompt` como texto
   y busca un renglón que ahora vive en el primer tramo. Ahora lo lee entera, con cada tramo en
   su sitio: `fuente_con_sus_tramos`, nueva en `tests/el_analisis.py`, hace para las funciones
   del módulo lo mismo que `fuente_del_analisis` hace para `analizar`.
4. **Una prueba nueva**, `tests/test_services/test_las_funciones_del_modulo_partidas_en_tramos.py`:
   - la función llama sus tramos en orden, y el último devuelve;
   - lo sabido empieza con todo lo que recibe;
   - cada tramo recibe lo que pide y borra lo que no existía;
   - nadie pide por su nombre lo que todavía no existe.
5. **El tope de 300** (`test_las_funciones_del_motor_no_pasan_de_300.py`) mide ahora también
   `glosa_ia_prompts.py`.
6. **La batería completa:** VERDE: 39.720 pruebas pasan y 112 se saltan, en 22 min 39 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,60 % (el piso de la Fase 1.3 sigue en 88,30 %).

**Lo que queda.** En `glosa_service.py`, la revisión del escrito de la IA (1.006 renglones) y
su función anidada (524): ver la sección 3u. En el resto de `app/` siguen 27 funciones de más de
300 renglones. La más grande es `lifespan` (`app/arranque/ciclo.py`, 1.869), el arranque del
motor. Esa función tiene un `yield` entre el arranque y el apagado, un `global`, funciones
anidadas que se usan a lo largo del arranque y los `ALTER` congelados de la Fase 4.1, así que
pide su propio análisis antes de tocarla.

## 3w. La Fase 2b, tercera parte: las funciones grandes del resto de `app/` (11-12-2026, rama `opencode/auditoria-fase-2b-3`)

Después de la segunda parte, `glosa_service.py` y el pedido a la IA ya no tenían funciones de
más de 300 renglones, salvo la revisión del escrito de la IA. En el resto de `app/` quedaban 27.
Esta parte parte 22 de ellas con el mismo método: tramos con nombre, movidos tal
cual, con sus comentarios y en el mismo orden. Siguen las órdenes de Yesid que cita la sección
3u. Sale de la rama de la segunda parte.

| Archivo | Función | Antes | Ahora | Tramos (renglones) |
|---|---|---|---|---|
| `app/services/glosas_adres_excel.py` | `construir_informe_paquete` | 669 | 153 | `_informe_paquete_la_hoja_de_datos` (130); `_informe_paquete_como_leer_y_el_resumen` (273); `_informe_paquete_causales_areas_y_centros` (150); `_informe_paquete_gestores_y_facturas` (213) |
| `app/services/preauditoria_excel.py` | `construir_consolidado_excel` | 739 | 127 | `_consolidado_la_hoja_facturas` (146); `_consolidado_como_leer` (205); `_consolidado_el_resumen` (198); `_consolidado_las_devoluciones_por_gestor_y_entidad` (279) |
| `app/services/informe_radicacion_y.py` | `escribir_excel` | 953 | 227 | `_excel_de_lo_radicado_el_resumen` (213); `_excel_de_lo_radicado_el_resumen_por_entidad` (174); `_excel_de_lo_radicado_radicadas_y_glosadas` (223); `_excel_de_lo_radicado_grupos_soportes_y_envios` (165); `_excel_de_lo_radicado_para_revisar_y_la_norma` (204) |
| `app/api/routers/diagnostico.py` | `diagnostico_completo` | 628 | 60 | `_diagnostico_el_servidor_la_base_y_los_soportes` (219); `_diagnostico_las_claves_de_la_ia` (241); `_diagnostico_errores_lotes_y_volumen` (181) |
| `app/api/routers/analizar.py` | `_persistir_y_responder` | 512 | 140 | `_persistir_la_entidad_el_estado_y_la_plata` (118); `_persistir_la_fila_de_la_glosa` (254); `_persistir_el_veredicto_y_el_expediente` (167) |
| `app/services/acta_conciliacion_pdf.py` | `pdf_acta` | 393 | 177 | `_pdf_acta_el_encabezado_y_la_tabla` (230); `_pdf_acta_observaciones_y_firmas` (109) |
| `app/services/dictamen_pdf.py` | `generar_pdf_dictamen` | 353 | 192 | `_pdf_dictamen_encabezado_ficha_y_detalle` (139); `_pdf_dictamen_respuesta_firma_y_pie` (137) |
| `app/services/oficio_devolucion_pdf.py` | `generar_pdf_oficio_devolucion` | 348 | 147 | `_pdf_oficio_encabezado_y_facturas` (216); `_pdf_oficio_firmas_y_pie` (100) |
| `app/api/routers/glosas.py` | `_reanalizar_impl` | 375 | 201 | `_reanalizar_el_texto_el_modo_y_la_plata` (131); `_reanalizar_guardar_el_escrito` (120) |
| `app/api/routers/glosas.py` | `mis_asignaciones` | 308 | 217 | `_mis_asignaciones_la_urgencia_y_la_vista` (135) |
| `app/services/asistente_radicacion.py` | `detalle` | 414 | 195 | `_detalle_los_documentos_uno_por_uno` (180); `_detalle_lo_obligatorio_y_lo_pendiente` (131) |
| `app/services/informe_radicacion_y.py` | `armar_informe` | 451 | 261 | `_informe_de_lo_radicado_factura_por_factura` (266) |
| `app/services/envio_de_la_respuesta.py` | `_enviar` | 308 | 232 | `_enviar_el_correo_y_su_constancia` (139) |
| `app/services/paquete_radicacion.py` | `preparar_factura` | 317 | 220 | `_preparar_factura_el_paquete_y_su_indice` (179) |
| `app/services/validador_dictamen.py` | `detectar_defectos_criticos` | 628 | 116 | `_defectos_el_inicio_el_correo_y_las_frases` (198); `_defectos_la_fuga_las_citas_y_la_plata` (228); `_defectos_la_longitud_y_lo_que_no_esta` (188) |
| `app/services/multi_codigo.py` | `_generar_seccion_codigo` | 549 | 184 | `_seccion_el_pedido_a_la_ia` (228); `_seccion_sin_soporte_y_los_hechos` (114); `_seccion_la_regla_y_el_cierre` (243) |
| `app/api/routers/tarifa_liquidador.py` | `buscar_codigo` | 464 | 176 | `_buscar_codigo_soat_y_propia` (124); `_buscar_codigo_el_puente_cups_soat` (220); `_buscar_codigo_lo_pactado_y_el_orden` (111) |
| `app/services/mallas_conciliacion_entidad.py` | `aplicar_a_mesa` | 343 | 188 | `_aplicar_a_mesa_renglon_por_renglon` (235) |
| `app/api/routers/analizar.py` | `_extraer_soportes_del_servidor` | 315 | 160 | `_soportes_del_servidor_uno_por_uno` (220) |
| `app/services/few_shot_gold.py` | `obtener_ejemplos_gold` | 390 | 225 | `_ejemplos_gold_los_filtros` (124); `_ejemplos_gold_lo_levantado_y_lo_parecido` (119) |
| `app/services/citation_verifier.py` | `verificar_citas` | 870 | 214 | `_citas_las_normas_y_las_sentencias` (218); `_citas_los_articulos` (222); `_citas_las_vacias_y_lo_leido` (108); `_citas_literales_lo_que_se_busca` (86); `_citas_las_literales_una_por_una` (234) |
| `app/services/few_shot_gold.py` | `bloque_few_shot_para_prompt` | 322 | 85 | `_few_shot_el_bloque_del_banco_hus` (270) |

Entre todas pasan de 10.649 a 3.897 renglones; los 52 tramos miden de 86 a
279.

**Cómo quedan.** Casi todas son informes (los Excel y los PDF), rutas de la página (el
diagnóstico, guardar y responder, re-analizar, mis asignaciones) y revisiones del escrito (las
citas, los defectos críticos, la sección de cada código adicional). Cada una llama a sus tramos
de forma escrita, uno por uno:

- lo que el tramo necesita le llega con su mismo nombre (`x=x`), o como «no existía»
  (`x=locals().get("x", _NO_EXISTE)`) cuando algún camino no lo crea, y el tramo lo borra al
  empezar;
- lo que el tramo crea y se lee después vuelve en un dict, y la función lo toma con los mismos
  nombres;
- un `return` de la mitad (el que corta cuando falta un dato) nunca va dentro de un tramo: se
  queda en la función.

En dos funciones el corte va dentro de un `if`: en `verificar_citas`, dentro de
`if citas_literales:` (la preparación y el ciclo de las citas literales); en
`bloque_few_shot_para_prompt`, dentro de `if solo_hus:` (todo menos su `return`).

**Cómo se comprobó, función por función y sin llamar a la IA:**

1. **Las funciones internas que cruzan tramos.** Una función interna lee lo de afuera cuando se
   la llama, no cuando se la define. Si queda en un lado y otro lado reasigna después algo que
   ella lee, antes veía el valor nuevo y después no. Una revisión nueva lo mira con la tabla de
   símbolos de Python antes de partir. Encontró un caso de verdad: en `_generar_seccion_codigo`,
   `_niega` lee `donde_niega_el_hecho`, que se reasigna más abajo. El corte se hizo de modo que
   las dos queden en el mismo tramo. La revisión se probó con un caso armado a propósito (lo
   marca) y con su arreglo (no lo marca).
2. **El rearmado:** con cada tramo puesto donde se lo llama, la función queda idéntica a la de
   antes, árbol contra árbol, y el resto del archivo también.
3. **El alcance exacto:** todo nombre que un tramo busca afuera existe en el módulo o es de
   Python. Si fuera una variable de la función que no le llega, fallaría al correr. También se
   probó con un caso armado (lo marca).
4. **Ruff** encontró un defecto de la herramienta, no del motor: no contaba `total_citas += 1`
   como lectura, y el tramo no habría recibido `total_citas`. Se corrigió antes de entregar, y
   la herramienta ahora calcula lo que lee cada tramo con los ámbitos exactos de Python. Con
   eso dejó de pasarles a los tramos variables que solo viven dentro de una comprensión.
5. **Un import que se usa en otro tramo.** Cuando un tramo importa algo que se usa después, o la
   función se lo pasa a un tramo como «no existía», el `import` lleva
   `# noqa: F401 (sale del tramo por …)` o `(pasa a un tramo con locals().get)`. Ruff no ve ese
   uso. El guion que lo pone solo lo pone si el nombre de verdad sale o pasa: un import sin uso
   seguiría saliendo como error.
6. **Las pruebas de cada módulo**, corridas después de cada corte. Tres leían una función como
   texto y ahora la leen con sus tramos en su sitio (`fuente_con_sus_tramos`):
   `test_si_falta_el_env_se_avisa.py` (el diagnóstico), `test_medir_tiempos_de_analizar.py`
   (guardar y responder) y `test_se_puede_saber_que_version_esta_corriendo.py`. Esta última
   la destapó la primera batería, que salió ROJO: buscaba en el texto del archivo en qué orden
   salen las secciones del diagnóstico, y los tramos quedan escritos más arriba. El orden del
   código que corre no cambió.
7. **Dos pruebas nuevas y una que se amplía:**
   - `test_las_funciones_partidas_con_llamadas_escritas.py`. Mira, de las 22, que
     cada tramo se llame una vez y en orden, que reciba exactamente lo que pide y de la forma en
     que lo pide, que borre lo que no existía y que la función tome justo lo que el tramo
     devuelve. Se probó dañando una llamada a propósito: la marca;
   - la del tope de 300 mide ahora todas las funciones de `app/`, no solo las del motor de
     glosas;
   - `tests/el_analisis.py` tiene las 22 en `TRAMOS_DE_LAS_FUNCIONES`, y la prueba de
     las coordinadoras solo mira las coordinadoras.
8. **La batería completa:** VERDE: 39.810 pruebas pasan y 112 se saltan, en 24 min 24 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,60 % (el piso de la Fase 1.3 sigue en 88,30 %).

**Lo que se vio de paso, y se arregló.**
`tests/test_api/test_la_clave_inicial_no_sirve_para_todo.py` fallaba si corría sola o de primera
en su proceso: 1 falla y 10 errores, «no such table: usuarios». Su fixture leía los usuarios sin
que nadie hubiera arrancado el motor, que es el que crea las tablas y los usuarios de la base de
prueba. En la batería pasaba porque otra prueba lo arrancaba antes; con otro orden habría
tumbado una batería sin que nada estuviera mal. Se comprobó en el árbol de la etapa 8, sin nada
de esta parte. Ahora la fixture arranca el motor antes de leer: sola pasa 14 de 14, y después de
la prueba de Alembic, 34 de 34.

**Lo que queda.** Siete funciones siguen pasando de 300 renglones. Están en `TODAVIA_PASAN`, no
pueden crecer, y cada una pide algo que el método de los tramos todavía no hace:

- `lifespan` (`app/arranque/ciclo.py`, 1.869): el arranque del motor, con un `yield` entre el
  arranque y el apagado, un `global` y los `ALTER` congelados de la Fase 4.1;
- la revisión del escrito de la IA (1.006) y su `_defectos_que_bloquean` (524): sus funciones
  internas leen variables de afuera que pueden no existir;
- `_procesar_filas_hoja` (497): el grueso está dentro de un ciclo de 447 renglones que sigue de
  largo con `continue`;
- `_analizar_impl` (461) y `armar` de COOSALUD (376 en motor-glosas): el grueso está dentro de
  un `try` cuyo `except` mira lo que alcanzó a pasar;
- `_procesar_filas_conceptos` (322): es un método, y los tramos de esta parte son funciones del
  módulo.
## 3x. La Fase 2b, cuarta parte: las funciones grandes que pedían algo más (11-12-2026, rama `opencode/auditoria-fase-2b-4`)

Después de la tercera parte quedaban siete funciones de más de 300 renglones, y cada una pedía
algo que el método de los tramos todavía no hacía (sección 3w). Esta parte le enseña eso a la
herramienta y parte las siete, más una octava que tenía exactamente 300 renglones
(`_portada_del_consolidado`, la portada del PDF consolidado): la auditoría pide menos de 300.
Son 8 en total, con el mismo método: tramos con nombre, movidos tal cual, con sus
comentarios y en el mismo orden. Siguen las órdenes de Yesid que cita la sección 3u.

Sale de la rama de la tercera parte, con `motor-glosas` traída antes con un merge normal (sin
forzar nada). Así `armar` de COOSALUD se parte en la versión del #1506, la que ya está
fusionada, y el PR no choca con ella.

`motor-glosas` se trajo hasta el #1512, sin el #1514 (COOSALUD v7). Con el #1514 la batería
sale en ROJO por una prueba que no es de esta parte: su `.cmd` nuevo se cierra sin pausa, y eso
lo arregla el #1516. Esta parte no toca ninguno de los 9 archivos del #1514, así que se
fusionan sin chocar.

El 14-12, cuando Yesid ya había fusionado hasta el #1520, GitHub marcó choques en este PR y en
el de la 3.4 sin que hubiera un solo renglón en conflicto: la rama y `motor-glosas` tenían dos
bases de fusión distintas. Se trajo `motor-glosas` otra vez, ya con el #1514 y el #1516, con un
merge normal.

| Archivo | Función | Antes | Ahora | Tramos (renglones) |
|---|---|---|---|---|
| `app/services/recepcion_service.py` | `RecepcionService._procesar_filas_conceptos` | 322 | 262 | `_conceptos_la_cache_y_lo_tomado` (67); `_conceptos_el_texto_de_cada_glosa_y_guardar` (48) |
| `app/services/recepcion_service.py` | `RecepcionService._procesar_filas_hoja` | 497 | 282 | `_hoja_los_datos_de_la_fila` (63); `_hoja_plazos_estado_y_campos` (187); `_hoja_actualizar_la_que_ya_estaba` (139); `_hoja_contar_la_fila` (87) |
| `app/api/routers/analizar.py` | `_analizar_impl` | 461 | 231 | `_analizar_impl_la_entrada` (87); `_analizar_impl_el_texto_y_la_plata` (86); `_analizar_impl_los_soportes_subidos` (95); `_analizar_impl_la_fecha_y_la_tarifa` (109); `_analizar_impl_la_ia_y_guardar` (132) |
| `app/arranque/ciclo.py` | `lifespan` | 1.869 | 185 | `_arranque_la_base_y_los_primeros_campos` (231); `_arranque_el_historial_y_adres` (174); `_arranque_buzon_bitacora_y_plata` (200); `_arranque_indices_y_preauditoria` (247); `_arranque_textos_usuarios_y_contratos` (240); `_arranque_mesa_alembic_y_sesion_nueva` (149); `_arranque_contratos_y_usuarios` (219); `_arranque_plantillas_y_banco_hus` (244); `_arranque_clausulas_y_cierre_de_semillas` (146); `_arranque_programadores_y_vigias` (103) |
| `app/services/paquete_coosalud.py` | `armar` | 376 | 186 | `_armar_organizar_y_consolidar` (69); `_armar_radicacion_y_planilla` (67); `_armar_lo_de_cada_factura` (79); `_armar_verificar_y_las_listas` (91); `_armar_guardar_plazos_y_calidad` (77); `_armar_el_resumen_y_el_zip` (130) |
| `app/services/glosa_service.py` | `_revision_lo_que_bloquea_y_el_banco._defectos_que_bloquean` | 524 | 57 | `_bloquean_tarifa_clinica_y_regimen` (202); `_bloquean_soportes_valor_y_plazos` (236); `_bloquean_lo_ultimo_y_la_lista` (156) |
| `app/services/glosa_service.py` | `GlosaService._la_revision_del_escrito_de_la_ia` | 1.006 | 294 | `_revision_citas_tarifa_y_contrato` (119); `_revision_lo_que_bloquea_y_el_banco` (221); `_revision_lo_que_pide_el_reintento` (87) |
| `app/services/dictamen_pdf.py` | `_portada_del_consolidado` | 300 | 277 | `_portada_lo_que_no_trae` (69) |

Entre todas pasan de 5.355 a 1.774 renglones; los 34 tramos miden de 48 a
247.

**Lo que la herramienta hace ahora** (`partir2.py`, en el borrador de la sesión; las partes 1 a 3
siguen con la de antes):

- **Métodos.** El tramo va al módulo, antes de la clase, y recibe `self` como cualquier otra
  variable. No se mueve nada que use `super()` sin argumentos, `__class__` ni un nombre con `__`
  (Python los cambia dentro de la clase).
- **Funciones internas.** Una función definida dentro de otra (`_defectos_que_bloquean`, dentro
  de la revisión del escrito de la IA) también se parte. Lo que lee de la función de afuera se
  le pasa al tramo por su nombre, y solo si se puede demostrar que siempre existe cuando se la
  llama: la función de afuera lo asigna seguro antes de definirla (también en sus `except`) y
  nunca lo borra. Si no, la herramienta se niega. Un caso armado mostró por qué: si el tramo lo
  recibiera como «no existía», la función interna dejaría de nombrarlo, Python ya no se lo
  guardaría y llegaría siempre como «no existía».
- **Dentro de un `try`.** Si algo falla a la mitad del tramo, lo que el tramo alcanzó a asignar se
  pierde, porque vivía en el tramo. Por eso la herramienta exige que nada de lo que corre después
  del error lo lea: ni el `except`, ni el `finally`, ni —si el `except` se traga el error— lo que
  sigue después del `try`, salvo que lo vuelva a asignar antes de leerlo. Lo que sigue se recorre
  en el orden en que de verdad corre, subiendo por los bloques que lo contienen.
- **Dentro de un ciclo.** Lo que viene de la vuelta anterior entra como entra lo de antes, y lo
  que la vuelta siguiente lee sale como sale lo de después. Con un `try` que se traga el error y
  sigue con la fila siguiente (la recepción del DGH), la vuelta siguiente tampoco puede leer lo
  que el tramo dejó a medias.
- **`global`, `async` y los `except X as e`.** Lo que la función declara `global` no se asigna en
  un tramo; un tramo con `await` es `async` y se llama con `await`; y la `e` de un
  `except X as e` de adentro del tramo no sale de él (Python la borra al salir del `except`),
  salvo que algo de después la lea sin volver a ligarla: en ese caso la herramienta se niega.

Por esa regla del error a la mitad, en la recepción de la hoja del DGH los dos contadores que
pasan de una fila a otra (`en_cero` y `conservaron`) se quedan en el método. En `_analizar_impl`
se quedan afuera las dos sentencias que rescatan el número de la factura, porque el `except` del
OCR lo lee. En el arranque, el `global` del motor ya revisado, el `yield` y el apagado se quedan
en `lifespan`. En la revisión del escrito de la IA se quedan las tres sentencias que asignan lo
que la revisión devuelve (la lista de defectos, los documentos a la vista y el ciclo del
reintento), porque su `try` se traga el error y devuelve lo que alcanzó a quedar.

**Cómo se comprobó, función por función y sin llamar a la IA:**

1. **Casos armados a propósito.** Trece casos pequeños: en siete la herramienta debe partir, y
   la función da lo mismo antes y después, también cuando falla a la mitad. En los otros seis
   debe negarse: un contador dentro del `try` de un ciclo, un `except` que lee lo del tramo, lo
   que se lee después de un `try` que se traga el error, un `global` asignado, una `e` que se
   lee después y una función interna que lee de afuera algo que puede no existir. Y al revés:
   obligada a partir donde se niega, el resultado cambia (el contador da 2 en vez de 3; el texto
   da «nada» en vez de «x»). Eso muestra que la negativa tiene razón.
2. **Las funciones internas que cruzan tramos:** ninguna, con la revisión de la tabla de
   símbolos de Python, ahora para tramos en cualquier bloque.
3. **El rearmado:** con cada tramo puesto donde se lo llama, la función queda idéntica a la de
   antes, árbol contra árbol, y el resto del archivo también. Hay una sola salvedad: los docstrings
   de las funciones internas se comparan sin su sangría (`inspect.cleandoc`), porque el formateador
   los vuelve a sangrar al cambiar de nivel. Cualquier otro texto se compara tal cual.
4. **El alcance exacto:** todo nombre que un tramo busca afuera existe en el módulo o es de
   Python (0 errores en las 8).
5. **Las pruebas de cada módulo**, después de cada corte: la recepción, el paquete de COOSALUD
   (en `motor-glosas`), el arranque (también la de los `ALTER` congelados y la que corre el
   arranque de verdad) y `_analizar_impl`.
6. **Las pruebas que leen el código como texto** lo leen ahora con sus tramos: cuatro de
   `_analizar_impl` y cuatro del arranque (la del vigía del bucle salió en la primera
   batería: leía el arranque desde «async def lifespan» hacia abajo, y el encendido del vigía
   quedó en un tramo). `fuente_con_sus_tramos` sirve también para métodos, y
   las dos pruebas de la estructura de los tramos encuentran un método o una función interna con
   `donde_esta`. El texto del análisis (`fuente_del_analisis`, que leen 48 pruebas) incluye ahora
   también los tramos del módulo de `glosa_service`, puestos donde se los llama: si no, una prueba
   de «esto ya no está» pasaría sola.
7. **La prueba del tope de 300:** `TODAVIA_PASAN` queda con ninguna: ninguna función de `app/` pasa de 300 renglones. Y pide ahora lo que pide la
   auditoría, «menos de 300»: una función de exactamente 300 también falla (así apareció la
   portada del PDF consolidado).
8. **La batería completa:** VERDE: 40.407 pruebas pasan y 110 se saltan, en 27 min 4 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,63 % (el piso de la Fase 1.3 sigue en 88,30 %).
   La primera corrida (11-12, de 21:05 a 21:33 en Bogotá) salió en ROJO: 19 de 40.287. Una
   era de aquí, la del vigía (punto 6). Las otras 18 venían de `motor-glosas`: 17 pruebas del
   robot de COOSALUD y de su informe necesitan `pypdf`, que no está en `requirements-dev.txt` y
   faltaba en este equipo (se instaló, como la instala `RADICAR_COOSALUD.cmd` en el PC), y la
   del `.cmd` sin pausa del #1514.
   La batería final de esta parte y la 3.4 juntas (14-12, ya con el #1514 y el #1516) salió en
   ROJO por una sola prueba, que no es de esta parte: la de la lista de la Papelera
   (`test_trae_por_que_cuando_y_quien`) tenía escrita la fecha del 12-11-2026, y la lista solo
   muestra lo borrado en los últimos 30 días. Desde el 12-12 a la 1:05 p. m. de Bogotá fallaba
   en todas las ramas, también en `motor-glosas`. Quedó con el arreglo del #1523 (chat de
   COOSALUD): el «hoy» de la papelera fijo en el día siguiente al borrado. El de esta parte
   («ayer») se juntó con ese al fusionar el #1525 y se quitó el mismo 14-12.

**Lo que se vio de paso, y se arregló (en la herramienta, no en el motor).**

- Al correr un tramo hacia la izquierda también se corrían los renglones de adentro de un texto
  de varios renglones, y ese texto cambiaba. El rearmado lo encontró en un docstring. Ahora esos
  renglones quedan tal cual.
- Para saber qué corre después de un `try`, la herramienta revisaba todas las sentencias de
  abajo, una por una y fuera de su sitio. Eso podía dar avisos falsos y también tapar uno: la
  primera vez, el arranque pasó la revisión por un golpe de suerte de ese mismo defecto. Ahora lo
  que sigue se recorre en el orden en que de verdad corre, y el arranque pasa por la razón
  correcta.
- El formateador juntó en un solo texto las dos partes de un mensaje del registro que se movió
  («Defectos detectados en primera respuesta»). El árbol es idéntico y el mensaje que sale es el
  mismo, pero una prueba buscaba el texto partido en dos; ahora mira el árbol.

**Lo que queda.** Nada: ninguna función de `app/` pasa de 300 renglones. La señal de la sección
7 de la auditoría («función más grande: menos de 300») se cumple.
## 4. Lo que decide Yesid (P-311)

1. **Dónde entra este plan**: antes de F14 (la medición de cierre del plan único), después,
   o a la par. El plan de normativa (MG-36) quedó igual: aparte, hasta que él diga.
2. **El chequeo de los programadores** (sección 2, punto 1): qué dice cuando están
   apagados a propósito. *Mientras tanto (lo propuso Claude, sección 3c):* «apagado a
   propósito», sin contarlo como falla.
3. **Fase 3, la sesión:** acortar los 480 minutos obliga a renovar el token sin que el
   gestor lo note. Los 480 se pusieron porque con 60 los gestores quedaban «zombis» a mitad
   de turno (10-06-2026, `app/core/config.py:89`). La revocación sí quedó hecha, sin
   tocar los 480 minutos (sección 3c).
4. **Fase 4, SQLite o PostgreSQL**: el plan ya dice que se decide con los números de 4.2,
   que necesitan el PC (sección 3d). La 4.1 quedó hecha sin tocar esa decisión: Alembic
   sirve igual con las dos.
5. **El piso de cobertura en el PC** (sección 3b): si `tools\VERIFICAR.cmd`
   también lo mide. Hoy solo el gate del contenedor.
6. **Fase 5, la página vieja:** qué pantalla queda oficial, una por una, para retirar la
   otra (sección 3e).
7. **Fase 2, si sigue:** se hicieron las etapas 1, 2 y 3 (secciones 3f, 3g y 3i), y Yesid
   las fusionó el 09-12 (#1449, #1450 y #1452). El 10-12 escribió «sigue y no te detengas,
   completa todo el plan», y se hicieron las etapas 4 a 14 (secciones 3j a 3t). Con la 14,
   `analizar` quedó como coordinador de 102 renglones. *Lo entendió Claude:* las fusiones y
   esa orden dicen que la Fase 2 sigue. Si prefiere que espere, los PR de las etapas se
   quedan en borrador y no se sigue con la siguiente.
8. **Fase 2b, si sigue:** con la Fase 2 no se cumplía la señal de la sección 7 de la
   auditoría («función más grande: menos de 300»). *Lo entendió Claude:* sus órdenes del
   10-12 la incluyen. Se le avisó el costo antes de empezar (sección 3u). Si prefiere que
   espere, los PR de la Fase 2b se quedan en borrador y no se sigue con la parte siguiente.

**Cómo quedó cada punto (15-12-2026).** El 09-12 Yesid contestó el 2, el 3, el 4 y el 5
(G-73: «(3) deje 480; (2) y (5) confirmadas; (4) con los números del PC»). Las fusiones del
09-12 al 14-12 cerraron el 7 y el 8: la Fase 2 y la 2b están en `motor-glosas`. El 15-12 le
pasó a Claude lo que quedaba: «TODOS ESTOS CAMBIOS USTED MISMA LOS PUEDE DECIDIR E INCLUSO
TOMAR UNA MEJOR OPCION DE LA QUE YO TOMARIA ENTONCES CONTINUA CON LOS TRABAJOS» (G-75). Lo
que sigue lo decidió Claude, por G-75:

- **El 1:** a la par de F14. Lo que se podía hacer sin el PC está hecho, y lo que falta medir
  (4.2) se mide en el PC en la misma visita que F14.
- **El 4, cómo se leen los números:** se queda SQLite, salvo que con los datos de verdad la
  Bandeja, el tablero o la búsqueda tarden más de 2 segundos, o que el registro del motor
  muestre «database is locked». Si pasa algo de eso, se pasa a PostgreSQL.
- **El 6:** lo decide el mapa de uso de 30 días (F8, `MAPA_DE_USO.cmd`). Se retira una
  pantalla vieja solo si en esos 30 días nadie la usó y la página nueva tiene la suya. Va una
  por PR, en borrador, y mientras tanto no se borra nada.
- **La CSP de verdad (lo que falta de la Fase 3, sección 3c):** sin un cambio grande de una
  vez. Cada pantalla de `index.html` que se toque por otra razón sale sin manejadores en
  línea. La CSP bloquea cuando una sesión de prueba en el PC con `CSP_SOLO_AVISAR=1` dé cero
  avisos de la página.

## 5. El texto de la auditoría, tal como lo mandó Yesid

> Esta no es una lista de opiniones. Cada hallazgo dice en qué archivo y en qué línea
> está, y cómo se comprobó. Lo que no se pudo comprobar queda dicho como tal.

### 1. Cómo se hizo

Se midió el repositorio completo y se leyó el código de los núcleos: arranque,
configuración, seguridad, autenticación, rutas, modelos, los servicios más grandes y el CI.
Además se hicieron cuatro análisis automáticos sobre el código:

- Mapa de las 862 rutas: cuáles piden sesión, cuáles piden token de agente y cuáles son
  públicas de verdad.
- Búsqueda de patrones de riesgo: SQL armado con texto, shell=True, eval, verify=False,
  rutas absolutas, archivos abiertos sin codificación.
- Medición del tamaño y del anidamiento de las funciones más grandes.
- Conteo de consultas a la base dentro de bucles (posibles N+1).

Lo que no se hizo, y por qué: no se ejecutó la suite completa (7.951 pruebas tardarían más
de lo que permite este espacio), no se probó contra la base real del hospital, no se
abrieron datos de pacientes, ni claves, ni el .env. Tampoco se levantó el motor con volumen
de producción: las conclusiones sobre rendimiento son sobre el código, no medidas en vivo.

### 2. Radiografía

| Dato | Valor |
|---|---|
| Archivos versionados | 4.058 |
| Archivos Python | 2.736 (414 en app/) |
| Líneas en app/ | 330.348 |
| Líneas en tools/ | 234.653 |
| Líneas en tests/ | 503.349 |
| Líneas en static/ | 82.245 |
| Líneas en docs/ | 155.153 |
| Rutas HTTP declaradas | 862 |
| Routers | 92 |
| Servicios | 272 |
| Funciones de prueba | 7.951 (en 1.979 archivos) |
| Rutas realmente públicas | 23 |
| Rutas con límite de peticiones | 11 |
| Índices de base declarados | 278 |
| Migraciones de Alembic | 1 |

### 3. Lo que está sano (y no hay que romper)

Esto importa tanto como lo que falla, porque el plan no puede tirar lo que ya funciona.

- La puerta de entrada está bien cerrada. De 862 rutas, solo 23 no piden sesión, y las 23
  son razonables: entrar, «olvidé mi clave», páginas, iconos, salud, versión y la llave
  pública de notificaciones. Todo lo demás pasa por app/api/deps.py, que tiene roles,
  bloqueo de clave temporal (error 428), 2FA con TOTP y must_change_password de verdad
  exigido.
- Los secretos se tratan con cuidado. El token del agente se compara con
  secrets.compare_digest (app/api/routers/lotes.py:251), las credenciales de entidades van
  cifradas con Fernet, el .env está ignorado, y el correo a entidades solo sale con
  GLOSAS_CORREO_MODO=real; por defecto es prueba.
- El contenedor no corre como root, y la imagen no lleva PDFs de pacientes (solo los .json
  de data/).
- El CI está mejor pensado que el promedio: cuatro grupos repartidos por duración medida,
  un solo chequeo que exige la rama, pip-audit con lista visible de vulnerabilidades
  conocidas, versión de ruff fijada y Playwright instalado de verdad.
- Los errores grandes están explicados. Los 1.252 except Exception no son descuido: casi
  todos llevan un comentario que dice por qué no se propaga (por ejemplo, «cerrar el libro
  de Excel es limpieza»).
- Los listados grandes ya evitan traer el payload completo (pre_auditoria.py usa
  load_only), y hay índices para el orden de la bandeja y la factura normalizada.
- Las pruebas del navegador ya no tienen la carrera del puerto: el motor abre con puerto 0
  y deja escrito el que le tocó en puerto.txt.

### 4. Hallazgos, de mayor a menor gravedad

**4.1 CRÍTICO — analizar son 9.327 líneas en una sola función**

Dónde: app/services/glosa_service.py, líneas 16.904 a 26.231.
Qué se midió: 9.327 líneas, 10 niveles de anidamiento, dentro de un archivo de 29.091
líneas con 442 funciones.
Por qué importa: es el corazón del negocio —de aquí sale el dictamen que se radica—. Un
cambio de una línea puede alterar cientos de casos, y el equipo no tiene forma de saber
cuáles. El archivo concentra además reglas de fechas, tarifas, SOAT, EPS, clínicas y de
redacción: todo mezclado.
Riesgo real: no es que «esté feo». Es que un arreglo para un caso puede romper otro sin que
nadie lo note, porque no hay una red que lo diga.

**4.2 ALTO — La sesión vive en el navegador sin una defensa contra XSS**

Dónde: el token se guarda en localStorage (static/index.html:9323, hus_token), dura 480
minutos y no hay forma de revocarlo antes de que venza.
La defensa que falta: app/core/cabeceras_seguridad.py lo dice con todas las letras: no hay
Content-Security-Policy. La página tiene scripts y estilos escritos dentro del HTML, así
que una CSP puesta a ojo dejaría el portal en blanco.
Por qué importa: si entra un script ajeno (un PDF raro, una librería, un campo mal
escapado), se lleva el token y con él la sesión entera, incluida la capacidad de radicar. Y
no hay logout del lado del servidor: el token sigue sirviendo hasta que vence.
Nota: el resto de la autenticación está bien (bcrypt con 12 rondas, 2FA disponible,
bloqueo de clave temporal). El hueco es el almacenamiento y la revocación, no la
contraseña.

**4.3 ALTO — No se mide la cobertura: 7.951 pruebas sin saber qué cubren**

Dato: no hay pytest-cov ni umbral en requirements-dev.txt, pytest.ini, pyproject.toml ni
el CI.
Señal concreta: preauditoria_service.py (2.904 líneas) aparece en solo 6 archivos de
prueba; paquete_coosalud.py (4.020 líneas) en 4. En cambio glosa_service aparece en 376
archivos, pero eso no dice qué porcentaje de sus 29.091 líneas se ejecuta.
Por qué importa: el verde de la suite hoy significa «nada de lo probado se rompió», no «el
motor está sano». Sin línea base no se puede refactorizar con seguridad (ver 4.1).

**4.4 MEDIO-ALTO — Dos rutas públicas cuentan de más**

GET /sistema/healthcheck-profundo (app/api/routers/sistema.py:702): es pública y devuelve
str(e)[:200] del error de base de datos. Un fallo de conexión puede mostrar rutas internas
o el nombre del archivo SQLite a cualquiera que abra la URL.
GET /sistema/ia-presence (app/api/routers/sistema.py:912): pública y dice si cada clave de
IA está cargada y cuántos caracteres tiene. Saber la longitud de una clave reduce el
trabajo de quien intente adivinarla.
Qué se propone: que las dos respondan solo «bien / mal» y que el detalle quede en el
registro del servidor.

**4.5 MEDIO-ALTO — El esquema de la base se construye a mano en el arranque**

Dónde: app/arranque/ciclo.py hace Base.metadata.create_all (línea 58) y después una
retahíla de ALTER TABLE ... ADD COLUMN (desde la línea 116). Alembic tiene una sola
migración.
Además: POST /admin/migracion-emergencia (app/api/routers/admin.py:99) ejecuta ALTER TABLE
historial ALTER COLUMN ... TYPE VARCHAR(300) con el nombre de columna metido en el texto.
Hoy ese SQL es de PostgreSQL, y la producción corre en SQLite: la ruta no puede funcionar
allá. La columna viene de information_schema, así que no es una inyección directa, pero es
código muerto que parece vivo.
Por qué importa: dos bases pueden terminar con esquemas distintos sin que nada lo detecte,
y un ALTER a mano que falle a mitad deja la base a medio camino. Es justo la clase de
problema que ya costó caro con las bases duplicadas del PC.

**4.6 MEDIO — Un solo archivo SQLite y un solo proceso**

Dónde: app/database.py (WAL, busy_timeout de 30 s, timeout=30), y Dockerfile con
--workers 1 por la memoria de la máquina.
Señal de rendimiento: el análisis encontró 911 lugares donde se consulta la base dentro de
un bucle. Muchos son legítimos (listas cortas), pero en los listados grandes son la causa
clásica de lentitud.
Qué falta: una medición con datos reales (cuántas filas, cuánto tarda la bandeja, cuánto
el dashboard) antes de decidir si SQLite sigue alcanzando.

**4.7 MEDIO — Hay dos pantallas para lo mismo**

static/index.html: 41.498 líneas, 2,3 MB, con estilos y scripts dentro.
static/v2/: 19.658 líneas de JavaScript, más v2.html.
Las dos conviven y el arranque monta las dos. Es la explicación más probable de por qué un
arreglo se hace en una y «desaparece» en la otra. No es un error de hoy: es una decisión
pendiente que se vuelve más cara cada semana.

**4.8 BAJO-MEDIO — El límite de peticiones cubre poco**

Solo 11 rutas tienen @limiter.limit, y están donde más importa: entrar (5/min), cambiar
clave (10/min), olvidé mi clave (5/min), credenciales (10/min).
Las rutas caras —las que llaman a la IA o generan exportaciones— no tienen tope propio. Un
bucle en una pestaña puede gastar cuota de Groq o Anthropic sin freno.

**4.9 BAJO — Deuda de higiene, acotada y medible**

| Señal | Cantidad | Comentario |
|---|---|---|
| TODO / FIXME / HACK | 213 | Casi todos con fecha y contexto |
| except Exception | 1.252 | La mayoría explicados; 29 son pass mudos |
| open() de texto sin encoding | 22 detectados | Casi todos binarios ("wb") o de librerías; quedan 1 o 2 reales |
| Prefijos de router repetidos | /asistente, /sistema | Verificar que no se tapa una ruta con otra |
| Rutas absolutas de Windows en app/ | 12 | En tools/ son 468, pero ahí es por diseño (corren en el PC) |

**4.10 BAJO — La documentación de auditoría quedó vieja**

AUDITORIA.md y ARCHITECTURE.md son del 20 de mayo de 2026 y hablan de 472 endpoints y
2.673 pruebas. Hoy hay 862 rutas y 7.951 pruebas.
AUDIT_CHECKLIST.md sigue con casillas sin marcar que ya se resolvieron (el límite de
peticiones en el login, por ejemplo). Un documento que dice que algo falta cuando ya está
enseña a no confiar en la lista.
Parte de lo que decía sigue abierto: el ALTER con texto de admin.py (4.5) y la falta de
response_model en glosas.

### 5. Plan de trabajo

Ordenado para que primero se cierre lo que puede hacer daño, después se construya la red
que permite tocar el cerebro sin miedo, y solo entonces se refactorice. Cada fase se puede
soltar sola.

**Fase 0 — Esta semana: tapar y medir (2 a 3 días)**

| # | Tarea | Cómo se comprueba | Riesgo |
|---|---|---|---|
| 0.1 | healthcheck-profundo e ia-presence: quitar el detalle técnico de la respuesta pública | Abrir las dos URLs sin sesión y ver que no aparece ningún error interno ni longitud de clave | Ninguno |
| 0.2 | Instalar pytest-cov y sacar la línea base de cobertura de app/services y app/api | Un informe guardado con el porcentaje por archivo | Ninguno |
| 0.3 | Marcar AUDITORIA.md y ARCHITECTURE.md como «histórico (mayo 2026)» o regenerar sus cifras; limpiar AUDIT_CHECKLIST.md | Leer los tres y que no contradigan la realidad | Ninguno |
| 0.4 | Revisar los 29 except ...: pass y los 2 open() de texto sin codificación | Cada pass con su razón, o con registro | Bajo |
| 0.5 | Quitar o marcar POST /admin/migracion-emergencia como solo PostgreSQL | La ruta responde 410/409 en SQLite con un mensaje claro | Bajo |

Resultado esperado: cero fugas de información por rutas públicas y un número de cobertura
con el que se pueda comparar.

**Fase 1 — Dos semanas: la red de seguridad del dictamen (5 a 8 días)**

| # | Tarea | Cómo se comprueba |
|---|---|---|
| 1.1 | Elegir 10 a 15 casos reales anonimizados que hoy producen un dictamen correcto y guardarlos como «casos de oro» (entrada → salida esperada) | Las pruebas corren y comparan el resultado completo, no solo que «no reviente» |
| 1.2 | Congelar lo que entra y lo que sale de analizar en una estructura explícita | Cualquier cambio de contrato rompe una prueba, no producción |
| 1.3 | Medir cobertura real de glosa_service.py y fijar un umbral que no baje | El CI falla si la cobertura del módulo baja |

Esto es lo que hoy no existe y es lo que hace peligroso el punto 4.1. Sin esta fase,
partir analizar es apostar.

**Fase 2 — Tres a cuatro semanas: partir analizar sin cambiar comportamiento (10 a 15
días)**

Se extrae por etapas, una por PR, sin tocar reglas:

1. Lectura y normalización de la entrada.
2. Resolución de entidad, contrato y tarifas.
3. Fechas, plazos y extemporaneidad.
4. Reglas duras por tipo de glosa.
5. Llamada a la IA y su cadena de respaldo.
6. Post-validadores y armado del escrito.

Cada etapa sale como función propia con sus casos de oro corriendo. Al final, analizar
debería quedar como un coordinador de menos de 300 líneas. No se reescribe: se muda.

**Fase 3 — En paralelo, dos semanas: sesión y navegador (5 a 8 días)**

| # | Tarea | Criterio |
|---|---|---|
| 3.1 | Inventario de scripts y estilos en línea de index.html y v2 | Lista cerrada, con dueño |
| 3.2 | CSP por nonce o hash, primero en modo «solo avisar» | El portal funciona igual y el navegador deja de permitir scripts ajenos |
| 3.3 | Acortar la vida del token y añadir renovación; revocación por usuario (jti o password_changed_at) | Cerrar sesión invalida el token de verdad; un cambio de clave bota las sesiones viejas |
| 3.4 | Límites por costo en rutas de IA y exportación | Una pestaña en bucle no puede quemar la cuota del día |

**Fase 4 — Un mes: datos y despliegue (8 a 12 días)**

| # | Tarea | Criterio |
|---|---|---|
| 4.1 | Adoptar Alembic como única vía de cambio de esquema; congelar los ALTER del arranque | Una migración reproduce la base desde cero y una prueba compara esquemas |
| 4.2 | Medir con datos reales: filas, tiempos de bandeja, dashboard y búsqueda | Números escritos, no impresiones |
| 4.3 | Atacar los N+1 de los 10 listados más pesados | Medición antes y después |
| 4.4 | Decidir SQLite o PostgreSQL con esos números | Decisión escrita en docs/DECISIONES_DEL_AUDITOR.md |

**Fase 5 — Continuo: orden (sin fecha de cierre)**

- Retirar el frontend viejo por pantallas, una por una, avisando en la bitácora cuál queda
  oficial.
- Convertir los 213 TODO en tareas con dueño o borrarlos.
- Resolver los prefijos repetidos /asistente y /sistema.
- Añadir response_model a las rutas de glosas más usadas.

### 6. Qué no hacer

- No reescribir el motor. 7.951 pruebas y años de reglas del hospital no se reemplazan en
  una campaña.
- No partir analizar antes de la Fase 1. Sería mover una bomba sin saber qué cables la
  sostienen.
- No poner CSP con unsafe-inline para «salir del paso»: no protege y da la falsa sensación
  de que sí.
- No migrar a PostgreSQL «porque es mejor» sin los números de la Fase 4.
- No tocar motor-glosas directamente ni borrar ramas sin la autorización de Yesid.

### 7. Cómo sabremos que mejoró

| Señal | Hoy | Meta |
|---|---|---|
| Función más grande | 9.327 líneas | Menos de 300 |
| Cobertura de glosa_service | Sin medir | Medida y con umbral que no baje |
| Rutas públicas con detalle interno | 2 | 0 |
| Rutas con límite propio | 11 | Todas las de IA y exportación |
| Esquema | create_all + ALTER a mano | Alembic únicamente |
| Documentos de auditoría | Mayo 2026, cifras viejas | Al día o marcados como históricos |
| Frontends | 2 conviviendo | 1 oficial |

### 8. Anexo: los pendientes de la auditoría de mayo, uno por uno

| Pendiente de AUDIT_CHECKLIST.md | Estado real hoy |
|---|---|
| Límite de peticiones en el login | Hecho (auth_router.py:28, 5/min) |
| Cambio de contraseña pidiendo la actual | Hecho en /auth/cambiar-password; el cambio por administrador sigue sin pedirla, que es lo correcto para ese rol |
| Dedup que borraba filas | Mejorado: ahora oculta con estado DUPLICADA_OCULTA, no borra |
| SQL con texto en admin.py | Sigue abierto (4.5), pero el nombre de columna viene del catálogo, no del usuario |
| Alerta cuando la IA no extrae cláusulas de un contrato | Sin verificar en esta revisión |
| response_model en glosas | Sigue abierto |
| Minificar index.html | Sigue abierto, y ahora pesa 2,3 MB |
