### «Marcar factura como RESPONDIDA» lee los escritos de los conceptos (02-12)

**02-12-2026.** La HUS0000577354 de FAMISANAR ($ 69.700, 7 conceptos CO0601 y CO0701)
vencía ese día por el libro. «Analizar todos» dejó los 7 escritos con el texto fijo de
cobertura, sin IA, listos y validados por el control de calidad. Al dar «✅ Marcar
factura como RESPONDIDA», la ventana lo bloqueó con dos avisos:
- «Falta código de respuesta», con el RE9901 puesto en cada concepto;
- «🔒 El piloto automático pide intervenir antes de enviar».

Yesid: «HOY MISMO NO, YA MISMO!!».

**La causa.** El botón le pregunta al piloto automático y al control de calidad por la
glosa del libro (#12029). Esa glosa no tiene escrito propio, porque los 7 quedaron en
sus conceptos:
- el piloto leía un escrito vacío y decía «INTERVENIR». Con los 7 escritos, su propia
  regla del texto fijo dice «lista para enviar»;
- el control de calidad buscaba el código de respuesta en la glosa del libro.

**Mientras se arreglaba:** «Marcar respondida» desde la Bandeja no tenía ese freno,
porque mira el veredicto de los escritos, no la confianza del piloto.

**Lo que se hizo** (rama `opencode/marcar-respondida-lee-los-conceptos`):
- **El piloto dice si el escrito no depende de su confianza.** Eso pasa cuando está
  corregido a mano y LISTO (la regla del 30-11), o cuando es el texto fijo del motor y
  está LISTO. En la glosa del libro se mira el escrito de cada concepto. Con eso, la
  confianza no bloquea el botón.
- **Lo que sigue bloqueando:** el hallazgo grave del control de calidad, la zona roja y
  un solo concepto escrito por la IA que nadie corrigió.
- **El control de calidad** audita los escritos de los conceptos, juntos, y el código de
  respuesta de quien contesta cada uno. Si a uno le falta el código, el aviso sale.

**Probado:**
- 16 pruebas nuevas:
  - el libro con texto fijo, y mezclado con lo corregido a mano;
  - un concepto escrito por la IA, uno NO LISTO, uno sin respuesta, y uno cuyo escrito
    cambió después;
  - la glosa sola, y la que no tiene veredicto;
  - el candado de la página, corrido en Node;
  - lo que contestan el piloto y el control de calidad.
- Se dañaron a propósito las tres partes (la página, el texto fijo y el control de
  calidad), y cada una hizo fallar sus pruebas.
- Las 561 pruebas vecinas (el candado del 30-11, los conceptos, el piloto, la Bandeja)
  siguen pasando.

#### PENDIENTE
- **Yesid:** fusionar y desplegar. Va en el PR único del paquete del 02-12 (PU-33), no en
  uno propio. Después, en «Analizar glosa», «Marcar factura como RESPONDIDA» de la
  HUS0000577354 debe abrirse sin el candado.

#### LO QUE SIGUE
- F5 y F4, en el mismo paquete
  (`bitacora/2026-12-02_1447_paquete-del-02-12-marcar-respondida-repeticion-f5-y-f4.md`).

#### CHANGELOG
- `app/services/respuesta_del_concepto.py`:
  - `es_texto_fijo()`: la marca «texto_fijo» de `modelo_ia`, la misma que mira el piloto;
  - `listo_sin_la_ia()`: lo corregido a mano o el texto fijo, LISTO; en la glosa del
    libro, el de todos sus conceptos;
  - `para_auditar()`: la glosa con el escrito y el código de sus conceptos.
- `app/api/routers/autopilot.py`: `/autopilot/glosa/{id}` trae `listo_sin_la_ia`.
- `app/api/routers/glosas.py`: `/glosas/{id}/auditoria` audita lo de `para_auditar()`.
- `static/index.html`: `_bloqueosEstadoFinal()` no bloquea por la confianza cuando
  `listo_sin_la_ia`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila de «Analizar glosa».
- Pruebas nuevas: `tests/test_services/test_marcar_respondida_lee_los_conceptos.py`
  (16).
