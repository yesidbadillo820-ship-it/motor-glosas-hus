### La tarifa del 106M02 de PROTEGER y la VDRL de SURA (24-11) (Claude Code)

A las 10 de la mañana Yesid reclamó, con razón: «aun no hemos ni radicado la
primera glosa». Se dejó quieto el análisis agrupado de «Analizar todos» (está a
medias en una copia de trabajo, sin subir) y se volvió a radicar. Yesid fusionó el
PR #1266, con los arreglos de PROTEGER y los permisos de la nube.

**PROTEGER, HUS0000574344: de dónde sale el $ 1.553.800 del día.** Yesid no quiere
que se le pida a otra área («no me pida que le pida a otros…», G-56). Se buscó en la
bitácora, en `docs/`, en los catálogos del motor, en las páginas 15 a 20 de la
Resolución 054 que él pegó hoy y en el libro del 17-11.

Lo comprobado:
- El 106M02 es el CUPS «internación en unidad de cuidado intermedio pediátrico
  paciente quemado». La tabla de homologación del motor
  (`app/data/cups_soat_homologacion.json.gz`) lo pasa al SOAT 38625, que vale
  100,44 UVB × $ 12.110 = $ 1.216.300 (Circular 047 de 2025). Es lo que pagó
  PROTEGER.
- El HUS cobra sus tarifas en salarios mínimos diarios (SMDLV), con su factor.
  Lo dice la Resolución 054 de 2026 en cada tabla, y su artículo doce dice que el
  valor se actualiza cada año con el salario mínimo. El $ 1.553.800 da 26,62 SMDLV
  (con el SMDLV de $ 58.375 que usa el motor, `app/services/uvb.py`).
- Ese código no está en el catálogo del HUS que tiene el motor: 2.594 códigos de
  las resoluciones 054, 124 y 283. La Unidad de Quemados de la 054 (pág. 17) solo
  crea las curaciones (869501H, H1 y H2).
- No es el SOAT antiguo en salarios mínimos. Las tablas SOAT de 2026 son las de
  antes multiplicadas por 4,2978 (así cuadra el 97,8 % de los códigos). Con eso, el
  38625 era 23,37 SMDLV, que hoy darían $ 1.364.200.
- En el DGH, la factura va con el plan de PROTEGER subsidiado. La tarifa la puso
  el manual que el DGH tiene para ese plan.

Lo que no cuadra: con la regla MG-06 (sin contrato, la tarifa institucional del
HUS como referencia y el SOAT supletorio), si el HUS no tiene adoptada esa tarifa
por resolución, lo que rige es el SOAT, que es lo que pagó PROTEGER. Por eso hace
falta la resolución que fija los 26,62 SMDLV.

Se le entregó a Yesid un comando que busca «106M02», «INTERMEDIO», «26,62»,
«1.553.8» y «QUEMAD» en todos los PDF, Excel, Word y ZIP de la carpeta de
resoluciones del HUS en `\\Prime` (solo lectura). Avisa cada 10 archivos y dice qué
páginas escaneadas no pudo leer. Se probó aquí con archivos armados a propósito.

**SURA ARL, HUS0000574652: lo que glosó y la resolución que propone Claude.** Del
libro del 17-11, hoja I:
- concepto 1, CL0101, sala de observación (5DSA01), $ 210.100: «la espera de los
  resultados de laboratorio clínico (VIH, VHB y VHC) no constituye, por sí sola,
  una indicación para facturar estancia en sala de observación»;
- conceptos 2 y 3, CL0801, VDRL (906915), $ 26.700 cada uno: «conforme a
  lineamientos técnicos vigentes del protocolo de riesgo biológico, dicha prueba
  no hace parte del tamizaje estándar para exposición laboral convencional».

La norma oficial es la Resolución 2468 de 2022 del Ministerio del Trabajo, que
adopta las guías de exposición a riesgo biológico. Se leyó el texto completo en
el normograma de la Cancillería:
- no nombra la VDRL ni la sífilis;
- la Guía III, para las ARL, en su numeral 5.1, dice: «Garantizar el
  asesoramiento y la asistencia, con disponibilidad de diagnóstico serológico
  temprano. Facilitar el acceso a la medicación en los casos necesarios en los
  plazos establecidos».

La resolución que propone Claude (falta que Yesid la apruebe):
- **Defender la observación ($ 210.100).** La propia ARL no objeta las pruebas
  de VIH, hepatitis B y hepatitis C. De su resultado depende la profilaxis, que
  la Guía III manda dar «en los plazos establecidos», y la observación es el tiempo
  de esa atención.
- **Aceptar las dos VDRL ($ 53.400).** Ni la guía oficial ni los protocolos de
  exposición laboral la traen, y defenderla con «el protocolo», sin nombrarlo, es
  lo que el control de calidad frena. Solo se defiende si la historia clínica dice
  que la fuente tenía sífilis o que fue exposición a fluidos sexuales.

#### PENDIENTE
- PROTEGER: correr el comando de búsqueda en el PC y pegar la salida. Con la
  resolución de los 26,62 SMDLV, se carga en el catálogo y el escrito la cita. Si
  no aparece, Yesid decide antes del 26-11. Sin aceptar nada, el escrito dice que
  el HUS aportará su tarifa y pide la conciliación.
- SURA: que Yesid apruebe la resolución. Vence el 27-11.
- El análisis agrupado («una vez por glosa igual», MG-22), a medias: el servidor
  ya copia la respuesta a los renglones gemelos con la plata de cada uno; falta
  la pantalla, las pruebas y la batería.

#### LO QUE SIGUE
- En el PC: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (ya con el
  #1266) y volver a analizar la HUS0000574344 con «⚖ Defender».
- SURA: «Refinar» del concepto 1 con los tres puntos de arriba; los conceptos 2 y
  3 en «✓ Aceptar 100%». Después, el PDF y la carpeta del GI.
