### La prueba inestable de la entrada única (09-11)

**Qué pasó.** El 09-11 la batería completa (`bash scripts/verificar.sh`) salió
ROJO por una sola prueba,
`test_el_mismo_archivo_otra_vez_se_reconoce_y_no_duplica_el_buzon`:
- falló en una corrida y pasó en la anterior, con el mismo código;
- sola pasaba siempre.

Así que el gate podía salir ROJO sin que el motor tuviera nada malo. Yesid
pidió arreglarla: «Haz esta tarea aquí».

**La causa.** No estaba en el motor sino en la prueba.
- El motor reconoce un archivo repetido por su huella (SHA-256), y eso está
  bien: el mismo archivo subido dos veces da la misma huella.
- Pero la prueba no subía dos veces el mismo archivo. Armaba el Excel de nuevo
  en cada subida, y openpyxl le graba adentro la hora en que se guarda
  (`docProps/core.xml`).
- Cuando las dos subidas caían en segundos distintos, salía otro archivo con
  otra huella, y la prueba fallaba. Con la máquina cargada, como en la batería
  en paralelo, pasaba más.

**Cómo se comprobó.**
- Dos libros armados en el mismo segundo salen idénticos. Uno armado un segundo
  después cambia solo en `docProps/core.xml`.
- Se obligó a que las dos subidas cayeran en segundos distintos. Así la prueba
  vieja falla siempre y la nueva pasa.
- Después del arreglo, las 25 pruebas de la entrada única pasaron 5 veces
  seguidas en paralelo.
- Se buscaron otras pruebas con la misma trampa. La de la pre-auditoría que
  re-sube un archivo compara filas, no bytes, así que no la tiene.

#### PENDIENTE

- Nada de esta prueba. Queda correr la batería completa en VERDE antes del PR
  de la sesión.

#### LO QUE SIGUE

- Si otra prueba compara la huella de un Excel armado con openpyxl, tiene que
  usar los mismos bytes, nunca armarlo dos veces.

#### CHANGELOG

- `tests/test_api/test_entrada_unica_api.py`: la prueba arma el libro una vez y
  sube esos mismos bytes las dos veces. El motor no cambió.
