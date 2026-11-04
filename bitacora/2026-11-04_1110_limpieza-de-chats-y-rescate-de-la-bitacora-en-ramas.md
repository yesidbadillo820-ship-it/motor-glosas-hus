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
rescatar». Se arregló: ahora un git que falla grita. Un error que se esconde
miente con la cara de un dato.

**3. Y aun arreglado, el informe siguió mintiendo: el clon de la nube está
RECORTADO.** Con el error ya a la vista, se le dijo a Yesid que de las ramas que
quedan **ninguna** comparte historia con `motor-glosas`. **Falso.** El mismo
día, con el bot ya entregado, él lo corrió en su PC y no coincidió nada:

| | Clon de la nube | PC de cartera |
|---|---|---|
| Ramas sin fusionar | 186 | **23** |
| Sin historia común | «todas» | **1** (`master`) |

La causa: el clon de la nube es *shallow*, solo guarda los commits recientes
(`.git/shallow`). Sin los commits viejos, `git merge-base` falla igual, y el bot
—que ya no se tragaba el error— lo clasificaba con el motivo equivocado. **No
basta con que el bot no se calle el error: tiene que saber de qué error se
trata.** Ahora detecta el clon recortado y lo grita arriba del informe, diciendo
que el dato no es de fiar y que hay que correrlo en el PC.

#### Lo que apareció al correrlo en el PC de verdad

De las 23 ramas sin fusionar, 22 salieron «con contenido». Pero al mirarlas, casi
todas traían **versiones viejas de archivos que ya existen hoy**
(`tools/organizar_objeciones_emssanar.py`, `tools/responder_glosas_fomag.py`,
`app/services/catalogo_eps.py`…): no es trabajo perdido, es una rama que quedó
atrás, y fusionarla **devolvería** el trabajo de hoy. Eso era puro ruido, justo
lo que Yesid quería quitarse de encima.

Lo que de verdad no está en ninguna parte es poco: `tools/adres/generar_fur.py`
(rama `claude/adres-radicacion`, 04-06), `tools/hospiai.py`
(`claude/radicador-share-real`, 23-07), la app de `delivery/`
(`claude/delivery-management-app-9smuT`, 08-05) y el libro de
`hijos-del-firmamento/` (`claude/hijos-firmamento-editorial-o068lm`, 17-07).
Esas cuatro son las únicas que vale la pena abrir.

Y una trampa más que salió del informe real: en unas diez ramas aparecía
`BITACORA.md` como «documento, se fusiona y listo». **No.** Es un archivo
juntado: la copia de una rama vieja es la de ESE día y borraría todo lo
posterior. Ahora el bot lo pone aparte y lo dice.

#### El bot que queda

`tools/revisar_ramas_sin_fusionar.py`, con su botón `tools/REVISAR_RAMAS.cmd`
(doble clic, sesión normal, sin administrador). **Se corre en el PC de cartera**,
no en la nube, y **antes de borrar el chat de un trabajo**. Por cada rama dice:

- **CON ALGO QUE LA PRINCIPAL NO TIENE**: lo único que de verdad puede estar
  perdido. No se borra ese chat. Si son notas o documentos, se fusionan; si hay
  **código**, ese chat cierra con su propio PR y su gate.
- **SOLO VERSIONES VIEJAS**: cambia archivos que la principal ya tiene todos.
  Nada que rescatar, y traerla devolvería el trabajo de hoy.
- **SOLO BITACORA/CHANGELOG**: lo único que cambia son los archivos juntados.
  No se fusionan a mano nunca.
- **VACÍA**: comparte historia y no cambia ni un archivo.
- **SIN HISTORIA COMÚN**: no se puede comparar, y dice por qué (otra historia,
  o el clon recortado). No se da por vacía.

Dentro de cada rama, cada archivo sale marcado: «ya está en la principal» o
«LA PRINCIPAL NO LO TIENE». Solo lee: no fusiona, no borra y no cambia nada.

**Cómo se comprobó.** 23 pruebas en
`tests/test_tools/test_revisar_ramas_sin_fusionar.py`, que arman repositorios de
git de verdad —uno de ellos **recortado a propósito**, con un clon `--depth 1`—.
Prueban los tres errores de arriba: que una rama que **amplía** una nota no se
escape; que un git que falla **grite** en vez de devolver vacío; que una rama
sin historia común no se reporte como vacía; y que el informe **avise a gritos**
cuando el clon está recortado, con el remedio. Más las del ruido: que una rama
de solo versiones viejas no asuste, y que `BITACORA.md` no salga como algo
fusionable.

Y lo que ninguna prueba sintética iba a dar (mandamiento 12): **la corrida de
Yesid en su PC**, que es la que destapó el clon recortado. Las 130 líneas de ese
informe valieron más que las 15 pruebas que había.

#### PENDIENTE
- Que Yesid borre los 21 chats respaldados y quede en los tres acordados.
- **Abrir las cuatro ramas que sí guardan algo que no está en ninguna parte** y
  decidir si sirve: `tools/adres/generar_fur.py`, `tools/hospiai.py`, la app de
  `delivery/` y el libro de `hijos-del-firmamento/`. El bot no puede decidirlo.
- La rama `master` (19-06) es la única sin historia común de verdad: es el
  repositorio de antes de rehacerse. Mirarla a mano si alguna vez hace falta.

#### LO QUE SIGUE
- Seguir con el ADRES: las 183 reclamaciones que no entraron al SIA
  ($1.176.659.867 las 151 con valor) y las 34 que se reenvían en vano.

#### CHANGELOG
- `tools/revisar_ramas_sin_fusionar.py`, `tools/REVISAR_RAMAS.cmd` (CRLF) y
  `tools/README_REVISAR_RAMAS.md` (nuevos, PR #1063).
- Después de la corrida de Yesid en el PC, al mismo bot:
  - detecta el **clon recortado** y lo grita arriba del informe, con el remedio;
  - distingue «sin historia común» de «no alcanzo a ver tan atrás»;
  - marca cada archivo **«ya está en la principal»** o **«LA PRINCIPAL NO LO
    TIENE»**, y las categorías SOLO VERSIONES VIEJAS y SOLO BITACORA/CHANGELOG;
  - `BITACORA.md` y `CHANGELOG.md` salen aparte: no se fusionan a mano.
- `tests/test_tools/test_revisar_ramas_sin_fusionar.py`: de 15 a **23 pruebas**.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-39 y G-40.
- PR #1060 y #1061: las 7 notas rescatadas y el OT-10.
