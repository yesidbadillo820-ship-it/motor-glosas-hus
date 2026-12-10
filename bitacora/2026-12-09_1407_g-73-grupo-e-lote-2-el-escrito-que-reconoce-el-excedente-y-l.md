### G-73 grupo E lote 2: el escrito que reconoce el excedente y los textos fijos (09-12)

Segundo lote del grupo E del informe. Yesid escribió el 09-12-2026: «E: de acuerdo con la
propuesta de cada una». Este lote hace dos puntos del motor, P-43 y P-48. Rama
`opencode/g73-grupo-e-lote-2`, PR en borrador contra `motor-glosas`.

**P-43 · El escrito que reconoce el excedente y pide todo queda NO LISTO.** Salió de la
batería del 13-10 (N17): un escrito decía que lo facturado supera la tarifa de
referencia del hospital y, en el mismo papel, pedía el pago íntegro. Salía LISTO. Ese
escrito se contradice en la cifra, y le da a la entidad el argumento para ratificar.
Ahora queda NO LISTO, con un recuadro rojo que copia la frase, para que el auditor lo
mire. El motor no cambia el texto: solo frena. Por eso no es una «red» más.

No se frena:
- la frase que cuenta lo que dice la entidad («la EPS afirma que lo facturado supera…»);
- la que lo niega («NO SUPERA la tarifa…»);
- el escrito que acepta algo: la diferencia, una parte o el excedente.

El freno se vuelve a mirar en «✍ Corregir a mano»: si el gestor quita la frase, el
escrito sale del NO LISTO. El bloque «EXCEDENTE FACTURADO» del prompt ya decía REVISAR
desde MG-25 (26-11): solo se le corrigió la nota que decía que P-43 seguía abierta.

**P-48 · Los textos fijos y los cierres.**
- **Extemporánea:** decía «SIN QUE NUESTRA INSTITUCIÓN RECIBIERA NOTIFICACIÓN FORMAL», y
  dos renglones antes daba la fecha en que se notificó la glosa (N21). Ahora dice «SIN
  QUE DENTRO DE ESE PLAZO NUESTRA INSTITUCIÓN RECIBIERA…».
- **Ratificación:** lo que se le pide a la IA como cierre era «la ESE HUS se reserva el
  derecho de acudir ante las autoridades competentes». Ahora es la frase de MG-07: «SE
  SOLICITA EL LEVANTAMIENTO DE LA GLOSA RATIFICADA; DE NO HACERLO, SE ACUDIRÁ A LA
  CONCILIACIÓN Y, DE SER NECESARIO, A LA SUPERINTENDENCIA NACIONAL DE SALUD». Cambió en
  los dos sitios donde estaba: el prompt del tono firme y el agente conciliador.
- **Salud Total:** los textos de TARIFA y de SOPORTE del TXT terminaban con «SE DARÁ POR
  LEVANTADA LA OBJECIÓN», el levantamiento tácito que MG-07 prohíbe. Ahora terminan con
  «NOTA: SEGÚN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, LA ENTIDAD DEBE PRONUNCIARSE EN LOS
  TÉRMINOS LEGALES; DE NO HACERLO, SE ACUDIRÁ A LA CONCILIACIÓN Y, DE SER NECESARIO, A LA
  SUPERINTENDENCIA NACIONAL DE SALUD.» El de TARIFA queda en 463 caracteres y el de
  SOPORTE en 367. El archivo acepta 500.
- **Dispensario:** el texto fijo de tarifa dice ahora «EL MANUAL TARIFARIO SOAT RIGE
  SUPLETORIAMENTE», sin «A FALTA DE CONTRATO» (DS-09: decir que no hay contrato es darle
  el argumento a la entidad). Vale solo para el Dispensario de Bucaramanga. A otro
  dispensario (P-116) y a las demás entidades sin contrato la frase les sigue completa
  (MG-06).

La pregunta de P-48 sobre la glosa inmotivada (¿art. 57 de la Ley 1438, o solo el
Decreto 4747 y el CPACA?) no tenía propuesta. Por eso no se tocó.

**De paso: el Dispensario escrito con tilde.** Buscando por dónde le salía al
Dispensario el «A FALTA DE CONTRATO», salió la causa. En «Analizar», el Dispensario no
pasa por ese texto fijo: tiene el suyo. Pero el motor no reconocía «DISPENSARIO
MÉDICO», con tilde, como el Dispensario (sí reconocía «DISPENSARIO MEDICO»). Esa glosa
se contestaba como la de una entidad sin contrato, con «A FALTA DE CONTRATO» y sin las
reglas del Dispensario (DS-09). El normalizador de pagadores ya trataba los dos nombres
como el mismo (`mismos_nombres`). Ahora el motor compara sin tildes. Otro dispensario
(Bogotá, naval, aéreo) sigue sin ser el de Bucaramanga (P-116).

**Lo que se vio de paso (no se tocó, sin orden):** los textos del área para COOSALUD
(`tools/consolidar_coosalud.py`, seis textos) y el bot de FOMAG
(`tools/responder_glosas_fomag.py`) también traen «SE DARÁ POR LEVANTADA LA…
GLOSA/OBJECIÓN». P-48 no los nombró. Los de NUEVA EPS se dejan «tal cual» por decisión
de Yesid (NE-02).

#### PENDIENTE
- **Preguntar a Yesid:** ¿los textos del área para COOSALUD y el bot de FOMAG también
  cambian a la frase de MG-07, como Salud Total?
- **P-48, glosa inmotivada:** sigue como está, porque no tenía propuesta.
- **P-60 y P-50** van en el lote 3 del grupo E. P-60 ya se comprobó con el caso real N06
  de la batería: FAMISANAR reconoció $279.900 por día de incubadora. Eso es el SOAT 38715
  (primer nivel) con el −5 % del contrato. El HUS factura el 38735 (tercer nivel).

#### LO QUE SIGUE
- En el PC, después de fusionar: analizar una glosa de tarifa del Dispensario y mirar
  que el texto fijo no diga «A FALTA DE CONTRATO»; bajar un TXT de Salud Total de una
  TARIFA y mirar la nota final.
- Grupo E, lote 3 (P-60 y P-50).

#### CHANGELOG
- **P-43.**
  - `app/services/frenos_del_escrito.py`: `MARCA_EXCEDENTE_Y_PIDE_TODO`,
    `MOTIVO_EXCEDENTE_Y_PIDE_TODO` y `reconoce_el_excedente_y_pide_todo(escrito)`, que
    mira frase por frase;
  - `app/services/glosa_service.py` (`_con_los_frenos_del_escrito`): el recuadro rojo,
    la corrección y el renglón en el registro;
  - `app/services/marcas_de_bloqueo.py`: la marca deja el escrito NO LISTO;
  - `app/services/escrito_cambiado.py`: se vuelve a mirar en «Corregir a mano»;
  - `app/services/glosa_ia_prompts.py`: la nota del bloque «EXCEDENTE FACTURADO».
- **P-48.**
  - `app/services/glosa_service.py`: `generar_texto_extemporanea` («DENTRO DE ESE
    PLAZO») y `generar_texto_injustificada` (`_a_falta_de_contrato`, vacío en el
    Dispensario); una nota vieja sobre el cierre de la ratificación, corregida;
  - `app/services/glosa_ia_prompts.py`: el cierre del tono firme;
  - `app/services/multi_agente.py`: el lineamiento del agente conciliador;
  - `app/services/salud_total_service.py`: la NOTA de TARIFA y de SOPORTE.
- **El Dispensario con tilde.** `glosa_service._es_dispensario_medico` compara sin
  tildes. Lo usan las ramas de tarifa de «Analizar» y `few_shot_gold`. Las 321 pruebas
  de los archivos del Dispensario pasan.
- **Guía:** un párrafo al final de 3.5 con lo que cambió en los escritos.
- **Pruebas nuevas:**
  - `tests/test_services/test_el_escrito_que_reconoce_el_excedente.py` (13);
  - `tests/test_services/test_los_textos_fijos_de_la_p48.py` (13, una del Dispensario
    con tilde).
- **Prueba ajustada:** en `test_el_dictamen_no_amenaza_al_pagador.py`, la nota de una
  prueba que decía que los textos de Salud Total traen el levantamiento.
- **Pruebas relacionadas:** 6.574 pasan y 9 se saltan, en 195 archivos más el juego
  dorado (347).
