### La ficha de una glosa ya no se cae si la glosa importada trae «radicado» (29-10)

**Por qué.** Salió al armar el plan de la página nueva: el plan revisa qué datos de la glosa ya entrega el motor. Yesid, 29-10-2026: «Haz esta tarea aquí».

**El defecto.**
- La ruta que abre una glosa (`GET /glosas/{id}`) declaraba el campo `radicado_info` como un diccionario.
- La base lo guarda como texto, y la importación de recepción escribe ahí la columna RADICADO de la hoja.
- Con cualquier texto en ese campo, la respuesta no pasaba la validación y el motor contestaba error 500 (`ResponseValidationError`).
- Esa ruta es la que usan «Responder» en Mis glosas y la vista dividida: una glosa así no se podía abrir.

**El arreglo.** El campo pasa a ser texto, en un renglón (`app/models/schemas.py`, `GlosaExpedienteOut`). No se cambia nada más:
- en la pantalla, nadie lee ese campo como objeto (se buscó en `static/`);
- en el resto del motor, todos lo tratan como texto.

**Comprobado:**
- La prueba nueva `tests/test_api/test_la_ficha_de_la_glosa_con_radicado.py` falló primero con el 500, en las dos glosas con texto y en el contrato. Ahora pasa, junto con la glosa sin radicado.
- Las pruebas del contrato de la ficha siguen en verde, con sus 36 campos (`test_contratos_de_respuesta.py`), y también las de las rutas con nombre.
- La verificación completa (`bash scripts/verificar.sh`) salió en VERDE.

**Falta el caso real** (mandamiento 12): abrir en el PC una glosa importada que traiga la columna RADICADO. No se sabe si las hojas reales de recepción la traen; si la traen, a alguien se le estaba cayendo «Responder».

#### PENDIENTE
- **Lo que no cuadra (se le avisa a Yesid):** la misma ruta entrega el nombre del paciente a cualquiera con sesión. Las listas sí aplican la regla de quién lo ve (`_paciente_visible`). No se cambió aquí, porque «Analizar» usa esa ruta para cargar la glosa. La bandeja nueva del plan aplica la regla.

#### LO QUE SIGUE
- El caso real en el PC, después del autodespliegue.

#### CHANGELOG
- **`app/models/schemas.py`:** `GlosaExpedienteOut.radicado_info` pasa de `Optional[dict]` a `Optional[str]`. Con eso, `GET /glosas/{id}` ya no da 500 con las glosas importadas que traen RADICADO.
- **`tests/test_api/test_la_ficha_de_la_glosa_con_radicado.py`:** 4 pruebas nuevas:
  - dos glosas con texto;
  - una sin radicado;
  - el contrato.
