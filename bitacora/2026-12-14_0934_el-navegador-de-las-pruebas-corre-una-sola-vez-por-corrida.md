### El navegador de las pruebas corre una sola vez por corrida (14-12)

**Qué se pidió.** Yesid: «Haz esta tarea aquí: “Correr una sola vez el navegador
de las pruebas de recarga”». Es la tarea que quedó propuesta el 10-12, después
de que el verificador saliera ROJO dos veces por las pruebas del navegador: una
vez por «Target crashed» (Chromium sin memoria) y otra por una carrera de
tiempos con la máquina cargada.

**Qué pasaba.** El verificador reparte la batería entre 4 trabajadores
(`-n auto`). Las pruebas del navegador hacen lo pesado en una fixture «de
módulo»: arrancan un motor de verdad y corren un guion de Playwright en
Chromium, y después varias pruebas leen lo que salió. Con la batería
repartida, esa fixture se arma una vez **por trabajador**. Si las pruebas de un
módulo caen en cuatro trabajadores, el motor y el Chromium arrancan cuatro
veces, al mismo tiempo, para sacar lo mismo. Pasa sobre todo al final de la
batería, cuando los trabajadores que terminaron se reparten lo que les falta a
los otros.

**Lo que se midió**, en el mismo contenedor y el mismo día. La memoria es la
que estaba en uso en todo el equipo, de 16 GB. Las horas son las del
contenedor (UTC).

| | Antes del arreglo | Con el arreglo |
|---|---|---|
| Verificador | ROJO, solo por la prueba de la papelera (otra nota de hoy) | **VERDE** |
| Pruebas | 40.319 pasaron, 1 falló, 259 saltadas | 40.333 pasaron (13 más: las del arreglo), ninguna falló, 259 saltadas |
| Tiempo de la batería | 19 min 54 s | 18 min 45 s |
| Veces que corrió `trabajo.js` (todos los escenarios de la recarga) | **4**, en los 4 trabajadores; tres en el mismo medio minuto (14:05:47, 14:06:06 y 14:06:11) | **1** |
| Veces que corrió `bandeja_navegable.js` | 2 | 1 |
| Las demás fixtures que llevan el arreglo | 1 cada una | 1 cada una |
| Lo más que hubo a la vez en la cola | 4 motores, 4 `node` y 26 procesos de Chromium | 2 motores, 4 `node` y 25 procesos de Chromium, pero ya de navegadores distintos que coinciden: la recarga, el FUR y las fotos de la entrada |
| Pico de memoria en uso | 14.293 MB (14:06:14, con los 4 `trabajo.js`) | 13.939 MB (14:32:04) |
| Tiempo con más de 13.000 MB en uso | unos 6 minutos (356 s) | unos 3 minutos y medio (214 s) |
| Procesos que el sistema mató por memoria | 0. El contenedor sí llegó a su tope de memoria | 0. También llegó a su tope |

**Lo que no se pudo comprobar hoy.** Ni antes ni después el sistema mató
procesos por falta de memoria; el 10-12 sí lo hizo, en 5 de 6 corridas. Que
el arreglo evite esas muertes es lo más probable, porque saca de la cola tres
navegadores pesados con sus motores, pero hoy no se repitieron, así que no se
pudo ver. La memoria sigue cerca del tope al final de la batería: la mayor
parte la usan los propios trabajadores de las pruebas, no los navegadores.

El mismo módulo solo (la bandeja navegable, 12 pruebas) con 4 trabajadores:

- con el código de antes: 4 `bandeja_navegable.js`, escritos en el mismo
  segundo; 12 pasaron, en 11,4 s;
- con el arreglo: 1. Las 12 pruebas cayeron en los 4 trabajadores, y tres de
  ellos leyeron lo que dejó el cuarto; 12 pasaron, en 7,9 s.

**El arreglo** (solo en las pruebas; el motor y las páginas no se tocaron):

- **El decorador.** `tests/test_frontend/una_vez_por_corrida.py` (nuevo) trae
  `@una_vez_por_corrida`, que se pone debajo de `@pytest.fixture`.
- **Un solo trabajador corre el navegador.** El primero que pide el resultado
  toma un candado de archivo en la carpeta temporal de la corrida, corre el
  navegador y deja lo que salió en un JSON. Los demás esperan y leen ese JSON,
  sin arrancar ni motor ni navegador.
- **Si algo sale mal.** Si el que corrió se saltó la prueba o falló, los demás
  se saltan o fallan con el mismo motivo y dicen en qué trabajador pasó. Si el
  trabajador se muere a la mitad, el sistema suelta el candado y el siguiente
  corre el navegador.
- **El candado.** El paquete `filelock` no está instalado, así que se hizo con
  lo que trae Python: `fcntl` en Linux y `msvcrt` en Windows, para
  `VERIFICAR.cmd`.
- **Dónde se puso.** Lo llevan 22 fixtures de 21 módulos: una línea más y el
  import en cada uno. No cambió nada de lo que prueban.
- **Cuatro se quedan como estaban**, porque sus pruebas revisan lo que el
  navegador dejó en el motor o en el buzón de ese trabajador: el correo de
  varias facturas, el motor que envía el correo, marcar radicada por correo y
  preparar paquete. Están en una lista, con el porqué de cada una.
- **Una guarda nueva.** `test_las_fixtures_del_navegador_corren_una_vez_por_corrida`
  falla si un módulo nuevo del navegador no lleva el decorador ni está en esa
  lista, y el mensaje dice qué hacer.
- **Comprobado que no choca.** Se revisó que el cambio se fusione sin choques
  con la rama `opencode/el-ci-instala-el-navegador`, que toca los mismos
  módulos.

#### PENDIENTE

- Las otras pruebas del navegador tienen su propio arranque, sin
  `_guion_en_el_navegador`, y no llevan el arreglo. Son, entre otras, los
  temas de Halloween y de Navidad, Dany en 3D, el liquidador, la landing y las
  fotos de la entrada. En los dos verificadores de hoy, cada guion de esos
  corrió una sola vez: los que se repiten son de pruebas distintas (uno por
  prueba). Por eso no se tocaron.
- Las cuatro que se quedan en su trabajador siguen corriendo una vez por cada
  trabajador que reciba sus pruebas. Hoy cayeron en uno solo.

#### LO QUE SIGUE

Entra con el PR; no le pide nada a Yesid. Si un verificador vuelve a salir
ROJO por «Target crashed», el siguiente paso es contar qué navegadores
coincidían en ese minuto, con el mismo método de esta nota: los guiones de
la carpeta temporal de la corrida, con su hora, y la memoria cada 2 segundos.

#### CHANGELOG

- `tests/test_frontend/una_vez_por_corrida.py` (nuevo): el candado, el JSON
  compartido y el decorador.
- `tests/test_frontend/test_una_vez_por_corrida.py` (nuevo, 13 pruebas):
  - cuatro trabajadores a la vez, y el navegador corre una vez;
  - se salta, falla y el trabajador muere a la mitad (SIGKILL);
  - lo que no cabe en un JSON;
  - la fixture decorada solo pide `request`;
  - la guarda, y que su lista no esté vieja.
- 21 módulos de `tests/test_frontend/` llevan `@una_vez_por_corrida`: en
  `test_la_pagina_se_recarga_sola.py`, las dos fixtures, `en_el_navegador` y
  `trabajo_en_el_navegador`.
- Las pruebas nuevas se comprobaron dañando el arreglo a propósito, una cosa
  a la vez:
  - sin el candado, falla 1;
  - sin reusar lo guardado, fallan 5;
  - si la fixture copia `__wrapped__` (como hace `functools.wraps`), falla 1
    y da 1 error;
  - si sin xdist no pasa por el JSON, falla 1.

  El archivo quedó idéntico después de cada prueba.
- Después de traer `motor-glosas` al día (con el #1523 y el #1525), el
  verificador completo salió **VERDE**: 40.475 pruebas pasaron y 259 se
  saltaron, en 21 min 46 s. `trabajo.js`, `recarga.js` y
  `bandeja_navegable.js` corrieron una vez cada uno.
