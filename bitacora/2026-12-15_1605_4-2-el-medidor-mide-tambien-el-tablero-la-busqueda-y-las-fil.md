### 4.2: el medidor mide también el tablero, la búsqueda y las filas (15-12)

**15-12-2026.** La 4.2 de la auditoría de Yesid pide «medir con datos reales: filas, tiempos
de bandeja, dashboard y búsqueda». El medidor (`tools/medir_bandeja.py`) solo medía la
bandeja. Desde hoy, en la misma corrida y sobre la misma copia de la base, mide también:

- **El tablero:** Inicio de la página nueva («Las cifras del mes»), el tablero en vivo y el
  historial de la página vieja (200 glosas).
- **La búsqueda:** la caja de búsqueda de la bandeja, sobre todas las glosas, también las
  cerradas.
- **Las filas:** cuántas hay en cada tabla de la base. Solo el número, nunca lo que hay
  adentro.

Si una de esas pantallas contesta con error, se anota y se sigue con las demás. Con estos
números se aplica la regla de SQLite o PostgreSQL que quedó en G-75: se pasa a PostgreSQL si
la bandeja, el tablero o la búsqueda tardan más de 2 segundos, o si el registro dice
«database is locked».

Rama `opencode/medir-4-2-tablero-y-busqueda`, sobre `motor-glosas` 3243a2664. No toca el
motor: solo la herramienta, su prueba y la guía de la auditoría (sección 3d).

Probado con 300 glosas inventadas: imprime las cuatro consultas nuevas y las 65 tablas
con sus filas. La prueba nueva falla con el medidor de antes («KeyError:
'tablero_y_busqueda'»). **Batería VERDE** (`bash scripts/verificar.sh` en fc7a81f8a): 40.606
pruebas pasan y 110 se saltan, en 35 min 2 s. El juego dorado pasa 347 de 347, y la
cobertura de `glosa_service.py` quedó en 88,62 %.

#### PENDIENTE

- Correrlo en el PC, con la copia de la base real. Se corre en la misma visita que F14,
  como quedó en G-75. Sesión normal, sin administrador y sin bots corriendo:

  ```
  cd C:\motor-glosas\repo
  py tools\medir_bandeja.py --copiar-de "C:\motor-glosas\repo\data\motorglosas.db" --carpeta "D:\USUARIO CARTERA\Documents\medicion_bandeja"
  ```

  Hace la copia él mismo, abre la base viva solo para leer y borra la copia al final. Deja
  `medicion_bandeja_<fecha>.json` en esa carpeta: ese archivo se sube al chat.
- Fusionar el PR de esta rama (lo fusiona Yesid).

#### LO QUE SIGUE

- Con el archivo de la medición, aplicar la regla de G-75 (SQLite o PostgreSQL) y anotarlo
  en P-311 y en `PROYECTO.md` (Fase 4).

#### CHANGELOG

- `tools/medir_bandeja.py`: `TABLERO_Y_BUSQUEDA` (cuatro consultas que se miden sin parar
  la corrida si una falla), `contar_filas` y lo que se imprime de las dos cosas.
- `tests/test_tools/test_medir_bandeja.py`: `test_mide_tambien_el_tablero_la_busqueda_y_las_filas`.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3d: lo que ya mide el medidor.
