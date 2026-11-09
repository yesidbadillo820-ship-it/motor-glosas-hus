### El menú por etapas: las dos fases, el contador de uso y el número rojo (09-11)

**Lo que dijo Yesid el 09-11-2026**, al ver la maqueta del menú
(https://claude.ai/artifact/87nVbafyR1bm5UWC3US3am): «dale, arranca con la fase 1, me
gusta y sigue con todas las demas implementaciones». Quedó como **PN-26** en
`docs/DECISIONES_DEL_AUDITOR.md`. La nota de la maqueta es
`2026-11-09_1236_maqueta-del-menu-por-etapas.md`.

**1. Fase 1: el menú va por etapas** (commit 192f6db7).
- **Las etapas:** 1 · Recibir, 2 · Responder, 3 · Enviar, 4 · Cerrar, 5 · Facturas
  nuevas, 6 · Consultar y 7 · Informes. Abajo, plegados, «Administración» y «En
  prueba». Ya no hay «Más herramientas».
- **De dónde sale:** todo el menú sale de una sola lista (`MENU`, en
  `static/v2/v2-base.js`), con la regla de quién ve qué de siempre.
- **Nadie pierde una pantalla.** El gestor ve 28, coordinación 34, administración 36 y
  consulta 31, las mismas de antes. Una prueba las cuenta.
- **Nombres nuevos:**
  - «Radicar facturas nuevas»;
  - «Radicar respuestas por entidad»;
  - «Radicar respuestas en portales»;
  - «Pre-auditoría antes de facturar».
- **Etiquetas:** «En prueba» en lo que no se ha probado en el PC con casos reales, y
  «Experimental» en la pre-auditoría antes de facturar.

**2. Fase 2: las repetidas van juntas, con pestañas** (commit c6d6691c).
- **Cómo se ve:** el menú muestra una entrada por familia, y arriba de la pantalla sale
  una fila de pestañas con las demás.
- **Las familias:**
  - Inicio, con Mi día y Mi desempeño;
  - Subir Excel, con la recepción y la importación masiva;
  - la bandeja, con Mis glosas, Vencimientos e Historial;
  - «Radicar respuestas a glosas»: los robots de los portales, por entidad y el centro
    de robots;
  - Validadores, con el RIPS y el ADRES;
  - Contratos y tarifas, con la malla;
  - Informes, con el mando ejecutivo y el tablero.
- **Lo que no cambia:** las direcciones (`#/mis-glosas` sigue abriendo «Mis glosas»)
  ni quién ve cada pantalla.
- **Cuántas entradas quedan:** el gestor, 16 a la vista y 2 plegadas; administración,
  17 y 8.
- **Para volver a la fase 1** basta con `MENU_CON_PESTANAS = false` en
  `static/v2/v2-base.js`.

**3. El contador de uso** (commit 63227a12).
- **Qué guarda:** cuántas veces abre cada rol cada pantalla, por día, en la tabla
  `uso_pantallas`. Guarda el rol, nunca quién.
- **Cuándo cuenta:** la página avisa al abrir cada pantalla. Volver a pintar la misma no
  cuenta, y si el aviso falla, la página ni se entera.
- **Dónde se ve:** en Diagnóstico, botón «¿Qué pantallas se usan?». Trae la cuenta por
  rol con los nombres del menú y la lista de las que nadie abrió.
- **Las rutas:** `POST /uso/pantalla` y `GET /uso/pantallas?dias=14`. El resumen es solo
  para coordinación y administración.

**4. El número rojo de la bandeja** (commit cd50074d).
- **Antes:** decía las vencidas, 4490 en el PC.
- **Ahora:** cuenta las que vencen en 3 días hábiles o menos (las críticas de PN-24),
  igual que la tarjeta de Inicio.
- **Las vencidas no se pierden:** salen al poner el mouse sobre el botón y en
  «Vencimientos».
- **Por qué este camino:** en el chat se dieron dos. El otro, marcar como contestadas
  las glosas viejas, es trabajo de Yesid con los datos. Se devuelve con un solo commit.

**5. Los documentos.**
- **La guía de uso (versión 1.1):**
  - la sección 1.2 explica el menú por etapas, las pestañas, las etiquetas y lo que ve
    cada rol;
  - cada una de las 36 pantallas dice «En el menú: …»;
  - las figuras 2 y 3 se volvieron a tomar en la copia de prueba, con datos ficticios.
    En las demás capturas el menú de la izquierda se ve como era, y la guía lo dice;
  - el Word se volvió a armar.
- **La exposición:** lleva dos notas con fecha que remiten a la guía, y su Word se
  volvió a armar.
- **Otros documentos:** `ENTRADA_UNICA.md` y `CONTEXTO_MUTUAL_SER.md` dicen dónde
  quedaron sus pantallas.
- **El registro de decisiones:** lleva PN-26, más notas en PN-17, PN-19, PN-23 y G-45.

**Cómo se comprobó.**
- **Las pruebas:** las del menú, las del contador y las del navegador. En el navegador,
  al abrir «Mis glosas» el menú marca la bandeja y salen sus cuatro pestañas.
- **En la copia de prueba, con datos ficticios:**
  - el menú con el gestor y con administración;
  - las pestañas sobre una pantalla propia (Informes) y sobre una de las de siempre (Mis
    glosas);
  - el tema de Navidad;
  - el contador de punta a punta: el gestor abrió pantallas y Diagnóstico las contó por
    rol. Cambiar la entidad de arriba no sumó.
- **La batería completa.**
  - **Primera vuelta: ROJO.** De 25.581 pruebas, pasaron 25.525, se saltaron 55 y falló
    1: la matriz de permisos (`tests/test_api/test_matriz_permisos.py`). Esa prueba
    pide que toda ruta que cambia datos tenga su decisión escrita, y
    `POST /uso/pantalla` no la tenía.
  - **El arreglo:** la ruta va en el cajón «servicio propio», como el contador de los
    atajos de texto. La usan todos los roles, también consulta, y solo suma uno a la
    cuenta de su rol.
  - **Segunda vuelta: VERDE**, sobre el commit 1b43626a. Pasaron 25.526 y se saltaron
    55, en 13 minutos y 46 segundos.

**Lo que se vio de paso.**
- **El orden de las etapas.** El 04-11 (G-45) Yesid dijo que su día empieza por las
  facturas para radicar. En la maqueta que aprobó, «Facturas nuevas» quedó en la etapa 5.
  Se hizo como la aprobó; si la quiere primero, se sube cambiando el orden de `ETAPAS`.
- **Dos errores de una vez.** En la primera vuelta del contador salieron dos errores de
  la página («Cannot set properties of null (setting 'innerHTML')»), con el gestor
  navegando rápido. No se repitieron en tres vueltas más ni navegando cada 0,9
  segundos. No se encontró de dónde salen.

#### PENDIENTE

- **De Yesid, en el PC:**
  1. Mirar el menú y las pestañas con su cuenta y, si puede, con la de un gestor.
  2. Decir si «Facturas nuevas» va primero (G-45).
  3. El número rojo: si prefiere ver otra vez las vencidas, se devuelve el commit
     cd50074d.
  4. En unas dos semanas, mirar en Diagnóstico «¿Qué pantallas se usan?» y decir qué
     baja a «En prueba».
- **Quitar la etiqueta «En prueba»** de lo que se pruebe en el PC con casos reales: es
  borrar `prueba: true` en `MENU`.
- **Volver a tomar las demás capturas de la guía** con el menú nuevo (`docs/guia/README.md`
  dice cómo).

#### LO QUE SIGUE

- **Si algo de las pestañas confunde**, se vuelve a la fase 1 con
  `MENU_CON_PESTANAS = false`, sin perder nada.
- **Con los datos del contador**, lo que nadie abra en dos semanas pasa a «En prueba».
  Lo decide Yesid.

#### CHANGELOG

- **Cambia:**
  - `static/v2/v2-base.js`:
    - `MENU`, `ETAPAS` y `FAMILIAS`;
    - `pintarMenu`, `marcarEnElMenu` y `pintarPestanas`;
    - `V2.contarUso`;
    - el número rojo (`V2.insigniasDe`).
  - `static/v2.html`: el lugar del menú y el de las pestañas.
  - `static/v2/v2.css`: las etapas, las etiquetas y las pestañas. La cuadrícula de la
    página tiene un renglón más, el de las pestañas.
  - `static/v2/v2-embebidas.js`: usa `V2.MENU` y la marca común del menú.
  - `static/v2/v2-radicacion.js` y `v2-radicar-facturas.js`: los nombres nuevos.
  - `static/index.html`: Diagnóstico, «¿Qué pantallas se usan?».
  - `app/main.py` y `app/models/db.py`: el router y la tabla `uso_pantallas`.
- **Nuevo:**
  - `app/services/uso_pantallas.py` y `app/api/routers/uso_pantallas.py`;
  - `tests/test_services/test_uso_pantallas.py`;
  - `tests/test_api/test_uso_pantallas_rutas.py`;
  - `tests/test_frontend/test_el_uso_de_las_pantallas.py`;
  - `docs/guia/img/03-menu-etapas.png`. Se quitó `03-menu-mas.png`.
- **Pruebas que leían el menú escrito a mano en `v2.html`:** ahora leen la lista. Se
  reescribió la de PN-19 («arriba solo las del día a día»): es la de las etapas.
- **Documentos:** la guía y su Word, la exposición y su Word, `docs/guia/README.md`,
  `ENTRADA_UNICA.md`, `CONTEXTO_MUTUAL_SER.md` y el registro de decisiones.
