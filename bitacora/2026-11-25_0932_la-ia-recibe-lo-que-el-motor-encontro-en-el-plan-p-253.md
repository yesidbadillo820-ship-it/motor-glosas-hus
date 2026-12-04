### La IA recibe lo que el motor encontró en el plan de beneficios (P-253) (25-11) (Claude Code)

**Lo que dijo Yesid** (25-11-2026, después de fusionar el #1277): «confirmo la G-60 y
dale con la P-253».
- **G-60 queda confirmada.** Así se hace la cobertura de FAMISANAR: el escrito del
  motor con la fila del Anexo 1 de la Res. 2765 de 2025 y el art. 53. Salió de
  «lo propuso Claude» en el registro.
- **P-253 pasó a ser decisión** (bajo G-60 en el registro). Cuando el motor no puede
  afirmar la cobertura, la IA recibe lo que el motor encontró.

**Lo que se hizo:**
1. **El dato para la IA** (`cobertura_pbs.dato_para_la_ia`). Va en las glosas CO0601 y
   CO0701 que el motor no escribe solo. Dice, de cada servicio objetado, una de
   cuatro cosas:
   - **la fila y que se puede afirmar** (el omeprazol, si llegara a la IA por otra
     razón);
   - **la fila con su condición** (el bicarbonato: solo las formas «no
     efervescentes»), y que solo se afirma si lo facturado la cumple;
   - **que no está con ese nombre**, y que no se puede afirmar que esté en el Anexo;
   - **si es un insumo**, el art. 53 (y el parágrafo del 40 si sirve para administrar
     medicamentos); si es de las excepciones expresas (silla de ruedas, lentes de
     contacto…), que no se puede afirmar.

   Con la regla: nombrar la fila sin comillas y sin la página, y lo que no se puede
   afirmar no se afirma. Las exclusiones son taxativas (art. 15 de la Ley 1751).
2. **El «argumento central» del módulo de cobertura de la IA.** Le ordenaba «El
   servicio está incluido en el Plan de Beneficios…» sin mirarlo. Con el dato, se
   cambia por el que manda leer el dato. Sin dato, como antes.
3. **Solo cuando aplica:**
   - con una EPS del régimen de salud;
   - con el servicio de 2026 según el RIPS (el Anexo que el motor tiene);
   - en una defensa;
   - cuando la observación habla de la cobertura. Si la entidad objeta que el
     insumo está incluido en la tarifa de la estancia, el plan no es la respuesta y
     no va dato.

   El ayudante `_es_eps_del_regimen_de_salud` lo usan el escrito del motor y el dato,
   la misma regla en los dos.
4. **«A.D.» es «en agua destilada».** La «DEXTROSA A.D. AL 10%» (la N02 de la batería
   del 14-10, NUEVA EPS, y una de FAMISANAR) es la fila 347, «DEXTROSA EN AGUA
   DESTILADA». Antes el motor no la encontraba.
5. **Las aclaraciones del Anexo, leídas por celda entera.** Una aclaración alta
   soltaba renglones a la fila vecina.
   - Un ejemplo: la 348 (DIACEREÍNA) no tiene aclaración y salía con «…EXCLUIDO DE
     LA FINANCIACIÓN CON».
   - Ahora los renglones seguidos forman una celda y la celda va a su fila. Si un
     grupo abarca dos filas, se parte.
   - Cambiaron 69 filas. Las revisé contra la imagen en las páginas 36, 39, 41, 46,
     52, 57, 59, 63, 67 y 68, y todas cuadran.
   - Las demás columnas no cambiaron. Ninguna fila de lo que objetó FAMISANAR
     cambió de veredicto: el motor sigue escribiendo 236 de los 239 grupos.

**Con el libro del 17-11:**
- los 3 grupos que van a la IA ahora llevan el dato;
- la dextrosa está en la fila 347, y su aclaración solo suma financiación (remite
  al art. 49), así que la IA puede afirmarla.

#### PENDIENTE
- **P-254** (ratificaciones de POSITIVA sin motivo): sigue en la sección 7, decide
  Yesid.
- **La primera glosa de cobertura que escriba la IA con el dato**, en el PC, es la
  prueba real: hay que mirar que nombre la fila y no la cite entre comillas.

#### LO QUE SIGUE
- Yesid revisa el PR de hoy, lo fusiona y corre el autodespliegue.

#### CHANGELOG
- `app/services/cobertura_pbs.py`: `dato_para_la_ia`, `TITULO_DEL_DATO`,
  `REGLA_DEL_DATO`, la aclaración que solo suma (`_ACLARACION_QUE_SUMA`) y «A.D.» en
  `nombres_del_producto`.
- `app/services/glosa_ia_prompts.py`: `_CO_ARGUMENTO_CENTRAL_CON_EL_DATO` y
  `con_lo_que_encontro_el_motor`.
- `app/services/glosa_service.py`: el dato en el camino de la IA y el ayudante
  `_es_eps_del_regimen_de_salud` (también lo usa el escrito de G-60).
- `tools/pbs/leer_anexo1.py`: la aclaración por celda (`_aclaraciones_por_celda`).
  `app/data/pbs_res2765_2025_anexo1.json` regenerado: 69 aclaraciones en su fila.
- `tests/test_services/test_la_ia_recibe_lo_que_encontro_el_motor.py`: 34 pruebas,
  incluido el motor completo. Sin el dato fallan las 2 del motor completo que lo
  esperan.
- `tests/test_services/test_la_cobertura_del_plan_de_beneficios.py`: la dextrosa ya
  se encuentra (fila 347); la prueba del nombre que no coincide usa otro.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-60 confirmada; P-253 pasa a decisión bajo
  G-60.
