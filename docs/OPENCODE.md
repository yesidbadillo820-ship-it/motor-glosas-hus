# OpenCode: cómo seguir trabajando cuando Claude se queda sin cupo

**Qué es esto.** OpenCode es un asistente de programación de código abierto,
parecido a Claude Code, que corre en la consola del PC de cartera. Sirve para
seguir trabajando en este repositorio cuando Claude llega a su límite de uso.
Esta guía explica:
- cómo dejarlo listo, una sola vez;
- cómo usarlo cada día;
- cómo pasar de un asistente al otro sin perder el hilo.

**La idea en una frase:** los dos asistentes leen y escriben **la misma
bitácora** del repositorio: `bitacora/`, `BITACORA.md` y
`docs/DECISIONES_DEL_AUDITOR.md`. No hace falta contarle a OpenCode lo que se
hizo con Claude, ni al revés: cada uno lo lee al arrancar.

| Archivo | Para qué |
|---|---|
| `AGENTS.md` | Lo que OpenCode lee solo al abrir el proyecto: dónde está el hilo, dónde se trabaja y qué no se hace. |
| `opencode.json` | La configuración de OpenCode para este proyecto. Carga `CLAUDE.md`, apaga el «compartir» y pide permiso antes de lo delicado (sección 4). |
| `.opencode/commands/arranque.md` | El comando `/arranque`: lee la bitácora y dice dónde quedó todo. |
| `.opencode/commands/cerrar.md` | El comando `/cerrar`: bitácora, gate, commit y push del tema. |

Esta guía la armó Claude el 21-10-2026, porque Yesid lo pidió así: «como sacar
el maximo provecho a OPENCODE y darle como un promt de todo lo que hemos hecho y
que el tenga como un hilo de todo para cuando tu te agostes en limites yo siga
trabajando con open code y el sepa de que va la cosa».
- Lo que dice de OpenCode se comprobó ese día en su documentación oficial
  (opencode.ai/docs).
- OpenCode cambia rápido: si algo no funciona igual, pegue la pantalla en el
  chat.
- Lo marcado «lo propuso Claude» está pendiente de que Yesid lo confirme, en la
  P-106 de `docs/DECISIONES_DEL_AUDITOR.md`.

## 1. Una sola vez: la copia de trabajo de OpenCode

**OpenCode no trabaja en `C:\motor-glosas\repo`.** Esa es la copia que corre
el motor, por dos razones:
- cada vez que se fusiona algo, el autodespliegue la deja igual a GitHub con
  `git reset --hard`, y borraría lo que OpenCode hubiera dejado ahí sin subir;
- un `git pull` hecho a mano ahí deja el motor corriendo con el código viejo
  (G-09).

Por eso OpenCode tiene su propia copia en `D:\motor-glosas\opencode`. Va en D:
porque C: anda justo de espacio. Esta carpeta la propuso Claude. Si usa otra,
cambie `$copia` en el bloque de abajo y avise para corregir `AGENTS.md`.

Pegue esto en **PowerShell, sesión normal, sin administrador**. Tarda uno o dos
minutos, porque copia el repositorio que ya está en el PC en vez de bajarlo de
internet:

```powershell
cd C:\motor-glosas\repo
$copia = 'D:\motor-glosas\opencode'
git clone -c core.autocrlf=false C:\motor-glosas\repo $copia
git -C $copia remote set-url origin https://github.com/yesidbadillo820-ship-it/motor-glosas-hus.git
git -C $copia fetch --prune origin
git -C $copia switch -C motor-glosas origin/motor-glosas
git -C $copia remote get-url origin
git -C $copia log --oneline -1
```

Lo que debe salir al final:
- el penúltimo renglón:
  `https://github.com/yesidbadillo820-ship-it/motor-glosas-hus.git`;
- el último: el último cambio fusionado, por ejemplo
  `4ead2bae Merge pull request #992 …`.

Dos casos posibles:
- **Si `git clone` dice «detected dubious ownership»,** cópielo directo de
  GitHub. Tarda más:
  `git clone -c core.autocrlf=false -b motor-glosas https://github.com/yesidbadillo820-ship-it/motor-glosas-hus.git $copia`.
- **Cualquier otro error:** pegue la pantalla en el chat.

**Por qué `-c core.autocrlf=false`** (22-10-2026). La primera copia se hizo
sin eso. Algo, probablemente OpenCode, reescribió después los archivos con
los finales de línea de Linux. Git vio entonces **2.685 archivos
«cambiados»** que en realidad eran idénticos a GitHub. Con ese ajuste, git y
OpenCode escriben los archivos igual y no vuelve a pasar. Los `.cmd`, `.bat`
y `.ps1` conservan los finales de Windows, porque los fija `.gitattributes`.

**Si en una copia ya hecha `git status` muestra miles de archivos cambiados**,
pegue esto. Primero comprueba que sea solo eso: si encuentra un archivo con
otro contenido de verdad, deshace lo que hizo, no toca nada y lo avisa.

```powershell
cd D:\motor-glosas\opencode
$real = git -c core.safecrlf=false diff --ignore-cr-at-eol --shortstat
if ($real) { "OJO, hay cambios de verdad, no se toca nada: $real" } else { git config core.autocrlf false; git add -u; $otro = git diff --cached --shortstat; if ($otro) { git reset -q; "OJO: hay archivos con otro contenido; se deshizo. $otro" } else { "Listo: eran solo los finales de linea." } }
(git status --short | Measure-Object).Count
```

## 2. Cada vez que vaya a trabajar con OpenCode

1. Abra PowerShell (sesión normal) y arranque OpenCode dentro de la copia:

   ```powershell
   cd D:\motor-glosas\opencode
   opencode
   ```

   Mire el nombre del modelo que muestra OpenCode. Si no es uno de los que no
   guardan datos (sección 4), cámbielo con `/models` antes de seguir.

2. Escriba **`/arranque`**. OpenCode:
   - revisa si quedó algo sin subir;
   - trae lo último de GitHub;
   - lee la bitácora y las ramas de Claude que todavía no se han fusionado;
   - le muestra el menú de proyectos y lo último que se trabajó.

   Si ya sabe el frente, póngalo al lado, por ejemplo
   `/arranque conciliación Secretaría de Salud` o
   `/arranque validador FURIPS oficio 01655`.

   **Si `/arranque` no aparece** (por ejemplo, con una versión distinta de
   OpenCode), pegue este mensaje, que hace lo mismo:

   > Lee AGENTS.md y haz el arranque de su sección 2: revisa la copia con git,
   > lee los 10 archivos más nuevos de bitacora/, las ramas sin fusionar y la
   > sección 1 de docs/DECISIONES_DEL_AUDITOR.md. Después muéstrame el menú de
   > proyectos y lo último que se trabajó, cada cosa con el archivo de donde
   > sale.

3. Trabaje como con Claude: dígale la tarea, la ruta del archivo o el error que
   le salió. A diferencia de Claude en la nube, OpenCode **sí ve los discos del PC** (D:,
   Y:, Z:). No hay que subirle archivos: basta la ruta.
4. Al terminar cada tema escriba **`/cerrar`**. OpenCode:
   - anota la bitácora, con «(OpenCode)» en el título;
   - corre el gate;
   - hace el commit y sube la rama `opencode/<tema>`;
   - si hubo código y el gate dio VERDE, abre el pull request en borrador o le
     da el enlace para abrirlo.

   Si solo hubo bitácora, no abre PR: la rama queda subida y Claude la lee al
   arrancar.

**Los bots con datos reales se siguen corriendo como siempre**, desde
`C:\motor-glosas\repo`, con la versión ya fusionada y desplegada. Lo que se
programe en la copia de OpenCode no se usa para una entrega real hasta que se
fusione y se corra `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.

## 3. Pasar de un asistente al otro

- **De Claude a OpenCode:** no hay que hacer nada. `/arranque` lee la
  bitácora, también la de las ramas de Claude que no se han fusionado. Lo que
  Claude dejó a medias está en el `#### LO QUE SIGUE` de su archivo.
- **De OpenCode a Claude:** igual. Claude revisa al arrancar las ramas
  `opencode/…` que no se han fusionado (`CLAUDE.md`).
- Los dos pueden trabajar el mismo día sin chocar, porque cada uno escribe su
  propio archivo de bitácora y en su propia rama.

## 4. Para sacarle el máximo provecho

**El modelo es lo que más importa.** OpenCode es solo el programa; la
inteligencia la pone el modelo que se escoja con `/models`. Se conecta un
proveedor con `/connect`.

- **Claude dentro de OpenCode: no.**
  - La suscripción de claude.ai no sirve ahí. La documentación de OpenCode
    (opencode.ai/docs/providers, leída el 21-10-2026) dice que usarla con
    complementos es algo que «Anthropic explicitly prohibits».
  - Solo funcionaría con una llave de API que se paga aparte, y por la G-24
    no se proponen gastos en IA de pago.
  - Además, la red del HUS bloquea a Anthropic (MP-05).
- **Los modelos gratis de OpenCode Zen sirven, pero no todos son iguales con
  los datos.** Aquí se ven nombres y cifras de pacientes, así que importa qué
  hace cada uno con lo que se le manda. Según la página de Zen
  (opencode.ai/docs/zen, 21-10-2026):
  - **Prometen no guardar ni entrenar con lo que se les manda:**
    GLM-5.3-Flash Free, DeepSeek V4.1 Flash Free, MiniMax M3.1 Flash Free y
    LongCat 2.5 Preview Free. **Use uno de estos** (lo propuso Claude).
  - **No usar con datos de pacientes:**
    - Big Pickle, Exo Free y los MiMo: pueden usar los datos para mejorar el
      modelo.
    - LL Alpha Free y Beam Free: guardan los datos 30 días.
    - Los Nemotron: dicen «no envíe datos personales o confidenciales».
    - Jev 1.13 Free: no dice nada.

  La lista cambia seguido: antes de escoger, revise esa página.
- **No use la llave de Groq del motor en OpenCode** (lo propuso Claude).
  OpenCode le manda mucho texto en cada pregunta. Si comparte la llave, se
  gasta el cupo por minuto que el motor necesita para redactar las glosas
  (MP-05).
- **Lo difícil, para Claude.** Una glosa clínica delicada, un cruce grande para
  DGH o un cambio de fondo del motor: si el modelo gratis no da la talla,
  `AGENTS.md` le pide a OpenCode decirlo y dejarlo en `LO QUE SIGUE` para
  Claude, en vez de entregar algo a medias.

**Los dos modos (tecla Tab).**
- **Build** es el modo normal: lee, escribe y corre comandos.
- **Plan** no edita archivos: sirve para pedirle que piense y proponga antes de
  tocar nada. Ojo: los comandos de la consola sí los puede correr en Plan.

Para algo delicado, empiece en Plan, revise lo que propone y luego pase a Build
con Tab.

**Comandos que conviene conocer:**

| Comando | Para qué |
|---|---|
| `/arranque` | Retomar el hilo (este proyecto). |
| `/cerrar` | Cerrar el tema: bitácora, gate, commit y push (este proyecto). |
| `/undo` | Deshace la última pregunta y los cambios que hizo en los archivos. `/redo` lo vuelve a poner. |
| `/compact` | Resume la conversación cuando se hace larga. OpenCode también lo hace solo cuando se llena. |
| `/sessions` | Volver a una conversación anterior. |
| `/new` | Conversación nueva. Conviene una por tema. |
| `/models` | Cambiar de modelo. |
| `/export` | Guardar la conversación como texto. |
| `@archivo` | Nombrar un archivo del repositorio en el mensaje, por ejemplo `@docs/CONTEXTO_COOSALUD.md`. |

**Los permisos ya vienen puestos** (`opencode.json`).

OpenCode **pregunta** antes de:
- borrar, mover, copiar, renombrar o sobrescribir archivos;
- tocar `Y:`, `Z:` o `\\Prime`;
- leer o escribir fuera de su copia de trabajo, por ejemplo en `D:\USUARIO
  CARTERA`;
- correr un programa de Python, un `.cmd`, un `.bat` o un `.ps1` (los bots
  suben a portales y a DGH). El gate también pregunta;
- `git push`, `git pull`, `git merge` y `git reset --hard`;
- matar procesos o tocar tareas de Windows.

Lo único que corre sin preguntar es la bitácora (`juntar_bitacora.py`) y las
pruebas (`pytest`).

No puede:
- hacer `push --force`;
- leer los archivos de claves (`credenciales`, `github_token`, `.env`), ni con
  su herramienta de lectura ni con un comando que los nombre.

Cuando pregunte, lea qué va a hacer antes de aprobar. No apruebe con
«siempre» nada que toque `Y:`, `Z:`, `C:\motor-glosas\repo\data` ni los bots
de cargue.

En `opencode.json` las reglas de comandos están dos veces, como `bash` y como
`shell`. No es un error: OpenCode las renombró, y así sirven en la versión
vieja y en la nueva.

## 5. Lo que no se hace con OpenCode

- No se trabaja en `C:\motor-glosas\repo` (sección 1).
- No se usa el «compartir» de OpenCode (`/share`). Publica la conversación en
  un enlace público de internet (opncd.ai/s/…), y aquí hay datos de pacientes.
  Ya viene apagado en `opencode.json`.
- No se le deja correr solo un bot que sube a un portal o a DGH. Siempre va
  primero el piloto de 1 factura, y con la orden de Yesid (`AGENTS.md`,
  sección 4).
- No se borra ni se mueve nada en `Y:`, `Z:` o `\\Prime\…`. OpenCode los ve
  porque corre en el PC, pero para él son de solo lectura.

## 6. Lo que falta comprobar en el PC

Esto se armó desde la nube, y Claude no ve el PC de cartera. Falta probar allá
(mandamiento 12):
- que `opencode --version` responda en PowerShell. El 07-10 había una carpeta
  de OpenCode de 2,27 GB en C:, y quedó como opcional borrarla para liberar
  espacio;
- que la red del HUS deje conectar con OpenCode Zen (a Anthropic la corta,
  MP-05);
- que la copia en `D:\motor-glosas\opencode` quede bien hecha (sección 1);
- que OpenCode muestre `/arranque` y `/cerrar` al escribir `/`;
- que al pedirle «borra el archivo X» pregunte antes de hacerlo;
- que `/cerrar` corra el gate hasta ver VERDE o ROJO, sin quedarse esperando
  una tecla;
- que `git -C D:\motor-glosas\opencode config user.email` devuelva el correo de
  la cuenta de GitHub, y que `git push` desde esa copia funcione.
