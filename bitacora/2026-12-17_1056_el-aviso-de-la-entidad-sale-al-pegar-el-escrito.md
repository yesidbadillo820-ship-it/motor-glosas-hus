### El aviso «no se identificó la entidad» sale al pegar el escrito (17-12)

**Qué pasó.** En la HUS0000582761 (Dispensario, glosa #10113), Yesid corrió hoy otra vez
la prueba de la herramienta de pegar los escritos. Los 22 grupos salieron LISTO. El CL0101
seguía así:

    CL0101 … NO LISTO → NO LISTO (ya estaba así) · No se sabe a qué entidad se le responde

**Por qué.**
- El 16-12, «Analizar todos» mandó el CL0101 (el primer concepto) sin la entidad, porque el
  desplegable todavía no tenía la lista. Eso ya se arregló en la página ese mismo día.
- Ese análisis dejó al final del dictamen, como párrafo suelto y por fuera del escrito, el
  aviso «⚠ REVISAR ANTES DE RADICAR: NO SE IDENTIFICÓ LA ENTIDAD PAGADORA». La respuesta de
  ese renglón quedó guardada con la entidad «OTRA / SIN DEFINIR».
- Después se le pegó el escrito de la médica, pero ningún cambio del escrito quitaba ese
  aviso: había que volver a analizar, con la IA.

Se reprodujo con el análisis de verdad (con una IA de prueba): el aviso queda después de la
nota «Generado con asistencia de IA».

**El arreglo (sin IA).** La revisión del escrito cambiado (la misma de «✍ Corregir a mano»,
«📋 Respuesta de DGH» y la herramienta de pegar) vuelve a mirar ese aviso.
- El aviso sale si el escrito es de una persona y se sabe a quién se le responde.
- La entidad se toma de la glosa o, si quedó «OTRA / SIN DEFINIR», de su factura (la glosa
  del libro).
- Con un escrito de la IA (el del análisis, o «Refinar») el aviso se queda: ese texto sí se
  escribió sin saber la entidad.
- Los frenos de esa revisión ahora usan esa misma entidad.
- La herramienta de pegar dice por qué cambió: «La entidad es DISPENSARIO MEDICO
  BUCARAMANGA: se quitó el aviso…».

Va en el mismo PR #1551 del arreglo de `corregir_el_gi.py` (G-44: un PR por sesión).

**Pruebas.** Hay 25 nuevas, en `tests/test_tools/test_el_aviso_de_la_entidad_se_vuelve_a_mirar.py`.
Con la revisión de antes fallan las 3 del caso de la 582761 (la prueba, el `--aplicar` y el
escrito que ya estaba pegado) y las 3 del aviso.

#### PENDIENTE
- La batería completa del PR #1551 (va con este arreglo y el de `corregir_el_gi.py`).
- En el PC, después de fusionar el #1551:
  - correr otra vez la prueba de pegar los escritos de la 582761 (debe decir «NO LISTO →
    LISTO» en el CL0101, con la nota de la entidad);
  - después, `--aplicar`, el ensayo y «🤖 Radicar en SIMED» con el GI-33-5881-2026.
- Comprobado solo con datos armados y con el análisis de prueba. Falta verlo con la factura
  real en el PC (mandamiento 12).

#### LO QUE SIGUE
- Radicar la HUS0000582761 en el SIMED con el GI-33-5881-2026 (Yesid, 17-12: «Con el
  GI-33-5881-2026»).

#### CHANGELOG
- `app/services/escrito_cambiado.py`:
  - `revisar(..., de_una_persona=None)`: sin decirlo, se toma `veredicto_origen` A_MANO;
  - `entidad_de_la_glosa` (la de la glosa o la de la glosa del libro);
  - `sin_el_aviso_de_la_entidad` (el párrafo suelto o el recuadro);
  - `Revision.notas`;
  - los frenos usan la entidad que se sabe.
- `app/services/catalogo_eps.py`: `es_una_entidad`. No lo es el marcador del desplegable,
  ni «… SIN IDENTIFICAR», ni el vacío.
- Quién escribió el escrito, en cada llamado:
  - `escrito_a_mano.guardar` y `respuesta_de_dgh`: `de_una_persona=True`;
  - «Refinar» (`app/api/routers/glosas.py`): `de_una_persona=False`.
- `tools/pegar_escritos_en_el_motor.py`: `de_una_persona=True`, y la nota de lo que se quitó.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila de «✍ Corregir a mano».
- Pruebas nuevas: `tests/test_tools/test_el_aviso_de_la_entidad_se_vuelve_a_mirar.py`.
