### ICFES en modo juego: lecciones, logros y más preguntas (24-10)

**Qué pidió Yesid (24-10-2026).** «Mejorar el archivo que tenemos de ICFES,
que sea más interactivo más dinámico más detallado más ameno y que den ganas de
estudiarlo, empezarlo y terminarlo, cuando lo tengas listo dámelo en HTML para
descargarlo y usarlo offline». Es el módulo de estudio del punto 11 del mapa
(`icfes/`); no toca el motor de glosas.

**Lo que quedó hecho.** La app sigue siendo un solo archivo HTML que funciona
sin internet y guarda el avance en el navegador. Se entregó por el chat.

- **Lecciones (nuevo).** 50 lecciones cortas, 10 por área, de 8 a 12 minutos
  cada una (unas 9 horas en total). Cada una trae:
  - un gancho, la idea clave y la explicación;
  - un ejemplo resuelto paso a paso, el truco y los errores comunes;
  - tarjetas de memoria y un chequeo de 2 o 3 preguntas.
  Las lecciones cubren todos los componentes de las cinco áreas. Viven en
  `icfes/lecciones/`, un archivo por área, y se revisan con
  `python -m icfes banco`.
- **Más preguntas.** El banco pasó de 110 a 260: Lectura Crítica 50,
  Matemáticas 54, Sociales 50, Ciencias 54 e Inglés 52.
- **El juego del estudio.** Todo esto va en la app y no cambia el plan ni el
  puntaje estimado:
  - puntos (XP) y niveles, de «Aspirante» a «Leyenda del 500»;
  - racha de días, meta del día y 3 misiones diarias;
  - 26 medallas;
  - reto relámpago de 60 segundos;
  - repaso con tarjetas de memoria;
  - una ruta hasta el día del examen;
  - un diploma al terminar;
  - un asistente de bienvenida (nombre, fecha del examen, meta y horas);
  - confeti, sonido (se puede apagar) y avisos cortos.
- **Navegación.** Ocho pantallas: Inicio, Aprende, Estudiar, Simulacro,
  Logros, Progreso, Plan y Ajustes. En el celular quedan 4 abajo y el botón
  «Más».

**Cómo se revisó el contenido.**
- Cada área la escribió un agente y la revisó otro, que no la había visto:
  resolvió todo sin mirar la clave y después comparó.
- Las 150 claves nuevas y todos los chequeos coinciden.
- Se corrigieron unos 40 detalles, entre otros:
  - un porcentaje que daba 57,2 personas;
  - una opción correcta que, leída al pie de la letra, era falsa;
  - la tasa de desempleo mal explicada;
  - la respiración celular, que no ocurre «toda» en las mitocondrias;
  - los «tres componentes» de Matemáticas, presentados como si fueran los del ICFES.
- **Comprobado contra la Guía de orientación Saber 11.° 2025-2 del ICFES:**
  - las 24 preguntas que no dan puntaje son del **cuestionario
    socioeconómico** (11 en la primera sesión y 13 en la segunda), no de
    «pilotaje» como decía el sistema desde que se armó; ya quedó corregido;
  - los niveles de Inglés son **Pre A1, A1, A2 y B1** (figura 5). Un revisor
    había puesto «A–, A1, A2, B1 y B+»; se devolvió a lo que dice la guía.
- **La pista de la opción más larga.** En Sociales y en Lectura Crítica la
  respuesta correcta era la opción más larga la mitad de las veces, y eso
  enseña a «adivinar por la más larga». Se alargaron distractores hasta
  dejarlo cerca de lo que daría el azar. Ahora `python -m icfes banco` avisa
  solo si vuelve a pasar. Esa regla se probó contra el banco anterior, y lo
  detecta tal como estaba.
- **Verificación a ciegas de lo cambiado.** Otro agente resolvió sin clave las
  50 preguntas a las que se les tocaron opciones, y las 50 coincidieron. De
  paso marcó datos que se corrigieron:
  - SOC-004 daba por buena una consulta popular para decidir un proyecto
    minero; la Corte Constitucional (SU-095 de 2018) dijo que una consulta
    municipal no puede prohibir la explotación del subsuelo. Se cambió el caso
    por un lote del municipio.
  - SOC-007: la plata de un municipio la vigila sobre todo la contraloría
    territorial, no solo la General (artículo 272).
  - SOC-050: los gobernadores se eligen desde 1991, no desde 1988.
  - CN-021 y CN-022: un fríjol en oscuridad se estira; ahora se mide la masa
    seca y no la altura.
- Tres chequeos de Matemáticas eran iguales a preguntas del banco; se les
  cambiaron los números.
- La frase del biombo de Platón se reescribió para que no se parezca a una
  traducción con derechos de autor.
- La app se probó en Chromium, en computador y en celular: asistente →
  lección completa → reto → práctica → logros, sin errores.
- Gate local (`bash scripts/verificar.sh`): VERDE, con 22.310 pruebas pasadas.

#### PENDIENTE
- Hay 25 temas del banco que todavía no tienen lección, como circuitos,
  refracción, pH y vacunas. Quedan para una segunda tanda.
- Varias lecciones usan el mismo ejemplo que alguna pregunta del banco; por
  ejemplo, el «20 % y luego 10 %» da el 28 % de MAT-001. Es a propósito, para
  que la lección y la práctica se correspondan, pero se puede cambiar.
- En el examen real, las partes 2 a 5 de Inglés tienen 3 opciones; el banco
  usa 4 en todas. Es una decisión de diseño que no se tocó.

#### LO QUE SIGUE
- Si Yesid pide más: la segunda tanda de lecciones de los temas sin lección.

#### CHANGELOG
- `icfes/lecciones.py` (nuevo): carga y valida las lecciones; `revisar_lecciones`
  y `resumen_lecciones`. Pruebas en `tests/test_icfes/test_lecciones.py`.
- `icfes/lecciones/*.json` (nuevo): 50 lecciones.
- `icfes/banco/*.json`: 150 preguntas nuevas y correcciones de revisión.
- `icfes/banco.py`: `revisar_banco` avisa cuando la correcta se delata por
  larga, por pregunta o por área (`TOPE_CORRECTA_MAS_LARGA`).
- `icfes/exportar_web.py`: las lecciones viajan dentro del HTML.
- `icfes/plantilla_web.html`: capa de juego, pantallas nuevas y fecha por
  defecto del examen en domingo.
- `icfes/cli.py`: `banco` muestra también las lecciones y sus avisos.
- `icfes/dominio.py`, `docs/GUIA_SISTEMA_ICFES.md` y
  `docs/ESTRATEGIA_ICFES_400.md`: cuestionario socioeconómico y conteos nuevos.
