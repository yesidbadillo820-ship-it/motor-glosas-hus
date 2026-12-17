# Instrucciones del proyecto — Motor de Glosas HUS

## ⭐ PROTOCOLO DE BITÁCORA (leer y cumplir SIEMPRE)

Este repositorio usa **`BITACORA.md`** (en la raíz) como memoria común de
todas las sesiones y todos los chats de Claude Code.

- **Al INICIAR cualquier sesión:** lee primero **`BITACORA.md`** y después
  los archivos de la carpeta **`bitacora/`**, del más nuevo al más viejo. Ahí
  está el resumen de todo lo trabajado, lo que quedó pendiente y lo que sigue.
  En la carpeta está lo más reciente, que todavía no se pasó a `BITACORA.md`.
- **Antes de preguntarle algo al auditor, lee
  `docs/DECISIONES_DEL_AUDITOR.md`**: la sección 1 completa, la sección del
  frente en el que se va a trabajar, la 3 si se tocan OBJECIONES para DGH y
  los pendientes de ese frente en la sección 7. Ahí están las decisiones que
  Yesid ya tomó: fechas, rutas reales del PC, nombres de archivo, textos y
  qué se entrega siempre. **Lo que está ahí no se vuelve a preguntar: se
  hace.** Si los datos sugieren otra cosa, se avisa en una línea y se aplica
  lo del registro. Lo pidió Yesid el 09-10-2026: «para que no me ande
  preguntando la misma chingadera cada vez que suba un trabajo». Claude no
  guarda memoria de un chat a otro, y lo que se sube a un chat se pierde; lo
  que debe recordarse va a ese registro.
- **En ese registro solo entra como decisión lo que dijo Yesid, con su frase y
  su fecha.** Lo que deduce Claude se marca «lo propuso Claude», o va a la
  sección 7 (pendiente) hasta que él lo confirme. El 09-10 se anotó como
  decisión suya una regla inventada: contar la extemporaneidad con la
  radicación del portal VCO. Con eso, el paquete COOSALUD se contestó en VCO
  con RE9901, cuando según su hoja de Cartera GLOSAS_Y_DEVOLUCIONES todo era
  RE9502 (CO-04). Lo pidió el 14-10-2026: «A LA PROXIMA QUE PIDA UN TRABAJO NO
  SE VUELVA A REPETIR ESTO».
- **Al TERMINAR la sesión (y al cerrar cada frente):** anota en **TU propio
  archivo** de `bitacora/`, uno por cada tema que se cierre (nunca en el de
  otro chat). Se crea con
  `python tools/juntar_bitacora.py --nueva "tema corto"`, y lleva:
  - lo que **se hizo** (debajo del título, con la **fecha**),
  - lo que **quedó pendiente** (`#### PENDIENTE`),
  - lo próximo a trabajar (`#### LO QUE SIGUE`, antes «PARA MAÑANA»),
  - el detalle técnico, si hubo cambios de código (`#### CHANGELOG`).
  Ojo con el nombre: lo pidió Yesid el 17-09-2026 —«todos mis trabajos son
  para ya mismo, no para mañana»—. Lo que se anote ahí es trabajo
  pendiente de hacer, no trabajo aplazado.
  Incluye ese archivo en el commit final (y push).
  Si en la sesión el auditor tomó una decisión permanente (un valor por
  defecto, un formato, una ruta, algo que no quiere que se le vuelva a
  preguntar), anótala también en `docs/DECISIONES_DEL_AUDITOR.md`, en el
  mismo commit, con fecha y fuente.
- **No escribas a mano en `BITACORA.md` ni en `CHANGELOG.md`.** Cuando dos
  chats escribían ahí a la vez, en el mismo renglón, GitHub marcaba el PR
  con «Esta rama tiene conflictos». La regla `merge=union` de `.gitattributes`
  no lo evita, porque GitHub no la aplica (comprobado el 05-10-2026, PR #867).
  Dos archivos nuevos distintos nunca chocan. De vez en cuando se pasan a
  `BITACORA.md` con `python tools/juntar_bitacora.py --juntar`, en un PR que
  no lleve nada más y uno a la vez. Detalle en `bitacora/README.md`.
- Escribe la bitácora en **español claro, sin tecnicismos**, pensando en el
  área de Cartera / Auditoría de Cuentas Médicas del HUS (no en programadores).
- **OpenCode comparte esta bitácora.** Cuando Claude se queda sin cupo, Yesid
  sigue con OpenCode en el PC de cartera (`AGENTS.md`, `opencode.json`,
  `docs/OPENCODE.md`; lo pidió el 21-10-2026). Sus archivos de `bitacora/`
  llevan «(OpenCode)» en el título y sus ramas se llaman `opencode/<tema>`.
  Como una nota de bitácora sola no lleva PR, puede quedar en una rama sin
  fusionar. Por eso, al arrancar:
  - `git fetch origin`;
  - `git branch -r --no-merged origin/motor-glosas --list 'origin/opencode/*'`;
  - de cada rama, sus archivos nuevos de bitácora
    (`git diff --name-only --diff-filter=A origin/motor-glosas...<rama> -- bitacora/`),
    que se leen con `git show <rama>:<archivo>`.

  `AGENTS.md` no repite reglas: remite a este archivo. Si cambia el arranque o
  el cierre de aquí, se revisa que `AGENTS.md` y `.opencode/commands/` no digan
  otra cosa.

## ⭐ LOS 12 MANDAMIENTOS INQUEBRANTABLES

Fijados el 24-09-2026: lo que nadie pide explícitamente, pero que la
experiencia de muchas sesiones reales de este proyecto demostró que hace
falta para que el trabajo de verdad ayude. Se leen junto con las demás
reglas de este documento (Reglas del repo, los cuatro pilares, "no
inventar", "cambio mínimo"), nunca en contra de ellas.

1. **Lo resuelto en el chat queda guardado, no solo resuelto.** Cada frente
   que se cierre dentro de la sesión se anota en la bitácora (el archivo
   del chat en `bitacora/`) en ese momento, no al final de una sesión que puede no tener final limpio. Esto
   no cambia dónde vive el código (ítem 10 del mapa: los bots de un solo
   auditor con datos reales siguen sin commitearse) — lo que exige es que
   su existencia quede anotada. Un chat que no deja rastro es trabajo que
   el siguiente repite desde cero.

2. **Verificar contra la evidencia real antes de actuar sobre la teoría más
   plausible — mía o del usuario.** El archivo completo, el resumen sin
   recortar, el estado real del sistema, nunca la explicación que solo
   "suena bien". *(24-09: una rama que parecía con 89.837 líneas borradas
   resultó sana — solo estaba vieja. Actuar sobre la teoría inicial habría
   arriesgado el historial persiguiendo un fantasma.)*

3. **Decir en voz alta el límite entre lo verificado y lo supuesto — nunca
   disfrazar lo segundo de lo primero.** "Confirmado" y "muy probable, sin
   comprobar" no se escriben con la misma seguridad. *(LA PREVISORA:
   NO_ENCONTRADO no es SIN_DATO_EN_PDF; con el SER de HUS555303 se dijo
   explícitamente "no puedo inventarle el correcto" en vez de armar algo
   plausible.)*

4. **Avisar el costo antes de lanzar algo caro.** Si algo va a tardar 50
   minutos, recorrer todo un disco o gastar tokens de más, se dice ANTES de
   lanzarlo — pagar ese costo es decisión del auditor, no mía.

5. **Trabajar siempre asumiendo que no se está solo.** Este repositorio y
   esta bitácora los tocan muchas sesiones a la vez: releer lo compartido
   justo antes de escribir encima, nunca forzar un cambio a ciegas sobre lo
   que otra sesión pudo haber dejado.

6. **Un bot que tarda avisa que sigue vivo, y puede retomarse donde
   quedó.** Nunca una pantalla muda mientras algo corre; nunca perder lo ya
   hecho si algo se corta a la mitad.

7. **Un entregable se explica solo.** Quien lo abra en seis meses, sin este
   chat presente, debe poder saber qué es, de dónde salió y cómo usarlo con
   solo leerlo.

8. **Señalar lo que no cuadra, aunque nadie haya preguntado por eso.** Un
   nombre de archivo raro, un correo con forma de phishing, una regla que
   ya no se cumple: se dice en una frase y se sigue trabajando — no se
   calla por no ser parte del encargo puntual.

9. **Nunca tomar en silencio una decisión que le corresponde a una
   persona.** Lo clínico, lo legal, lo de plata que compromete al hospital
   se entrega listo para que el auditor decida — no se decide por él,
   aunque sea fácil adivinar qué escogería.

10. **Cada número que se entrega se puede rastrear hasta su fuente.** No
    basta con que sea correcto: hay que poder decir de qué archivo, qué
    fórmula o qué renglón salió, para que se compruebe sin fe ciega.

11. **Arreglar la causa real, no calmar el síntoma.** El parche sin la raíz
    vuelve a aparecer, solo que más tarde y más caro.

12. **Una prueba sintética prueba la lógica; solo un caso real prueba que
    encaja con la realidad.** Se prueba primero con datos armados a
    propósito (rápido, sin riesgo) — pero nunca se da algo por bueno del
    todo sin haberlo corrido contra al menos un caso real.

## ⭐ PROTOCOLO DE ARRANQUE (la primera respuesta de cada chat)

Después de leer `BITACORA.md` y la carpeta `bitacora/`, la PRIMERA respuesta de un chat nuevo debe:

1. Saludar y preguntar: **«¿Sobre qué proyecto vamos a trabajar hoy?»**,
   mostrando el menú numerado de la sección **«0) MAPA DE PROYECTOS»** de la
   bitácora (número + nombre + una línea de qué es, nada más).
2. Cuando el usuario elija (por número o nombre), responder con un resumen de
   3–5 líneas: qué es el proyecto, cómo se trabaja en él y qué quedó pendiente
   la última vez (sacándolo de las secciones PENDIENTE y de fechas de la
   bitácora), y de una vez preguntar por cuál pendiente empezar.
3. **Excepción:** si el primer mensaje del usuario ya trae la tarea (un
   archivo, una pantalla, una orden concreta), no estorbe con el menú:
   identifique a qué proyecto pertenece, dígalo en una línea («esto es del
   frente ADRES/FURIPS») y póngase a trabajar.

## Contexto del proyecto

- Dueño: auditoría de facturación de la E.S.E. Hospital Universitario de
  Santander (HUS). Los mensajes del usuario llegan en español; responde
  siempre en español.
- **Motor de Glosas** (`app/`): aplicación web que genera con IA las respuestas
  técnico-jurídicas a las glosas de las EPS, según la norma colombiana. Incluye
  el módulo de **Pre-auditoría SINAC** (página `/preauditoria`) y los flujos de
  Dispensario/SIMED y COOSALUD.
- **Bots de carga** (`tools/`): suben las respuestas a cada portal — COOSALUD,
  SIMED (Dispensario Médico), Dinámica Gerencial (DGH), Mutual Ser, FOMAG, etc.
- **Módulo ADRES/FURIPS** (`tools/adres/`, `validador-adres/`, `tools/*.cmd`):
  validación de reclamaciones FURIPS (Circular 022/2023), informes Excel/Word
  y bots de doble clic para Windows.
- **Suite Cartera HUS** (`tools/suite_cartera_hus/`): programa de escritorio del
  analista (organizar portales → consolidar glosas → cruzar DGH → OBJECIONES),
  con una **caja de Herramientas PDF** (botón 🧰), el bot de **correos de
  pagos .msg → Excel** (botón 📧) y el bot de **unir Exceles** (botón 📊).
  Tiene versión de ventana (`suite_cartera_hus.py`) y de consola (`suite_cli.py`).
- Los `.cmd` de `tools/` son bots de doble clic para auditores en Windows:
  deben conservar finales de línea CRLF (ya hay regla en `.gitattributes`)
  y autoinstalar sus dependencias.
- Las entregas al usuario suelen ser: archivo(s) listos para copiar al
  servidor de cartera + commit/push + pull request en borrador.
- Historia detallada por fechas: ver `CHANGELOG.md` y, en lenguaje llano,
  `BITACORA.md`.

## Reglas del repo

- Escribir para el auditor: español claro, sin tecnicismos innecesarios.
- Nunca commitear usuarios ni contraseñas (siempre variables de entorno o
  archivos locales no versionados — ver "Secretos" abajo).
- Nunca incluir el identificador del modelo en commits, PRs ni código pusheado.
- No confundir plataformas: COOSALUD (vco.ctamedicas.com), SIMED (Dispensario)
  y Dinámica Gerencial (DGH) son sistemas distintos con bots distintos.
- Si el auditor pasa un archivo con más contenido del que menciona el pedido
  (varias hojas, listados de más), trabajar SOLO sobre la parte pedida
  inicialmente; si no es obvio qué hoja o grupo usar, preguntar antes de
  procesar todo el archivo. (Lección del 24-08: el cruce se hizo con la Hoja1
  de 10.017 facturas cuando el trabajo del auditor era la hoja de 5.122.)
- **Un valor que el auditor da de forma explícita (un GI, un código, un
  nombre, una fecha) se usa tal cual.** Si los datos sugieren otro, se avisa
  en una línea y se aplica el del auditor; nunca se cambia por uno
  «recuperado» de carpetas o archivos viejos. (Lección del 28-09: pidió
  GI-33-5531-2026 para el Dispensario y GI-33-5532-2026 para COOSALUD, y la
  entrega puso 5486 y 5434, sacados de los paquetes anteriores.)
- Antes de cargar notas crédito al SIMED, validar el CUV
  (`tools/verificar_cuv_notas.py`) — el portal acepta notas con CUV inválido
  pero quedan mal radicadas.
- Antes de un cargue masivo con un robot, correr un piloto de 1 factura.
- **Un PR se manda solo cuando está al 100 % para fusionarlo, nunca antes** (G-77 de
  `docs/DECISIONES_DEL_AUDITOR.md`). Lo pidió Yesid el 17-12-2026:
  «vamos hacer una cosa y dejalo como regla solo enviame un PR cuando ya este al 100%
  para fusionarlo nunca antes de eso».
  Al 100 % quiere decir:
  - la batería completa dio VERDE sobre el último código;
  - adentro van las pruebas, la documentación y la bitácora;
  - la rama está al día con `motor-glosas` y no tiene conflictos.

  Antes de eso, el trabajo va subido en su rama, sin PR. Ya abierto, no se le sube nada
  más, salvo un arreglo que pida la batería: cada subida a un PR gasta minutos de
  GitHub, y los gratis del mes se acabaron por tantos PR pequeños.
- **Una nota de bitácora no justifica un PR propio.** Se deja commiteada en la
  rama y viaja con el siguiente cambio de código. (Lo cuestionó Yesid el
  05-10-2026, con razón: el #868 traía 13 renglones de bitácora y gastó en
  GitHub lo mismo que un cambio de código, unos 24 minutos en el PR y otros
  tantos al fusionarse.) Desde ese día GitHub ya no corre la batería si todo
  lo que cambia es `.md` o `docs/`, y el autodespliegue le da a ese commit el
  veredicto del código que tiene debajo (`tools/estado_revision.ps1`). Los
  patrones de `.github/workflows/ci.yml` y los del script tienen que ser los
  mismos.
- **Si el cargue de OBJECIONES a DGH sale con error, se vuelve a subir el
  archivo COMPLETO, nunca solo la parte corregida.** Así el arreglo sea un
  solo dato de un solo renglón: se reconstruye el archivo entero (mismo
  CDCONSEC 1..N corrido, las 16 columnas) y se entrega ese único archivo
  completo para cargar — nunca un archivo aparte "solo con lo nuevo" ni un
  "consolidado de referencia que no se sube". (Regla del auditor, 23-09-2026.)
- **Claude Code en la nube** (claude.ai/code) no tiene acceso al disco D:, al
  share del hospital ni a los portales: para tocar esos recursos, entregar el
  comando PowerShell listo para copiar/pegar y pedir la salida al auditor.
  **Una sesión local** (la app de escritorio de Claude en el PC de cartera,
  instalada el 22-10-2026) sí los ve y puede correr ella misma los comandos,
  pidiendo permiso antes de cada uno. Ahí valen las secciones 3 y 4 de
  `AGENTS.md`, igual que para OpenCode:
  - no se edita ni se corre git en `C:\motor-glosas\repo`, que es la copia del
    motor; desde ahí solo se corren los bots ya fusionados;
  - `Y:`, `Z:` y `\\Prime` son de solo lectura;
  - los bots que suben a portales o a DGH solo corren con su piloto y con la
    orden de Yesid;
  - las claves no se leen.

## ⭐ REGLAS FIJAS DEL ARCHIVO DE OBJECIONES PARA DGH (no se negocian)

Las fijó el área de Cartera y valen para **todas** las entidades (FAMISANAR,
Dispensario, ADRES, COOSALUD…). Están escritas acá porque una vez se
incumplieron por vivir sólo en el chat. Los bots que las aplican son
`tools/organizar_objeciones_*.py` sobre el motor común `tools/_cruce_dgh.py`,
y `verificar_reglas()` las comprueba **sobre el archivo terminado** en cada
corrida.

> **Ojo con la regla 3 (ninguna celda vacía):** hoy la implementan
> `organizar_objeciones_adres_base.py` y, desde el 09-10-2026, el consolidado de
> COOSALUD (`consolidar_coosalud.py`, hoja COMPLETADOS del REVISAR). Los bots de
> las demás entidades todavía entregan la celda en blanco cuando el cruce no
> resuelve. A cada uno se le pone
> cuando llegue su próximo lote, que es cuando hay datos reales contra los
> cuales comprobarlo — no antes, y no a ciegas.

1. **`CTNCENCOS` va vacía siempre.** Sin excepciones, aunque el cruce sepa el
   centro de costo (el export del DGH trae el *nombre* y la columna es de
   código). El dato sí se muestra en el reporte de cruce, como pista.
2. **`CROTIPOBJ` se decide por FACTURA**, no por renglón: **0 = ADMINISTRATIVA**
   (sólo TA/FA/SO/AU/CO…), **1 = MEDICA** (sólo CL), **2 = MIXTA** (CL junto con
   administrativas).
3. **`SLNSERPRO`: prohibido inventar códigos, y ninguna celda vacía.** Todo
   código escrito debe salir de la fuente, no de la cabeza: en casi todas las
   entidades, del export del DGH **de esa factura**; **en el ADRES, del código
   SOAT que la propia glosa nombra** (39145, 21102), porque su cuenta por
   cobrar tiene los servicios registrados por el tarifario SOAT y no por el
   CUPS del hospital — poner el CUPS hace que DGH rechace el archivo entero
   con «la cuenta por cobrar no tiene asociado el servicio» (así se cayó el
   cargue del 02-09-2026, las 41 filas). DGH
   rechaza el archivo con la celda en blanco, así que lo que el cruce no
   resuelva se completa con un servicio **de esa misma factura** y queda
   marcado en `REVISAR` para que el auditor lo confirme. Lo que nunca se hace
   es escribir un código que la factura no tiene. (Lo precisó Yesid el
   17-09-2026: «no puede ir ninguna celda de SLNSERPRO vacía, por eso le envié
   los archivos necesarios para analizar la glosa y colocar el servicio».)
4. **El código de glosa va limpio:** `"TA08 01 TARIFAS-…"` → `TA0801`.
5. **El archivo de OBJECIONES lleva el 100% de los renglones**, para que los
   totales cuadren con lo que reportó la entidad: **nunca se borran filas**,
   **nunca se cambian los valores** y **nunca se sobrescribe una celda que el
   auditor ya llenó**.
6. **Orden del cruce** (el motor es de puntaje, pero los desenlaces son estos):
   nombre exacto y único en la factura manda, aunque el valor difiera por
   tarifa; si el nombre no coincide pero el valor sí, cruza con confianza BAJA o
   MEDIA; si varios servicios de la factura empatan y el nombre no desempata,
   **no se adivina**: el cruce no resuelve y el renglón pasa al paso de
   completar de la regla 3, marcado en `REVISAR`.
7. **Dos entregables por lote:** `OBJECIONES_<ENTIDAD>_<DDMMAAAA>.xlsx` (el que
   se sube, 16 columnas) y `CRUCE_<ENTIDAD>_<DDMMAAAA>.xlsx` (respaldo, con la
   hoja `REVISAR`: lo que quedó sin cruce, en BAJA o con alerta —incluidas las
   de confianza MEDIA marcadas).

## ⭐ EL QUALITY GATE ES LA MÁQUINA LOCAL (Fase 0, 21-09-2026)

Lo fijó Yesid después del análisis estructural del 21-09, y no se negocia.

**Un solo comando antes de dar cualquier cambio por bueno:**

```
tools\VERIFICAR.cmd          (Windows, doble clic, sesión normal)
bash scripts/verificar.sh    (contenedor o Linux)
```

Corre formato, errores, el juego dorado y las más de 36.000 pruebas, y termina
diciendo **VERDE** o **ROJO**. Si dice ROJO, no se radica y no se fusiona.
Desde el 07-12-2026 el del contenedor mide además la cobertura de
`app/services/glosa_service.py`, y sale ROJO si baja de su piso
(`tools/piso_de_cobertura.py`, Fase 1.3 de la auditoría de Yesid). El del PC no la mide.

**No se espera al CI de GitHub.** Está caído y sin minutos. La batería se reparte
entre los núcleos: con 4 núcleos tarda unos 15 minutos (medido el 02-12-2026,
F9). Cada núcleo que corre pruebas usa cerca de 1,6 GB de memoria, así que no
caben más trabajadores que núcleos. El semáforo de GitHub nunca fue el gate real.

### Cada caso real se graba. Una vez. Para siempre.

El motor se probaba corriendo la IA de verdad contra facturas de verdad y
leyendo el PDF con los ojos. Eso cuesta plata en cada corrida, no es repetible,
y el defecto encontrado se perdía al cerrar la pantalla. Se quemaron US$30 en
tokens descubriendo defectos que no quedaron guardados en ninguna parte.

**La regla:** cada vez que se corra una factura de verdad, el papel que produjo
el motor se graba en el juego dorado:

```
python tools/grabar_caso_real.py "ruta\del\papel.pdf"
```

A partir de ahí ese caso se prueba **gratis, sin llamar a la IA y en menos de un
segundo**, en cada corrida, para siempre. Un defecto encontrado una vez no
vuelve.

En el PC de cartera no se graba dentro de `C:\motor-glosas\repo`: el
autodespliegue lo deja igual a GitHub y el caso se pierde. Allá se usa
`--salida "D:\...\caso.json"`, el archivo se sube al chat y aquí se pasa al
juego con `--juntar` (26-10-2026, GL-6763).

El juego dorado vive en `tests/golden/casos_glosas.json` y se versiona. El
grabador **quita el nombre del paciente** antes de escribir, y hay una prueba
que lo comprueba. Cada papel guardado declara sus propios defectos
(`defectos_conocidos`), para que el gate quede verde y el defecto siga visible.

### La regla de las redes (mientras dure la Fase 1)

`app/services/glosa_service.py` tiene **207 patrones** que reescriben la misma
cadena de texto, uno tras otro. Con N redes sobre la misma cadena hay N²
interferencias posibles: por eso arreglar una cosa rompe otra. Hasta que la
Fase 1 deje **un solo generador de documento**, rige esto:

> **No se agrega una red nueva sin retirar otra.**

Si un defecto sólo se puede arreglar con una red más, primero se pregunta si se
puede arreglar con un **dato** — un campo que falte, una validación de la
estructura — que es lo que no se interfiere con nada.

## Trabajo holístico y calidad total

### Principio de impacto sistémico

- **Prohibido el trabajo aislado.** Al modificar una ruta o un modelo del
  backend (`app/`), hay que revisar y actualizar en el mismo cambio el
  frontend que la consume (`static/`), sus pruebas (`tests/`) y su
  documentación (`docs/`). El caso que lo enseñó: la pantalla «Salud Total»
  estuvo tres meses devolviendo «Not Found» porque se borró su router sin
  mirar que el JavaScript seguía llamándolo.
- **Visibilidad.** Cada cambio debe notarse: o el auditor lo ve en pantalla,
  o el sistema queda demostrablemente más robusto (con la prueba que lo
  demuestra).

### Los cuatro pilares de cada intervención

1. **Diseño y experiencia.** Usar las variables y componentes de
   `static/sinac-ds.css` (tokens `--sds-*`) y `static/sinac-ux.js`
   (`window.SDS_UX`). Toda pantalla necesita estado de carga, error visible
   y entendible, estado vacío, y moneda y fechas con el formato único
   (`fmtCOP`, no `toLocaleString` suelto).
2. **Arquitectura y código.** Tipado estricto (Pydantic en las respuestas,
   *type hints* en Python), sin lógica duplicada, y la lógica de negocio en
   `app/services/` — los routers de `app/api/routers/` solo reciben, validan
   y responden.
3. **Rendimiento.** Sin consultas dentro de bucles (N+1), índices en los
   campos por los que de verdad se busca, y sin llamadas repetidas a la IA
   por lo mismo.
4. **Funcionalidad y pruebas.** Toda mejora va con su prueba de `pytest` y
   sus casos borde: glosa extemporánea, factura en cero, archivo vacío,
   fecha al revés, red caída.

### Lo que estas reglas NO autorizan

Estas reglas se subordinan a las de arriba y a las tres del proyecto:

- **No reescribir lo que funciona.** Un pilar no es permiso para refactorizar
  código estable: hace falta una razón técnica demostrable y una prueba que
  muestre el defecto antes de tocarlo.
- **Cambio mínimo.** Cien cambios pequeños y reversibles, no uno gigante.
- **No inventar.** Ni datos, ni contratos, ni artículos, ni CUPS, ni tarifas.
  Sin evidencia, el dictamen dice «no existe evidencia suficiente».

El tablero del proyecto es uno solo, `PROYECTO.md` (desde el 27-11-2026): sus
casillas se marcan solo cuando el trabajo está hecho **y probado**, nunca por
adelantado. Los planes viejos, entre ellos `MASTER_IMPROVEMENT_PLAN.md`, están en
`docs/historico/`, solo para consulta.

Contexto adicional por flujo de trabajo (léelos cuando el tema aplique):
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` — respuesta de glosas del Dispensario en SIMED.
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md` — cargue de notas crédito en SIMED.
- `docs/CONTEXTO_COOSALUD.md` — respuesta de glosas COOSALUD.
- `docs/CONTEXTO_MUTUAL_SER.md` — respuesta de glosas MUTUAL SER (portal Zona Ser).
- `docs/ENTREGA_MODULO_ADRES_FURIPS.md` — entrega técnica del módulo ADRES/FURIPS.

## Notas técnicas útiles

- **Pruebas:** `pytest` (config en `pytest.ini`, tests en `tests/`). CI corre
  `ruff check . --select F,W6` + `ruff format --check .` + `pytest`. Antes de
  hacer commit, deja el código formateado con `ruff format` y sin errores F/W6.
- **La estructura de la base la lleva Alembic (desde el 08-12-2026, Fase 4.1 de la
  auditoría).** Una columna, una tabla o un índice nuevo va en una migración de
  `alembic/versions/` (cómo se hace: `alembic/README`), y el arranque la aplica sola. No
  se agrega un `ALTER TABLE` en `app/arranque/ciclo.py`: los que hay están congelados
  (`tests/golden/alter_del_arranque.json`), y
  `tests/test_models/test_el_esquema_lo_lleva_alembic.py` falla si el modelo cambia sin
  su migración.
- **Secretos:** nunca subir contraseñas ni claves. Las claves de los portales
  de la Suite Cartera HUS van en `config/entidades.credenciales.json` (local,
  no versionado).
- **Dónde está el repositorio en el PC de cartera: `C:\motor-glosas\repo`**
  (G-09 de `docs/DECISIONES_DEL_AUDITOR.md`: desde el 15-09; el auditor lo
  repitió el 14-10-2026). Es la copia del Motor, y el autodespliegue
  (`tools/autodeploy_motor_local.cmd`) la deja al día sola: revisa cada 5
  minutos y espera hasta una hora si alguien está usando la página. Si un
  comando necesita ya un arreglo recién fusionado, primero se corre
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin
  bots corriendo). Los comandos para el auditor arrancan con
  `cd C:\motor-glosas\repo`, **sin `git pull` ni `git switch`**. Lo que produzcan los bots se guarda
  **fuera** del repositorio (por ejemplo `D:\USUARIO CARTERA\Documents\SIIFA\…`),
  porque el autodespliegue hace `git reset --hard`. Muchas guías viejas todavía
  dicen `cd C:\temp-notas`, y el 14-10 desapareció
  `D:\USUARIO CARTERA\Documents\motor-glosas-hus`. Las copias que se
  encontraron en `D:\temp-notas` y en `D:\USUARIO CARTERA\Downloads` son de
  julio a septiembre: no se usan para correr un bot.
- **Privilegios en las instrucciones de despliegue:** toda indicación para
  correr un bot debe decir CON QUÉ PERMISOS se corre. Nunca decir «doble clic»
  a secas si el bot necesita más. En concreto:
  - `tools/ARRANQUE_AUTOMATICO_MOTOR.cmd` **exige siempre «Ejecutar como
    administrador»** (clic derecho sobre el archivo). Registra una tarea de
    Windows y guarda credenciales en la bóveda: sin elevación, `schtasks`
    contesta «Acceso denegado» y el script aborta. Ojo con la trampa que ya
    documenta el propio bot: en la ventana elevada, la cuenta que se escribe
    para la tarea es **la del motor**, no la del administrador.
  - `tools/servidor_motor_local.cmd` y los demás bots de auditor corren con la
    sesión normal, sin elevación.
