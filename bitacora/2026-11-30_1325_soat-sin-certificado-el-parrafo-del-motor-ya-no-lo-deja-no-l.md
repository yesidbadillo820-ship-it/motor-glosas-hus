### SOAT sin certificado: el párrafo del motor ya no lo deja NO LISTO (30-11) (Claude Code)

La HUS0000570465 de SANITAS (SO3601, $ 21.488.164, vencía el 30-11) salió NO LISTO dos
veces con «Afirma lo que dice un documento que no se aportó: CERTIFICADO DE AGOTAMIENTO
DEL SOAT». La causa no era la IA: era el motor.

**Lo que se hizo:**
- **El motor ya no se frena a sí mismo.** Cuando no hay certificado de agotamiento, el
  motor pega su párrafo de cobertura SOAT: «… ESE HECHO SE ACREDITA ÚNICAMENTE CON EL
  CERTIFICADO DE AGOTAMIENTO EXPEDIDO POR LA ASEGURADORA, QUE ESTA IPS GESTIONA Y
  APORTARÁ COMO SOPORTE…». El freno del documento que no se aportó leía «certificado…
  expedido por» como si el escrito dijera lo que el certificado registra. Así, toda glosa
  de tope SOAT sin certificado quedaba NO LISTO por el párrafo del propio motor. Ahora
  esa frase, que dice qué documento prueba el agotamiento y que se aportará, no cuenta
  como afirmación. Es la misma frase en los dos lados (`FRASE_DEL_CERTIFICADO_POR_APORTAR`).
- **«Corregir a mano» vuelve a mirar ese aviso.** Antes el recuadro rojo se quedaba
  pegado: aunque el gestor quitara la frase, el escrito seguía NO LISTO. Ahora, con el
  escrito nuevo, si ya no afirma el documento el recuadro sale; si lo sigue afirmando,
  vuelve.
- **El freno sigue frenando lo que debe:** el escrito que dice lo que consta en un
  certificado que nadie aportó («EL CERTIFICADO DE AGOTAMIENTO… CONSTA QUE EL TOPE SE
  AGOTÓ…») sigue NO LISTO.

#### PENDIENTE
- La HUS0000570465: Yesid la corrige con el texto que ya se le mandó a SANITAS en la
  HUS557819 («texto B»), que el freno no marca.
- El escrito de esa factura que dejó la IA de respaldo traía un párrafo de otra causal
  (descripción quirúrgica y registro anestésico). Ese día el motor escribía con Groq,
  porque Anthropic no conectaba y Gemini no tenía saldo. Hay que mirarlo aparte.

#### CHANGELOG
- `app/services/glosa_service.py`: `FRASE_DEL_CERTIFICADO_POR_APORTAR` (la usa
  `_parrafo_cobertura_soat`); `_RE_DEFINICION_LEGAL_DEL_DOCUMENTO` aparta esa frase,
  con o sin tilde; `recuadro_documento_no_aportado` y
  `documentos_no_aportados_del_recuadro` (el recuadro, que antes estaba escrito dentro
  del análisis).
- `app/services/escrito_cambiado.py`: el recuadro del documento que no se aportó se
  vuelve a mirar con el escrito corregido.
- Pruebas: `tests/test_services/test_el_soat_sin_certificado_no_queda_no_listo.py` (7).
