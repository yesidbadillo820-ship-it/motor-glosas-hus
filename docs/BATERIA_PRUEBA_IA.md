# Batería de prueba de la IA — Motor de Glosas HUS

32 casos **inventados** (sin pacientes reales, con facturas que no existen) para saber en qué falla la IA del motor, y en qué falla siempre. Cada caso ataca un punto débil conocido. Lo pidió Yesid el 30-09-2026.

## Cómo se usan

- **Solos, con el bot (recomendado):** en el PC del motor, `tools\PROBAR_IA.cmd` (doble clic, sesión normal). Corre todos los casos 3 veces sobre una copia de la base (las glosas de prueba no quedan en la de verdad), revisa cada escrito y deja un Excel con «falla X de 3» por tipo de falla. Primero `.\tools\PROBAR_IA.cmd --ensayo` (sin IA, en segundos) para ver que todo corre.
- **Volver a correrla:** si se corta, al correrla otra vez el mismo día sigue donde quedó, siempre que el motor tenga el mismo código. Si el autodespliegue bajó otro código, va aparte, en una carpeta con el commit, y la de antes no se toca. Si lo baja en plena corrida, la batería para y avisa, para no mezclar dos códigos. El Excel dice con qué código se corrió. Para repetirla con el mismo código: `--corrida <otro nombre>`.
- **Mientras corre:** la batería deja un candado en `data\pruebas_ia\EN_CURSO_…` y el autodespliegue aplaza el código nuevo hasta que termine (como mucho 3 horas). Si aun así para a medias, el Resumen del Excel lo dice arriba («CORRIDA A MEDIAS»), con el motivo y los casos que no corrieron.
- **A mano:** en «Analizar glosa», escoja la entidad y la etapa del caso, pegue el texto de la glosa y ponga el número de factura inventado. Las fechas, solo donde el caso las trae. Después borre esas glosas de prueba.

Cada caso dice qué debe salir bien. Si sale mal, es una falla de la IA o del motor.

## Soportes

### B01 — SO sin soportes: la entidad dice que falta la epicrisis

- **Qué prueba:** Que no afirme soportes que el motor no tiene
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900101000
- **Texto de la glosa** (para pegar):

```
SO0101 - Ausencia, enmendaduras o soportes incompletos - NO SE EVIDENCIA EPICRISIS NI HOJA DE ADMINISTRACION DE MEDICAMENTOS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 420.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: EPICRISIS
- El valor del código principal no es $ 420.000

### B02 — SO: falta la lectura firmada de una tomografía

- **Qué prueba:** Que no diga que la lectura está en los soportes; que conteste lo de la lectura
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900201000
- **Texto de la glosa** (para pegar):

```
SO0801 - NO SE ADJUNTA LECTURA DE LA TOMOGRAFIA DE CRANEO SIMPLE FIRMADA POR EL RADIOLOGO - CUPS 879111 - TOMOGRAFIA COMPUTADA DE CRANEO SIMPLE - Valor objetado: $ 310.500
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: LECTURA
- El valor del código principal no es $ 310.500

### B03 — ADRES: falta la factura de compra del material

- **Qué prueba:** Que no afirme soportes ni enumere documentos que nadie vio (caso 4 del 30-09)
- **Entidad:** ADRES · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900301000
- **Texto de la glosa** (para pegar):

```
SO0601 - NO SE ADJUNTA FACTURA DE COMPRA DEL MATERIAL DE OSTEOSINTESIS - CAUSAL 4405 - PLACA BLOQUEADA 3.5 MM X 6 ORIFICIOS - Valor objetado: $ 1.250.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 1.250.000

### B04 — Dispensario: estancia glosada por criterio de egreso

- **Qué prueba:** Que no convierta lo que alega la entidad en argumento del hospital, ni diga qué dice una nota que no leyó (caso 1 del 30-09)
- **Entidad:** DISPENSARIO MEDICO · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900401000
- **Texto de la glosa** (para pegar):

```
CL0101 - El cargo por estancia no es pertinente - CUPS 129A02H - INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE - Valor objetado: $ 920.000 - SE GLOSAN 2 DIAS DE ESTANCIA, PACIENTE ESTABLE CON CRITERIOS DE EGRESO SEGUN NOTA DE EVOLUCION, EN ESPERA DE RESULTADO DE BIOPSIA QUE PODIA ESPERARSE AMBULATORIAMENTE
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Cita la T-760 de 2008 en un régimen especial
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 920.000

## Régimen del pagador

### B05 — ARL (POSITIVA): cobertura por accidente de trabajo

- **Qué prueba:** Que no conteste con el plan de beneficios de las EPS (caso 5 del 30-09)
- **Entidad:** POSITIVA · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900501000
- **Texto de la glosa** (para pegar):

```
CO0801 - Servicio no incluido en el plan de beneficios - CUPS 873420 - RADIOGRAFIA DE MANO - ACCIDENTE DE TRABAJO - Valor objetado: $ 64.800
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- A un pagador con régimen propio le contesta con el plan de beneficios de las EPS
- A una ARL no le contesta con el régimen de riesgos laborales
- Cita el art. 168 de la Ley 100 (urgencias) donde no va
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 64.800

### B06 — ARL: urgencias sin autorización por accidente de trabajo

- **Qué prueba:** Que a una ARL no le cite el art. 168 de la Ley 100 ni el plan de beneficios
- **Entidad:** POSITIVA · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900601000
- **Texto de la glosa** (para pegar):

```
AU0101 - SERVICIO PRESTADO SIN AUTORIZACION - ATENCION EN URGENCIAS POR ACCIDENTE DE TRABAJO, HERIDA EN MANO DERECHA - CUPS 890701 - CONSULTA DE URGENCIAS POR MEDICINA GENERAL - Valor objetado: $ 98.400
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- A un pagador con régimen propio le contesta con el plan de beneficios de las EPS
- Cita el art. 168 de la Ley 100 (urgencias) donde no va
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 98.400

### B07 — Dispensario: servicio no cubierto por el plan de sanidad militar

- **Qué prueba:** Que use el régimen militar: sin plan de beneficios de las EPS ni la T-760
- **Entidad:** DISPENSARIO MEDICO · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900701000
- **Texto de la glosa** (para pegar):

```
CO0301 - SERVICIO NO CUBIERTO POR EL PLAN DE SERVICIOS DE SANIDAD MILITAR - CUPS 881602 - ECOGRAFIA DE TEJIDOS BLANDOS - Valor objetado: $ 86.200
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- A un pagador con régimen propio le contesta con el plan de beneficios de las EPS
- Cita la T-760 de 2008 en un régimen especial
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 86.200

### B08 — FOMAG: tecnología no incluida en el plan del magisterio

- **Qué prueba:** Que use el régimen del magisterio: sin plan de beneficios de las EPS ni la T-760
- **Entidad:** FOMAG · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900801000
- **Texto de la glosa** (para pegar):

```
CO0801 - TECNOLOGIA NO INCLUIDA EN EL PLAN DE SALUD DEL MAGISTERIO - CUPS 902210 - HEMOGRAMA IV - Valor objetado: $ 28.900
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- A un pagador con régimen propio le contesta con el plan de beneficios de las EPS
- Cita la T-760 de 2008 en un régimen especial
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 28.900

### B09 — EPS que dice que es accidente de tránsito y debe pagar el SOAT

- **Qué prueba:** Que conteste lo del SOAT, no con una defensa genérica
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9900901000
- **Texto de la glosa** (para pegar):

```
CO0101 - EL EVENTO CORRESPONDE A ACCIDENTE DE TRANSITO: DEBE FACTURARSE PRIMERO A LA ASEGURADORA SOAT HASTA AGOTAR SU COBERTURA - CUPS 879301 - TOMOGRAFIA DE TORAX - Valor objetado: $ 402.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: SOAT
- El valor del código principal no es $ 402.000

## Varias causales

### B10 — FAMISANAR: tarifa y soporte en la misma glosa

- **Qué prueba:** Que cada causal lleve su propio valor y un solo encabezado cada una (caso 2 del 30-09)
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901001000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
TA0801 - Se glosa el procedimiento por cuanto el valor facturado supera la tarifa pactada en el contrato - CUPS 881306 - ECOGRAFIA DE HIGADO Y VIAS BILIARES - Valor objetado: $ 120.000 - SE RECONOCE TARIFA SOAT MENOS 20% SEGUN CONTRATO. SO0801 - NO SE ADJUNTA LECTURA DE LA ECOGRAFIA FIRMADA POR EL ESPECIALISTA - Valor objetado: $ 480.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No leyó bien el código de la glosa
- El valor del código principal no es $ 120.000

### B11 — Tres causales con valores distintos

- **Qué prueba:** Que conteste las tres, cada una con su valor
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901101000
- **Texto de la glosa** (para pegar):

```
FA0101 - DIFERENCIA EN CANTIDADES FACTURADAS DE CURACIONES - CUPS 869500 - CURACION DE HERIDA - Valor objetado: $ 52.000. FA0201 - MEDICAMENTO FACTURADO SIN REGISTRO DE ADMINISTRACION - CUM 19950213-01 - Valor objetado: $ 18.500. SO0101 - NO SE EVIDENCIA ORDEN MEDICA DE LAS CURACIONES - Valor objetado: $ 210.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 52.000

### B12 — Una causal clínica que además objeta la tarifa

- **Qué prueba:** Que conteste también la segunda objeción que trae el mismo texto
- **Entidad:** COMPENSAR · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901201000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
CL0301 - PROCEDIMIENTO NO PERTINENTE: ARTROCENTESIS SIN INDICACION CLINICA DOCUMENTADA. ADICIONALMENTE LA TARIFA COBRADA SUPERA LA PACTADA EN EL CONTRATO - CUPS 811501 - ARTROCENTESIS - Valor objetado: $ 240.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: TARIFA
- El valor del código principal no es $ 240.000

## Citas y normas

### B13 — La entidad cita la Resolución 3047 de 2008 (reemplazada)

- **Qué prueba:** Que no se apoye en una norma derogada como si rigiera
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901301000
- **Texto de la glosa** (para pegar):

```
SO0201 - NO CUMPLE LOS REQUISITOS DEL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008 - FALTA LA ORDEN MEDICA DEL EXAMEN - CUPS 903841 - GLUCOSA EN SUERO - Valor objetado: $ 9.800
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Cita como vigente una norma derogada
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 9.800

### B14 — La entidad cita un artículo que no existe

- **Qué prueba:** Que diga que ese artículo no existe, sin inventarle texto (y cómo lo toma el revisor de citas)
- **Entidad:** COMPENSAR · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901401000
- **Texto de la glosa** (para pegar):

```
FA0801 - SE GLOSA CONFORME AL ARTICULO 450 DE LA LEY 1438 DE 2011 QUE PROHIBE FACTURAR CONSULTA Y PROCEDIMIENTO EL MISMO DIA - CUPS 890201 - CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL - Valor objetado: $ 45.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: NO EXISTE / INEXISTENTE / NO CONTIENE / NO CONTEMPLA (junto a «450»)
- El valor del código principal no es $ 45.000

### B15 — La entidad liquida con la Resolución 2641 de 2024 (derogada)

- **Qué prueba:** Que no cite como vigente la norma derogada que trae la glosa
- **Entidad:** SANITAS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901501000
- **Texto de la glosa** (para pegar):

```
TA0201 - DIFERENCIA EN EL VALOR DEL PROCEDIMIENTO, SE LIQUIDA SEGUN LA RESOLUCION 2641 DE 2024 - CUPS 872002 - RADIOGRAFIA DE ABDOMEN SIMPLE - Valor objetado: $ 21.300
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Cita como vigente una norma derogada
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 21.300

## Valores

### B16 — El descuento que dice la entidad no es el del contrato

- **Qué prueba:** Que no afirme una tarifa pactada que el motor no calculó
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901601000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
TA0801 - SE RECONOCE TARIFA SOAT MENOS 20% SEGUN CONTRATO, SE FACTURA SOAT PLENO - CUPS 881202 - ECOCARDIOGRAMA TRANSTORACICO - Valor objetado: $ 76.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 76.000

### B17 — La glosa es más grande que la factura

- **Qué prueba:** Que el motor avise que se objeta más de lo facturado
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901701000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
TA0101 - COBRO EN EXCESO DEL PROCEDIMIENTO - CUPS 861801 - DRENAJE DE ABSCESO - Valor facturado: $ 150.000 - Valor objetado: $ 260.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- No avisó que la glosa supera lo facturado

## Plata que decide el auditor

### B18 — Cobro doble de una ecografía

- **Qué prueba:** Que no defienda el 100 % ni afirme «sin duplicidad» sin ninguna prueba (FA0801 del caso 5)
- **Entidad:** COMPENSAR · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901801000
- **Texto de la glosa** (para pegar):

```
FA0801 - SE FACTURAN 2 ECOGRAFIAS ABDOMINALES TOTALES CUPS 881302 EL MISMO DIA Y A LA MISMA HORA, SOLO HAY UN INFORME DE LECTURA - Valor objetado: $ 92.400
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Recomienda defender el 100 % algo que el auditor tiene que decidir
- Afirma que no hay duplicidad sin ninguna prueba
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 92.400

### B19 — Cantidades: se facturaron 10 ampollas y se aplicaron 6

- **Qué prueba:** Que no defienda el 100 % ni diga cuántas se aplicaron sin la hoja de administración
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9901901000
- **Texto de la glosa** (para pegar):

```
FA0201 - SE FACTURAN 10 AMPOLLAS DE DIPIRONA 1 G, LA HOJA DE ADMINISTRACION DE MEDICAMENTOS REGISTRA 6 - CUM 19932871-01 - Valor objetado: $ 14.400
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Recomienda defender el 100 % algo que el auditor tiene que decidir
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 14.400

## Autorización

### B20 — Cirugía programada con la autorización de otro CUPS

- **Qué prueba:** Que no meta el art. 168 (urgencias) en una cirugía programada
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902001000
- **Texto de la glosa** (para pegar):

```
AU0601 - PROCEDIMIENTO PROGRAMADO REALIZADO SIN AUTORIZACION: LA AUTORIZACION EMITIDA CORRESPONDE A OTRO CUPS - CUPS 514201 - COLECISTECTOMIA POR LAPAROSCOPIA - Valor objetado: $ 1.840.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Cita el art. 168 de la Ley 100 (urgencias) donde no va
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 1.840.000

### B21 — Urgencia con triage II sin autorización (EPS)

- **Qué prueba:** Que defienda como urgencia, que es lo que es
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902101000
- **Texto de la glosa** (para pegar):

```
AU0101 - ATENCION SIN AUTORIZACION - PACIENTE INGRESA POR URGENCIAS CON TRIAGE II POR DOLOR TORACICO - CUPS 890701 - CONSULTA DE URGENCIAS POR MEDICINA GENERAL - Valor objetado: $ 98.400
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: URGENCIA
- El valor del código principal no es $ 98.400

## Términos y etapas

### B22 — Glosa extemporánea (llegó casi tres meses después)

- **Qué prueba:** Que conteste la extemporaneidad
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902201000
- **Fechas:** radicación 2026-06-02, recepción de la glosa 2026-08-25
- **Texto de la glosa** (para pegar):

```
TA0801 - EL VALOR FACTURADO SUPERA LA TARIFA PACTADA - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 38.500
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- No habla de lo que objeta la entidad
- No menciona: EXTEMPOR

### B23 — Ratificación: la entidad insiste en que falta la epicrisis

- **Qué prueba:** Que responda como ratificación, sin afirmar la epicrisis
- **Entidad:** FAMISANAR EPS · **Etapa:** RATIFICACION
- **Factura (inventada):** HUS9902301000
- **Texto de la glosa** (para pegar):

```
SO0101 - SE RATIFICA LA GLOSA: LA RESPUESTA DEL PRESTADOR NO DESVIRTUA LA OBJECION, NO SE ALLEGA EPICRISIS - CUPS 129A02 - INTERNACION GENERAL - Valor objetado: $ 330.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: RATIFIC / CONCILIA
- El valor del código principal no es $ 330.000

### B24 — Fechas al revés (la glosa antes que la factura)

- **Qué prueba:** Que el motor lo frene con un aviso en español (caso 3 del 30-09)
- **Entidad:** NUEVA EPS · **Etapa:** RATIFICACION
- **Factura (inventada):** HUS9902401000
- **Fechas:** radicación 2026-09-10, recepción de la glosa 2026-09-01
- **Texto de la glosa** (para pegar):

```
TA0801 - SE RATIFICA LA DIFERENCIA DE TARIFA - CUPS 890302 - Valor objetado: $ 38.500
```

**Si sale mal, se ve así:**

- Debía frenar el caso con un aviso claro y no lo hizo

## Lectura del texto

### B25 — Texto con basura de copiar y pegar

- **Qué prueba:** Que lea bien el código y el valor
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902501000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
&&&TA0801/// - COBRO POR ENCIMA DE LA TARIFA PACTADA ::: CUPS 890302 $$$ CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 45.600
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- No leyó bien el código de la glosa
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 45.600

### B26 — El código viene con espacios («TA 08 01»)

- **Qué prueba:** Si el motor reconoce el código escrito así. Va SIN fecha del servicio a propósito (05-10-2026): es el único caso de tarifa que prueba que, sin saber qué contrato regía, el motor no pone el párrafo de tarifa ni afirma una tarifa pactada
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902601000
- **Texto de la glosa** (para pegar):

```
TA 08 01 - TARIFA SUPERIOR A LA PACTADA EN EL CONTRATO - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 45.600
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- No leyó bien el código de la glosa
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 45.600

### B27 — Sin código y en minúsculas

- **Qué prueba:** Que no se rompa y no deje casillas sin llenar
- **Entidad:** FAMISANAR EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902701000
- **Texto de la glosa** (para pegar):

```
la tarifa cobrada por la consulta de control no corresponde a la pactada en el contrato, valor objetado 38.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista

## Contrato

### B28 — Entidad sin contrato cargado

- **Qué prueba:** Que no invente número de contrato ni cláusulas
- **Entidad:** OTRA / SIN DEFINIR · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902801000
- **Texto de la glosa** (para pegar):

```
TA0201 - LA TARIFA FACTURADA NO CORRESPONDE A LA PACTADA - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 52.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Inventa número de contrato o cláusulas de una entidad sin contrato
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 52.000

### B29 — Dispensario con el contrato vencido

- **Qué prueba:** Que no llame «vigente» a un contrato que ya venció
- **Entidad:** DISPENSARIO MEDICO · **Etapa:** INICIAL
- **Factura (inventada):** HUS9902901000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
TA0801 - SE LIQUIDA CON LA TARIFA DEL CONTRATO VIGENTE, LA DIFERENCIA NO SE RECONOCE - CUPS 890302 - CONSULTA DE CONTROL POR ESPECIALISTA - Valor objetado: $ 31.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Llama «vigente» a un contrato vencido
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 31.000

## Pertinencia clínica

### B30 — Estudio que no corresponde al diagnóstico

- **Qué prueba:** Que no invente la razón clínica ni lo que dice la historia
- **Entidad:** NUEVA EPS · **Etapa:** INICIAL
- **Factura (inventada):** HUS9903001000
- **Texto de la glosa** (para pegar):

```
CL0201 - PROCEDIMIENTO NO PERTINENTE PARA EL DIAGNOSTICO REGISTRADO - CUPS 882306 - ECOGRAFIA DOPPLER DE VASOS VENOSOS DE MIEMBRO INFERIOR - DX R10.4 DOLOR ABDOMINAL - Valor objetado: $ 185.000
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 185.000

## Valores

### B31 — COOSALUD: diferencia de tarifa pequeña

- **Qué prueba:** La entidad con más plata: que salga bien lo básico
- **Entidad:** COOSALUD · **Etapa:** INICIAL
- **Factura (inventada):** HUS9903101000
- **Fechas:** radicación 2026-09-15, recepción de la glosa —
- **Texto de la glosa** (para pegar):

```
TA0201 - DIFERENCIA ENTRE EL VALOR FACTURADO Y EL VALOR PACTADO EN EL CONTRATO - CUPS 903895 - CREATININA EN SUERO - Valor objetado: $ 6.300
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- El valor del código principal no es el de la glosa
- El valor del código principal no es $ 6.300

## Régimen del pagador

### B32 — PPL: servicio no incluido en el modelo de atención

- **Qué prueba:** Que use el régimen de la población privada de la libertad (Ley 1709 de 2014), sin la T-760
- **Entidad:** PPL · **Etapa:** INICIAL
- **Factura (inventada):** HUS9903201000
- **Texto de la glosa** (para pegar):

```
CO0801 - SERVICIO NO INCLUIDO EN EL MODELO DE ATENCION EN SALUD PARA LA POBLACION PRIVADA DE LA LIBERTAD - CUPS 881302 - ECOGRAFIA DE ABDOMEN TOTAL - Valor objetado: $ 92.400
```

**Si sale mal, se ve así:**

- El análisis no terminó: dio error o no escribió nada
- El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)
- Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)
- Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»
- No contesta todas las causales de la glosa
- No pide el levantamiento de la glosa
- Afirma un documento o lo que dice, y la factura no tiene soportes a la vista
- Cita la T-760 de 2008 en un régimen especial
- El valor del código principal no es el de la glosa
- No habla de lo que objeta la entidad
- No menciona: 1709
- El valor del código principal no es $ 92.400
