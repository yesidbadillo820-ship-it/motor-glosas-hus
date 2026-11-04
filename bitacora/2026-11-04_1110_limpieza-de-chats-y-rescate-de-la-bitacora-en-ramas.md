### Quedar en 3 chats, y lo que casi se pierde al limpiarlos (04-11)

**Qué pidió Yesid (04-11-2026).** Tenía 25 chats abiertos del proyecto: «hay una
opción de poder unificar todo esto para borrar todo y que solo nos queden máximo
3 chats y sin tanto ruido visual». Fusionar chats no se puede —la lista es de la
aplicación—, pero borrarlos sí, de a uno.

Se le dijo que lo que importa no es el chat sino si su trabajo quedó en la
bitácora, y que de los 25, veinte estaban bien respaldados. Él decidió: **tres
chats —Trabajo del día, Motor y bots, y Personal— y la regla de dejar la nota en
la bitácora antes de borrar cada uno.**

#### Lo que apareció al revisar antes de borrar

Antes de borrar el chat de SANITAS/UISALUD había que escribirle su nota, porque
UISALUD no aparecía en ninguna parte del repositorio. **No hubo que escribir
nada: ese chat sí había dejado sus dos notas, pero en una rama que nunca se
fusionó.** De ahí salió revisar las demás.

Se revisaron las **193 ramas sin fusionar**. Seis traían bitácora que nunca
llegó a `motor-glosas`:

| Nota | Rama |
|---|---|
| Por dónde se contestan las glosas de SANITAS y de UISALUD | `claude/bold-ritchie-v7o2d0` |
| Las carpetas de respuesta del 03-11 (Chicamocha, SANITAS, UIS, FAMISANAR) | `claude/bold-ritchie-v7o2d0` |
| SIIFA Socorro, cargue del 03-11 | `claude/siffa-facturas-bot-a2osez` |
| Auditoría previa DUSAKAWI | `claude/focused-hopper-e6k58d` |
| Informe sep–oct Girón (OpenCode) | `opencode/informe-sep-oct-giron` |
| Glosas aceptadas de septiembre | `claude/excel-glosas-aceptadas-campos-l3ru9n` |

Más el **OT-10** del registro de decisiones, que venía en la misma rama. Entraron
en el PR #1060. Las dos de SANITAS/UISALUD eran el único registro del canal de
respuesta de esas entidades: los correos, los asuntos, el formato de los
adjuntos, los cinco consecutivos del 03-11 y lo pendiente. Estuvieron a un clic
de perderse.

**Después apareció una séptima**, que el primer barrido no vio: el Dispensario
del acta 910 (`claude/beautiful-cori-8s7raj`), con 89 líneas sobre cómo saber qué
nota está validada y cuál cargada sin tocar el portal, y la trampa de que el
robot de respuestas de glosa guarda el pantallazo con el mismo nombre que el de
notas. Entró en el PR #1061. La bitácora quedó en **189 notas**.

#### Dos errores de Claude, y lo que se hizo con ellos

**1. El primer barrido buscó solo notas NUEVAS.** Con ese filtro no se ve una
rama que *amplía* una nota que ya existe, ni una que mejora una guía de `docs/`.
Así se escapó la del acta 910. Se repitió mirando el diff completo.

**2. Se reportaron «186 ramas vacías» que no lo estaban.** El comando
`git diff principal...rama` **falla** cuando las dos ramas no comparten ni un
commit («no merge base»), y la función que llamaba a git se tragaba el error y
devolvía cadena vacía. El informe contó esos fallos como «sin nada que
rescatar». Al comprobarlo: de las ramas que quedan, **ninguna** comparte historia
con `motor-glosas` —son de antes de que se rehiciera el repositorio— y no se
puede afirmar que estén vacías. Un error que se esconde miente con la cara de un
dato.

#### El bot que queda

`tools/revisar_ramas_sin_fusionar.py`, con su botón `tools/REVISAR_RAMAS.cmd`
(doble clic, sesión normal, sin administrador). Se corre **antes de borrar el
chat de un trabajo** y contesta una de tres cosas por rama:

- **CON CONTENIDO**: hay trabajo sin fusionar. No se borra ese chat. Si son
  notas o documentos, se fusionan; si hay **código**, ese chat cierra con su
  propio PR y su gate.
- **VACÍA**: comparte historia y no cambia ni un archivo. Nada que rescatar.
- **SIN HISTORIA COMÚN**: no se puede comparar, y se dice así. No se da por
  vacía.

Solo lee: no fusiona, no borra y no cambia nada.

**Cómo se comprobó.** 15 pruebas en
`tests/test_tools/test_revisar_ramas_sin_fusionar.py`, que arman repositorios de
git de verdad. Dos prueban justo los errores de arriba: que una rama que
**amplía** una nota no se escape, y que una rama **sin historia común** no se
reporte como vacía. Otra comprueba que un git que falla **grite** en vez de
devolver vacío. Se corrió además contra el repositorio real: 186 ramas, todas
sin historia común, reportadas como lo que son.

#### PENDIENTE
- Que Yesid borre los 21 chats respaldados y quede en los tres acordados.
- Las 186 ramas sin historia común siguen ahí. Si alguna guarda algo que todavía
  sirva, hay que mirarla a mano; el bot no puede decidirlo. Son de mayo a
  septiembre de 2026.

#### LO QUE SIGUE
- Seguir con el ADRES: las 183 reclamaciones que no entraron al SIA
  ($1.176.659.867 las 151 con valor) y las 34 que se reenvían en vano.

#### CHANGELOG
- `tools/revisar_ramas_sin_fusionar.py`, `tools/REVISAR_RAMAS.cmd` (CRLF) y
  `tools/README_REVISAR_RAMAS.md` (nuevos).
- `tests/test_tools/test_revisar_ramas_sin_fusionar.py` (nuevo, 15 pruebas).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-39 y G-40.
- PR #1060 y #1061: las 7 notas rescatadas y el OT-10.
