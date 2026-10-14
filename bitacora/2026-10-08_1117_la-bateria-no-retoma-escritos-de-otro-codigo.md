### La batería de la IA ya no retoma escritos de otro código (08-10)

**Qué pasó:**
- Yesid mandó un segundo `BATERIA_IA_20261008_b2.xlsx`, armado a las 10:26,
  para medir el D7 (#928).
- **No era una corrida nueva.** Se comprobó comparando los dos Excel:
  - los 78 escritos son idénticos a los de las 9:01;
  - tienen los mismos números GL (4971 en adelante) y los mismos segundos;
  - el Excel dice «0 min»;
  - la columna nueva «Antes de radicar, complete» sale vacía en todos.
- **La causa:** la batería sigue la corrida del día donde quedó.
  - A las 9:01 ya se habían hecho los 78, así que no corrió nada.
  - Solo volvió a armar el Excel, con el formato nuevo.
  - Nada en el Excel decía qué código había escrito esos escritos. Medir el
    D7 con ese Excel habría sido medir el código de antes del #923.
- Aunque hubiera corrido, a las 10:26 el PC muy probablemente todavía no
  tenía el #928: se fusionó a las 10:25 y el autodespliegue pasa cada 5
  minutos. No está comprobado: hace falta el registro del PC.

**Lo que cambió en la batería (`tools/probar_ia.py`):**
- **Cada análisis guarda el código del motor que lo escribió:** el commit y,
  si había cambios sin commitear, su huella.
- **Solo se retoma lo que escribió el mismo código.**
  - Si la corrida del día ya tiene escritos de otro código, la nueva va
    aparte, en una carpeta con el commit en el nombre (por ejemplo
    `20261008_b2_a9587347`).
  - La de antes no se toca.
- **Si el autodespliegue baja otro código en plena corrida, la batería para.**
  - Lo comprueba después de cada análisis.
  - Ese análisis no se guarda, y la consola dice que se vuelva a correr; la
    corrida nueva irá aparte.
  - Hacía falta porque el autodespliegue hace `git reset` sobre el mismo
    repositorio mientras la batería corre, y el motor carga muchos módulos
    solo cuando los usa.
- **Si git no contesta y no se sabe qué código corre, no se retoma nada:**
  todo se corre de nuevo, aparte. Antes, «sin código» contaba como «el mismo
  código» que las filas viejas sin código.
- **El Excel dice con qué código se corrió** y cuántos análisis ya estaban
  hechos.
- **Si lo pedido ya estaba hecho con el mismo código:**
  - la consola lo dice («OJO: … no se corrió nada nuevo») y explica cómo
    repetirlo (`--corrida <otro nombre>`);
  - no copia la base del motor (0,37 GB) para nada.
- **`--nueva` solo borra lo de la corrida que se va a usar,** nunca la de otro
  código.
- **Avisa de todas las copias de la base que ya no se pueden seguir:** las de
  corridas que quedaron a medias con un código que ya no está.
- **En Windows, el sello lee lo que dice git como UTF-8.**
  - Con la página de códigos de Windows, una «Í» en cambios sin commitear
    dejaba el sello vacío, sin avisar.
  - Se arregló también en `medir_bateria_sin_ia.py`.
- **Los `.cmd` no se tocaron, a propósito.** Windows los lee por posición
  mientras corren. Si el autodespliegue les cambiara el largo a mitad de una
  corrida, al terminar leerían basura.

**Revisión en contra:**
- 3 revisores (lógica, Windows y pruebas o textos) y un verificador por
  hallazgo.
- De 19 hallazgos, se confirmaron 14. Varios estaban repetidos.
- Se arreglaron:
  - `--nueva` borraba la corrida del código viejo;
  - el sello vacío;
  - el cambio de código en plena corrida;
  - el «OJO» falso después de un Ctrl+C;
  - el Excel al cortar con `--casos`;
  - las copias olvidadas;
  - una prueba que pasaba por casualidad;
  - dos textos imprecisos («anterior al 08-10» y la concordancia de
    «Retomada»).
- Quedaron sin tocar, porque los verificadores los tumbaron:
  - el largo del commit abreviado;
  - `--casos` sobre una corrida a medias, que ya pasaba antes del cambio.

**Lo que esto dice de la batería de las 9:01 (supuesto, sin comprobar):**
- El autodespliegue aplicó el #923 a las 9:29, con esa batería corriendo.
- Los análisis que corrieron después pudieron cargar pedazos del código
  nuevo. El análisis de esa batería (73 de 78 NO LISTO) se sigue tomando
  como del código viejo, pero puede estar mezclado.

**Comprobado:**
- 15 pruebas nuevas en `tests/test_tools/test_probar_ia.py`:
  - las 9 de la primera entrega fallan con la herramienta de antes;
  - las 6 de la revisión, y las 2 que se pusieron al día, fallan con la
    primera entrega;
  - la de Windows falla si se quita la lectura en UTF-8.
- El caso real se simuló con los 78 escritos de las 9:01 y una IA falsa, en
  una segunda corrida:
  - la corrida nueva se fue a su propia carpeta y corrió los 78;
  - el diario de las 9:01 quedó igual, byte a byte;
  - la consola dijo por qué.
- El control completo dio VERDE.

#### PENDIENTE

- **Yesid:** correr la batería con el #928 en el PC, en sesión normal.
  1. `cd C:\motor-glosas\repo`.
  2. `git log -1 --format=%h`: tiene que dar `a9587347` o uno más nuevo.
  3. `.\tools\PROBAR_IA_NUEVA.cmd --corrida 20261008_d7`.
  4. Mandar el Excel, que queda en `data\pruebas_ia\20261008_d7_b2\`.
- Con este cambio fusionado, ya no hace falta el `--corrida`: si el código
  cambió, la corrida va aparte sola.
- Fusionar este cambio no estorba una batería que esté corriendo: Python ya
  tiene cargada la herramienta y los `.cmd` no cambian.

#### LO QUE SIGUE

- Con el Excel del D7, contar:
  - los NO LISTO;
  - los escritos con citas inventadas (eran 26 de 78);
  - lo que sale como «antes de radicar, complete».

#### CHANGELOG

- `tools/probar_ia.py`:
  - nuevos: `sello_del_codigo`, `etiqueta_del_codigo`, `elegir_corrida`,
    `copias_que_ya_no_se_siguen` y `filas_de`;
  - `leer_hechas(…, codigo)`: un sello vacío no retoma nada;
  - `correr(…, codigo=, sello_actual=)` guarda el campo `codigo` en cada fila
    y para si el código cambia;
  - en `main`:
    - la carpeta aparte;
    - `--nueva` después de elegir la carpeta;
    - las líneas «Código del motor» y «Retomada»;
    - el «OJO» solo si ya estaba hecho;
    - sin copia de la base cuando no queda nada por correr.
- `tools/medir_bateria_sin_ia.py`: `_commit` lee git en UTF-8.
- `docs/BATERIA_PRUEBA_IA.md` y el generador: la viñeta «Volver a correrla».
- `tests/test_tools/test_probar_ia.py`: 15 pruebas nuevas y 2 al día.
