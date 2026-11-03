### El PDF que se llama solo con el número de la factura es la historia clínica (MG-18) (03-11)

Viene de la glosa #5119 (COMPAÑIA MUNDIAL SOAT, factura HUS0000555686,
SO0201). El escrito salía con «⛔ NO RADICAR TODAVÍA: para responder una glosa
SO0201 hace falta la historia clínica, y no aparece en el expediente».

Yesid revisó el expediente y dijo: «el pdf trae la historia clínica». Se le
preguntó qué traen todos los PDF que en el servidor de radicación se llaman
solo con el número de la factura (`HUS555686.pdf`, sin HEV_, EPI_ ni FEV_), y
contestó: **«Siempre la historia»**. Quedó como **MG-18** en
`docs/DECISIONES_DEL_AUDITOR.md`.

**Por qué pasaba.** El motor reconoce cada soporte por el comienzo de su nombre,
como lo pide la Res. 2284 (HEV_ = historia clínica, EPI_ = epicrisis…). Este PDF
no traía ningún comienzo, así que el motor lo dejaba como «OTRO». Con la regla
«Solo lo seguro» del 28-10 (MP-13), un documento que no está en su propio
archivo no cuenta, y por eso aparecía el «NO RADICAR».

**Lo que cambió:**
- El motor cuenta ese PDF como historia clínica, igual que un HEV_. En las
  glosas que piden historia clínica ya no sale el «NO RADICAR» por falta de
  historia.
- Vale solo con el número exacto de la factura. `HUS555686_ANEXO.pdf` o
  `HUS555686 (1).pdf` siguen como «OTRO» (lo propuso Claude).
- El índice de soportes que ya está guardado en el PC se corrige solo al
  arrancar el motor, sin volver a recorrer el servidor.

#### PENDIENTE

- **Probarlo en el PC.** Cuando el motor se actualice, vuelva a analizar la
  #5119. Ya no debe salir el «NO RADICAR… falta la historia clínica», y en el
  recuadro de soportes ese PDF debe aparecer como historia clínica.
- Las glosas que ya tienen escrito conservan el aviso hasta que se rehagan
  (botón «Rehacer la IA (sin correo)» del lote, o «Re-analizar con IA»).
- Sigue pendiente su decisión: ¿una consulta de control por especialista
  necesita una orden médica aparte?

#### LO QUE SIGUE

- La R2 de la radicación (correo), cuando Yesid decida el buzón, la primera
  entidad y si cada envío se confirma.

#### CHANGELOG

- `app/services/soportes_autodiscovery_service.py`: `_clasificar_archivo`
  reconoce `HUS\d{4,12}.PDF` (el nombre entero) como `("HEV",
  "historia_clinica")`. El índice guardado ya volvía a clasificar lo que estaba
  como «otro» al cargarse, así que la regla también le llega a ese índice.
- `tests/test_services/test_el_pdf_de_la_factura_es_la_historia.py`: 14 pruebas.
  - Las 5 que fallaban ahora pasan: el nombre, el «NO RADICAR» de la SO0201 y el
    índice guardado.
  - Las 9 de control siguen pasando: los demás nombres se clasifican igual y
    con algo más en el nombre no se adivina.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-18.
