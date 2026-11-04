### El CI ya no se cae cuando falla una fuente de paquetes de afuera (04-11, tarde)

**Qué pasó.** En el PR #1069 (corrida 41900019011) se cayó la máquina 4 de 4
de las pruebas sin correr una sola prueba. Antes de las pruebas, el CI instala
LibreOffice con `apt-get`. Primero pide la lista de paquetes de todas las
fuentes que trae la máquina de GitHub. Una de esas fuentes, la de Microsoft
(`packages.microsoft.com`), contestó «403 Prohibido». Con eso `apt-get update`
terminó en error (código 100) y el script se detuvo. Las otras tres máquinas
de esa misma corrida sí instalaron: el 403 iba y venía.

**Lo que se comprobó en los registros del CI** (no en la teoría):
- **La máquina de GitHub NO trae LibreOffice completo, y antes tampoco lo
  traía.** El comentario del script decía lo contrario. El 14-09 (imagen
  ubuntu-24.04, corrida 34901227842) y hoy (imagen ubuntu-26.04, corridas
  41900019011 y 41900358187), todas las máquinas dicen «Faltan módulos:
  instalando…». O sea que el riesgo estuvo en cada corrida desde septiembre;
  hoy fue la primera vez que pegó.
- LibreOffice sale de las fuentes de Ubuntu (`azure.archive.ubuntu.com`), no de
  la de Microsoft. Esa fuente no hace falta para nada de esto.
- Las corridas 3008 y 3010 de hoy también salieron en rojo, pero por otra
  cosa: ahí sí se corrieron las pruebas, y esas fallas se arreglaron en sus
  propios PR.

**Lo que se arregló:**
- `scripts/preparar_entorno_pruebas.sh`: si `apt-get update` falla, ahora es un
  **aviso**, no un fallo. Se sigue con lo que sí bajó y se instala LibreOffice
  desde las fuentes de Ubuntu. En GitHub el aviso queda en amarillo en el
  resumen de la corrida, para que no se pierda.
- Lo que decide sigue siendo la comprobación del final: si LibreOffice no
  queda completo, el paso sale en rojo y dice qué módulo falta.
- La fuente de Microsoft no se borra ni se salta. Hoy falló esa y mañana puede
  ser otra. Y en un contenedor de trabajo no se tocan las fuentes de quien
  trabaja.
- Se corrigió el comentario que decía que la máquina de GitHub ya trae
  LibreOffice.

**Otro problema que apareció en el camino: un job que parecía pegado.** En la
corrida 41900358187 (la fusión del #1069 en `motor-glosas`), la máquina del
grupo 1 se quedó en ese mismo paso desde las 19:48 (hora de GitHub). Las otras
tres lo terminaron en 21 a 42 segundos. Mientras siguió así, el autodespliegue
del PC contestaba **CORRIENDO** y no bajaba el #1069.

- **Lo que se creyó primero, y estaba mal:** que se había colgado. Con esa
  idea, el PR #1072 le puso al paso un **tope de 10 minutos** en
  `.github/workflows/ci.yml`. Fue antes de poder leer el registro, porque
  GitHub no lo entrega mientras el job corre.
- **Lo que mostró el registro** (cuando el job terminó): no estaba colgado.
  Bajaba LibreOffice del espejo de Ubuntu (`azure.archive.ubuntu.com`) a
  **45 KB por segundo**. apt dijo «Fetched 116 MB in 42min 50s», y solo
  `libreoffice-core` (44,8 MB) tardó 16 minutos. El paso terminó **bien**, a
  los 43 minutos.
- **Con el tope de 10 minutos, ese caso habría salido ROJO** en vez de verde.
  Se subió a **60 minutos** el mismo día, en el PR del gate (nota
  `bitacora/2026-11-04_1558_verificar-sh-prepara-libreoffice-y-extract-msg.md`). Así deja
  terminar una descarga lenta y sigue cortando un cuelgue de verdad, que sin
  tope GitHub esperaría seis horas.
- **No hubo que hacer nada a mano.** Esa corrida la canceló sola la fusión
  siguiente (corrida 3021, del #1071, por la regla del CI que cancela la
  corrida vieja de la misma rama). A esa la canceló la de la fusión del #1072
  (corrida 3023), que salió **VERDE** a las 20:48. Con eso, el PC ya puede
  bajar el #1069, el #1071 y el #1072.

**Cómo se probó:**
- **En el contenedor, con apt de verdad.** Se puso una fuente de mentiras que
  contesta 403 a todo. LibreOffice se dejó a medias: sin Writer, Calc, Draw ni
  Impress, como llega a la máquina de GitHub.
  - El script de antes se cayó con código 100, igual que en el CI.
  - El arreglado avisó, instaló los cuatro módulos y terminó «Todo listo».
  - Después se quitó la fuente de mentiras y apt quedó como estaba.
- **6 pruebas nuevas** en `tests/test_tools/test_preparar_entorno_pruebas.py`,
  con un `apt-get` de mentiras que contesta lo mismo que el 04-11.
  - Con el script nuevo pasan las 6, en unos 5 segundos.
  - Con el de antes fallan 4, con el mismo mensaje que el CI («Faltan
    módulos: instalando…», las dos líneas de Microsoft y código 100).
  - Las otras 2 pasan igual con los dos scripts, como debe ser: cuidan el
    camino normal, que no cambió.
- **En la máquina de GitHub de verdad** (corrida 41906600918, ubuntu-26.04
  con apt 3.2.0), con la misma fuente de mentiras en 403:
  - el script de antes terminó en 100;
  - el arreglado dejó el aviso amarillo, instaló Writer, Calc, Draw e
    Impress desde Ubuntu y la comprobación dijo «Todo listo».
  - Tardó 55 segundos. Se hizo con una prueba temporal que se agregó y se
    quitó en commits seguidos, antes de abrir el PR, para no correr dos
    veces la batería completa.
- **`bash scripts/verificar.sh`: VERDE.** 25.263 pruebas pasan, 71 se saltan
  y ninguna falla (15 minutos en este contenedor de 4 núcleos).
  - Esa corrida empezó antes de poner el tope de `ci.yml`. Por eso, sobre
    la versión final se volvió a pasar la verificación rápida y las 116
    pruebas que leen `ci.yml`, la bitácora y el script: 107 pasan, ninguna
    falla, y las 9 que se saltan son de PowerShell, que no hay en el
    contenedor.
  - Formato y errores, también con ruff 0.16.0, la versión que fija el CI.
- **CI del PR #1072:** VERDE (corrida 3022). Yesid lo fusionó a las 20:39, y
  la corrida de la fusión en `motor-glosas` (3023) también salió VERDE, con
  las cuatro máquinas preparando en 25 a 37 segundos.

**Ojo, algo que no cuadraba.** Este contenedor era nuevo y no tenía instaladas
las dependencias del proyecto ni `extract-msg`. Al correr el script, este
instaló `extract-msg`. `verificar.sh` instalaba las dependencias de Python,
pero no LibreOffice ni `extract-msg`. Yesid pidió arreglarlo el mismo día
(G-41), y quedó hecho: ver la nota
`bitacora/2026-11-04_1558_verificar-sh-prepara-libreoffice-y-extract-msg.md`.

#### PENDIENTE

- **Si los espejos lentos se repiten (lo propuso Claude):** guardar los
  paquetes de LibreOffice entre corridas del CI (`actions/cache`), para no
  bajar 116 MB por máquina en cada corrida. De las 12 máquinas que se
  revisaron hoy (corridas 3017, 3019 y 3023), pasó en una. No se hace
  mientras no se repita.

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `scripts/preparar_entorno_pruebas.sh`:
  - `apt-get update` va dentro de `if !`. Si falla, `avisar` (con
    `::warning` en GitHub Actions y `AVISO:` en otra parte) y se sigue.
  - `apt-get install` también va dentro de `if !`, con un mensaje. La
    comprobación final sigue saliendo con `exit 1` si faltan módulos.
  - Se corrigió el comentario sobre la máquina de GitHub.
- `.github/workflows/ci.yml`: `timeout-minutes: 10` en el paso «Preparar
  herramientas de prueba». El mismo día pasó a `60`, porque el job «pegado»
  resultó ser una descarga lenta que terminó bien (ver arriba).
- `tests/test_tools/test_preparar_entorno_pruebas.py` (nuevo, 6 pruebas).
  Corre el script de verdad con `bash`, en una máquina de mentiras:
  - LibreOffice a medias en una carpeta temporal;
  - `apt-get`, `sudo`, `pip` y `python` de mentiras en el PATH.

  Casos: el 403 del 04-11, que el aviso se vea (también en GitHub), que siga
  en rojo si LibreOffice no queda, el camino normal sin avisos, y que no
  llame a apt si ya está completo. Se salta en Windows.
- Prueba temporal en la máquina de GitHub
  (`.github/workflows/prueba-temporal-fuente-caida.yml`). Se agregó y se quitó
  en commits seguidos: no queda en el PR.
