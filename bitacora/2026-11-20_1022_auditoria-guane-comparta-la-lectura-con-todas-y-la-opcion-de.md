### Auditoría Guane / Comparta: la lectura con --todas y la opción --demas (20-11)

**Lo que corrió Yesid en el PC:**
- **A las 09:55, la lectura con `--todas`.** Pasó por el OCR 1.617 páginas de los PDF de
  las facturas sin la 8.1, en 12:03 con 4 procesos (0,45 segundos por página). El cálculo
  de la nota de las 09:32 era de 20 a 30 minutos. Las cifras de la 8.1 no cambiaron: son las
  de la versión 4.
- **A las 10:05, otra vez la búsqueda de las 609.** Con el texto nuevo apareció una
  pendiente más, con $371.950 en juego. Su número sale en una página de factura de otro
  documento, con la palabra «factura» al lado.

| Las 609 | A las 09:08 | A las 10:05 | En juego a las 10:05 |
|---|---:|---:|---:|
| Solo salen en listas | 602 | 601 | $224.131.482 |
| Hay algo con su número: abrir y revisar | 4 | 5 | $483.350 |
| Su PDF está en la descarga del recurso | 2 | 2 | $1.938.250 |
| Un nombre parecido | 1 | 1 | $3.400 |

Con alguna pista quedan 8 facturas y $2.425.000: el 1,1 % de lo que está en juego en las
609. Las páginas con texto pasaron de 11.983 a 13.600. Las sin texto bajaron de 3.551 a 1.934,
en 197 documentos.

**Lo que no cuadró: el resumen de la lectura no decía qué leyó.** Con `--todas`, el resumen
solo hablaba de las 1.741 con la 8.1, que ya estaban leídas. Solo había un rastro de las
facturas sin la 8.1: la línea «en esta corrida: 1.617 páginas con OCR». Quedaba debajo de las
páginas de la 8.1, como si fueran de ellas. Si algún PDF de esas facturas fallaba, tampoco
lo decía.

**El arreglo: `leer_soportes.py`, versión 2026-11-20.**
- **El resumen dice aparte lo de ESTA CORRIDA:** cuántos PDF leyó de las facturas con la
  8.1, de las demás (`--todas`) y de los demás PDF (`--demas`), y cuántas páginas pasaron por
  el OCR. Si no quedaba nada por leer, lo dice.
- **Con `--todas`, el resumen trae las facturas sin la 8.1:** cuántas tienen PDF, cuántos
  PDF se leyeron, los problemas, las páginas y el tipo de su PDF.
- **`--demas` es nuevo.** Lee los demás PDF escaneados, los que no son el PDF de ninguna
  factura reclamada (listados, expediente, anexos), para que la búsqueda de las pendientes
  busque también en su texto. Son las unas 1.039 páginas que quedan sin texto fuera de la
  8.1. La cuenta es de Claude: las 1.934 menos las 895 de la 8.1, que ya pasaron por el OCR
  sin texto.

**Cómo se probó:**
- 6 pruebas nuevas con carpetas inventadas. Una repite lo del PC: primero la 8.1 y después
  `--todas`. Otra comprueba que, con `--demas`, la búsqueda de las pendientes encuentra un
  número que solo está en un listado escaneado.
- Se dañó el código a propósito en 12 partes, y las pruebas lo atraparon las 12 veces. La
  primera tanda atrapó 11. La que faltaba (contar con texto una página en blanco) se cubrió
  con una hoja en blanco en el listado de la prueba.
- `tools/LEER_SOPORTES_AUDITORIA.cmd` no se tocó: pasa las opciones tal cual, y no se cambia
  un `.cmd` que puede estar corriendo.

#### PENDIENTE

- **Yesid**, en sesión normal, sin administrador:
  - fusionar el PR;
  - correr `autodeploy_motor_local.cmd YA`;
  - correr la lectura con `--todas --demas` (unos 8 minutos);
  - correr otra vez `BUSCAR_PENDIENTES_AUDITORIA.cmd`;
  - subir los dos resúmenes.
- **Yesid:** abrir las 8 con pista en las hojas `Por_el_nombre`, `En_el_texto` y `Parecidos`
  del último Excel de la búsqueda.
- Lo de la nota de las 09:32: el archivo de la Clínica, la búsqueda por paciente, el informe
  ejecutivo actualizado y el CD (P-230).

#### LO QUE SIGUE

Los resúmenes de la lectura con `--demas` y de la búsqueda. Con ellos queda leído todo lo
escaneado de los tres orígenes, menos las hojas en blanco.

#### CHANGELOG

- `tools/auditoria_documental/leer_soportes.py` (versión 2026-11-20):
  - `otros_escaneados` (nuevo) y la opción `--demas`;
  - `_seccion_de_esta_corrida`, `_seccion_de_las_demas` y `_seccion_de_los_otros` (nuevas);
  - en `armar_resumen`, las líneas de la corrida salen del bloque de la 8.1;
  - en `main`, los PDF de la corrida se cuentan por grupo, y los de `--demas` entran en
    `todos`.
- `tests/test_tools/test_leer_soportes_auditoria.py`: 6 pruebas nuevas, en la sección 8.
- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - el estado de las etapas 4 y 5;
  - la versión 2026-11-20 en la etapa 5;
  - la sección «Lo que mostró la lectura con `--todas` y la búsqueda de las 10:05 (20-11)».
