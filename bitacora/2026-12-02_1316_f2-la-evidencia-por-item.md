### F2 la evidencia por ítem (02-12)

**02-12-2026.** F3 se fusionó a las 12:48 p. m. (#1384). Yesid lo desplegó y contestó las
seis propuestas de F2 en un solo mensaje: «sí a las seis, ya desplegué y abre» (registro,
PU-32). Con eso arrancó F2.

**Lo que se hizo.** Cada ítem de una glosa (cada renglón de los conceptos) lleva ahora un
**sello** que dice si su escrito tiene la prueba a la vista:
- **Verificado con soporte:** en las causales que se defienden con la historia clínica,
  cada soporte que pide la glosa se halló en un PDF radicado, con archivo y página, y el
  escrito lo cita. En tarifas y cobertura, el escrito cita una norma o una cláusula que
  existe.
- **Refutado:** el escrito cita lo que no está en lo que se leyó: un folio, una frase, un
  artículo o una norma.
- **No verificado:** todo lo demás, con el motivo.

Así quedó cada una de las seis respuestas:
- **Sin IA.** El sello sale de lo que el análisis ya trae: la revisión de citas contra los
  PDF leídos y los soportes hallados. No llama a la IA, y una prueba lo comprueba.
- **Se guarda por ítem, con la huella del escrito.** Si el escrito cambia después (editado,
  refinado, restaurado), la ficha dice «el escrito cambió».
- **Lo viejo no se adivina.** Los ítems de antes de hoy quedan «sin sello», y se cuentan
  aparte.
- **Se ve en la ficha.** Va una chapa por concepto en la ficha de la Bandeja de la página
  nueva, nunca en el papel que se radica.
- **No frena nada:** los frenos de siempre siguen igual. No se tocó el generador del
  escrito.
- **La repetición de glosas grabadas lo cuenta.** Pone el sello del escrito grabado al lado
  del de hoy: es el «antes y después» del plan.
- **Las 1.035 glosas sin ítems.** Una herramienta de solo lectura dice por dónde entró cada
  una (`tools\GLOSAS_SIN_ITEMS.cmd`). No crea ni cambia nada.
- **Guía para el auditor:** `docs/EVIDENCIA_POR_ITEM.md`.

**Lo que Claude precisó al programarlo (lo propuso Claude, en PU-32):**
- qué hallazgos de la revisión refutan: cinco, cuando son graves;
- que los de un soporte que no se leyó dejan el ítem «no verificado»;
- que en tarifas y cobertura el escrito tiene que citar al menos una norma, una sentencia o
  una cláusula.

**Probado:**
- 53 pruebas nuevas: la regla, el paso al ítem, la ficha, la pantalla, la repetición, la
  herramienta y las columnas nuevas en una base vieja.
- La herramienta da exactamente las mismas glosas que la lista «sin ningún ítem» de la línea
  base, con la misma base y el mismo rango, y deja la base igual: solo lee.
- Se dañaron a propósito tres reglas: la severidad de lo que refuta, la huella y el paso del
  sello cuando solo cambia el veredicto. Cada una hizo fallar su prueba, y el código volvió
  igual.
- **No probado con una glosa real** (mandamiento 12): eso es el antes y el después con 10
  glosas grabadas en el PC.

#### PENDIENTE
- **Yesid, en el PC, PowerShell normal y sin administrador, después de desplegar F2:**
  - la repetición de 10 glosas grabadas, `.\tools\REPETIR_GLOSAS_GRABADAS.cmd --ultimas
    10`, y mandar el bloque «Sello de la evidencia (F2)» del resumen;
  - `.\tools\GLOSAS_SIN_ITEMS.cmd`, y mandar el conteo por grupo;
  - el pantallazo de la tarjeta de F3 con una glosa real (para marcar F3).
- **Claude:** con eso, decir el número del antes y el después en el registro, y marcar F2.

#### LO QUE SIGUE
- F5, los límites por función, cuando Yesid despliegue F2 y confirme que el motor arranca
  (PU-16).
- semana 4: temas con la regla de aceptación del 02-12 (PU-31); piloto Azul noche primero y
  con el visto bueno de Yesid.

#### CHANGELOG
- `app/services/veredicto_guardado.py`:
  - `sello_de_la_evidencia()` arma el sello;
  - `guardar()` lo deja en la glosa;
  - `sellar_el_concepto()` lo pasa al ítem;
  - `leer_sello()` lo lee con la huella.
- `app/services/respuesta_del_concepto.py`: `pasar_al_concepto()` y el oyente de la sesión
  pasan el sello al ítem.
- `app/models/db.py` y `app/arranque/ciclo.py`:
  - `historial.veredicto_sello`;
  - `conceptos_glosa.sello_evidencia`, `sello_motivo`, `sello_soportes`, `sello_huella` y
    `sello_en`, con su migración de arranque.
- `app/services/bandeja_glosas.py` y `app/api/routers/bandeja_glosas.py`: la ficha trae el
  sello de cada ítem (`SelloOut`).
- `static/v2/v2-bandeja.js` y `static/v2/v2.css`: la chapa de cada concepto. El CSS solo
  acomoda.
- `app/services/repeticion_glosas.py`: el sello grabado y el de hoy, en el resumen.
- `tools/glosas_sin_items.py` y `tools/GLOSAS_SIN_ITEMS.cmd`: nuevos, de solo lectura.
- `docs/EVIDENCIA_POR_ITEM.md`: nuevo.
- `docs/DECISIONES_DEL_AUDITOR.md`: PU-32.
- `PROYECTO.md`: F3 desplegado y F2 en su PR.
- Pruebas nuevas:
  - `tests/test_services/test_el_sello_de_la_evidencia.py` (24);
  - `tests/test_services/test_el_sello_pasa_al_item.py` (11);
  - `tests/test_api/test_el_sello_sale_en_la_ficha.py` (2);
  - `tests/test_frontend/test_el_sello_se_ve_en_cada_concepto.py` (4);
  - `tests/test_services/test_la_repeticion_cuenta_el_sello.py` (3);
  - `tests/test_tools/test_glosas_sin_items.py` (7);
  - `tests/test_models/test_migracion_sello_evidencia.py` (2).
