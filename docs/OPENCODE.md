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
| `opencode.json` | La configuración de OpenCode para este proyecto. Carga `CLAUDE.md`, apaga el «compartir» y pide permiso antes de borrar, mover o subir. |
| `.opencode/commands/arranque.md` | El comando `/arranque`: lee la bitácora y dice dónde quedó todo. |
| `.opencode/commands/cerrar.md` | El comando `/cerrar`: gate, bitácora, commit y push del tema. |

Esta guía la armó Claude el 21-10-2026, porque Yesid lo pidió así: «como sacar
el maximo provecho a OPENCODE y darle como un promt de todo lo que hemos hecho y
que el tenga como un hilo de todo para cuando tu te agostes en limites yo siga
trabajando con open code y el sepa de que va la cosa». Lo que dice de OpenCode
se comprobó ese día en su documentación oficial (opencode.ai/docs). OpenCode
cambia rápido: si algo no funciona igual, pegue la pantalla en el chat.

## 1. Una sola vez: la copia de trabajo de OpenCode

**OpenCode no trabaja en `C:\motor-glosas\repo`.** Esa es la copia que corre
el motor. Cada vez que se fusiona algo, el autodespliegue la deja igual a GitHub
con `git reset --hard`, y lo que OpenCode hubiera dejado ahí sin subir se
borraría. Por eso OpenCode tiene su propia copia en `D:\motor-glosas\opencode`.
Va en D: porque C: anda justo de espacio.

Pegue esto en **PowerShell, sesión normal, sin administrador**. Tarda uno o dos
minutos, porque copia el repositorio que ya está en el PC en vez de bajarlo de
internet:

```powershell
cd C:\motor-glosas\repo
$copia = 'D:\motor-glosas\opencode'
git clone C:\motor-glosas\repo $copia
git -C $copia remote set-url origin (git -C C:\motor-glosas\repo remote get-url origin)
git -C $copia fetch origin
git -C $copia switch -C motor-glosas origin/motor-glosas
git -C $copia log --oneline -1
```

Al final debe salir un renglón con el último cambio fusionado, por ejemplo
`4ead2bae Merge pull request #992 …`. Si sale un error, pegue la pantalla en el
chat.

## 2. Cada vez que vaya a trabajar con OpenCode

1. Abra PowerShell (sesión normal) y arranque OpenCode dentro de la copia:

   ```powershell
   cd D:\motor-glosas\opencode
   opencode
   ```

2. Escriba **`/arranque`**. OpenCode revisa si quedó algo sin subir, trae lo
   último de GitHub y lee la bitácora. Luego le muestra el menú de proyectos y
   lo último que se trabajó. Si ya sabe el frente, póngalo al lado, por
   ejemplo `/arranque conciliación Secretaría de Salud` o
   `/arranque validador FURIPS oficio 01655`.

   **Si `/arranque` no aparece** (por ejemplo, con una versión distinta de
   OpenCode), pegue este mensaje, que hace lo mismo:

   > Lee AGENTS.md y haz el arranque de su sección 2: revisa la copia con git,
   > lee los 10 archivos más nuevos de bitacora/, las ramas sin fusionar y la
   > sección 1 de docs/DECISIONES_DEL_AUDITOR.md. Después muéstrame el menú de
   > proyectos y lo último que se trabajó, cada cosa con el archivo de donde
   > sale.

3. Trabaje como con Claude: dígale la tarea, la ruta del archivo o el error que
   le salió. A diferencia de Claude, OpenCode **sí ve los discos del PC** (D:,
   Y:, Z:). No hay que subirle archivos: basta la ruta.
4. Al terminar cada tema escriba **`/cerrar`**. OpenCode:
   - corre el gate;
   - anota la bitácora, con «(OpenCode)» en el título;
   - hace el commit y sube la rama `opencode/<tema>`;
   - le da el enlace para abrir el pull request en GitHub.

## 3. Pasar de un asistente al otro

- **De Claude a OpenCode:** no hay que hacer nada. `/arranque` lee la bitácora
  y también las ramas de Claude que todavía no se han fusionado. Lo que Claude
  dejó a medias está en el `#### LO QUE SIGUE` de su archivo.
- **De OpenCode a Claude:** igual. Si la rama `opencode/<tema>` todavía no se
  ha fusionado, dígale a Claude el nombre de la rama, o fusione primero el PR.
- Los dos pueden trabajar el mismo día sin chocar, porque cada uno escribe su
  propio archivo de bitácora y en su propia rama.

## 4. Para sacarle el máximo provecho

**El modelo es lo que más importa.** OpenCode es solo el programa; la
inteligencia la pone el modelo que se escoja con `/models`. Se conecta un
proveedor con `/connect`.

- **Claude dentro de OpenCode: solo con llave de API, que se paga aparte.**
  La suscripción de claude.ai (Pro o Max) no se puede usar en OpenCode:
  - Anthropic lo prohíbe en sus condiciones desde febrero de 2026;
  - la propia documentación de OpenCode dice «Anthropic explicitly prohibits
    this».

  Una llave de API de console.anthropic.com se cobra por uso, aparte de la
  suscripción. Lo que se gaste ahí es plata del hospital o suya: decídalo
  antes.
- **Los modelos gratis de OpenCode Zen sirven, pero no todos son iguales con
  los datos.** Aquí se ven nombres y cifras de pacientes, así que importa qué
  hace cada uno con lo que se le manda. Según la página de Zen (21-10-2026):
  - **Prometen no guardar ni entrenar con lo que se les manda:**
    GLM-5.3-Flash Free, DeepSeek V4.1 Flash Free, MiniMax M3.1 Flash Free y
    LongCat 2.5 Preview Free. **Use uno de estos.**
  - **No usar con datos de pacientes:**
    - Big Pickle, Exo Free y los MiMo: pueden usar los datos para mejorar el
      modelo.
    - LL Alpha Free: guarda los datos 30 días.
    - Los Nemotron: dicen «no envíe datos personales o confidenciales».
    - Beam Free: guarda los datos 30 días.
    - Jev 1.13 Free: no dice nada.

  La lista cambia seguido: antes de escoger, revise opencode.ai/docs/zen.
- **No use la llave de Groq del motor en OpenCode.** OpenCode le manda mucho
  texto en cada pregunta. Si comparte la llave, se gasta el cupo por minuto que
  el motor necesita para redactar las glosas (MP-05). Si quiere Groq en
  OpenCode, saque otra llave.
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
| `/cerrar` | Cerrar el tema: gate, bitácora, commit y push (este proyecto). |
| `/undo` | Deshace la última pregunta y los cambios que hizo en los archivos. `/redo` lo vuelve a poner. |
| `/compact` | Resume la conversación cuando se hace larga. OpenCode también lo hace solo cuando se llena. |
| `/sessions` | Volver a una conversación anterior. |
| `/new` | Conversación nueva. Conviene una por tema. |
| `/models` | Cambiar de modelo. |
| `/export` | Guardar la conversación como texto. |
| `@archivo` | Nombrar un archivo del repositorio en el mensaje, por ejemplo `@docs/CONTEXTO_COOSALUD.md`. |

**Los permisos ya vienen puestos** (`opencode.json`):
- OpenCode **pregunta** antes de:
  - borrar, mover o renombrar;
  - subir a GitHub (`git push`);
  - `git reset --hard`;
  - matar procesos o tocar tareas de Windows;
  - leer o escribir fuera de la copia de trabajo, por ejemplo en D:, Y: o Z:.
- No puede:
  - hacer `push --force`;
  - leer los archivos de claves (`credenciales`, `github_token`, `.env`).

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
- que la copia en `D:\motor-glosas\opencode` quede bien hecha (sección 1);
- que OpenCode muestre `/arranque` y `/cerrar` al escribir `/`;
- que al pedirle «borra el archivo X» pregunte antes de hacerlo;
- que `/cerrar` corra `tools\VERIFICAR.cmd` sin quedarse esperando una tecla;
- que `git push` desde esa copia funcione con la cuenta de GitHub del PC.
