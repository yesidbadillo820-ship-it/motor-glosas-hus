### El encargo del 23-11: la jornada de la Bandeja (23-11)

**Qué se pidió.** Yesid subió el documento «Encargo para Claude Code · Motor de Glosas
· 23-11-2026». Es el plan del día en bloques: 0, el enlace; 1, lo visual; 2, la
navegación; 3, la ficha sin trampas; 4, la velocidad; 5, el cierre. Pidió: «este es
todo el trabajo para hoy revisa y dame tu punto de vista, recuerda tambien la
importancion del agente de codigo y auditor en salud muy importante ya que en la
tarde empiezo a enviar en vivo y directo las 15 que tengo asignadas».

**Lo que encontró la revisión.** Se comprobó en el código de `origin/motor-glosas`
80b8117d del 23-11.
- **El encargo describe una versión vieja.** Se escribió sobre f2ae7a90 (PR #1219).
  Desde ahí entraron 23 fusiones, y `v2-bandeja.js` creció unas 500 líneas.
- **Ya estaba hecho:**
  - T0.2, el enlace de la fila con todo;
  - T0.4, «Ver en Todas»;
  - T0.5, con prueba en el navegador;
  - T2.1, con «Sin calificar» como quinta pestaña, como la revisión del 20-11;
  - T2.2;
  - T2.4, menos la casilla «Ir a página»;
  - T2.5.

  T2.6 y T1.4 estaban a medias.
- **Chocan con lo que decidió Yesid:**
  - T1.2, toda la página a 15 px, contra PN-71 («Empezar por la Bandeja», «Dejar
    menú y nombres»);
  - T3.1, «Marcar radicada» apagado sin escrito, contra PN-69 («Pedir el motivo»).

  Se aplica el registro mientras él no diga otra cosa.
- **T0.3 contradice el diseño de F0.** El encargo quiere que, al volver por el menú,
  la Bandeja abra siempre en «Abiertas». Hoy conserva la pestaña de esa visita, y eso
  lo propuso Claude. Decide Yesid.
- **T0.1 tiene una trampa.** La casilla de entidad acepta parte del nombre, y la barra
  de arriba solo acepta nombres completos y filtra todas las pantallas. Se propone
  copiar a la barra solo una entidad completa de la lista.
- **PELIGRO en P.2 y P.3 (para OpenCode, o quien ejecute el encargo).** El encargo
  pide commitear «tal como están» tres archivos modificados de una copia local:
  `static/v2.html`, `static/v2/v2-bandeja.js` y `static/v2/v2-base.js`. Ese arreglo
  ya está fusionado. Si la copia es de la versión del #1219, commitearla encima de
  hoy deshace lo fusionado después. **No se commitean sin compararlos antes** con
  `git diff --stat origin/motor-glosas -- <los tres>`.
  - **Comprobado el 23-11 con la salida de Yesid** en `D:\motor-glosas\opencode`.
    La comparación dio 241, 1.676 y 1.434 líneas borradas y ninguna agregada. Son
    justo los archivos enteros de GitHub (`origin/motor-glosas`, 14642f51). Con la
    revisión que siguió se vio por qué: en esa copia los tres no existen. Está en una
    rama del 22-10, de antes de la página nueva (detalle en PENDIENTE). No hay nada
    que rescatar, y P.3 no se ejecuta.
    - Para limpiar la copia sin perder nada, `git stash push` de los tres.
    - Para trabajar, se sale de `origin/motor-glosas`.

**Para la tarde de las 15, lo que se le recomendó:**
- fusionar antes del mediodía y no fusionar mientras manda, porque el
  autodespliegue reinicia el motor;
- mirar si alguna de las 15 quedó como borrador del piloto automático, porque esa
  no sale sin el clic de una persona;
- revisar cada escrito en el chat antes de mandarlo;
- grabar cada caso real con `tools\grabar_caso_real.py --salida`.

**Hecho del encargo.** T3.2: «Eliminar» pide el número de la factura y se puede
deshacer.
- La ventana pide escribir el número de la factura. Si la glosa no tiene factura,
  como las que deja el corte del OCR con «N/A», pide el número de la glosa. Con
  otro número no borra nada y lo dice.
- Después de borrar, durante 10 segundos, una barra ofrece **Deshacer**. Usa la
  restauración de la Papelera y la glosa vuelve con su mismo número. Si no se puede,
  por ejemplo porque la factura se volvió a cargar, la barra lo dice y la glosa
  sigue en la Papelera.
- Lo que el encargo pide no tocar sigue igual: el motivo, los avisos de antes, los
  30 días y la ruta del borrado.
- **Sale de `origin/motor-glosas`, no del paso 1 del agente (G-52).** Se pidió en el
  chat el 23-11. No depende del paso 1: lo único que lo ataba era el sitio de la
  hoja de estilos, al lado de un comentario que solo trae el paso 1. La barra quedó
  junto a `.bj-ficha-vacia`.
  - Su rama es `opencode/bandeja-eliminar-con-deshacer`. Sale de `motor-glosas`
    9448d277, que ya trae el paso 1 (#1239).
  - Yesid autorizó el 23-11 las ramas `opencode/<tema>` del encargo, el push y los PR
    en borrador. No autorizó fusionar.
- **La barra va debajo del aviso.** La ficha vacía pone lo suyo en fila, así que
  con la barra se le pone `con-deshacer` y pasa a columna. Sin la barra, la ficha
  vacía se ve como siempre.
- **El número se compara sin espacios y sin distinguir mayúsculas.** Se pidió en el
  chat el 23-11: «que un espacio de más no impida borrar». Al deshacer, se recarga
  la lista y se vuelve a abrir la ficha de esa glosa. Ya estaba así, y las pruebas
  ahora lo vigilan.
- Prueba: `tests/test_frontend/test_eliminar_pide_la_factura_y_se_deshace.py`, con
  6 pruebas que leen el archivo y 6 en el navegador, con coordinación:
  - un número equivocado no borra nada;
  - con « hus0000910045 », en minúsculas y con espacios, sí borra;
  - la barra queda debajo del aviso;
  - «Deshacer» devuelve la glosa con su mismo número, la fila vuelve a la lista y
    queda marcada;
  - con «hus 0000910046», con un espacio en medio, sí borra;
  - sin tocarla, la barra se va a los 10 segundos.
- Contrapruebas:
  - sin el cambio, fallan 5 y las 6 del navegador no corren; la que lee lo que no
    se toca pasa en los dos casos, como debe ser;
  - sin limpiar espacios y mayúsculas, falla la que lee el archivo y el recorrido
    del navegador se cae, porque no borra.

#### PENDIENTE
- **La copia `D:\motor-glosas\opencode` (revisada el 23-11 con la salida de Yesid).**
  - Está en la rama `opencode/informe-sep-oct-giron`, que no trae `origin/motor-glosas`
    (`ancestro=1`). Su último commit en GitHub es del 22-10, de antes de la página
    nueva.
  - Por eso `static\v2` no existe y los tres archivos dan `False`. Nunca estuvieron en
    esa rama: `git log --diff-filter=D` no muestra ningún borrado.
  - No hay ningún archivo modificado. Los «3 archivos modificados sin commit» del
    encargo no son de esta copia. P.3 no tiene nada que commitear, y no hay nada que
    rescatar.
  - Para trabajar ahí se sale de lo de hoy:
    `git switch -c opencode/<tema> origin/motor-glosas`.
  - Hay archivos sin versionar que no están en GitHub. Lo que se hizo con cada uno
    (lo pidió el chat del 23-11):
    - **`bitacora/2026-10-27_0820_verificacion-y-novedades-siifa-socorro.md`**, de
      OpenCode. Yesid pegó su texto y se rescató tal cual, en UTF-8, pero **en su
      propia rama**: `opencode/bitacora-siifa-socorro-27-10`, PR #1241, que Yesid fusionó el 23-11. Con ella va OT-14, su
      decisión: «entonces por fecha» es frase de Yesid del 27-10-2026, anotada por
      la sesión de OpenCode. Lo que deja pendiente, las 303 de Sanitas, se cargó el
      03-11 y entró, según las bitácoras del 03-11 y del 17-11.
    - **`AGENTS claude.md`: no se sube.** Se identificó el 23-11 con la salida que
      pegó Yesid:
      - **no es una copia del `AGENTS.md` del repositorio.** Tiene 31.463 bytes, del
        21-10 a las 2:07 p. m., con la huella `0b30b12c…`. El `AGENTS.md` de esa copia
        tiene 9.345 bytes y la huella `4a5b1a1f…`, idéntica a la de GitHub;
      - es un borrador de un «archivo de contexto para OpenCode», armado con la
        memoria y los chats de Claude de julio a octubre;
      - **trae datos personales**: nombre, cargo y NIT de la empresa. **El nombre
        que trae no es el de Yesid**: puede ser el perfil de otra persona. Por eso no
        se copia aquí;
      - cuatro minutos después se guardó `BITACORA_OPENCODE/AGENTS.md`, de 32.770
        bytes y otra huella (`d7bea7cc…`). Muy probable, sin comprobar: es la versión
        siguiente del mismo borrador.

      Lo que sirve de ahí ya vive en `CLAUDE.md`, `AGENTS.md`, el registro y la
      bitácora. Lo que se haga con esos dos archivos lo decide Yesid; no se tocan.
    - **`BITACORA_OPENCODE/`: no se sube.** Tiene un `AGENTS.md` de 32.770 bytes y la
      carpeta `anexo`, del 21-10. El `AGENTS.md` de GitHub tiene 9.345 bytes.
  - Ese día también corrió `conectar_claude.py`, que no es del repositorio y cambió
    `claude_desktop_config.json` de la app de escritorio.
- **Lo que Yesid todavía no ha decidido.** Así lo dijo el 23-11, con la orden de no
  inventarlo:
  1. el nombre del botón «Responder»;
  2. si los duplicados «PDF radicable» y «Copiar el escrito» se dejan (a) o se
     quitan (b);
  3. si se puede medir con datos reales.

  Las tareas que dependen de esto quedan para el final, y se avisa cuáles son.
- **Lo que quedó claro el 23-11:**
  - **Las ramas.** Yesid autorizó trabajar, commitear y subir las ramas
    `opencode/<tema>` del encargo, y abrir su PR en borrador. Es una rama y un PR por
    tema. No se fusiona nada, nunca se fuerza un push, y no se toca `motor-glosas`
    directamente.
  - **T0.3 se hace como dice el encargo**: abre siempre en «Abiertas». Lo de hoy, que
    al volver por el menú conserva la pestaña, lo propuso Claude.
  - **T1.2 y T3.1 no se hacen como dice el encargo, porque chocan con PN-71 y
    PN-69**, que sí son decisiones de Yesid. Se aplica el registro (CLAUDE.md: «lo que
    está ahí no se vuelve a preguntar: se hace»).
- **Mirar en pantalla, en el PC:** «Eliminar» con su número y «Deshacer» (en la nube
  se probó con Chromium y datos inventados).

#### LO QUE SIGUE
El resto del encargo, en este orden:
1. T3.4, la «Zona delicada», y T3.3, los oyentes del menú;
2. T0.1 con el ajuste, y T0.3 como dice el encargo;
3. T1.1, T1.3, T1.4 y T1.6;
4. T2.3, «Ir a página» y las flechas;
5. el bloque 4, medir con datos inventados si no hay permiso.

T1.5 queda para otro día, porque se cruza con PN-71.

#### CHANGELOG
- `static/v2/v2-bandeja.js`:
  - `numeroParaConfirmar()`, `esElMismoNumero()` y `SEGUNDOS_PARA_DESHACER`;
  - `eliminar()` con el campo `confirmar` y con `papelera_id` de la respuesta;
  - `ofrecerDeshacer()`.
- `static/v2/v2.css`: `.bj-deshacer` y `.bj-deshacer-error`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila de «Eliminar» en 3.2.
- Prueba nueva: `tests/test_frontend/test_eliminar_pide_la_factura_y_se_deshace.py`.
