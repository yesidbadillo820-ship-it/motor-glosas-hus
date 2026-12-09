### La Fase 5 de la auditoría: contratos de respuesta, rutas que no se tapan y marcas de pendientes (08-12)

**08-12-2026.** Es del frente del Motor de Glosas: el plan de la auditoría de Yesid (P-311,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3e). La Fase 5 es «orden, sin fecha de
cierre»; aquí va lo que se podía hacer sin el PC y sin decisiones de él. La rama sale de la de
la Fase 4.

**Lo que se hizo.**

- **Contratos de respuesta en las rutas de glosas más usadas.** La Bandeja ya tenía contrato
  en sus once rutas de datos, menos «respuestas enviadas», que ahora lo tiene. También lo
  tienen «Refinar», «Corregir a mano» (leer el escrito) y la nota crédito, las rutas por glosa
  que más llama la página de siempre. Cada una contesta exactamente lo mismo que antes, llave
  por llave: un contrato mal hecho bota en silencio lo que no declara, y la pantalla dejaría de
  recibirlo.
- **Ninguna ruta tapa a otra.** La auditoría pidió revisar los prefijos repetidos `/asistente`
  y `/sistema`. Se revisaron las 1.041 rutas: ninguna repetida y ninguna con parámetro que se
  trague a una fija registrada después. No había nada que mover, y la prueba que ya miraba las
  repetidas ahora también mira las que se tragan a otras.
- **Las 213 marcas de pendientes.** Casi todas eran la palabra «TODO» del español en
  mayúscula («devuelve TODO lo que…»). En `app/` no queda ninguna marca de programador (0
  FIXME, 0 HACK, ningún `# TODO:`), y una prueba no deja entrar una nueva. Lo que falta va en
  `PROYECTO.md` o en la bitácora, con fecha y dueño.
- **Lo que no se tocó:** retirar las pantallas viejas, una por una. Qué pantalla queda oficial
  lo decide Yesid.

**Cómo se probó.**

- `tests/test_api/test_las_rutas_de_glosas_tienen_contrato.py` (8 pruebas), con datos de cada
  caso.
- `tests/test_api/test_ninguna_ruta_pisa_a_otra.py` (dos pruebas nuevas) y
  `tests/test_tools/test_no_quedan_marcas_de_trabajo_pendiente.py` (2).
- Se dañaron a propósito los contratos de cinco maneras, y una vez se registró una ruta que se
  traga a las demás: las pruebas lo notaron las seis veces.
- Batería completa: **VERDE** en `04bbca622` (la punta, encima del #1447): 38.339 pruebas y
  los 347 casos del juego dorado; la cobertura de `glosa_service.py` quedó en 87,70 % (el
  piso es 87,30 %). Tardó 43 minutos.

#### PENDIENTE
- Retirar el frontend viejo por pantallas: lo decide Yesid, una por una.

#### LO QUE SIGUE
- Fase 2: partir `analizar`, etapa por etapa.

#### CHANGELOG
- `app/api/routers/bandeja_glosas.py`: `RespuestasEnviadasOut` y `ArchivoEnviadoOut` en
  `GET /bandeja-glosas/{id}/respuestas-enviadas`.
- `app/api/routers/glosas.py`: `RefinarOut`, `EscritoAManoOut` y `NotaCreditoOut`.
- Pruebas: `test_las_rutas_de_glosas_tienen_contrato.py` y
  `test_no_quedan_marcas_de_trabajo_pendiente.py` (nuevas), y
  `test_ninguna_ruta_pisa_a_otra.py` (la ruta con parámetro que se traga a otra).
