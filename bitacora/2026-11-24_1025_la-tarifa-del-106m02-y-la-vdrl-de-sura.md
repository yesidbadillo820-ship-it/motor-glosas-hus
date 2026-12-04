### La tarifa del 106M02 de PROTEGER y la VDRL de SURA (24-11) (Claude Code)

A las 10 de la mañana Yesid reclamó, con razón: «aun no hemos ni radicado la
primera glosa». Se dejó quieto el análisis agrupado de «Analizar todos» (está a
medias en una copia de trabajo, sin subir) y se volvió a radicar. Yesid fusionó el
PR #1266, con los arreglos de PROTEGER y los permisos de la nube.

**PROTEGER, HUS0000574344: de dónde sale el $ 1.553.800 del día.** Yesid no quiere
que se le pida a otra área («no me pida que le pida a otros…», G-56). Se buscó en la
bitácora, en `docs/`, en los catálogos del motor, en las páginas 15 a 20 de la
Resolución 054 que él pegó y en el libro del 17-11. Después, con un comando que
Yesid corrió en el PC, en los 404 archivos de la carpeta de resoluciones del HUS
en `\\Prime` (solo lectura).

Lo comprobado:
- El 106M02 es el CUPS «internación en unidad de cuidado intermedio pediátrico
  paciente quemado». La tabla de homologación del motor
  (`app/data/cups_soat_homologacion.json.gz`) lo pasa al SOAT 38625, que vale
  100,44 UVB × $ 12.110 = $ 1.216.300 (Circular 047 de 2025). Es lo que pagó
  PROTEGER.
- **La fuente que faltaba:** el Acuerdo de Junta Directiva del HUS No. 03 del 14 de
  febrero de 2018, artículo 1, parágrafo primero: «Los servicios de la Unidad de
  Quemados serán facturados a la tarifa establecida en el…». La frase se cortó en
  la salida. Lo citan dos documentos del HUS de 2020: «CONTRATACION 31 ENERO
  2020.docx» y «tarifas cups.docx». El PDF del acuerdo («ACUERDO No. 03 DE 2018
  (4).pdf») está escaneado y el comando no lo pudo leer.
- **Cómo lo cobra el HUS:** en su hoja «Manual Tarifario SOAT 2025 UVB
  OFICIAL.xlsx», el SOAT 38625 «Cuidado intermedio» va con el código 106M02 y con
  tres valores de 2025:
  - 26,64 salarios mínimos diarios (el Decreto 2423 de 1996): $ 1.264.100, que es
    26,64 × $ 47.450;
  - 23,37 UVT (el Decreto 2644 de 2022): $ 1.163.800;
  - 100,44 UVB: $ 1.160.300.
- Con el salario mínimo de 2026 ($ 1.750.905, $ 58.363,50 el día), 26,64 salarios
  dan $ 1.554.800. El HUS cobró $ 1.553.800: cuadra, salvo $ 1.000 de redondeo que
  todavía no se explica. El HUS cobra el 106M02 con el SOAT viejo en salarios
  mínimos.
- **Corrección de lo que se anotó en la mañana:** se escribió que el 38625 «era
  23,37 SMDLV». Estaba mal: 23,37 son UVT (Decreto 2644 de 2022). El valor viejo
  en salarios mínimos es 26,64.
- El primer comando se cortó a las 200 coincidencias, y desde el archivo 141 (de
  2025 en adelante: 2026, mallas de contratación, vigencias anteriores) ya no
  mostró nada. Fue error de Claude: buscaba palabras demasiado comunes
  («INTERMEDIO», «QUEMAD»), que salen en cientos de medicamentos e insumos. Se le
  entregó un segundo comando, con solo los términos exactos. También junta en un
  PDF los escaneados que hay que leer con los ojos: el Acuerdo 03 de 2018, el
  Acuerdo 03 de 2007 y la Resolución 450 de 2024 de internación.

Lo que decide la defensa: el texto completo del parágrafo.
- Si dice que la Unidad de Quemados se factura con el Decreto 2423 de 1996 en
  salarios mínimos, la tarifa la fijó la Junta y el HUS la defiende (MG-06: sin
  contrato, la tarifa institucional).
- Si dice «la tarifa SOAT vigente», el SOAT vigente en 2026 es el de UVB, que es
  justo lo que pagó PROTEGER, y la defensa no se sostiene.

Lo decide Yesid, con el texto a la vista.

**SURA ARL, HUS0000574652.** Del libro del 17-11, hoja I:
- concepto 1, CL0101, sala de observación (5DSA01), $ 210.100: «la espera de los
  resultados de laboratorio clínico (VIH, VHB y VHC) no constituye, por sí sola,
  una indicación para facturar estancia en sala de observación»;
- conceptos 2 y 3, CL0801, VDRL (906915), $ 26.700 cada uno: «conforme a
  lineamientos técnicos vigentes del protocolo de riesgo biológico, dicha prueba
  no hace parte del tamizaje estándar para exposición laboral convencional».

La norma oficial es la Resolución 2468 de 2022 del Ministerio del Trabajo, que
adopta las guías de exposición a riesgo biológico (texto completo leído en el
normograma de la Cancillería).
- No nombra la VDRL ni la sífilis.
- La Guía III, la de las ARL, en su numeral 5 dice que «se sugieren aspectos
  relevantes para la Administradora de Riesgos Laborales (ARL)». En el 5.1 dice
  que se debe promover, en cada empresa afiliada, la asignación de recursos para
  «Garantizar el asesoramiento y la asistencia, con disponibilidad de diagnóstico
  serológico temprano» y «Facilitar el acceso a la medicación en los casos
  necesarios en los plazos establecidos».
- En la mañana Claude dijo que el 5.1 «ordena» garantizar el diagnóstico. Era
  exagerado: es lo que la ARL debe promover. El texto del «Refinar» se corrigió.

La resolución que propone Claude (falta que Yesid la confirme):
- defender la observación ($ 210.100) con el 5.1 de la Guía III y el art. 17 de la
  Ley 1751 de 2015 (autonomía profesional);
- aceptar las dos VDRL ($ 53.400).

**Lo que salió al refinar.** Yesid abrió la factura en «Analizar» y usó «Refinar»
en la tarjeta de la glosa #9444. El instructivo de Claude («en el concepto 1,
Refinar») estaba mal dicho: esa tarjeta no es la del concepto 1, es la de la glosa
del libro. Resultado:
- el bloque del CL0101 quedó bien, salvo que cita «el artículo 17 del Código de
  Ética Médica (Ley 23 de 1981)». Ese artículo dice «La cronicidad o incurabilidad
  de la enfermedad no constituye motivo para que el médico prive de asistencia a
  un paciente» (normogramas de la Supersalud y de la Cancillería). No habla de
  autonomía;
- Refinar le puso la fecha de hoy al escrito de la #9444. Ese escrito (el de
  varios códigos, del 17-11) quedó más nuevo que las respuestas de los conceptos
  (23-11) y es el que iría al PDF (`manda_lo_de_los_conceptos`);
- y ese escrito trae, para la VDRL, «POR VALOR OBJETADO DEL VALOR OBJETADO
  CONSIGNADO EN EL EXPEDIENTE», y que la Res. 2284 de 2023 «exige un informe de par
  académico o auditor médico de la misma especialidad».

**De dónde salen esos errores (comprobado en el código):**
- **El «par académico».** Lo ordena el propio motor: `glosa_ia_prompts.py` (el
  bloque de «vicios»). A toda glosa CL o PE le pone «AUSENCIA DE CONCEPTO TECNICO
  ESPECIALIZADO… (Res. 2284/2023 Anexo Tecnico 3). Sin ese soporte la glosa es
  invalida», y le exige a la IA nombrar al menos un vicio. Es P-63 (14-10), sin
  decidir desde entonces. Ya salió en la GL-4683 y en otros casos.
  - El articulado de la Res. 2284 que se pudo leer (normogramas de la Supersalud y
    de la Alcaldía de Bogotá) no dice nada de «par», «especialidad» ni
    «pertinencia».
  - El Anexo 3 no está en esas páginas, y el PDF del Ministerio contestó «429,
    demasiadas peticiones».
- **La Ley 23.** El mismo archivo le da a la IA «Ley 23/1981 (Ética Médica): Art.
  1, Art. 11 (decisión independiente), Art. 12» y «PREVALENCIA DEL CRITERIO MÉDICO
  (Ley 23/1981 Art. 11…)». El art. 11 dice «La actitud del médico ante el paciente
  será siempre de apoyo…»: tampoco es la decisión independiente. El corpus del
  motor solo tiene el art. 34 de esa ley, así que el control de calidad no lo ve.
- **La frase del valor.** Es la frase neutra contra cifras inventadas: la IA
  escribió un valor que no estaba en la glosa y el motor lo cambió por esa frase,
  que quedó pegada a «DEL».

#### PENDIENTE
- PROTEGER (vence el 26-11): correr el segundo comando, subir el PDF de los
  escaneados y leer el parágrafo completo del Acuerdo 03 de 2018. Con eso Yesid
  decide; si se defiende, se carga el 106M02 en el catálogo del motor con su
  fuente.
- SURA (vence el 27-11): Yesid confirma lo de la VDRL, corre «Analizar todos» con
  los modos de cada concepto, refina el concepto 1 en su panel, revisa el PDF
  consolidado y radica.
- Motor, para arreglar con prueba y PR:
  1. P-63: quitar del prompt la orden del «concepto técnico especializado»
     mientras el motor no tenga el texto del Anexo 3 que lo diga (lo propuso
     Claude);
  2. Ley 23: corregir lo que el prompt dice de sus artículos y cargar en el corpus
     los arts. 10, 11, 12 y 17 con el texto oficial, para que el control de calidad
     los compare;
  3. PN-82: «Refinar» y «Re-analizar» en la tarjeta de una glosa del libro cuyos
     conceptos ya tienen respuesta cambian el escrito que va al PDF sin avisar;
  4. la frase neutra pegada a «DEL».
- Lo que ya estaba: el análisis agrupado (MG-24) a medias; el asistente del 91 %
  con 0 casos.

#### LO QUE SIGUE
- SURA: radicarla con el PDF consolidado de los tres conceptos.
- PROTEGER: leer el Acuerdo 03 de 2018 y que Yesid decida.
- Los cuatro arreglos del motor, en ese orden.
