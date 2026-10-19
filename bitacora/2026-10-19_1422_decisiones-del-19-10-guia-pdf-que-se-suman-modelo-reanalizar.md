### Las respuestas de Yesid a P-74…P-79 y su pedido P-80: la guía, los PDF que se suman, el modelo, re-analizar y preguntas a los PDF (19-10)

Yesid contestó una por una las preguntas que dejó abierto el rediseño de
«Analizar glosa», y pidió algo nuevo:

> P-74 - debe preguntar · P-75 - se suma · P-76 - se van pero si no pasan a
> grok · P-77 - si · P-78 - no · P-79 - debe respectar · P-80 - debe el motor
> tambien permitir en ese mismo consultas, ejemplo le subo un pdf y le
> pregunto en donde dice que se le realiza el procediendo y debe decir la
> fecha el medico y todo

Quedaron en `docs/DECISIONES_DEL_AUDITOR.md` como MP-03 a MP-09, con su frase.
Ojo: ese mismo día otro chat abrió también una «P-74», la de las facturas
viejas de COOSALUD en DGH. Esa sigue abierta en la sección 7. La respuesta
«debe preguntar» es de la guía, la única de las dos que pregunta eso.

**Hecho hasta ahora:**

- **La guía pregunta la etapa y el valor aceptado (MP-03).** Al tocar la
  flecha, después de la entidad, la factura y las fechas, pregunta la etapa y
  el valor aceptado, una vez por glosa.
  - Si el texto dice «ratifica», la opción «Ratificación» sale marcada con
    «lo dice la glosa»; el gestor confirma.
  - Si el concepto está marcado «Aceptar» en la lista, el valor lo pone ese
    modo y no se pregunta.
  - Si se cambian desde su pastilla, ya cuentan como contestados.
- **Claude en los casos complejos (MP-05):** el motor ya hacía lo que Yesid
  dijo. Solo cambió el texto que ve el administrador.
- **«Seguir sin la factura» (MP-07):** quedó como estaba; la pastilla ya lo
  decía.

#### PENDIENTE

- **Lo que falta construir:**
  - P-75: los PDF subidos se suman a los del servidor;
  - P-77: el selector («Automático» / «Pensar a fondo» y, para el
    administrador, el modelo);
  - P-79: re-analizar respeta el «Aceptar» y el valor aceptado;
  - P-80: preguntas a los PDF en la misma caja.
- **MP-06:** quién escoge el modelo lo propuso Claude. El gestor escoge entre
  «Automático» y «Pensar a fondo»; solo el administrador escoge el modelo.
  Es para no chocar con la regla del 06-10. Yesid lo puede cambiar.

#### LO QUE SIGUE

- Terminar P-75, P-77, P-79 y P-80, con su revisión en contra, el control
  local en VERDE y el PR.

#### CHANGELOG

- `static/index.html`:
  - `paQueFalta` pide `etapa` y `valor`; el valor no se pide si el concepto
    está marcado «Aceptar»;
  - nuevas: `paYaContestado(id)` y `paEtapaDelTexto(texto)` (pura);
  - el control de la etapa marca la sugerida (`.pa-op-sugerida`);
  - `paEnviar` manda `modo`.
- `app/services/estado_ia_modelos.py`: el texto de Claude para el
  administrador (MP-05).
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - MP-03 a MP-09 en la 5.8, con los dos renglones de MP-01 que cambiaron;
  - sin P-74…P-79 de «Analizar glosa» en la sección 7.
- `tests/test_frontend/test_analizar_como_claude.py`: `TestSoloPreguntaLoQueFalta`
  según MP-03 (antes probaba que NO se preguntaban).
