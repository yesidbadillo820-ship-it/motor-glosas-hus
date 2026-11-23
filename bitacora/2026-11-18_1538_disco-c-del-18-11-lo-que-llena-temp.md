### Disco C: del 18-11: lo que llenaba Temp, y siete zips de Clínica Guane que se borraron (18-11)

**Qué pasó.** Yesid mandó una foto del PC del motor con **5,94 GB libres de 110 GB** en C:
(«ayudame a limpiar»). El 13-11 había quedado en 8,72 GB. Se midió primero, en sesión
normal (G-11).

**Lo que mostró la medición:**
- Lo que él aprobó el 13-11 ya estaba casi limpio: de la caché de npm solo quedaba `_npx`
  (0,59 GB, no se toca), el actualizador de Freebuff ya no estaba y la papelera de C:
  tenía 0,02 GB. O sea, el segundo comando del 13-11 sí se corrió.
- La carpeta `data` del motor suma unos 2,2 GB y todo tiene tope: los respaldos van a D:,
  de los informes de radicación de Y: se guardan los últimos 10 y las grabaciones de
  glosas llegan a 2 GB como máximo.
- `AppData\Local` sigue en unos 31,4 GB (31,7 el 10-11). Chrome es lo más grande, con 9,38
  GB, y no se toca (decisión del 13-11).
- El PC se reinició ese día a las 2:02 p. m. Desde entonces, lo que más escribió en el
  disco fue el Explorador de Windows (81,65 GB, una copia grande que no iba a C:), el
  indexador de búsqueda (6,22 GB; su índice vive en C:) y la app de Claude (2,97 GB).
- En `Temp` (3,62 GB) había 8 carpetas `<uuid>_download_2026-11-18…`, todas de las 14:56 y
  las 14:57 de ese día, cada una con una parte de unos 142 MB de
  `D07_804006936_SOPORTES.N.zip`. **804006936 es Clínica Guane** (SIIFA). El motor no
  crea carpetas ni archivos con ese nombre; por el momento y por lo que escribió la app de
  Claude, parecen descargas de esa app (sin comprobar). También estaban
  `pytest-of-cartera` (0,66 GB, lo deja `VERIFICAR.cmd`) y `Diagnostics` (0,52 GB,
  registros de Office).

**Lo que se hizo (sesión normal, sin administrador):**
- Un comando borró los temporales de más de 7 días, la caché de descargas de npm, la
  papelera de C: y el actualizador de Freebuff: liberó 0,23 GB.
- Otro borró 7 de las 8 carpetas de descarga (dejó la más nueva), `pytest-of-cartera` y
  `Diagnostics`: **liberó 2,11 GB. C: quedó en 6,80 GB.**

**El error de Claude, y la lección.** Claude dijo que esas carpetas eran «de esta semana»
y que eran descargas «tiradas», sin haber visto la fecha completa: el nombre salía cortado
(«…_download_2026-11-1…»). Eran de ese mismo día y eran soportes de trabajo. Y el comando
que mostraba qué había adentro venía pegado al que borraba, así que no hubo cómo frenar al
ver el nombre del archivo. `Remove-Item` no pasa por la papelera: las 7 partes no se
pueden recuperar de ahí. **Desde ahora: el comando que identifica va solo, y el que borra
se da después de leer lo que salió. Nada en Temp de menos de 7 días se borra sin saber de
quién es** (quedó en G-11).

#### PENDIENTE

- **Yesid:** decir si esos zips de Clínica Guane le hacían falta. La parte que quedó (.5)
  se copió a `D:\USUARIO CARTERA\Downloads\rescatado_temp_18-11`. Las otras 7 no están ni
  en `C:\Users\cartera` ni en `D:\USUARIO CARTERA` (búsqueda del 18-11). Se le dio otra
  búsqueda en todo D: y en E:. Si no aparecen, hay que volver a bajarlas de donde vinieron.
- La medición con administrador (puntos de restauración, índice de búsqueda,
  actualizaciones de Windows) no se pudo hacer: las dos ventanas quedaron sin elevar
  («Con administrador: False»).
- Siguen las decisiones de Yesid del 06-11 y el 10-11: desinstalar Copilot; pasar a D: o
  borrar lo que el motor no usa (`.cache\puppeteer`, `football-predictor`, `.rustup`,
  `C:\dev`); quitar `flutter`, `android-sdk` y `jdk`; quitar `C:\SamFwTool`; el DISM con
  administrador.

#### LO QUE SIGUE

Saber de dónde salen las carpetas `<uuid>_download_…` de Temp. Si son de la app de Claude,
cada archivo grande que llega por ahí deja una copia en C:.

#### CHANGELOG

Sin cambios de código. `docs/DECISIONES_DEL_AUDITOR.md`: en G-11, la lección del 18-11
(lo anotó Claude).
