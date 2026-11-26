### El motor ya no propone aceptar (26-11) (Claude Code)

Yesid, 26-11-2026, cuando Claude, al revisar la HUS0000576192 (FAMISANAR), volvió a
plantear aceptar la diferencia de la Rx de tórax: «el motor nunca va aceptar nada a menos
que sea como dije las de pertinencia que esas las contestan las doctoras y avances
aceptan». Ya lo decía MG-25 (24-11). Con esa frase quedó resuelta P-251: lo que todavía
proponía aceptar se cambió.

**Lo que quedó hecho:**
- Cinco recuadros para el auditor terminaban en «El motor no recomienda defender el
  100 %», y algunos decían «corresponde aceptar ese valor» o «si acepta una parte,
  escríbala en «Valor aceptado»». Son el cobro doble, la diferencia de cantidades, la
  cuenta de la tarifa que favorece a la entidad, la tarifa de referencia y la tarifa que
  depende de la fecha del servicio. Ahora dicen qué revisar antes de radicar y cierran
  con «El escrito defiende toda la glosa: desde el motor no se acepta nada (MG-25)».
- El aviso de la cuenta de la tarifa decía «Decida si se acepta esa parte». El de la
  tarifa SOAT del contrato decía «decida si se acepta». El del contrato que no regía
  decía «decida cuánto se defiende». Ya no.
- **La entidad sin contrato que reconoce el SOAT en UVB (MG-23).** El aviso se llamaba
  «DECIDA SI ACEPTA LA DIFERENCIA CON EL SOAT EN UVB». Ahora se llama «REVISE CON QUÉ SE
  SUSTENTA LO FACTURADO FRENTE AL SOAT EN UVB». La norma y la cuenta siguen igual, y
  también sigue el freno al «SOAT pleno» que la cuenta contradice. Al segundo intento,
  la IA ya no oye «esa diferencia la decide el gestor»: defiende toda la glosa y pide la
  mesa de conciliación.
- Los escritos guardados antes traen el título viejo del aviso. Ese título tampoco llega
  al PDF que se radica.
- Los botones «Aceptar 100 %» y «Aceptar parcial» se quedan, para lo que acepten las
  médicas en una glosa de pertinencia (CL) o se concilie después.
- Una prueba lee todos los textos que el motor puede mostrar y falla si alguno vuelve a
  pedir decidir si se acepta. Ya encontró uno que se había escapado: el aviso del
  contrato que no regía.

#### PENDIENTE
- El texto fijo del cobro doble que Yesid aprobó el 30-09: «EL HOSPITAL VERIFICARÁ EL
  REGISTRO DE CADA … Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR». El motor lo
  exige en los escritos de cobro doble y de cantidades. Con la frase del 26-11 debería
  quitarse, pero choca con una aprobación expresa suya: se le preguntó a Yesid.

#### LO QUE SIGUE
- Con la respuesta de Yesid, el texto del cobro doble.

#### CHANGELOG
- `app/services/glosa_service.py`: los cinco recuadros «LO DECIDE EL AUDITOR».
- `app/services/generador/tarifas.py`: el aviso de la cuenta de la tarifa y el del contrato
  que no regía (`excedente_con_el_contrato_apartado`).
- `app/services/tarifa_lookup_service.py`: la razón de «Lo facturado pasa el SOAT 2026 con
  el descuento pactado».
- `app/services/soat_sin_contrato.py`: `MARCA`, `MOTIVO`, el aviso y la segunda orden a la IA
  (`para_la_ia`).
- `app/services/marcas_de_bloqueo.py`: la marca y el motivo nuevos del aviso de la entidad
  sin contrato.
- `app/utils/html_a_texto.py`: el título viejo del aviso también se quita del papel.
- Pruebas: `tests/test_services/test_el_motor_no_propone_aceptar.py` (nueva) y los ajustes
  de `test_lo_que_mostro_la_tanda_3.py`, `test_el_soat_en_uvb_sin_contrato.py` y
  `test_los_datos_que_faltan_no_son_no_listo.py`.
