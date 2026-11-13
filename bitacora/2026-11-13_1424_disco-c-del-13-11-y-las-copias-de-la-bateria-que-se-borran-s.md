### El disco C: del 13-11, y las copias de la batería que ahora se borran solas (13-11)

**Qué pasó.** Yesid mandó una foto del PC del motor con **4,19 GB libres de 110
GB** en C: («ayudame a optimizar el espacio»). El 10-11 había quedado en 14,19.
Se midió primero (G-11), con un comando que solo mide. Salió:

| Qué | GB |
|---|---|
| Libre en C: al medir | 4,78 |
| `data\pruebas_ia`: tres copias de la base de baterías cortadas el 12-11, de 0,85 GB cada una | 2,56 |
| Caché de Chrome (Chrome estaba abierto: 20 procesos) | 5,96 |
| Temporales del usuario | 2,53 |
| Papelera de C: | 1,54 |
| `AppData\Local\npm-cache` | 2,82 |
| `AppData\Local\@codebufffreebuff-desktop-updater` (el actualizador de Freebuff) | 0,51 |

`data\backups` estaba en 0: las copias diarias ya se pasan a D:.

**Lo que decidió Yesid:** «el chrome no lo vamos a tocar de resto tocar todo».

**Lo que se hizo:**
- Primer comando (sesión normal, sin administrador): borró las tres copias de la
  batería y los temporales de más de 7 días. Si hubiera habido una batería
  corriendo, no borraba las copias. **Liberó 2,70 GB: C: quedó en 8,72 GB.**
- Segundo comando, ya entregado, con lo demás: la caché de descargas de npm (no
  `_npx`), la papelera de C: sola (no la de D:, donde el 10-11 quedaron los 462
  archivos que mandó Freebuff, entre ellos `SOPORTES.zip`) y el actualizador de
  Freebuff. Falta la salida.

**La causa, arreglada en el código.** La batería de prueba de la IA solo borraba
su copia de la base cuando la corrida terminaba completa. Si se cortaba, la
copia quedaba para seguir donde iba. Pero el aviso de «copias que ya no se
pueden seguir» solo miraba las corridas del mismo día, así que las del 12-11
nadie las vio. Es la tercera vez (07-10, 20-10 y 13-11). Ahora, al arrancar, la
batería borra sola las copias de corridas cortadas con otro código, de
cualquier día. Esas ya no se pueden seguir, y lo que alcanzaron a correr sigue
en su carpeta, con su Excel. Si hay otra batería corriendo, o no se sabe el
código del motor, solo avisa, como antes. La copia que el mismo código todavía
puede seguir no se toca.

#### PENDIENTE

- **Yesid:** pegar la línea «Liberado: …» del segundo comando.
- Si C: vuelve a bajar de 10 GB, siguen las decisiones del 10-11, que son de
  Yesid: desinstalar Copilot, pasar a D: o borrar lo que el motor no usa
  (`.cache\puppeteer`, `football-predictor`, `.rustup`, `C:\dev`), quitar
  `C:\SamFwTool`, y el DISM con administrador (WinSxS pesa 18 GB). La caché de
  Chrome, no: lo dijo hoy.
- `AppData\Local\Programs` (4,35 GB) y `Packages` (4,06 GB) no se han desglosado.

#### LO QUE SIGUE

Cuando corra la próxima batería, el comienzo de la pantalla dirá si borró
copias viejas («Se borraron N copia(s) de la base…»). Si hubo, es la prueba en
el PC de que el arreglo funciona.

#### CHANGELOG

- `tools/probar_ia.py`: `copias_que_ya_no_se_siguen(base, codigo, actual)` mira
  las corridas de cualquier día (antes solo las del día; ya no recibe el nombre
  de la corrida); `hay_otra_bateria_corriendo` (candado renovado hace menos de
  15 minutos, `CANDADO_VIGENTE`, el mismo plazo del autodespliegue);
  `borrar_las_que_ya_no_se_siguen` (la copia con su -wal y su -shm; lo que
  Windows no deja borrar se dice con la ruta). Al arrancar las borra, salvo que
  haya otra batería corriendo o no se sepa el código: entonces solo avisa. La
  cabecera del programa lo cuenta.
- `tests/test_tools/test_probar_ia.py`: la prueba del aviso se partió en seis
  (todas las corridas, el borrado al arrancar, otra batería corriendo, sin
  código, el candado viejo y el archivo que Windows no deja borrar).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-11, con la decisión del 13-11 sobre
  Chrome y el borrado de las copias (lo aplicó Claude).
