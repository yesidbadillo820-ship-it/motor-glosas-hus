### La prueba de la papelera que caducó el 12-12 (14-12)

**Qué pasó.** El verificador del 14-12 salió ROJO por una sola prueba, que no
tenía que ver con lo que se estaba haciendo:
`tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py::TestLaLista::test_trae_por_que_cuando_y_quien`.
La prueba borra una glosa, le pone como fecha de borrado el 12-11-2026 y pide
la lista de la papelera. La papelera solo muestra lo borrado en los últimos 30
días (`DIAS_PARA_RESTAURAR`, en `app/services/papelera.py`), así que desde el
12-12-2026 la lista salía vacía. Fallaba también sola, y fallaba igual en la
rama principal: era la fecha, no el código.

**El arreglo de este chat** (solo en la prueba; la papelera no se tocó). La
prueba fijaba el reloj de la papelera en el 20-11-2026, ocho días después del
borrado. Antes: 1 falló y 59 pasaron en ese archivo. Después: 60 pasaron.

**El que quedó es el del #1525.** El mismo 14-12, el #1525 («Pruebas que se
vencen solas») arregló la misma prueba, y entró primero a `motor-glosas`. Ese
arreglo también fija el reloj, y además pone la fecha del borrado en «ayer» y
no en un día fijo. Al traer `motor-glosas` al día, los dos arreglos chocaron en
los mismos renglones, y quedó el del #1525 tal cual. Este PR ya no cambia ese
archivo.

#### PENDIENTE

Nada de este frente.

#### LO QUE SIGUE

Nada de este frente.

#### CHANGELOG

- `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py`: quedó igual a
  `motor-glosas`, con el arreglo del #1525. El de este chat (un `monkeypatch`
  de `papelera.ahora_utc` al 20-11-2026) quedó en el commit `4bd99d86` y no
  llega a la rama principal.
