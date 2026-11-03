### Bandeja con glosas de muchos conceptos (03-11)

Fase 3 del plan de mejora del 03-11. Yesid abrió en la bandeja la
HUS0000569920 (FAMISANAR, 49 conceptos, $4.524.840) y vio tres problemas.

- **El letrero no es un escrito.** Por ser de alta cuantía (más de $2
  millones), la regla del coordinador dejó la glosa para el gestor, y lo
  guardado era el letrero «GLOSA REQUIERE SOPORTES — pendiente de análisis
  con IA». Aun así, la ficha decía «Este escrito no dice dónde está la
  prueba». Ahora dice que todavía no hay escrito y por qué, con el botón
  «Escribirlo en Analizar».
- **Soportes de todas las causales.** «Los soportes que necesita esta glosa»
  salían solo de la primera causal (CL0101: historia clínica y epicrisis).
  Ahora salen de todas: la SO0701 pide además la hoja de administración de
  medicamentos, y cada soporte dice qué causal lo pide.
- **Motivos repetidos.** Cada concepto traía pegados los motivos de los
  demás renglones del mismo servicio («CL0701 …$25900 SO0701 …$25900 CL0701
  …$51800 SO0701 …$51800»). No es un error de la importación: así viene en la
  columna de observación de cada renglón del Excel del DGH (comprobado en el
  lote del 03-11, 1.294 letras en el CL0701). Ahora la ficha y el texto que lee
  la IA se quedan con el pedazo que empieza con la causal del concepto y
  termina con su valor. Si no hay uno solo que sea ese, se deja entero: no se
  adivina.

#### PENDIENTE

- **Las glosas ya importadas** conservan el texto de la IA con los motivos
  repetidos (`texto_glosa_original`) hasta que se vuelva a subir el Excel de
  recepción, que lo rearma. La ficha ya los muestra bien.

#### LO QUE SIGUE

- Fase 4: las resoluciones del HUS en la ficha y en el escrito. Esperando que
  Yesid suba la Res. 100 de 2026 con su correo, la Res. 288 de 2025 y la
  Res. 283 de 2026.

#### CHANGELOG

- `app/services/recepcion_service.py`: `observacion_propia`, que usa
  `componer_texto_desde_conceptos`.
- `app/services/bandeja_glosas.py`:
  - `escrito_pendiente`;
  - `la_prueba_del_escrito` no se aplica sobre el letrero;
  - `soportes_de(..., otros_codigos=)` con la causal que pide cada tipo;
  - `soportes_de_la_glosa` pasa todas las causales de los conceptos;
  - el motivo de cada concepto pasa por `observacion_propia`.
- `app/api/routers/bandeja_glosas.py`: `EscritoOut.pendiente`.
- `static/v2/v2-bandeja.js`: el aviso de «todavía no hay escrito».
- `tests/test_api/test_bandeja_de_glosas.py`: 6 pruebas nuevas.
