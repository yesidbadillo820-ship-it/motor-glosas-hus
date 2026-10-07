### GL-4967: el CL0101 de la 538275 sigue sin contestar la estancia (07-10)

**Lo que llegó:** el pantallazo de la GL-4967, que es el CL0101 de la
HUS0000538275 (Dispensario Médico). Salió «NO LISTO PARA RADICAR» por el freno
«Responde a otra cosa».

**El freno tiene razón.**
- La entidad objeta la internación: dice que el procedimiento era ambulatorio
  y que no hacía falta hospitalizar.
- El escrito defiende la autonomía del médico y la cirugía, pero no explica
  por qué hacía falta la hospitalización.
- Es lo mismo de la GL-4641, la GL-4650 y la GL-4662. La diferencia es que el
  28-09 el motor le puso «✓ 77 % ENVIAR» a la GL-4662, y hoy la detiene. Eso
  es el arreglo de los frenos del 28-09 funcionando.
- **Lo que falta no es código, es un dato:** la razón clínica de la estancia,
  con el folio y la fecha de la epicrisis o de la historia, por ejemplo una
  vigilancia del posoperatorio o una complicación. Si ese dato está, se
  defiende con él; si no está, no hay con qué defender la estancia. **Lo
  decide Yesid** leyendo la epicrisis.

**El escrito lo hizo Groq.** La pantalla dice «Anthropic: sin conexión;
Gemini: sin saldo». No es nuevo: pasa desde el 28-09, porque la red del
hospital bloquea a Anthropic y la cuenta de Gemini no tiene saldo. Mientras
siga así, todos los escritos salen de Groq.

**El contrato salió bien:** el 440-DIGSA, con la fecha del servicio sacada
del RIPS (11-07-2026).

**El aviso BAJA del art. 17 de la Ley 23 de 1981 es correcto, y el error es
de la plantilla del hospital, no de la IA.**
- La plantilla CL-G01 del banco HUS (`data/plantillas_hus_base.json`,
  «AUTONOMÍA MÉDICA — LEY 1751/2015 ART. 17») cita bien el art. 17 de la Ley
  1751 de 2015, con su texto. Después dice: «DICHA AUTONOMÍA ESTÁ TAMBIÉN
  AMPARADA POR EL ARTÍCULO 17 DE LA LEY 23 DE 1981 (CÓDIGO DE ÉTICA MÉDICA)».
- Ese art. 17 de la Ley 23 de 1981 dice otra cosa: «La cronicidad o
  incurabilidad de la enfermedad no constituye motivo para que el médico prive
  de asistencia a un paciente». Fuente: normograma oficial de la
  Supersalud, https://normograma.supersalud.gov.co/compilacion/docs/ley_0023_1981.htm
  (consultado el 07-10-2026).
- Parece que el «17» se copió del art. 17 de la Ley 1751, que viene justo
  antes. Es una suposición, no está comprobada.
- Las otras dos plantillas del banco que nombran la Ley 23 de 1981 la citan
  sin artículo.
- Ya estaba anotado el 29-09 como decisión de Yesid: «quitarlo, cambiarlo o
  dejarlo». Es texto aprobado por el área, así que el motor no lo cambia solo.

#### PENDIENTE

- **Decisión de Yesid: el art. 17 de la Ley 23 en la plantilla CL-G01.** La
  propuesta es dejar «DICHA AUTONOMÍA ESTÁ TAMBIÉN AMPARADA POR LA LEY 23 DE
  1981 (CÓDIGO DE ÉTICA MÉDICA)…», sin el artículo, como las otras dos.
  - El cambio va en el archivo del banco y, además, como corrección de la
    plantilla ya guardada en la base del PC. El arranque solo crea las
    plantillas que faltan, así que sin esa corrección la base del PC seguiría
    con el texto viejo.
  - Se hace igual que la corrección de la Res. 2641, del 05-10.
- **Decisión de Yesid: la estancia de la GL-4967.** Defenderla con la razón
  clínica de la epicrisis (folio y fecha) o aceptarla.

#### LO QUE SIGUE

- Con la respuesta de Yesid sobre el art. 17: corregir la plantilla en el
  archivo y en la base del PC, con su prueba.
