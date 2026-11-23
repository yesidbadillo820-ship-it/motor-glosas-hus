### Bloque 4 del encargo: medir la bandeja y después mover (23-11) (Claude Code)

Es el bloque 4 del «Encargo para Claude Code · Motor de Glosas · 23-11-2026».
Su objetivo: dejar números del costo de la bandeja y bajar el tiempo con un cambio
medible, no con una corazonada. Va en la rama `opencode/motor-bandeja-rapida`,
que sale de `motor-glosas` 812d1ca7, ya con los bloques 0, 1 y 2.

**Medido solo con datos inventados.** No hay permiso para correr el guion sobre
la copia con datos reales (encargo, sección 13). Por eso:
- son 8.000 glosas inventadas, cerca de las 7.909 de verdad;
- se midieron en la nube: una máquina virtual con 4 núcleos (Intel Xeon a
  2,10 GHz), el 23-11-2026 entre las 18:56 y las 19:05 UTC;
- sirven para comparar antes y después en el mismo equipo y con la misma base,
  no como el tiempo del PC.

El guion (`medir_bandeja.py`) no se subió, como pide el encargo. Quedó en la
carpeta de trabajo de la sesión. Puede medir también una COPIA de la base real,
si Yesid lo autoriza.

**T4.1 · El «antes».** Cada consulta se pidió una vez en frío y después cinco
veces, contra el motor de verdad (la misma aplicación, en el mismo proceso). Se
anotó la mediana, y se hicieron dos rondas intercaladas (antes, índice, caché, y
otra vez), para que el equipo no favorezca a ninguno.

| Consulta | Antes | Solo el índice | Índice y caché |
|---|---|---|---|
| Resumen | 224 / 206 ms | 259 / 219 ms | **8 / 9 ms** |
| Lista, página 1 | 30 / 29 ms | 29 / 26 ms | 25 / 29 ms |
| Lista con «HUS» | 32 / 34 ms | 28 / 24 ms | 30 / 30 ms |
| Lista, página 20 | 33 / 30 ms | 24 / 27 ms | 24 / 38 ms |

Con la caché, solo la primera vez cuenta todo: en frío, entre 600 y 700 ms, igual
que antes. El EXPLAIN de la lista, antes, decía lo que esperaba el encargo:
`SCAN historial` y `USE TEMP B-TREE FOR ORDER BY`. O sea, ordenaba toda la tabla
en cada página.

**T4.2 · El índice del orden (hecho, adaptado).**
- El índice que traía el encargo, (fecha base, id DESC), **no lo usaba la base**:
  el orden de la lista empieza por «tiene fecha o no». Se comprobó con el mismo
  EXPLAIN: seguía diciendo `USE TEMP B-TREE`.
- `ix_glosa_orden_bandeja` lleva las tres partes del orden: (fecha base vacía),
  fecha base, id DESC. Va en el modelo y en el arranque, con el mismo nombre.
- Ahora el plan dice `SCAN historial USING INDEX ix_glosa_orden_bandeja`.

La consulta de la lista sola, sobre la misma base, 50 veces cada una (mediana,
dos rondas):

| Consulta | Sin índice | Con índice |
|---|---|---|
| Abiertas, página 1 | 6,5 / 4,4 ms | 0,18 / 0,18 ms |
| Abiertas, página 20 | 11,1 / 7,8 ms | 1,4 / 1,5 ms |
| Todas, página 1 | 3,2 / 3,5 ms | 0,17 / 0,22 ms |
| Todas, página 100 | 13,9 / 20,8 ms | 2,9 / 3,3 ms |

La consulta baja entre 5 y 35 veces. En la petición completa (unos 28 ms) la
ganancia es de pocos milisegundos y se pierde entre el ruido, porque con 8.000
glosas el orden pesaba poco frente al resto. Esa parte crece con la tabla. Por
eso el índice se deja: el encargo pide revertir si el tiempo no baja, y el de la
consulta sí baja, medido.

**T4.3 · La caché del resumen (hecha, con dos cambios al encargo).**
- **La llave lleva quién pregunta.** El encargo la pedía por (alcance,
  entidad), pero el gestor ve lo suyo aun en «Todas»: con esa llave le saldrían
  las cifras de otro. Lleva también la base.
- **Se borra sola con cualquier cambio a una glosa.** Lo hacen los oyentes de
  la sesión, en vez de llamarla a mano en tres sitios: así no se escapa ningún
  camino (responder, radicar, calificar, borrar, reasignar, subir glosas nuevas,
  los cambios en lote). Al confirmarse el cambio, la cifra cambia de inmediato.
- Lo que se cuenta mientras se confirma un cambio no se guarda.
- **Con varios procesos, cada uno tiene su copia**, y el cambio que haga uno, el
  otro lo ve a los 30 segundos. En el PC el motor corre en un solo proceso
  (`servidor_motor_local.cmd`), y nada escribe las glosas por fuera del motor:
  se buscó.
- El resumen bajó de unos 210 ms a 8 ms por petición, salvo la primera.

**T4.4 · Paginación por llave: no se justifica hoy.** Con el índice, la página
100 tarda 3 ms y la 1, 0,2 ms. La búsqueda por LIKE no se tocó.

**Qué se probó:**
- `test_indices_historial.py`: 10 pruebas, todas pasan. 4 son nuevas:
  - la lista usa el índice y no ordena toda la tabla;
  - sin el índice, sí la ordenaba;
  - el arranque lo crea en una base que ya existe;
  - el del arranque y el del modelo son el mismo.
- `test_el_resumen_de_la_bandeja_se_guarda.py`: 11 pruebas nuevas, todas pasan.
  Cubren:
  - veinte pedidos seguidos cuentan una vez;
  - los cambios se ven de inmediato: uno suelto, en lote, una glosa nueva y una
    borrada;
  - lo que se deshace no cambia nada;
  - cada usuario y cada base tienen sus cifras;
  - a los 30 s vuelve a contar;
  - lo contado durante un cambio no se guarda.
- Todas las que usan el resumen o la bandeja, con la caché puesta: 600 pruebas,
  todas pasan. Entre ellas van las del navegador, que levantan el motor de
  verdad.
- Sobre la rama ya montada en el bloque 2: pasan 149, entre ellas las del índice
  con el orden nuevo de `_orden_de_la_bandeja()`.

#### PENDIENTE
- **Medir con la base real**, si Yesid lo autoriza: el guion corre sobre una
  COPIA, sin escribir nada y sin abrir datos de pacientes. Sin ese permiso, todo
  lo de arriba es con datos inventados.
- Con varios procesos, cada uno tendría su copia de la caché, con 30 s de atraso
  como mucho. Hoy el PC corre uno solo.

#### LO QUE SIGUE
- El cierre del encargo (bloque 5) y el reporte final.

#### CHANGELOG
- `app/models/db.py`: `Index("ix_glosa_orden_bandeja", …)` en
  `GlosaRecord.__table_args__`.
- `app/main.py`: `SQL_INDICE_ORDEN_BANDEJA` y su bloque en el arranque, junto al
  de `ix_historial_factura_norm`.
- `app/services/bandeja_glosas.py`:
  - `resumen()` guarda 30 s;
  - `_resumen_sin_cache()` es el de antes, sin cambios;
  - `olvidar_resumen()`;
  - los oyentes `after_flush`, `do_orm_execute`, `after_commit` y
    `after_rollback` de la sesión.
- `tests/conftest.py`: cada prueba empieza sin cifras guardadas.
- Pruebas: `tests/test_core/test_indices_historial.py` (4 nuevas) y
  `tests/test_services/test_el_resumen_de_la_bandeja_se_guarda.py` (nueva).
