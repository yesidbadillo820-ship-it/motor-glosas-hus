### F1: el reloj de los cinco hitos (02-12)

**Antes de empezar F1, cómo quedó F0.** El #1374, con la línea base congelada, se fusionó
a las 9:52 a. m. El autodespliegue lo aplicó a las 9:53 y no escribió «el motor NO volvió
solo». A las 9:57 la página abrió (pantallazo de Yesid). En el PC, las huellas de los dos
archivos coinciden con el `.sha256`: el CSV da `F4FF6FAD…FD9F2C6E` y el JSON
`4DAE095F…AEA342C4`. Era la prueba real de la regla de `.gitattributes`, y salió bien. F0
queda marcado como hecho en `PROYECTO.md`.

**02-12-2026, 10:13 a. m. en adelante.** Antes de escribir código, Claude le mandó a Yesid
cinco propuestas juntas, por la regla de la sexta pregunta. Yesid contestó: «sí a las
cinco, arranque F1» (PU-30). Su respuesta a la propuesta 2 contesta también P-289, que
queda resuelta.

**Lo que se comprobó antes:**
- **La cita del plan es correcta.** La Res. 948 de 2026, art. 15, dice textual
  «veintidós (22) días hábiles, contados a partir de la fecha de expedición de la factura».
  `plazo_radicacion.py` decía que los 22 días eran «regla del área, no cita normativa»; ya
  dice de dónde salen.
- **El art. 57 de la Ley 1438** dice 20, 15 y 10 días en el texto verificado del motor. La
  frase de los 5 días para pagar la corta con «(…)»: ese número sale del plan.
- **Los avisos de los correos** están en 10, 5 y 3 días, como dice el plan. No se tocaron.

**Lo que se hizo.** En la ficha de cada glosa, en la Bandeja de la página nueva, salen los
cinco plazos de su factura, cada uno con cómo va. Arriba sale un solo estado:
- radicar (22 días hábiles), formular (20), responder (15), decidir (10) y pagar (5);
- el estado único es el del plazo del HUS más urgente que siga abierto, con los mismos
  colores del plazo de siempre;
- los plazos de la entidad salen en gris, aunque se haya pasado («La entidad se pasó del
  plazo»);
- la respuesta cuenta con la fecha en que se radicó ante la entidad;
- sin fecha de la factura o sin fecha de pago se dice, y no se estima;
- todo va detrás de la bandera RELOJ_CINCO_HITOS, que arranca apagada. Los correos no
  cambian.

No se creó ningún servicio nuevo: el reloj está en `motor_vencimientos.py`, como pide el
plan, y usa el calendario de festivos y los plazos que ya tenía el motor. La guía para el
auditor está en `docs/RELOJ_CINCO_HITOS.md`.

**Probado:**
- 29 pruebas del cálculo. Revisan los cinco plazos, el último día en 0, los festivos de
  noviembre y diciembre de 2026, la hora de Bogotá de la radicación, que lo de la entidad no
  suene, el pago sin fecha y una factura con varias glosas.
- 4 de la ruta: apagada no calcula nada; encendida trae la factura entera sin las copias
  ocultas y con la fecha de la radicación de cuentas.
- 6 de la pantalla.
- La cuenta del plazo de responder da lo mismo que el plazo de siempre
  (`vencimiento_dinamico.py`), y los correos salen iguales con el reloj apagado y encendido.
- No se ha visto todavía con una factura real (mandamiento 12): eso se hace en el PC con la
  bandera encendida.

#### PENDIENTE
- **Yesid:** para verlo, encender la bandera en el PC **antes de fusionar**, porque el
  autodespliegue solo reinicia el motor cuando hay código nuevo. Se hace en PowerShell
  normal y sin administrador, sin leer el resto del `.env`:

  ```
  cd C:\motor-glosas\repo
  Add-Content -Path .\.env -Value "`r`nRELOJ_CINCO_HITOS=1"
  ```

  Después:
  - fusionar el PR;
  - desplegar con `tools\autodeploy_motor_local.cmd YA`;
  - abrir una glosa en la Bandeja de la página nueva.
- **Claude:** con el pantallazo de una factura real, revisar que las fechas cuadren y cerrar
  F1 en `PROYECTO.md`.

#### LO QUE SIGUE
- F3, la ficha del pagador, con los cinco servicios de pagador que ya existen, cuando
  Yesid despliegue F1 y confirme que el motor arranca.

#### CHANGELOG
- `app/services/motor_vencimientos.py`:
  - el reloj de los cinco hitos (`hitos()`, `medir_hito()`, `linea_de_tiempo()`), con la
    bandera `RELOJ_CINCO_HITOS`;
  - el comentario de arriba ya dice que la alerta crítica es a 3 días.
- `app/services/bandeja_glosas.py`: `reloj_de_la_factura()`, que lee las glosas de la
  factura y la fecha de la radicación de cuentas.
- `app/api/routers/bandeja_glosas.py`: `GET /bandeja-glosas/{id}/reloj` (`RelojOut`).
- `static/v2/v2-bandeja.js` y `static/v2/v2.css`: el reloj en la ficha, con los colores del
  plazo de siempre.
- `app/services/plazo_radicacion.py`: de dónde salen los 22 días.
- `docs/RELOJ_CINCO_HITOS.md`: nuevo.
- `docs/DECISIONES_DEL_AUDITOR.md`: PU-30, y la respuesta de P-289.
- `PROYECTO.md`: F0 hecho, y F1 en su PR.
- Pruebas nuevas:
  - `tests/test_services/test_reloj_cinco_hitos.py` (29);
  - `tests/test_api/test_reloj_cinco_hitos_en_la_bandeja.py` (4);
  - `tests/test_frontend/test_el_reloj_se_ve_en_la_ficha.py` (6).
