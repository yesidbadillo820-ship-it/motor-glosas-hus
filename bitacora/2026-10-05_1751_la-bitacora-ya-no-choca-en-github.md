### La bitácora ya no choca en GitHub: cada tema se anota en su propio archivo (05-10, noche)

**Qué pidió Yesid:** «Esta rama tiene conflictos — corrige esto, que por más
que se trabaje en otras ramas no vuelva a salir conflictos».

**Qué pasaba (comprobado con el PR #867):**
- GitHub marcaba el PR con «Esta rama tiene conflictos». El choque era en
  `BITACORA.md`: otro chat había fusionado su entrada en el mismo renglón
  donde estaba la mía (arriba del todo).
- El 10-09 se había puesto una regla (`merge=union` en `.gitattributes`)
  para que git juntara las dos entradas solo. **En el PC y en los chats
  funciona; GitHub no la aplica.** La prueba: el mismo merge, hecho con git,
  salió limpio, y con la regla apagada git chocó en `BITACORA.md`, igual que
  GitHub. Por eso el aviso seguía saliendo aunque no hubiera nada que
  decidir.
- El conflicto del PR #867 se resolvió trayendo lo último de la rama
  principal. GitHub lo marcó «sin conflictos» y Yesid lo fusionó.

**El arreglo de fondo:** dejar de escribir dos veces en el mismo renglón.
- Cada tema se anota en **su propio archivo nuevo**, en la carpeta
  `bitacora/`, con un nombre que nadie más usa (fecha, hora y tema). Dos
  archivos nuevos distintos nunca chocan, ni en GitHub ni en ningún lado.
- `tools/juntar_bitacora.py`:
  - `--nueva "tema"` crea el archivo con su esqueleto;
  - sin nada, muestra qué se juntaría (no escribe);
  - con `--juntar`, pasa cada parte a su sección de `BITACORA.md` y de
    `CHANGELOG.md`, y borra los archivos ya pasados. Si un archivo está mal
    escrito, no toca nada y dice cuál.
- `CLAUDE.md` (el protocolo de la bitácora y el mandamiento 1), la cabecera
  de `BITACORA.md`, la nota de `.gitattributes` y `bitacora/README.md` dicen
  la regla nueva.
- Este PR solo cambia, en `BITACORA.md`, la cabecera, que nadie más edita.
  La entrada de la conciliación ya había entrado con el PR #867.

**Pruebas:** `tests/test_tools/test_la_bitacora_no_choca.py`, 32 casos.
Con git de verdad: dos chats escribiendo en el mismo renglón chocan, y con
dos archivos nuevos no. La herramienta pasa cada parte a su sección sin
perder un renglón. Además, cada archivo real de la carpeta tiene que estar
bien escrito, o el gate local se pone en ROJO.

**Con lo real:**
- La herramienta se corrió sobre la `BITACORA.md` y el `CHANGELOG.md` de
  verdad, en una copia. Cada parte cayó en su sitio: lo hecho arriba, lo
  pendiente en «3) PENDIENTE», lo que sigue debajo de la nota de
  «4) LO QUE SIGUE».
- También se simuló un chat que todavía escribe a la manera vieja (cambia la
  fecha y mete su entrada arriba): **no choca** con la cabecera nueva.

**Lo que se encontró en el camino:** la primera versión de la herramienta
fijaba la carpeta al cargarse, y una prueba borró un archivo real de
`bitacora/` en vez del de prueba. Se recuperó de la copia, se corrigió la
causa y quedó una prueba que lo vigila.

#### PENDIENTE

- **Lo que esto NO arregla:** si dos ramas cambian el mismo pedazo de código
  (por ejemplo, la misma función de `static/index.html`), el choque es de
  verdad y lo resuelve el chat que llegue segundo, mirando los dos cambios.
  Lo que se acaba es el choque de todos los días, el de la bitácora.
- **Los chats que ya estaban abiertos** antes de este cambio siguen con la
  regla vieja hasta que traigan lo nuevo de la rama principal. Durante ese
  rato todavía puede salir algún choque en `BITACORA.md`.
- **Comprobado con git; falta verlo en GitHub.** La prueba de fuego es el
  próximo día con dos PR abiertos a la vez. Si GitHub vuelve a marcar
  conflicto, mandar el pantallazo.

#### LO QUE SIGUE

- Fusionar el PR de este arreglo. No toca la base de datos.
- De vez en cuando, pasar los archivos de `bitacora/` a `BITACORA.md`:
  `python tools/juntar_bitacora.py --juntar`, en un PR que no lleve nada más
  y uno a la vez.

#### CHANGELOG

## Sesión 05-oct-2026 (noche) — La bitácora sin choques en GitHub: un archivo por tema

GitHub no aplica `merge=union` de `.gitattributes` al calcular si un PR se
puede fusionar. Se comprobó con el PR #867: GitHub decía `mergeable_state:
dirty`, y `git merge-tree` con la regla salía limpio. Con la regla apagada en
`.git/info/attributes`, el conflicto estaba en `BITACORA.md`.

- **`bitacora/`** (nuevo): un archivo por tema, `AAAA-MM-DD_HHMM_tema.md`, con
  título `### …` y secciones opcionales `#### PENDIENTE`, `#### LO QUE SIGUE`
  y `#### CHANGELOG`. El README explica el porqué y el uso.
- **`tools/juntar_bitacora.py`** (nuevo): `--nueva`, revisión sin escribir
  (por defecto) y `--juntar`. Valida antes de escribir: si un archivo está
  mal o falta un ancla (`**Última actualización:**`, `## 3) PENDIENTE`,
  `## 4) LO QUE SIGUE`, `# Registro de cambios`), sale con 1 sin tocar
  nada. La carpeta se resuelve al llamar, no al importar.
- **`CLAUDE.md`**: el protocolo de bitácora pide el archivo propio y prohíbe
  escribir a mano en `BITACORA.md` / `CHANGELOG.md`; mandamiento 1 y
  protocolo de arranque citan la carpeta.
- **`BITACORA.md`**: solo cambia la cabecera (líneas 5–13). La separa un
  renglón sin tocar de la fecha que editan los demás.
- **`.gitattributes`**: `merge=union` se queda (sirve en merges locales),
  con la nota de que GitHub no lo aplica.
- **Pruebas:** `tests/test_tools/test_la_bitacora_no_choca.py` (32). Incluye
  dos merges reales con `git` en un repositorio temporal (se saltan si no
  hay git) y la validación de los archivos reales de `bitacora/`.
