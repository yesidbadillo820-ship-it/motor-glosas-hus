### Disco C: del 24-11: de 4,45 a 13,42 GB libres (24-11)

**Qué pasó.** Yesid mandó una foto del PC del motor con **4,45 GB libres de 110
GB** en C: («ayudame a limpiar el disco»). El 18-11 había quedado en 6,80 GB. Se
midió primero, en sesión normal y con comandos cortos (G-11). Al medir, C: ya
estaba en 6,64 GB: subió solo, y no se sabe por qué.

**Lo que mostró la medición:**

| Dónde | GB | Qué se hizo |
|---|---|---|
| `AppData\Local\Google` (Chrome) | 10,57 | nada: no se toca (13-11) |
| `Packages\Claude_pzs8sxrjxfjjc` (la app de Claude) | 3,25 | nada: es la app en uso, y no se sabe qué guarda |
| `C:\motor-glosas\repo\data` | 2,29 | nada: todo tiene tope |
| `Temp` | 1,73 | lo de más de 7 días y `Diagnostics` |
| `Microsoft\Edge` | 1,61 | la caché: no liberó nada |
| `.cache` | 1,52 | Puppeteer (0,66). La de OpenCode (0,85) se dejó |
| restos de actualizar OpenCode | 1,31 | borrados |
| `Programs\Python` | 1,22 | nada: lo usan los bots |
| `MSTeams` | 0,95 | nada |
| `npm-cache` | 0,64 | nada: es casi todo `_npx`, que no se toca |
| actualizador de Freebuff | 0,55 | borrado: volvió a aparecer, y se aprobó el 13-11 |
| `.rustup`, `C:\dev`, `Pub`, `SamFwTool` | 1,56 | borrados; `C:\dev`, pasado a D: |
| papelera de C: | 0,00 | — |

`C:\flutter`, `C:\android-sdk` y los `jdk` ya no están en C:. El DISM midió el
almacén de Windows (WinSxS) en 10,38 GB reales, con 5,71 GB de copias, 6 paquetes
que se pueden quitar y la recomendación de limpiarlo.

**Una cifra mía estuvo mal.** El primer comando dio «Temp de más de 7 días: 2,03
GB», más que todo Temp (1,73 GB). Redondeaba cada carpeta antes de sumar, y con
cientos de carpetas pequeñas el total se infló. Se dijo en el chat, y el comando
que borró midió lo liberado con el espacio libre de antes y de después.

**Lo que decidió Yesid.** Se le preguntó qué más limpiar, y marcó las cuatro
opciones: el DISM, los restos de OpenCode, las herramientas que el motor no usa y
la caché de Edge. Quedó en G-11.

**Lo que se liberó** (sesión normal, salvo el DISM, que se corrió con
administrador):

| Paso | GB | Libre en C: |
|---|---|---|
| Temp de más de 7 días, `Diagnostics` y el actualizador de Freebuff | 1,03 | 7,60 |
| Puppeteer, `.rustup`, `Pub`, SamFwTool y `C:\dev` (a D:) | 2,34 | 9,88 |
| Restos de actualizar OpenCode | 1,31 | 11,14 |
| Caché de Edge | 0,00 | 11,14 |
| DISM (`/StartComponentCleanup`) | unos 2,28 | **13,42** |

Lo del DISM sale de la diferencia entre las dos últimas mediciones. Su pantalla
no se vio en el chat.

`C:\dev` quedó en `D:\USUARIO CARTERA\Documents\MOVIDO DE C 24-11-2026\dev`.

#### PENDIENTE

- **La caché de Edge no liberó nada**: el 1,61 GB de Edge no es caché. No se
  buscó qué es.
- **La app de Claude ocupa 3,25 GB** en `Packages`. Antes de tocarla hay que
  medir qué guarda, solo midiendo: puede tener las sesiones y los archivos que
  llegan por el chat.
- **Copilot** ya no aparece en `AppData\Local`. Si sigue instalado, está en
  `Program Files`; no se midió.

#### LO QUE SIGUE

Si C: vuelve a bajar de 10 GB:

- lo mismo de hoy, que ya está aprobado (G-11): los temporales de más de 7 días,
  los actualizadores de Freebuff y OpenCode y el DISM;
- después, medir qué guarda la app de Claude.

Chrome sigue sin tocarse.

#### CHANGELOG

Sin cambios de código. `docs/DECISIONES_DEL_AUDITOR.md`: en G-11, lo que se limpió
el 24-11, con la propuesta de Claude de que se pueda repetir sin preguntar.
