### «Los documentos confirman el agotamiento»: sin certificado, ya no pasa (30-11) (Claude Code)

La HUS0000570465 de SANITAS (SO3601, tope del SOAT, $ 21.488.164) no tenía el
certificado de agotamiento entre sus 14 soportes. Ese día el motor escribía con Groq,
porque Anthropic no conectaba y Gemini no tenía saldo. El escrito traía:

> «LA HISTORIA CLÍNICA, LA FACTURA ELECTRÓNICA, LOS RIPS Y LOS DEMÁS DOCUMENTOS ADJUNTOS
> CONFIRMAN LA TOTALIDAD DE LA FACTURACIÓN Y EL AGOTAMIENTO DE COBERTURA SEGÚN LO REQUERIDO.»

Es falso: ninguno de esos documentos prueba que el tope se agotó; solo el certificado de
la aseguradora, que no estaba. Y unos renglones más abajo, el párrafo del motor decía lo
contrario: «ESTA INSTITUCIÓN NO AFIRMA EN ESTE ESCRITO QUE EL TOPE SE ENCUENTRE AGOTADO».
El motor lo dejó pasar por dos lados:
- lo que borra las frases del SOAT sin certificado solo conocía las palabras «AGOTÓ» y
  «AGOTADO»;
- el freno del documento que no se aportó solo miraba el documento puesto antes del verbo.

**Lo que se hizo:**
- **Al analizar:** el motor borra la frase que da por probado el agotamiento sin
  certificado y lo dice en «Revisado» («Quité del escrito lo que afirmaba sobre el
  agotamiento del SOAT…»). Las demás frases se quedan.
- **En lo corregido a mano o refinado:** el escrito queda NO LISTO con «Afirma lo que
  dice un documento que no se aportó: CERTIFICADO DE AGOTAMIENTO DEL SOAT».
- **No se toca:** lo que dice cómo se prueba el agotamiento («SE ACREDITA ÚNICAMENTE CON
  EL CERTIFICADO…»), lo que lo niega o lo cuenta la entidad («NO SE EVIDENCIA EL
  AGOTAMIENTO…»), lo que anuncia que se aportará, el párrafo del motor y el texto que ya
  se le mandó a SANITAS en la HUS557819 («texto B»).
- «EL HOSPITAL PONE A DISPOSICIÓN… EL CERTIFICADO» no se borra. Ya sale en «Lo que el
  escrito cita» como «Búsquelo antes de radicar», porque puede que el hospital sí lo
  tenga fuera de lo radicado.

#### PENDIENTE
- Desde antes, al analizar se borra de un escrito de la IA la frase del orden legal
  («…HASTA SU TOPE, AGOTADO ESTE RESPONDE EL ADRES…»), y el motor la repone con su
  párrafo. No se pierde nada, pero queda anotado.

#### LO QUE SIGUE
- Grabar en el juego dorado el papel de la HUS0000570465, cuando Yesid lo saque del PC
  con `--salida`.

#### CHANGELOG
- `app/services/glosa_service.py`: `dice_que_se_probo_el_agotamiento(oracion)`. La usan
  `_oracion_afirma_agotamiento` (lo que borra al analizar) y
  `_familias_afirmadas_sin_respaldo` (el freno, por oración, en el HTML también).
  `FAMILIA_DEL_CERTIFICADO_DE_AGOTAMIENTO` es el nombre del certificado en el freno.
  No es un patrón que reescriba más texto: es lo que reconoce lo que ya se borraba.
- Pruebas: `tests/test_services/test_los_documentos_no_prueban_el_agotamiento.py` (18).
  Con el código de antes, sobre el escrito real: no se borraba nada y el freno no marcaba
  nada.
