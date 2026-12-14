### La prueba de la papelera que caducó el 12-12 (14-12)

**Qué pasó.** El verificador del 14-12 salió ROJO por una sola prueba, que no
tenía que ver con lo que se estaba haciendo:
`tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py::TestLaLista::test_trae_por_que_cuando_y_quien`.
La prueba borra una glosa, le pone como fecha de borrado el 12-11-2026 y pide
la lista de la papelera. La papelera solo muestra lo borrado en los últimos 30
días (`DIAS_PARA_RESTAURAR`, en `app/services/papelera.py`), así que desde el
12-12-2026 la lista salía vacía. Fallaba también sola, y fallaba igual en la
rama principal: era la fecha, no el código.

**El arreglo** (solo en la prueba; la papelera no se tocó). La prueba fija el
reloj de la papelera en el 20-11-2026, ocho días después del borrado. Todo lo
demás que revisa sigue igual: el motivo, la hora de Bogotá («12/11/2026
13:05:09»), quién la borró, el estado, la factura y el valor.

**Comprobado.** Antes: 1 falló y 59 pasaron en ese archivo. Después: 60
pasaron. Ninguna otra prueba pone a mano una fecha de borrado en la papelera.

#### PENDIENTE

Nada de este frente.

#### LO QUE SIGUE

Nada de este frente.

#### CHANGELOG

- `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py`: en
  `test_trae_por_que_cuando_y_quien`, `monkeypatch` de `papelera.ahora_utc` al
  20-11-2026 15:00 UTC.
