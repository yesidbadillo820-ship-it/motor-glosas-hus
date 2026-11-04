# REVISAR_RAMAS — qué trabajo quedó en ramas que nadie fusionó

Se corre **antes de borrar el chat de un trabajo**. Dice si la rama de ese chat
todavía tiene notas de bitácora, documentos o código que nunca llegaron a
`motor-glosas`.

> **Una nota no está a salvo por estar escrita, sino por estar fusionada.**

## Por qué existe

El 04-11-2026, al dejar solo 3 chats y borrar los demás, se revisaron las ramas
antes de borrar. Aparecieron **seis con notas que nunca llegaron a la rama
principal**, entre ellas las dos de SANITAS y UISALUD, que eran el único
registro del canal de respuesta de esas entidades: a qué correo se contesta, con
qué asunto, con qué adjuntos y qué quedó pendiente. Estuvieron a un clic de
perderse.

## Cómo se usa

**Doble clic** en `tools\REVISAR_RAMAS.cmd` (sesión normal, **sin** «ejecutar
como administrador»). Muestra solo lo que hay que mirar.

**Desde PowerShell**, si quiere el detalle completo:

```powershell
cd C:\motor-glosas\repo
py tools\revisar_ramas_sin_fusionar.py
py tools\revisar_ramas_sin_fusionar.py --rama claude/mi-chat
py tools\revisar_ramas_sin_fusionar.py --salida "D:\USUARIO CARTERA\Documents\ramas.txt"
```

| Opción | Efecto |
|---|---|
| `--solo-con-contenido` | No lista las ramas vacías (el `.cmd` ya lo pasa solo). |
| `--rama TEXTO` | Solo las ramas cuyo nombre contenga ese texto. |
| `--sin-traer` | No baja novedades del remoto; usa lo que ya está. |
| `--salida RUTA` | Guarda el informe en un archivo de texto. |
| `--principal RAMA` | Otra rama principal (por defecto `motor-glosas`). |

**Solo lee.** No fusiona, no borra y no cambia nada.

## CÓRRALO EN EL PC DE CARTERA, NO EN LA NUBE

El clon de la nube tiene la **historia recortada**: solo guarda los commits
recientes. Con eso git no alcanza a ver hacia atrás, falla al comparar y **toda
rama vieja sale como «no se puede comparar»**. El 04-11-2026 ese informe dio
**186 ramas sin historia común**; el mismo bot, el mismo día, en el PC de
cartera dio **23 ramas y una sola sin historia**. El bueno era el del PC.

Ahora el bot **se da cuenta y lo grita** arriba del informe, con lo que hay que
hacer. El sitio correcto para correrlo es `C:\motor-glosas\repo`.

## Lo que contesta por cada rama

| | Qué significa | Qué hacer |
|---|---|---|
| **CON ALGO QUE LA PRINCIPAL NO TIENE** | Trae archivos que no existen en ninguna otra parte. Es lo único que de verdad puede estar perdido. | **No borre ese chat.** Si son notas o documentos, se fusionan. Si hay **código**, ese chat cierra con su propio PR y su gate (`tools\VERIFICAR.cmd`). |
| **SOLO VERSIONES VIEJAS** | Cambia archivos, pero la principal ya los tiene todos. Quedó atrás. | Nada que rescatar. **Traerla devolvería el trabajo de hoy.** |
| **SOLO BITACORA/CHANGELOG** | Lo único que cambia son los archivos juntados. | Nada que rescatar: esos **no se fusionan a mano nunca** (se arman con `juntar_bitacora.py`). La copia de una rama vieja es la de ese día y borraría lo de después. |
| **VACÍA** | Comparte historia y no le cambia ni un archivo. | Nada que rescatar. El chat se puede borrar. |
| **SIN HISTORIA COMÚN** | Git no puede decir qué le falta: o viene de antes de que se rehiciera el repositorio, o el clon está recortado. El informe dice cuál de las dos. | No se da por vacía. Si guarda algo que todavía sirva, se mira a mano. |

Dentro de cada rama, **cada archivo sale marcado**: `(ya está en la principal)`
o `<- LA PRINCIPAL NO LO TIENE`. Con eso se ve de una qué mirar y qué ignorar.

## Las tres trampas que este bot ya tiene tapadas

Las tres dieron un informe falso antes de arreglarse, y las tres eran la misma
clase de error: **un dato que se ve igual de seguro siendo falso.**

1. **Filtrar por archivos nuevos.** Buscar solo notas *nuevas* no ve una rama
   que **amplía** una nota que ya existe. Así se escapó la del Dispensario del
   acta 910, con 89 líneas de conocimiento real. Ahora se mira todo el diff.
2. **Tragarse el error de git.** `git diff A...B` **falla** cuando las ramas no
   comparten historia; la primera versión devolvía vacío y el informe daba
   **186 ramas «vacías» que no lo estaban**. Ahora un git que falla grita.
3. **El clon recortado.** Con lo anterior arreglado el informe seguía mintiendo,
   ahora con «sin historia común». Ahora el bot distingue las dos cosas y avisa.

## Lo que el bot NO puede hacer

- **No sabe qué chat corresponde a qué rama.** Se guía por el nombre, que suele
  parecerse al del chat (`claude/<algo>`).
- **No mira dentro de los archivos.** Dice que una rama trae una nota, no si esa
  nota ya está contada en otra parte.
- **No ve los chats.** Si un trabajo nunca dejó rama, aquí no aparece: esa nota
  hay que escribirla antes de borrar el chat.
