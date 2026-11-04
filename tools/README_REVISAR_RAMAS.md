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

## Las tres respuestas que da

| | Qué significa | Qué hacer |
|---|---|---|
| **CON CONTENIDO** | La rama le cambia archivos a la principal: hay trabajo sin fusionar. | **No borre ese chat.** Si son notas o documentos, se fusionan. Si hay **código**, ese chat cierra con su propio PR y su gate (`tools\VERIFICAR.cmd`). |
| **VACÍA** | Comparte historia con la principal y no le cambia ni un archivo. | Nada que rescatar. El chat se puede borrar. |
| **SIN HISTORIA COMÚN** | No comparte ni un commit con la principal: viene de antes de que se rehiciera el repositorio. Git **no puede** decir qué le falta. | No se da por vacía. Si guarda algo que todavía sirva, se mira a mano. |

Esa tercera categoría es la que hace que el informe se pueda creer. `git diff A...B`
**falla** cuando las ramas no comparten historia, y la primera versión de este bot
se tragaba ese error y devolvía vacío: el informe daba **186 ramas «vacías» que no
lo estaban**. Ahora un git que falla grita, y lo que no se puede comparar se dice.

## Lo que el bot NO puede hacer

- **No sabe qué chat corresponde a qué rama.** Se guía por el nombre, que suele
  parecerse al del chat (`claude/<algo>`).
- **No mira dentro de los archivos.** Dice que una rama trae una nota, no si esa
  nota ya está contada en otra parte.
- **No ve los chats.** Si un trabajo nunca dejó rama, aquí no aparece: esa nota
  hay que escribirla antes de borrar el chat.
