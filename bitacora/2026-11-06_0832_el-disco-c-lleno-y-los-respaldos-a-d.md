### el disco C: lleno y los respaldos a D: (05 y 06-11)

Yesid mandó una foto del disco del PC de cartera: **5,74 GB libres de 110 GB**.
Windows necesita 10 a 15 GB para funcionar bien, y ahí mismo corre el Motor:
con tan poco, los bots se caen a mitad de un trabajo y Windows Update falla.

Se midió primero y se borró después, nunca al revés. Lo que apareció:

| Dónde | Pesaba | Qué se hizo |
|---|---|---|
| Caché de Chrome | 8,46 GB | los Service Workers y los Snapshots se van; el perfil NO se toca |
| `C:\motor-glosas\repo\data` | 4,27 GB | los respaldos viejos **se movieron** a D:, no se borraron |
| Temporales y papelera | 1,7 GB | borrados |
| `C:\$WinREAgent` | 1,5 GB | basura de una actualización; borrado con administrador |
| Actualizaciones viejas | 0,83 GB | borradas con administrador |

Quedó en **10,22 GB libres**. Falta el paso de Chrome (unos 3 GB) y el DISM,
que pide reiniciar primero porque Windows tenía una actualización a medias
(`0x800f0806`).

**Dos cosas que NO se tocaron, a propósito:** la base de datos viva del Motor
(`motorglosas.db` y su `-wal`, 0,90 GB), y los perfiles de Chrome, que pueden
tener las sesiones de los portales. Y dos preguntas quedaron en manos de Yesid:
los perfiles sueltos de Chrome (~3 GB) y `flutter` + `android-sdk` + `jdk`
(2,62 GB), que el Motor no usa.

#### Los respaldos ahora nacen en D:

Yesid, 06-11-2026: «sí, que los respaldos nazcan en D:». Con la base en 764 MB,
las tres copias ocupaban 2,3 GB de un disco que ya no daba más. Ahora el Motor
lee `BACKUPS_DIR` y los escribe directo en el otro disco.

**La trampa que se evitó.** El PC tiene dos rotaciones a la vez: el Motor
conserva **3** copias y la tarea de las 9:00 conserva **60** en D: (dos meses).
Si los respaldos hubieran nacido en esa misma carpeta de D:, la rotación del
Motor habría borrado 57 copias la primera madrugada. Por eso van a una carpeta
aparte (`…\RESPALDOS MOTOR\diarios`), y la tarea de las 9:00 ahora **se planta
sola** si el origen y el destino son la misma carpeta: no copia ni borra nada y
lo deja escrito en el registro.

**Y si D: no responde, el respaldo no se detiene:** vuelve solo a la carpeta de
siempre en C: y lo dice. Un respaldo que se para en silencio es peor que uno que
ocupa espacio.

#### PENDIENTE

- **Lo que Yesid tiene que hacer en el PC** cuando esto se fusione (sesión
  normal): poner `BACKUPS_DIR` en el `.env`, escribir la carpeta en
  `data\origen_backup.txt`, y mover lo que ya hay en `data\backups` a D:. Los
  comandos quedaron en el chat.
- **Revisar que `data\destino_backup.txt` no apunte a la misma carpeta** que
  `BACKUPS_DIR`. Si apunta, hay que cambiar una de las dos.
- **El paso de Chrome y el DISM**, que todavía no se corrieron.
- **Las dos preguntas abiertas:** los perfiles de Chrome y las herramientas de
  programación (flutter, android-sdk, jdk).
- Nada de esto se probó contra el PC de verdad: se probó con carpetas armadas
  (mandamiento 12).

#### LO QUE SIGUE

- Mirar por qué `soportes_indice.json` pesa 0,46 GB: lo arma
  `app/services/soportes_autodiscovery_service.py` y se puede rehacer, pero
  nadie lo limpia nunca.

#### CHANGELOG

- `app/services/backup_sqlite.py`: `_dir_backups()` lee `BACKUPS_DIR` y manda
  los respaldos a esa carpeta; la crea si no existe, le quita las comillas que
  Windows suele dejar pegadas, y si no se puede escribir vuelve a
  `data/backups` con un aviso en el registro. El renglón del registro ahora
  dice en qué carpeta quedó (mandamiento 10).
- `tools/copiar_backup_motor_glosas.cmd`: lee de `data\origen_backup.txt` (por
  omisión, `data\backups`) en vez de tener la carpeta escrita a mano, y se sale
  sin copiar ni borrar si el origen y el destino son la misma carpeta.
- `tests/test_services/test_backup_sqlite.py`: 7 pruebas nuevas — sin la
  variable nacen donde siempre, con la variable nacen en el otro disco, la
  carpeta se crea sola, el disco caído no deja al hospital sin respaldo, la
  variable vacía o con comillas no estorba, la rotación corre en la carpeta
  nueva, y el registro dice dónde quedó.
- `tests/test_tools/test_la_copia_diaria_no_llena_el_disco.py`: 3 pruebas
  nuevas sobre el freno de la tarea de las 9:00.
