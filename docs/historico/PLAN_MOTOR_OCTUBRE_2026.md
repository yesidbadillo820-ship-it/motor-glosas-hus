# Plan: el Motor de Glosas confiable — octubre 2026

Escrito el 07-10-2026 a pedido de Yesid, auditor de Cartera del HUS:

> «quiero otro plan detallado para mejorar e implementar el motor como el que
> le pedí chats atrás, ojalá en un Word»

Este plan **pone al día y reemplaza** el del 30-09-2026
(`docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md`), que queda como historia. Sale de
comparar aquel plan con lo que hay hoy en el código (versión `40f87cf5`,
fusionada en el PR #920 el 07-10), con las tres baterías de prueba de la IA
(30-09, 05-10 y 06-10), con las dos repeticiones de las 205 glosas grabadas
en el PC (07-10) y con la bitácora. Cada número dice de dónde salió, aquí o
en el anexo (la fuente de cada paso de la sección 8 está en el anexo F). Lo
que no se pudo comprobar dice «sin comprobar».

**Cómo se usa:** cada sesión que trabaje en el motor toma el siguiente paso
sin hacer de la sección 8. Cuando queda hecho **y probado** (control local en
VERDE y un caso real), lo marca aquí con fecha y evidencia y lo anota en su
archivo de `bitacora/`. Lo que le toca a Yesid (sección 9) no lo decide
ninguna sesión: se le entrega la propuesta lista. Lo que Yesid ya decidió
(9.0) no se reabre sin él.

---

## 1. En diez líneas

1. **El motor ya casi no deja pasar un escrito malo como bueno, pero el
   escrito sigue saliendo malo.** En la última batería, 72 de 78 análisis
   quedaron NO LISTO, y de los 6 LISTO, 2 traían entre comillas una
   «cláusula 5» inventada (con el revisor de citas de hoy, esas dos ya salen
   con hallazgo grave; falta probarlo en el motor completo).
2. **El escrito lo sigue redactando la IA (Groq)** con un prompt de unas
   60.000 letras de instrucciones más unas 13.000 del caso (72.500 a 75.700 en
   total, sin soportes), y el motor lo corrige después. Anthropic está
   bloqueado por la red del hospital y Gemini no tiene saldo: **hoy el motor
   no lee ningún soporte escaneado.**
3. **La Fase 0 del plan del 30-09 está hecha.** Las que cambiaban quién
   escribe (leer sin IA, hechos, generador, candado) no han empezado, salvo
   la cuenta de tarifas (TA), que ya la pone el motor.
4. **La regla «no se agrega una red sin retirar otra» no se cumplió:** en el
   archivo principal del análisis, las reescrituras del texto pasaron de 204
   (17-09) a 237 (hoy) y los patrones de texto de 207 a 250 (estos cuentan
   también los que solo leen o frenan); solo se retiró una red. Cada arreglo
   bueno dejó una pieza más encima.
5. **Primero se cierran las puertas** (fase 1): hoy un escrito NO LISTO se
   puede marcar respondido, imprimir como radicable, mandar en el Excel y, ya
   marcado, subirlo al portal con el robot.
6. **Después se arregla la vara de medir** (fase 2): el juego dorado solo
   tiene papeles de 2 facturas, de CO y TA; ninguno de SO, AU, CL ni FA.
7. **Luego se lee todo sin IA** (fase 3): Tesseract, que ya corre en el PC con
   otro bot, y el texto completo de cada página (hoy un PDF de más de 4
   páginas llega recortado a 7.000 letras).
8. **Con los hechos y su folio, el motor escribe familia por familia** (fases
   4 y 5); la IA solo pule, con un candado (fase 6), y las redes se retiran
   (fase 7).
9. **«100 % fiable» se mide con tres ceros:** cero LISTO con defecto, cero
   citas inventadas en un LISTO, cero caminos para radicar un NO LISTO. Hoy:
   6 de 19 LISTO malos (05-10) y 2 de 6 (06-10).
10. **Costo en IA de pago: cero.** Hay 38 decisiones que son de Yesid
    (sección 9) y 14 que ya tomó y el motor tiene que respetar (9.0); las
    cinco del grupo A destraban casi todo el plan.

### Palabras de este plan

| Palabra | Qué quiere decir aquí |
|---|---|
| Red | Pieza del motor que corrige el texto de la IA después de escrito (borra, cambia o reacomoda frases) |
| Patrón / reescritura | Lo que usa una red: el patrón busca un pedazo de texto; la reescritura lo cambia por otro |
| Freno | Control que deja el escrito NO LISTO y dice por qué |
| Prompt | Las instrucciones que se le mandan a la IA junto con los datos del caso |
| OCR | Programa que lee el texto de una página escaneada (aquí, Tesseract) |
| Juego dorado | Papeles reales guardados para probar el motor gratis, sin llamar a la IA |
| Batería | Casos inventados, sin pacientes, que se le pasan a la IA para ver en qué falla |
| Repetición | Volver a pasar las glosas grabadas en el PC por el motor nuevo, sin llamar a la IA |
| Folio | El documento y la página del soporte de donde sale un dato |

---

## 2. Dónde estamos hoy (07-10-2026)

### 2.1 El motor por dentro

- El archivo que corrige lo que escribe la IA tenía 204 reescrituras de texto
  el 17-09 y hoy tiene 237 (250 patrones, contando los que solo leen o frenan).
- Tiene 21 frenos que buscan frases, más el del revisor de citas: deciden si
  un escrito sale NO LISTO (el 17-09 eran 13, más el del revisor).
- Hay 16.980 pruebas automáticas. El detalle, con su fuente, en el anexo B.

### 2.2 Lo que dicen las baterías de prueba de la IA

Casos inventados, sin pacientes; cada uno se corre 3 veces con el motor del PC.

| | 30-09 | 05-10 | 06-10 (nueva) |
|---|---|---|---|
| Análisis y duración | 96 en 39 min | 96 en 47 min | 78 en 25 min |
| Escritos de Groq / texto fijo | 81 / 12 | 81 / 12 | 63 / 15 |
| NO LISTO | 77 | 77 | 72 |
| Con «falta el soporte» entre los motivos (propio de la prueba) | 75 | 75 | 63 |
| NO LISTO solo por ese motivo | 26 | 49 | 28 |
| Con alguna falla en los chequeos | 32 | 20 | 25 |
| Citas graves | 19 % | 17 % | 22 % |
| Afirma soportes que no hay | 3 % | 6 % | 29 % |
| No contesta lo que se objeta | 26 % | 11 % | 13 % |
| Régimen equivocado | 5 de 12 | 0 de 12 | 1 de 12 |
| Escritos de Groq con hallazgo grave, revisor de hoy (aproximado) | 28 de 81 | 38 de 81 | 22 de 63 |

Fuente: hojas Resumen, Detalle y Escritos de cada `volcado.json` (anexo C).
Los renglones de «falta el soporte» salen de partir por punto y coma la
columna «Por qué quedó NO LISTO». La última fila se volvió a correr hoy
(anexo B) y dio igual; es aproximada porque corre sin la base de cláusulas.
Ya no falla en ninguna: el valor del código, un encabezado por código,
marcas sin llenar, contestar cada causal, la Res. 2641 como plan de
beneficios.

### 2.3 Lo que dicen las glosas reales

- **Medición del 30-09** (90 días; `BITACORA.md:1458-1530`): 4.691 conceptos
  por $7.679M; 1.429 ($6.858M) son la cola de recepción, sin código. Lo
  analizado: TA 2.078 ($314M, el 85 % escrito sin IA, con texto fijo o
  plantilla), SO 121 ($251M), AU 428 ($173M), CO 520 ($41M), CL 31 ($22M),
  FA 84 ($20M). COOSALUD es el 59,7 % de los conceptos y el 81 % de la plata,
  casi toda en la cola de recepción sin código (962 de esos 1.429 conceptos
  son suyos); su parte en lo que el motor analiza está sin medir.
- **Escritos reales VALIDADO o ENVIAR que no se podían radicar:** al menos 14
  entre el 28-09 y el 06-10 (cifra aproximada, sin lista completa; 5 de
  ellos, del 28-09, en `BITACORA.md:2847-2856`). Se arreglaron o ahora se
  frenan, menos el escrito que le da la razón a la entidad (GL-4677, 4680,
  4684) y el dato clínico inventado (GL-4958).
- **HUS0000538275:** al menos 10 corridas; el CL0101 no contestó la estancia
  en ninguna (GL-4641 a GL-4967). Hoy el freno lo detiene, con razón: falta
  un dato de la epicrisis, no código.
- **Repetición de las 205 glosas grabadas (07-10, sin IA):** 41/37 iguales,
  11/10 cambiaron, 152/157 peores, 1 no se pudo. De 150 bloqueos nuevos, 146
  son «falta la fecha del servicio» (143 del Dispensario). Causa probable,
  sin comprobar: que entraron por la importación masiva con las fechas del
  lote escritas y esas fechas no llegaban al motor (arreglado en el #912 para
  lo que se importe desde entonces). Lo confirma Yesid
  (`bitacora/2026-10-07_0927…md:33-34`). Hubo 73 hallazgos de cita literal
  falsa en 43 glosas; de las 59 nuevas, leídas una por una, unas 45 son
  inventadas de verdad (`bitacora/2026-10-07_1044…md:13-20`). Ojo: en 191 y
  192 glosas el prompt ya no es el grabado; la repetición mide redes y
  frenos, no el prompt.

### 2.4 Cómo corre en el PC

- Una tarea de Windows revisa cada 5 minutos y, cada vez que llega código
  nuevo, deja el PC igual al repositorio (borra lo que se haya cambiado ahí),
  instala y reinicia (`tools/autodeploy_motor_local.cmd:105-107`, `:223`,
  `:278`, `:287`).
- **Nada frena código malo antes del PC.** El CI de GitHub no arranca desde
  el 15-09: GitHub dice que fallaron pagos recientes o que hay que subir el
  límite de gasto (no dice cuál). Después de reiniciar solo se mira que el
  proceso exista. El único control es el VERIFICAR local.
- Las copias de la base van a D:, del mismo PC; no hay copia fuera ni prueba
  de restauración. Los registros se borran enteros al pasar de 5 MB.
- **El disco C: casi se llena:** el 07-10 llegó a 0,81 GB libres (en unos dos
  días el motor ya no habría podido guardar en la base); tras la limpieza
  quedó con 9,08 GB (`bitacora/2026-10-07_0937_espacio…md:17`, `:51`).

### 2.5 Lo que dicen las respuestas reales del DGH (agregado el 07-10, tarde)

Yesid pasó dos exportes del trámite de objeción del DGH (N° 2 y N° 3):
12.686 conceptos, 2.106 facturas, $1.645 millones objetados. Se revisaron por
programa y texto por texto, con los hallazgos graves verificados en contra
(`bitacora/2026-10-07_1639_revision…md`).
- **El área responde con plantillas:** el N° 2 usa 33 textos para 8.332
  conceptos. Es la prueba de que el camino de este plan (el motor escribe con
  plantilla aprobada + datos) es el que el área ya usa a mano.
- **Pero las plantillas reales contestan de frente la causal solo en el 5,5 %
  de los conceptos respondidos** (608 de 11.015). La más usada (4.500
  conceptos de COOSALUD) defiende la tarifa en general, sin decir si hubo
  recargo ni dar la cuenta. Por eso el motor no debe copiarlas tal cual: la
  plantilla pone la forma; los datos del caso (la cuenta, el soporte con su
  folio, la fecha) ponen la respuesta.
- **Normas que repiten las plantillas reales:**
  - la Res. 2641 de 2024 como plan de beneficios;
  - las Res. 3047 de 2008 y 4331 de 2012, derogadas;
  - el «art. 48 de la Ley 1751», que no existe;
  - el art. 20 del Decreto 4747 para el trámite de glosas (es el 23);
  - la NOTA que le atribuye al art. 57 de la Ley 1438 la «aceptación tácita».

  Son las mismas que el motor ya aprendió a no repetir (D37).
- **Códigos de respuesta:** el área usa RE9901 para «no acepta», aunque su
  nombre oficial dice «la glosa siendo justificada ha podido ser subsanada
  totalmente»; el N° 3 usa también RE9602 en 990 conceptos (D36).

---

## 3. Qué se cumplió del plan del 30-09

| Paso | Estado al 07-10 | Evidencia |
|---|---|---|
| 0.1 Aviso sin soportes, un encabezado, fechas | Hecho | PR #844 |
| 0.2 Cada causal con su valor | Hecho | PR #846 |
| 0.3 A una ARL no le llegan normas del plan de beneficios | Hecho (el plan decía «en la rama»); extendido a Dispensario, FOMAG, PPL y Policía | PR #847, #850, #858. Ojo: N11-1 y N11-2 (ARL) salieron LISTO con una cláusula inventada entre comillas |
| 0.4 El revisor no repite el aviso | Hecho | `citation_verifier.py:178-192` |
| 0.5 Medir dónde está la plata | Hecho | `tools/CONTAR_GLOSAS_POR_FAMILIA.cmd` |
| 0.6 Qué contestaron los bots | Descartado por Yesid | plan del 30-09, renglón 144 |
| 0.7 Citas «textuales» con la referencia detrás | Hecho y ampliado | `citation_verifier.py:353` |
| 0.8 Batería de prueba de la IA | Hecho: 32 + 26 casos, corrida tres veces | `tools/probar_ia.py` |
| Decisiones: Res. 2641 y las 14 plantillas que afirman soportes | Hechas | `plantillas_hus_base.json` sin «2641»; `few_shot_gold.py:63-98` |
| Decisiones: «concepto técnico» y art. 17 de la Ley 23 | Abiertas | `glosa_ia_prompts.py:1283`; `plantillas_hus_base.json:327` |
| Decisión: HUS0000548749 (vencía el 02-10) | Sin comprobar si se radicó | nada posterior al 30-09 |
| 1.1 OCR local | No empezado | `pdf_service.py:138-220` sigue con Anthropic → Gemini |
| 1.2 Mapa de folios local | No empezado (lo arma Groq con el texto) | `forense_con_groq.py` |
| 1.3 MEDIR_LECTURA_LOCAL | No existe | `ls tools` |
| 2 Hechos con documento y página | No empezado | no existe `class Hecho` |
| 3.2 TA | **Parcial:** cuenta con el anexo y la tabla SOAT 2026; faltan cirugías por grupo, salarios mínimos y el régimen de COOSALUD | `generador/tarifas.py` (489 renglones) |
| 3.2 SO, FA, AU, CO | Parcial: arreglos de prompt y frenos, sin generador | anexo A |
| 3.2 CL | No empezado | GL-4967 |
| 3.3 «Decide el auditor» | Parcial: avisa en 2 casos (cobro doble y cuenta de tarifa que favorece a la entidad), sin las dos salidas armadas | `glosa_service.py:17685`, `:17875` |
| 3.4 Un solo sitio arma el escrito | No empezado | — |
| 4 Candado y modelo local | No empezado | ni `verificar_que_no_agrega` ni Ollama |
| 5 Retirar redes | Al revés: 1 retirada; los patrones subieron de 207 a 250 y las reescrituras de 204 a 237 | anexo B |
| 6 Tablero; juego dorado | No existe; el dorado no creció | — |
| 6 Los cinco casos como pruebas fijas | 4 de 5 (falta GL-4687) | ninguna prueba nombra la 999904 |
| 7 Contratos en PDF, asistente | No empezado | `extractor_clausulas_contrato.py` |

Del plan del 30-09 se mantienen, aunque no se hayan empezado: el plan B del
OCR (3.3), los soportes de procedimientos, estancia y diagnóstico (4.5) y la
medida de cuántos escritos corrigió el auditor a mano (U3b).

**Lo que cambió en el camino:** se empezó por TA y no por SO, porque la
batería del 30-09 mostró que la IA nunca escribía la cuenta (Yesid lo
aprobó). El trabajo fue «batería → arreglos aprobados uno por uno →
repetición»; cerró muchos defectos, pero cada uno con una pieza más. El 06-10
Yesid fijó el alcance: «solo encargarte del motor y que todo funcione al pie
de la letra» (`bitacora/2026-10-06_0831…md:3-4`). No hay en la bitácora una
decisión de aplazar las fases 1 a 3: este plan las retoma (D1).

---

## 4. Lo que más falla hoy

| # | Defecto | Cuánto | De quién | Familias | Lo ataca |
|---|---|---|---|---|---|
| 1 | Citas literales inventadas | 73 hallazgos en 43 glosas (2.ª repetición); 16 a 28 escritos por batería | IA (el motor solo frena) | TA, AU, SO, FA | 5.1, 6.1 |
| 2 | Le atribuye a una norma lo que no dice: «art. 57: diez días», Ley 100 art. 2 como regla de tarifas, Res. 2284 | Por batería (30-09, 05-10, 06-10): art. 57, 11, 17 y 10 escritos; Ley 100 art. 2 como regla de tarifas, 3, 11 y 7; Res. 2284, 9, 21 y 14. La Ley 100 art. 2, citada por cualquier motivo y no verificable en el corpus: 29 escritos del 05-10 y 06-10 | IA + hueco de datos (el motor no tiene esos artículos) | todas | 5.1, 6.1 |
| 3 | Afirma soportes o hechos clínicos que nadie vio | 29 % en la batería del 06-10; GL-4958 | IA | SO, FA, AU, CL | fases 3-4, 5.3 |
| 4 | No contesta lo que se objeta, o le da la razón a la entidad | 11-13 %; GL-4677, 4680, 4684, 4967 | IA + falta el dato clínico | CL, AU, FA | 4.1, 5.7, 5.8 |
| 5 | En tarifa afirma el valor sin la cuenta | 8, 11 y 6 escritos | mixto: en N16, N22, N25 el motor no puso su párrafo (causa sin comprobar) | TA | 5.2 |
| 6 | NO LISTO por falta de la fecha del servicio | 146 de 150 bloqueos nuevos | causa probable, sin comprobar: la importación masiva no pasaba las fechas del lote (arreglada en el #912 para lo nuevo); lo confirma Yesid | TA 113, SO 17, FA 9, AU 6, CO 1 | D28 |
| 7 | Texto aprobado o del prompt con un error que sale siempre | art. 17 de la Ley 23 en el 100 % de los CL (21 de 21) | motor; lo decide Yesid | CL y todas | 1.9 |
| 8 | Contenido de contrato inventado, sin comillas | la vigencia del contrato en N11-1; B07-2, B08-2, B32, GL-4685, GL-4895 | IA; sin freno (decisión del 05-10) | CO, TA | 6.1 |
| 9 | Frases rotas por las redes | Los dos casos conocidos («CORRESPONDE AL Y EL» y el verbo comido por la red de EPS) están arreglados (05-10 y #909) y siguen en 5 papeles grabados del dorado. Hoy, sin casos nuevos medidos (06-10: 0 fallas de 12) | motor | todas | 1.4, fase 7 |
| 10 | Lee mal datos del caso («19 FR» como drenes, FMQ943 como mamoplastia) | GL-4642, 4647, 4652, 4958 | IA; dato del material agregado el 06-10, sin corrida real | SO, AU | 4.3 |
| 11 | Un NO LISTO se puede marcar respondido, imprimir, ir al Excel con ⛔ o, ya marcado, subirse al portal | 5 caminos + PDF + Excel + radicación en portales (libro y Excel al portal) + reanálisis en lote (sin comprobar) | motor | todas | 1.1, 1.2 |

---

## 5. Qué hace hoy la IA en el motor, y qué la reemplaza

| Para qué | Hoy | Con este plan ($0) |
|---|---|---|
| Texto de un PDF con texto | Sin IA, recortado a 7.000 letras | Completo, página por página (3.2) |
| Leer un escaneado | Anthropic → Gemini: **hoy no lee nada** | Tesseract en el PC (3.3) |
| Mapa de folios | Anthropic y Gemini fallan; Groq solo con el texto | Mapa local (3.4) |
| Datos clínicos del caso | La IA al escribir, sin comprobar | Extractores con folio (fase 4) |
| Escribir (5 llamadas por análisis) | Groq y tres modelos de respaldo | El motor por familia (5); la IA pule (6) |
| Cuenta de tarifa | **El motor**, dentro del escrito de Groq | Igual, en el escrito del motor |
| Textos fijos (extemporánea, ratificación, factura de compra) | **Sin IA** | Igual |
| Cláusulas de un contrato en PDF; asistente; búsqueda | IA de Anthropic | Fase 8 |

Fuente: los 11 archivos de `app/` con llamadas directas a una IA (anexo B);
el nombre de cada pieza, en el anexo A.

---

## 6. Las tres reglas que cambian todo

> **1. El motor arma el escrito. La IA, si existe, solo lo pule.**

Es la regla del 30-09, todavía sin aplicar. Un número, fecha, código, norma
o documento que no esté en los datos no entra al escrito.

> **2. Lo que el motor sabe va como dato, no como frase dentro del escrito.**

Hoy el NO LISTO se decide buscando 21 frases en mayúsculas dentro del mismo
texto, más el revisor de citas, y los avisos del motor viajan en esa misma
cadena: antes de revisar las citas, el motor tiene que separar sus propios
avisos del texto de la IA (anexo F). Ya pasó que el revisor leyó un aviso del
motor como texto del hospital. Y como el veredicto no se guarda, una glosa
NO LISTO se puede marcar respondida.

> **3. Una pieza nueva sobre el escrito solo entra si sale otra, y una prueba
> lo vigila.**

La regla estaba en `CLAUDE.md`, pero nadie la contaba: en veinte días las
reescrituras pasaron de 204 a 237 y los patrones de 207 a 250, a veces con la
razón «no es una red nueva: es ésta, mirando lo que antes no miraba».

Hoy:

```
glosa + soportes recortados → prompt de ~75.000 letras (60.000 de instrucciones)
  → Groq escribe → ~37 pasos de limpieza en cadena
  → 21 frenos que buscan frases + el del revisor de citas → pantalla
```

Con este plan:

```
glosa, soportes completos (con OCR), contrato, RIPS y factura
          ↓
  HECHOS CON FOLIO (documento, página, frase)
          ↓
  REGLAS POR FAMILIA + PLANTILLA APROBADA del banco HUS
          ↓
  ESCRITO DEL MOTOR (cada frase sabe de dónde salió)
          ↓
  [opcional] la IA pule → CANDADO: si agrega un dato, se descarta
          ↓
  VEREDICTO GUARDADO COMO DATO (LISTO / DECIDE EL AUDITOR / NO LISTO)
```

---

## 7. La meta: qué quiere decir «100 % fiable» y cómo se mide

**Fiable** quiere decir: (1) ningún escrito que el motor deje radicar (LISTO
o VALIDADO) tiene un defecto que lo haga no radicable, y (2) ningún NO LISTO
puede salir del hospital por descuido. Cuántos salen listos sin IA mide
**utilidad**: un motor que frena todo es fiable pero no ayuda.

| # | Indicador | Cómo se mide | Hoy | Meta propuesta (la fija Yesid con el primer tablero) |
|---|---|---|---|---|
| F1 | LISTO con defecto | leer uno por uno los LISTO de la batería y de las corridas reales | 6 de 19 (05-10); 2 de 6 (06-10), con el código de cada día | 0 |
| F2 | Cita o contenido inventado en un LISTO | revisor en la revisión final + lectura | 05-10: 5 (B32×3, B07-2, B08-2); 06-10: 2 (N11-1, N11-2). Con el revisor de hoy, las dos de N11 ya salen con hallazgo ALTA (falta probarlas en el motor completo) | 0 |
| F3 | Reales VALIDADO o ENVIAR no radicables | bitácora de cada corrida real | ≥14 (28-09 a 06-10; aproximada, sin lista completa) | 0 en el mes |
| F4 | Caminos para que salga un NO LISTO | una prueba por camino | 5 caminos + PDF + Excel + radicación en portales (libro y Excel al portal) + reanálisis en lote (sin comprobar) | 0 |
| F5 | Repetición de las glosas grabadas | corre sola tras cada actualización | a mano; «peores» sin explicar: sin comprobar | sola; 0 sin explicar |
| U1 | Escritos de la IA con hallazgo grave | revisor de hoy sobre la batería | 60 de 144 (42 %) en las dos últimas | menos del 5 % |
| U2 | Conceptos LISTO sin IA, por familia | tablero (2.3) | TA escrito sin IA en el 85 % (1.769 de 2.078, 30-09). Cuántos salieron LISTO: sin medir; las demás familias, sin medir | TA ≥ 90 %; las demás, con el primer tablero |
| U3 | Bloqueos por falta de fecha | repetición | 146 de 150 | 0 en lo importado desde el #912, si Yesid confirma que la causa era la importación masiva (D28) |
| U3b | Escritos que el auditor corrigió a mano antes de radicar | tablero (2.3) | sin medir | se fija con el primer tablero |
| U4 | Páginas de soportes con texto | `MEDIR_LECTURA_LOCAL` (3.1) | escaneadas leídas: 0 %; cuántas hay: sin comprobar | ≥ 95 % |
| C1 | Cobertura del juego dorado | papeles reales por familia | CO 15, TA 6; SO, AU, CL, FA: 0 | ≥ 3 por familia y entidad grande |
| C2 | Redes sobre el escrito | patrones y reescrituras de los archivos que tocan el escrito (1.4) | archivo principal: 250 y 237; suma de los 8 archivos de 1.4: 374 y 279 | nunca sube; baja por familia |

Solo F1 a F4 en cero son propuestas firmes; las demás cifras son un punto de
partida.

**Cuándo se dice «100 % fiable»** (propuesta para Yesid): F1 a F4 en cero
durante cuatro semanas seguidas de trabajo real, con una batería y una
repetición en ese tiempo, y C1 cumplida. Antes, el auditor lee cada escrito
antes de radicar, como hoy.

---

## 8. Las fases

Ordenadas por impacto: primero lo que evita radicar algo malo sin costo;
después lo que deja medir gratis; después lo que cambia quién escribe. Cada
paso se comprueba con datos inventados **y** un caso real (mandamiento 12).
La fuente de cada «Por qué» está en el anexo F, con el mismo número de paso.

### Fase 1 — Ya mismo: cerrar las puertas (sin IA y sin plata)

**1.1 El NO LISTO queda guardado y cierra todas las salidas.** Se hace en
pasos pequeños, cada uno con su prueba y su control en VERDE; solo 1.1b y
1.1d esperan a D2.
- **1.1a** Guardar con la glosa el veredicto (NO LISTO, REVISE, VALIDADO) y
  sus motivos, sin cambiar nada más.
- **1.1b** El servidor no deja marcar RESPONDIDA un NO LISTO, venga de donde
  venga: Mis glosas, selección de varias, piloto automático, tablero,
  «Dictamen ya generado» y el reanálisis en lote. Del reanálisis en lote,
  además, comprobar con una prueba si hoy corre ahí el freno de «responde a
  otra cosa» (anotado el 28-09; no se sabe si sigue igual). Si no corre, se
  arregla con el dato (el orden del texto que se arma), no con una red.
- **1.1c** El PDF sale con «NO LISTO — NO RADICAR».
- **1.1d** El Excel lo deja en su renglón, con el valor de la entidad y la
  respuesta en PENDIENTE — NO LISTO, y no deja descargarlo para radicar hasta
  que el auditor lo resuelva o lo saque a mano (según D2).
- **1.1e** En Radicar en portales (el libro del robot y «Subir Excel de
  respuestas al portal»), el libro rechaza la glosa que tenga el NO LISTO
  guardado y dice el motivo. Hoy ese libro solo exige RESPONDIDA y el control
  de calidad, que no usa la lista de frenos (sin comprobar si atrapa los
  mismos casos).
- **1.1f** Los motivos se ven al reabrir la glosa y en Historial.
- **Por qué:** el veredicto solo existe mientras se analiza y no se guarda en
  la base; el PDF radicable sale limpio con un NO LISTO; el robot de
  radicación ofrece todo lo que está RESPONDIDA. Lo más seguro es que el
  propio servidor no deje marcar una glosa así, venga de donde venga.
- **Se comprueba:** una prueba por camino; en el PC, la GL-4967 no se deja
  marcar ni imprimir, un concepto NO LISTO no aparece en Radicar en portales
  y el piloto de 1 factura no lo toma. **Costo:** sin IA; una columna nueva.
  **Decide:** Yesid (D2), porque cambia los estados del piloto automático y
  el Excel.

**1.2 El Excel radicable sin los recuadros del motor.** La lista de recuadros
que se quitan antes de la celda de la entidad sale de la misma lista de
frenos. La regla de la confianza baja («menor de 0,50», cuando la confianza
se guarda de 0 a 100) no se corrige sola: si se pasa a la escala real, cada
concepto con confianza menor de 50 diría en la columna DECISIÓN «NO ACEPTA
(VALIDAR SOPORTE HC ANTES DE RADICAR)», que es una instrucción interna en un
papel para la entidad. Propuesta: esa columna solo dice NO ACEPTA, ACEPTA o
ACEPTA PARCIAL, y el «validar soporte» pasa a un aviso interno que no sale
del hospital. Antes, en el PC, se cuenta con una consulta de solo lectura
cuántos conceptos cambiarían.
- **Por qué:** la lista tiene 9 marcas y le faltan al menos 5, como «falta el
  soporte de la causal»; la regla de la confianza nunca se cumple. El sufijo
  «validar soporte» copia la marca del archivo modelo que fijó Yesid en junio.
- **Se comprueba:** una prueba con cada una de las 21 marcas y un lote real.
  **Costo:** sin IA. **Decide:** la lista de recuadros, nadie (es un error);
  la columna DECISIÓN, Yesid (D35), porque cambia el formato institucional
  del Excel.

**1.3 COOSALUD: el contrato según el régimen.** La función que escoge el
contrato vigente elige primero por el régimen y después por la fecha.
- **Por qué:** comprobado el 07-10: «COOSALUD CONTRIBUTIVO» el 15-03-2026
  devuelve el contrato subsidiado 68001S00060339-24, y tras el 30-04-2026 el
  «SUBSIDIADO» devuelve el contributivo; hoy desempata por fecha, sin mirar el
  régimen. COOSALUD es el 81 % del valor guardado ($6.228M de $7.679M), pero
  casi todo es la cola de recepción, que el motor no analizó (962 de los 1.429
  conceptos sin código). Su parte en lo que el motor sí escribe está sin
  medir: se mide con `CONTAR_GLOSAS_POR_FAMILIA` filtrando los conceptos con
  código.
- **Se comprueba:** las cuatro combinaciones y una glosa real de cada
  régimen. **Costo:** sin IA. **Decide:** Yesid da el dato (D26).

**1.4 Un tope para las redes.** Una prueba que falla si suben los patrones o
las reescrituras de los archivos que tocan el escrito: el archivo principal
del análisis (250 y 237), el revisor de citas (42 y 12), el del prompt (39 y
7), el del acuerdo de voluntades (10 y 1), el de la factura de compra (20 y
9), el que parte en oraciones para las dos redes de citas (4 y 0), el que
pasa el escrito a texto para el Excel (6 y 12) y el de varios códigos (3 y
1). La lista de archivos vive en la misma prueba, y un archivo nuevo que
reescriba el escrito tiene que entrar en ella. Cada retiro baja el tope en
el mismo cambio. Igual para los colores sueltos de la pantalla (2.397).
- **Por qué:** la regla subió todos los días sin que nadie la vigilara (serie
  en el anexo B). Con un tope en un solo archivo, la red nueva se puede poner
  en el archivo de al lado: el 06-10 una pieza nueva de las dos redes de
  citas entró en otro archivo.
- **Se comprueba:** si sube uno, sale ROJO. **Costo:** sin IA. **Decide:**
  nadie; las cifras viejas de `CLAUDE.md` («207 patrones», «más de 13.800
  pruebas») se corrigen con permiso de Yesid, porque son las reglas.

**1.5 Lo que se graba en el PC no se borra.** El grabador escribe los papeles
del PC en un archivo fuera de git (en `data/`) y el control lee los dos.
- **Por qué:** el grabador escribe en el archivo del juego dorado, que es del
  repositorio, y la actualización automática revisa cada 5 minutos y, cada
  vez que llega código nuevo, deja el PC igual al repositorio y borra lo
  cambiado.
- **Se comprueba:** grabar en el PC, esperar una actualización y ver que
  sigue. **Costo:** sin IA. **Decide:** Yesid escoge la forma (D4).

**1.6 Después de cada actualización: la página contesta y las glosas
grabadas se repiten solas.** Si la instalación de piezas falla, no se
reinicia con el código nuevo; tras reiniciar se comprueba que la página
conteste; la repetición corre en segundo plano y su resumen sale en
Diagnóstico.
- **Por qué:** hoy solo se mira que el proceso exista, la instalación no se
  revisa y la repetición la lanza alguien con doble clic. Propuesto el 28-09.
- **Se comprueba:** la prueba de la regla del byte (11.675 bytes antes de la
  línea que pone el código al día) y un simulacro en el PC. **Costo:** sin IA; cuánto
  tarda la repetición está sin medir. **Decide:** Yesid, la hora, si estorba.

**1.7 Avisos que dicen la verdad.** El aviso «Use el Auditor Forense» dice
que hoy no funciona; el panel de tarifa no dice «no se pudo leer la tarifa
pactada» cuando la cuenta SOAT sí salió; los hallazgos del revisor salen en
palabras, no con su código interno; si el disco del servidor no responde, se
dice «no se sabe» y no «no hay soportes»; tras «Refinar con IA» se va el
recuadro rojo viejo (sin comprobar en el código de hoy).
- **Se comprueba:** una prueba por aviso y verlo en el PC. **Costo:** sin
  IA. **Decide:** nadie, es un error.

**1.8 Lo pequeño que está roto.** La prueba que falla corrida sola (3 de 6);
el pedazo de una clave vieja de Groq en un comentario del bot del servidor,
con cuidado porque ese bot no para; el control local (VERIFICAR) con lectura
en UTF-8, la revisión de formato con su alternativa y el Python del motor; y
el caso 4 del 30-09 (GL-4687) como prueba fija.
- **Se comprueba:** `VERIFICAR.cmd` en el PC sale VERDE con PYTHONUTF8; la
  prueba suelta pasa 6 de 6; el vigilante sigue vivo después de quitar el
  comentario. **Costo:** sin IA. **Decide:** nadie, es un error.

**1.9 Textos y datos que se corrigen apenas Yesid decida.** En el archivo y
en la base del PC, con su prueba, como la Res. 2641 el 05-10: el art. 17 de
la Ley 23 (D6), las cláusulas en el prompt (D7), el «concepto técnico» (D8) y
«prese nte» en la cláusula Quinta de FAMISANAR (D27).
- **Se comprueba:** D6, volviendo a analizar el CL0101 de la GL-4967 (un
  análisis, hasta 5 llamadas a Groq); D7, con la batería, porque cambia todos
  los escritos (25 a 47 min de Groq); D8, cualquier CL o PE de la repetición,
  sin IA; D27, la cláusula Quinta de FAMISANAR contra el PDF del contrato.

**1.10 Lo que dejó abierto la limpieza de cláusulas (07-10).** Para cada
punto: se comprueba con la próxima repetición en el PC
(`tools\REPETIR_GLOSAS_GRABADAS.cmd`, sesión normal); costo: sin IA.
1. Nombres de entidad cortos o genéricos («SALUD», «POLICIA») pueden tomar
   las cláusulas de otra entidad, también en el prompt (no se vio ningún
   caso).
2. Cláusulas que la limpieza no ve: la del renglón de abajo, la que va
   después de una sigla, «CLÁUSULA 8.1» y las de comillas al revés o con
   comillas adentro. El revisor de citas sí las ve y deja NO LISTO si están
   alteradas.
3. Si el texto de la glosa va entre comillas en la misma oración que una
   cláusula bien copiada, se borra la oración entera (arreglarlo pide pasarle
   la glosa a la limpieza).
4. «…CINCO MIL» pasa donde la cláusula dice «…CINCO MILLONES», con el
   contrato entre los soportes. Depende de la regla del 07-10 sobre las citas
   recortadas: si se toca, se le pregunta a Yesid.
5. Mirar en la próxima repetición si un término entre comillas («GLOSA
   EXTEMPORÁNEA») sale como cita falsa (en 292 escritos medidos no pasó).
6. Confirmar la cláusula quinta del Dispensario, la cuarta de COMPENSAR y la
   primera del PPL.
7. El hallazgo de la lista de soportes cita la tabla de respuesta (5 glosas
   del Dispensario); el hallazgo es correcto, solo falla la frase que muestra.

De los 21 hallazgos sin verificar de la ronda 3, se marca cuáles ya se
cerraron en el #920 y cuáles siguen (por lo menos el 1, la cifra recortada
que pasa como copia exacta, y el 9, el texto de la glosa entre comillas,
siguen según la bitácora).

### Fase 2 — La vara de medir: gratis, repetible y completa

**2.1 La batería graba lo que produce.** Guarda sus análisis en su carpeta
para medir cualquier arreglo sin IA (hoy la grabación está apagada); el
chequeo «pide el levantamiento» acepta «el reconocimiento íntegro»; el
informe muestra los demás frenos aparte del de «falta el soporte», que hoy
los tapa (63 de 78 lo tienen entre sus motivos; solo 28 quedan NO LISTO
únicamente por eso).
- **Por qué:** hoy medir un arreglo cuesta otra corrida de 25 a 47 minutos.
- **Se comprueba:** una corrida (25 min) y una repetición sin IA que dé lo
  mismo. **Costo:** una corrida de Groq. **Decide:** se le pregunta a Yesid
  «encontré esto, ¿lo implemento?», salvo que D1 apruebe la fase 2 entera.

**2.2 El juego dorado cubre lo que de verdad se radica.** Grabar los papeles
que faltan: GL-4639 a 4653, 4660 a 4662, 4668, 4669, 4675, 4677, 4679, 4680,
4681, 4683, 4684, 4958 a 4967 (las que el PC todavía tenga en PDF; las que
no, se dice cuáles se perdieron). Las de texto fijo (la SO4201) y las de
aceptación (GL-4959, 4960) no abren con «ESE HUS NO ACEPTA», que es lo único
que reconoce el grabador: se graban cuando el grabador reconozca
aceptaciones y textos fijos, no solo defensas; hasta entonces quedan
anotadas. Meta del juego dorado: 3 papeles reales por familia y por entidad
grande (COOSALUD, Dispensario, FAMISANAR, ADRES). Y declarar los defectos de
contenido que hoy pasan: Res. 2641 o 5269 en 11 de 22 papeles, verbo comido
en al menos 5.
- **Por qué:** 22 papeles de 2 facturas (21 de la 549506), solo CO (15) y TA
  (6); faltan justo SO, AU, CL y FA.
- **Se comprueba:** control VERDE con los nuevos. **Costo:** sin IA; los PDF
  están en el PC. El grabador quita el nombre y el documento del paciente,
  pero deja la factura, el servicio y lo clínico del escrito. **Decide:** se
  le pregunta a Yesid «¿lo implemento?» (salvo que D1 apruebe la fase 2
  entera); cuántos papeles reales van al repositorio espera a D30.

**2.3 El tablero de fiabilidad.** Un bot de solo lectura (sesión normal) que
da los indicadores de la sección 7 por familia y entidad, juntando el conteo
por familia, la repetición y la batería; solo números. Antes de contar, junta
los nombres de una misma entidad (hoy el Dispensario sale con dos nombres y
197 conceptos, $52M, están en «OTRA / SIN DEFINIR»). La repetición deja de
contar como «nuevo» un aviso que solo cambió de redacción (los 44 del tope
tarifario; hoy los avisos se comparan por texto exacto).
- **Por qué:** la meta del 30-09 nunca se fijó porque no había con qué medir.
- **Se comprueba:** las cifras del tablero cuadran con
  `CONTAR_GLOSAS_POR_FAMILIA` y con la última repetición en el PC (Yesid pega
  las dos). **Costo:** sin IA. **Decide:** Yesid fija las metas con el
  primer tablero.

**2.4 La muestra de 30 glosas reales por entidad (decidida el 28-09).** En
este orden: Dispensario; después SOAT, Fiduprevisora y Policía; después
FAMISANAR y ADRES (COOSALUD va aparte, en la fase 8). Sin empezar. Mide si la
IA contesta lo que objeta la entidad ahora que la observación va en el
prompt. Es distinta de la meta del juego dorado (2.2).
- **Costo:** 30 análisis con Groq por entidad (hasta 5 llamadas cada uno);
  el tiempo, sin medir (como referencia, la batería hizo 78 análisis en 25
  minutos). Se avisa antes de lanzar cada entidad.
- **Decide:** ya lo decidió Yesid (9.0). Si se propone cambiarla, va como
  decisión nueva en la sección 9, con lo que dice hoy y lo que se propone.

### Fase 3 — Leer todos los soportes sin IA (era la Fase 1)

**3.1 Medir cuántos soportes de las glosas son escaneados.**
`tools\MEDIR_LECTURA_LOCAL.cmd` (sesión normal) recorre una muestra de
facturas con glosa (propuesta: 50) y solo da números: páginas con texto,
imagen y vacías. Avisa cada 10 facturas que sigue vivo y, si se corta,
retoma donde quedó.
- **Por qué:** «casi todos están escaneados» se dijo el 06-10 de los soportes
  de las devoluciones de NUEVA EPS; para las glosas está sin comprobar.
- **Costo:** solo lectura; el tiempo, sin medir. **Decide:** nadie; Yesid
  pega el resumen.

**3.2 El texto completo, página por página.** Los extractores leen cada
página completa con la pieza de lectura de PDF que ya está instalada; el
recorte queda solo para el prompt.
- **Por qué:** de un PDF de más de 4 páginas llegan 3.000 letras del
  principio, 2.000 del medio y 2.000 del final.
- **Se comprueba:** un PDF inventado de 30 páginas con la fecha de egreso en
  la 17; en el PC, la epicrisis de la 538275. **Costo:** sin IA.

**3.3 OCR local con Tesseract dentro del motor.** Antes de Anthropic y
Gemini. Reutiliza lo que ya hace `AUDITAR_DEV_EPS` (instala Tesseract,
convierte la hoja en imagen y reparte según la memoria), sin la ventana de
error de Windows que hoy lo traba (pendiente del 06-10) y con un tiempo
máximo por hoja: si se pasa, la página queda como «no se pudo leer» y el
análisis sigue. Mientras lee, la pantalla dice cuántas hojas lleva. Lo leído
se guarda por su huella, en D: y con un tope de tamaño; un dato de OCR va
marcado y, si es plata o fecha, pide confirmación. **Plan B:** PaddleOCR
(gratis y local) si la medición de 3.1 o la calidad en español no alcanzan.
- **Por qué:** hoy el motor salta los escaneados y solo lo anota en el
  registro.
- **Se comprueba:** una imagen inventada de texto conocido; en el PC, un
  soporte real comparando 20 números a ojo (el 06-10, 46 autorizaciones
  salieron con una o dos cifras distintas de las del JSON; lo más probable es
  el OCR, sin descartar un error de digitación).
- **Costo:** gratis. En el PC: 3 a 5 s por hoja; unos 670 MB por lector (470
  MB de Python y 200 MB de Tesseract), y el bot reserva 700 MB; con 5
  lectores terminó y con 7 se cayó (8 procesadores). En el contenedor de la
  sesión, una hoja carta gastó 220 MB en Tesseract. Una historia de 40 hojas,
  2 a 3,5 minutos con un lector (40 × 3 a 5 s). Espacio en disco: sin medir;
  se mide en el piloto antes de dejarlo prendido.
- **Instalación:** `tools\INSTALAR_OCR_LOCAL.cmd`. Sin comprobar: el motor
  corre con la cuenta del motor y el Tesseract de `AUDITAR_DEV_EPS` quedó en
  la carpeta de quien lo corrió; el instalador debe dejarlo donde lo vea esa
  cuenta y decir con qué permisos se corre.
- **Decide:** Yesid, el español (D3); sin él lee «Afios» por «Años».

**3.4 El mapa de folios local.** Por página: tipo de documento, fechas,
secciones (EPICRISIS, EVOLUCIÓN, TRIAGE…) y códigos. Parte de lo que ya busca
11 títulos página por página y del extractor de folios. Vive en el PC, en una
base local guardada en D:, nunca en GitHub (Ley 1581).
- **Se comprueba:** con las facturas 548749, 411355, 538275, 549506 y 541440.
  **Costo:** sin IA; espacio en disco, sin medir.

**Lista la fase 3:** en la muestra real, el 95 % o más de las páginas con
texto, y el mapa sin IA.

### Fase 4 — Los hechos, cada uno con su folio (era la Fase 2)

Cada hecho lleva documento, página y la frase literal (anexo D). Orden: lo
que hoy traba casos reales.

| Paso | Documento | Hechos | Por qué primero |
|---|---|---|---|
| 4.1 | Epicrisis y evoluciones | ingreso, egreso, días, diagnósticos, conducta o plan con su folio | Es el dato que le falta a la GL-4967 (y a las 4641, 4644, 4650, 4662) |
| 4.2 | Hoja de urgencias | triage, hora de llegada, motivo | AU es $173M; hoy el triage solo es un freno |
| 4.3 | Descripción quirúrgica | materiales y cantidades | SO y FA del Dispensario (FMQ); GL-4679; «19 FR» leído como drenes |
| 4.4 | Factura (XML) y hoja de medicamentos | facturado contra aplicado | FA falla en 8 de 18 escritos de las dos últimas baterías (44 %) |
| 4.5 | Soportes de procedimientos, estancia y diagnóstico (OPF, PDE, PDX) | procedimiento, días, resultado | El segundo concepto de la 548749 (GL-4680, la estereotaxia) depende del OPF |

Se comprueba con documentos inventados con el formato de Dinámica Gerencial
y, en el PC, con las cinco facturas conocidas contra lo que confirma el
auditor. Sin IA. Sacar el dato no lo decide nadie; **la conclusión clínica es
del auditor.**

### Fase 5 — El motor escribe, familia por familia (era la Fase 3)

En todos los pasos: se comprueba con datos inventados, con los papeles
reales de la familia (2.2), con un piloto de una factura y con la batería
antes y después (25 a 47 min de Groq); y el papel de la familia respeta cada
decisión de 9.0 que le toca. **Yesid aprueba el texto de cada familia** antes
de que salga, porque reemplaza lo que hoy escribe la IA y usa las plantillas
del hospital.

**5.1 Los términos y las normas los pone el motor.** El párrafo de términos
(art. 57 de la Ley 1438) sale literal del corpus; se cargan, de una fuente
oficial, los artículos que la IA más cita y el motor no tiene (Ley 100 art.
2, la Res. 2284 completa, el último artículo de 5 normas). Lo no cargado no
se puede citar.
- **Por qué:** «el art. 57 da diez días» en 11, 17 y 10 escritos, cuando el
  texto que tiene el motor da 20 días hábiles para glosar, 15 al hospital
  para responder y 10 a la entidad para decidir. La Ley 100 art. 2 está
  citada en 29 escritos del 05-10 y 06-10 (no verificable en el corpus), y
  como regla de tarifas en 3, 11 y 7; la Res. 2284 en 9, 21 y 14. Del corpus,
  la Ley 100 tiene los arts. 168, 177 y 178, y la Res. 2284 solo el 5.
- **Costo:** sin IA. Función Pública no se alcanza desde aquí: Yesid
  descarga el texto o se usa otra fuente oficial. Es un dato, no una red.
- **Decide:** Yesid aprueba el párrafo de términos tal como va a salir, antes
  de que entre a cualquier escrito. Se comprueba con la repetición (sin IA) y
  con un piloto de una glosa real de cada familia.

**5.2 TA: terminar la cuenta.** Cirugías por grupo (D13), contratos en
salarios mínimos, régimen de COOSALUD (1.3) y que el párrafo del motor salga
siempre (en N16, N22 y N25 no salió; lo probable es la falta de fecha, sin
comprobar). El texto fijo de tarifa conserva «tarifas propias» y «el manual
SOAT rige supletoriamente» (decisión del 07-10). Caso real: una glosa «SOAT
−X %» con el RIPS en el servidor.

**5.3 SO: el motor busca el soporte.** Con el mapa de folios busca el
documento que exige la causal: si está, lo nombra con archivo y página; si
no, no dice que se aportó. SO es lo que más plata escribe Groq ($251M), falla
en 11 de 27 escritos de la IA (40 %) y el 06-10 afirmó soportes en el 29 %.
La SO4201 del Dispensario sigue con el texto del 17-09 (decisión del 28-09).
Factura de compra: según D11.

**5.4 AU.** El motor pone el triage, la hora de llegada y el motivo con su
folio (4.2). La regla que convierte el triage en «atención inicial de
urgencias» la aprueba Yesid antes de que salga (D34, con la propuesta
escrita); si el triage falta o no es claro, la glosa pasa a «decide el
auditor» con las dos salidas. El art. 168 solo va cuando esa regla lo dice.

**5.5 FA.** Renglones contra la hoja de medicamentos, la descripción
quirúrgica y el RIPS. Un cobro doble real queda en «decide el auditor» con las
dos salidas; la diferencia de cantidades (B19), según D16 (no escogida el
01-10).

**5.6 CO.** El párrafo del régimen lo escribe el motor (ARL, SOAT/ADRES,
Dispensario, FOMAG, PPL, Policía); la IA no parafrasea la Res. 2284.

**5.7 CL, de última.** El párrafo «FRENTE A LA GLOSA…» se arma con los hechos
de 4.1. Si dicen lo mismo que la entidad, el motor no concluye «pertinente»:
pasa a «decide el auditor». Hoy nada lo ve (GL-4677, 4680, 4684).

**5.8 «Decide el auditor» con las dos salidas armadas:** defender con los
hechos X o aceptar con el valor Y, y lo que falta para decidir. Hoy solo
avisa, en dos casos (cobro doble y cuenta de tarifa que favorece a la
entidad).

**Lista cada familia:** llega a la meta del tablero (2.3), ningún dato queda
sin fuente y sus redes se retiran (fase 7).

### Fase 6 — La IA solo pule, con candado (era la Fase 4)

**6.1 El candado:** todo número, fecha, código, norma, artículo, cláusula y
documento del texto de la IA tiene que estar en el borrador del motor; si
agrega uno, queda la versión del motor.
- **Por qué:** el revisor no puede comprobar una paráfrasis (Res. 2284,
  vigencia del contrato en N11-1), y el contrato inventado sin comillas no
  tiene freno.
- **Se comprueba:** sin IA, sobre los 225 escritos de Groq de las baterías:
  ¿cuáles habría descartado? **Costo:** sin IA.

**6.2 Quién pule.** Groq mientras responda. Un modelo local (Ollama) solo
después de mirar el PC: 15,8 GB de memoria (2,9 GB libres en la corrida del
06-10), 8 procesadores, tarjeta de video desconocida (anexo E). Que alcance:
sin comprobar. Si se instala, decide Yesid.
- **Costo:** un modelo de 7 u 8 mil millones de parámetros ocupa varios GB de
  disco (sin comprobar cuántos); no cabe en C: sin decidir antes dónde va, y
  la memoria libre ya fue un límite para el OCR.

**6.3 El prompt se achica.** Cuando el motor escribe una familia, salen sus
órdenes del prompt (hoy 34 «NUNCA» y 38 «PROHIBIDO» en el archivo del
prompt; en un prompt armado llegan de 24 a 26 de cada uno). Se mide con la
batería antes y después (25 a 47 min de Groq cada una).

### Fase 7 — Retirar las redes y lo que sobra (era la Fase 5)

Primero lo que no cambia el papel. Se comprueba con el juego dorado ampliado
y la repetición: el papel sale igual. Sin IA.

- **7.1 Código muerto:** 8 funciones (304 renglones) que el motor no llama,
  entre ellas la red que les quitaba las comillas a las citas falsas (147
  renglones; retirada el 07-10 y dejada «por si se decide volver»). Esa
  todavía la usan 8 archivos de prueba, que se retiran con ella. Yesid
  confirma que no vuelve; queda en git.
- **7.2 Una sola lista de limpiezas:** hoy se copia a mano después del
  refinamiento y ya falló el 05-08.
- **7.3 Una sola copia de cada herramienta:** 12 copias de la herramienta que
  quita las tildes (10 en los servicios del motor) y 6 maneras de normalizar
  el nombre de la EPS; si comparan distinto, prompt, limpieza y revisor ven
  entidades distintas.
- **7.4 Frenos y avisos como dato** (regla 2), junto con el paso 1.1.
- **7.5 Un solo sitio arma el documento:** la impresión del navegador (con su
  propia limpieza) usa el PDF del servidor, como ya lo hace el consolidado; se
  borra la versión vieja sin uso.
- **7.6 Por cada familia que pasa al motor, se apagan sus redes** y baja el
  tope de 1.4. Ojo: 146 archivos de prueba importan 166 funciones internas del
  archivo principal; las pruebas de una red se retiran con ella y se vigila el
  papel final.

### Fase 8 — Lo demás (baja prioridad)

- Contratos en PDF (usa la IA de Anthropic) y asistente: que sin IA se
  apaguen sin romper la glosa (sin comprobar).
- COOSALUD dentro del motor (paso 4 del plan del 28-09, sin empezar).
  COOSALUD es el 81 % del valor guardado ($6.228M de $7.679M), pero casi todo
  es la cola de recepción, que el motor no analizó (962 de los 1.429
  conceptos sin código); su parte en lo que el motor escribe está sin medir
  (1.3). Yesid dice cuándo (D1).
- Lo que falta del ADRES 411355: la observación copiada en cada renglón, el
  «4405» tomado como código, las listas de códigos que no son una sola.
- Registros que guarden el anterior al pasar de 5 MB; copia fuera del PC
  (D32).
- Pantalla: una sola paleta con su tope (2.397 colores sueltos, 2.801 estilos
  a mano, 48 usos del sistema de diseño), dos contrastes bajos (4,17 y 4,07
  a 1), controles chicos a 390 px y las revisiones con Yesid en el PC.
- Fechas sin zona horaria (36 módulos, según la bitácora) y voseo en 27
  renglones del backend.
- Guías desactualizadas: `docs/CONTEXTO_DISPENSARIO_GLOSAS.md` (11-09) y la
  de migración, que habla de Docker.
- `static/terapia-fisica-paciente-encamado.html` no tiene que ver con glosas
  y se publica con el motor: confirmar si debe estar ahí.
- **Pendientes sueltos del motor** (anotados del 28-09 al 07-10; fuente en el
  anexo F):
  1. Las plantillas que llenan el lugar de las apartadas se toman en orden y
     no por tema: a una creatinina le pueden llegar TA-G03 y TA-G04.
  2. El revisor no lee las citas con barra («ART. 300 LEY 100/1993»).
  3. No hay control para frases dañadas de la IA («NO EXISTE IMPERIO DE
     INPERTINENCIA»).
  4. Se inventan nombres de soporte (EPICRISIS_… cuando el real es EPI_…);
     se puede comprobar contra el inventario del expediente.
  5. La «Nota: Generado con asistencia de IA» sale en escritos de texto fijo.
     **Resuelto el 10-11-2026:** sin IA, la nota y el sello dicen «Texto fijo
     del área, sin IA» (`app/services/nota_del_pie.py`).
  6. El auditor forense arma el mapa aunque el escrito sea texto fijo.
  7. La ficha del contrato se contradice cuando la entidad está sin
     identificar (468334).
  8. El Dispensario sale con dos nombres y hay 197 conceptos en «OTRA / SIN
     DEFINIR»; eso parte las cifras del tablero (2.3).

---

## 9. Decisiones de Yesid

### 9.0 Lo que Yesid ya decidió y el motor tiene que respetar (no se reabre sin él)

Una sesión que arme el escrito de una familia o apague sus redes revisa esta
lista antes de cambiar nada.

| Fecha | Decisión | Fuente |
|---|---|---|
| 25-09 | El art. 168 solo va si viene al caso: no se le entrega a la IA cuando la glosa no nombra urgencias | `BITACORA.md:4062-4066` |
| 28-09 | Los documentos que lee la IA: «por causal, hasta 5» | `BITACORA.md:3336` |
| 28-09 | La SO4201 del Dispensario con el texto del 17-09 | `BITACORA.md:23827` |
| 28-09 | Las glosas se graban en el PC con el texto clínico y no se suben a GitHub | `BITACORA.md:2992-2994` |
| 28-09 | La muestra de 30 glosas reales por entidad, en su orden (2.4) | `BITACORA.md:2415-2426` |
| 30-09 | Las preguntas se hacen como «encontré esto que ayuda al motor, ¿lo implemento?» | `BITACORA.md:1452-1454` |
| 30-09 | Sin soportes no se usan las 14 plantillas que afirman soportes; además se apartaron SO-G09 y SO-G03, que se devuelven si él prefiere solo las 14 | `BITACORA.md:1132-1135` |
| 05-10 | La frase del silencio («…a la conciliación y, de ser necesario, a la Superintendencia») | `BITACORA.md:23699-23702` |
| 05-10 | No frenar el contenido de contrato inventado sin comillas (lo resolvería el candado, D12) | `BITACORA.md:23769-23771` |
| 06-10 | La aceptación parcial lleva su defensa, y la IA recibe el dato del material FMQ y del calibre FR | `bitacora/2026-10-06_1514…md` |
| 06-10 | «Marcar respondida» no sale con conceptos NO LISTO | `bitacora/2026-10-06_1404…md:5-9` |
| 07-10 | La cita falsa queda NO LISTO (no se vuelve paráfrasis); la ratificación de tarifa lleva la cuenta; en SOAT se dejan los dos textos («tarifas propias» y «SOAT supletorio») | `bitacora/2026-10-07_0927…md:44-62` |
| 07-10 | «Re-analizar» usa las fechas guardadas | `bitacora/2026-10-07_0959…md:15-16` |
| 07-10 | La limpieza respeta las cláusulas de la base, solo cuando son copia exacta | `bitacora/2026-10-07_1230…md:3-4`, `:51` |

### Decisiones que esperan a Yesid

Ninguna sesión las decide. Cada una lleva la propuesta y su fecha.

**A. Las que destraban el plan**

| # | Decisión | Propuesta | Desde |
|---|---|---|---|
| D1 | El orden de este plan | Fases 1-2 (puertas y medida) → 3 (leer) → 4 (hechos) → 5 (el motor escribe); COOSALUD dentro del motor cuando él diga | 07-10 |
| D2 | Guardar el NO LISTO en la base y cerrar sus salidas | Columna nueva; con NO LISTO no se marca RESPONDIDA, el PDF dice «NO LISTO — NO RADICAR» y Radicar en portales no lo toma. Y qué hace el Excel radicable con un concepto NO LISTO: dejarlo en PENDIENTE (recomendado, así cuadra el total) o sacarlo (el total ya no cuadra con lo que mandó la entidad y ese concepto queda sin respuesta) | 29-09 / 06-10 |
| D3 | El español del OCR (`spa.traineddata`) | Instalarlo: gratis; con administrador si Tesseract está en Program Files; por usuario, sin administrador | 06-10 |
| D4 | Grabar el juego dorado desde el PC sin que lo borre la actualización | Un archivo en `data/` que el control también lea, y el PDF al chat para versionarlo (según D30) | 28-09 |
| D5 | El CI de GitHub: pagar o apagar (GitHub dice pagos fallidos o límite de gasto; no dice cuál) | No pagar; dejar escrito que el control es VERIFICAR, más la prueba de salud (1.6) | 15-09 / 07-10 |

**B. Textos aprobados y normas**

| # | Decisión | Propuesta | Desde |
|---|---|---|---|
| D6 | Art. 17 de la Ley 23/1981 en la CL-G01 (habla de la cronicidad, no de la autonomía) | «…AMPARADA POR LA LEY 23 DE 1981 (CÓDIGO DE ÉTICA MÉDICA)», sin artículo, como SO-G05 y CL-G10; en el archivo y en la base del PC | 29-09 / 07-10 |
| D7 | El prompt prohíbe citar cláusulas y a la vez pide «CITA TEXTUALMENTE» (`glosa_ia_prompts.py:1121`, `:1137` contra `:1316`, `:3911`) | «Salvo las del bloque CLÁUSULAS LITERALES, copiadas al pie de la letra»; medirlo con la batería | 07-10 |
| D8 | «Vicio de ausencia de concepto técnico especializado» en toda CL o PE (`:1283`) | Sacarlo de la orden fija mientras el motor no tenga el texto de la Res. 2284 que lo respalde; si se quiere, como texto del banco con su fuente | 25-09 / 30-09 |
| D9 | Qué fecha manda cuando vienen dos; urgencias antes de hospitalizar | La primera fecha de la atención en el RIPS, como la cuenta SOAT, con aviso si cambia el contrato | 28-09 / 30-09 |
| D10 | ¿La frase del silencio aprobada el 05-10 cierra la pregunta del 25-09? | Darla por cerrada si Yesid lo confirma | 25-09 |
| D11 | Factura de compra: ¿a otras entidades?, ¿se sigue anexando en el ADRES?, ¿el art. 87 del Dec. 2423 para la osteosíntesis del contrato 440? (hoy deja NO LISTO esas SO y TA) | Decidir una por una | 29-09 |
| D12 | Contenido de contrato inventado sin comillas, sin freno | No lo escogió el 05-10; propuesta: no agregar freno, lo resuelve el candado (6.1) | 05-10 |
| D36 | Código de respuesta para «no acepta»: RE9901 (lo que usa el área; su nombre oficial dice «la glosa siendo justificada ha podido ser subsanada totalmente») o RE9602 («la glosa es injustificada al 100 %»), que el N° 3 ya usa en 990 conceptos | Decidirlo por tipo de respuesta: RE9602 cuando se demuestra que la glosa no procede; RE9901 cuando se subsanó (se envió el soporte que faltaba). El motor y los bots siguen lo que se decida | 07-10 |
| D37 | Las plantillas del área en el DGH: la NOTA del art. 57 («aceptación tácita»), la Res. 2641 como plan de beneficios, el art. 20 del Decreto 4747, el «art. 48 de la Ley 1751» y el contrato subsidiado de COOSALUD dicho vigente | Corregirlas en el DGH; el detalle, con cuántos conceptos y valor, en `REVISION_RESPUESTAS_DGH_07-10.xlsx` (hoja Normas) | 07-10 |
| D34 | La regla que convierte el triage en «atención inicial de urgencias» (5.4) | Propuesta escrita antes de la fase 5: qué triage y qué datos de la hoja de urgencias cuentan; si falta o no es claro, «decide el auditor» con las dos salidas | 07-10 |

**C. Plata y tarifas**

| # | Decisión | Propuesta | Desde |
|---|---|---|---|
| D13 | Cirugías en contratos «SOAT menos X %» (3.921 CUPS por grupo) | Conectar el liquidador que ya existe, con piloto de una factura | 05-10 |
| D14 | La entidad dice un descuento y el contrato otro (−20 % contra −5 %) | Avisar siempre al auditor; al escrito solo si él lo aprueba | 30-09 |
| D15 | Homologación CUPS→SOAT en «el código no corresponde» | La escribe el motor, como dato con su fuente | 29-09 |
| D16 | Diferencia de cantidades (B19), ¿como el cobro doble? | Sí: «LO DECIDE EL AUDITOR» con las dos salidas | 01-10: Yesid no la escogió ese día; se le vuelve a preguntar por si cambió de idea |
| D16b | LA PREVISORA con accidente de tránsito recibe la tarifa del FOMAG (SOAT −15 %); un SOAT va a tarifa plena | No escogida el 01-10; ¿se arregla? | 01-10 |
| D16c | FIDUPREVISORA sola no encuentra el contrato del FOMAG | No escogida el 01-10; ¿se arregla? | 01-10 |
| D17 | Anthropic (bloqueado por la red) y Gemini (sin saldo) | No pagar; OCR local. Si se quiere Anthropic, pedir a Sistemas `api.anthropic.com` sin inspección. Nunca una clave gratis de Gemini (Ley 1581) | 28-09 / 07-10 |
| D35 | La columna DECISIÓN del Excel radicable (1.2) | Solo NO ACEPTA, ACEPTA o ACEPTA PARCIAL; el «validar soporte» como aviso interno. Antes se cuenta en el PC cuántos conceptos cambian | 07-10 |

**D. Clínicas, caso por caso**

| # | Caso | Lo que hace falta | Desde |
|---|---|---|---|
| D18 | Estancia de la GL-4967 (CL0101, HUS0000538275) | Defender con la razón clínica de la epicrisis (folio y fecha) o aceptar | 07-10 |
| D19 | GL-4677 (CL0301) | Defender con la homologación (814725 y 814731 → SOAT 18215) o aceptar y reliquidar | 29-09 |
| D20 | GL-4679 (CL0601) | Ver en la descripción quirúrgica si consta un segundo dispositivo | 29-09 |
| D21 | HUS0000548749 (GL-4680/4684), vencía el 02-10 | Confirmar qué se radicó (sin comprobar) | 30-09 |
| D22 | GL-4963 (FA0302), salió VALIDADO | Mirar antes de radicar el 39106 y el 39119 en la factura y lo que dice la Res. 2284 | 06-10 |
| D23 | ADRES 411355 (GL-4681) | Cómo contestar los 259 conceptos | 30-09 |

**E. Datos que solo Yesid consigue**

| # | Dato | Para qué | Desde |
|---|---|---|---|
| D24 | Contrato del Dispensario después del 30-07-2026 | Un servicio de agosto hoy queda sin contrato | 29-09 |
| D25 | Acto de Costos con el precio de los FMQ y el «numeral 2.8» de la Res. 1885/2024 (Anexo Técnico 1, págs. 10-12) | Sin él, toda SO del Dispensario sobre un FMQ sale NO LISTO. Cuando llegue, volver a analizar las siete SO4201 de la HUS0000541440 ($55.882.100; texto fijo, sin IA) y radicarlas (`BITACORA.md:23815`, `:26118-26121`) | 17-09 / 29-09 |
| D26 | ¿Se renovó el subsidiado de COOSALUD después del 30-04-2026? | Paso 1.3 | 05-10 |
| D27 | Cláusula Quinta de FAMISANAR: confirmar «presente» en el PDF (la base dice «prese nte») | Si la IA la copia bien, la limpieza la borra | 07-10 |
| D28 | Glosas del Dispensario grabadas sin fecha (¿por la importación masiva? sin comprobar) | Primero, que Yesid confirme por dónde entraron. Recomendado: escribirles la fecha sin volver a importar (sin IA); se entrega primero la lista de las 143, de solo lectura. Si se prefiere volver a importar: costo de 143 análisis con Groq (sin medir; como referencia, la batería hizo 78 análisis en 25 minutos), primero el piloto con 1 glosa, y antes comprobar que no quedan glosas repetidas. Son los 143 bloqueos de la repetición | 07-10 |
| D29 | HUS0000468334: la glosa real de la entidad | Saber de dónde salió el concepto vacío | 06-10 |

**F. Operación y datos personales**

| # | Decisión | Propuesta | Desde |
|---|---|---|---|
| D30 | El nombre de una paciente sigue en el historial de GitHub (Ley 1581) | Consultar a protección de datos del hospital antes de reescribir la rama. La consulta incluye si el juego dorado puede crecer con papeles reales en el repositorio (sin nombre ni documento, pero con factura y texto clínico), o si se guardan como en 1.5, fuera de git | 05-10 |
| D31 | Un caso real en las pruebas de `AUDITAR_DEV_EPS` (su factura sale en 41 renglones) | Cambiarlo por datos inventados; borrar el historial es parte de D30 | 06-10 |
| D32 | Copia fuera del PC con prueba de restauración, y la grabadora dentro de las copias | Sí a las dos | 07-10 |

La antigua D33 (mesa de conciliación) pasó a «Otros frentes», porque no es
del motor.

**Otros frentes, fuera del motor** (para que no se pierdan):

| Frente | Lo que espera a Yesid |
|---|---|
| Mesa de conciliación (la trabaja otra sesión) | Las 8 del acta (renglón sin decidir, rótulo, hoja oficio, firmar con pendientes, fórmulas de la Hoja2, actas ya entregadas, columnas OBSERVACION y ABOGADO, valores 25,1; `BITACORA.md:23663-23685`), más: la tarifa con el CUPS de la glosa (si Yesid lo aprueba), guardar las fechas para avisar la extemporaneidad (cambia la base), una hoja del ingeniero ya llena para probar, confirmar que el acta abre sin «[Reparado]» y el comando que busca otras mesas con el 25,1 |
| COOSALUD, 10 facturas en VCO | Si los renglones de calidad con texto de tarifas se corrigen con el ingeniero. Ojo: el GI 5531/5532 parece cruzado con el del Dispensario; se aplica el que diga Yesid |
| MUTUAL | Subir el archivo del 24-09 corregido (118 renglones, $29.517.105); TA2901 con $77.500 de más; el 19/02 cobrado dos veces |
| Bots de OBJECIONES | Las dudas del repaso (total de la entidad, renglones sin factura, renglón TOTAL, hoja activa, NORSALUD S05801) |
| SIIFA Guane | El código de 2 renglones en REVISAR; faltan 4 glosas de Salud Mía |
| ADRES | Reclamar la HUS464331 ($143.000 sobre $71.500); el SER de la HUS555303 |
| Cartera y Dispensario | Las 10 facturas del 09-09 vencidas; la regla de notas crédito dobles; **cambiar la clave del portal SIMED**, que estuvo en el repositorio (no se sabe si ya se cambió) |
| Bot de julio del SIMED | Cita la Res. HUS 194 de 2025, derogada por la 100 de 2026: ¿se sigue usando? |
| Agente de bots y disco C: | El filtro por fecha para radicar; las limpiezas opcionales del disco |

---

## 10. Lo que el motor NO va a hacer solo (dicho de frente)

- **El juicio clínico.** Por qué una estancia era necesaria, o si una
  atención fue de urgencias, lo concluye el auditor o el auditor médico; el
  motor pone los hechos con su folio.
- **Decidir aceptar o defender** cuando los hechos le dan la razón a la
  entidad, o cuando compromete plata del hospital.
- **Suplir un soporte, un contrato o una tarifa que no están.** Sin la
  historia en el servidor, sin el contrato del Dispensario después del 30-07
  o sin el acto de Costos, el escrito queda NO LISTO.
- **Leer letra a mano ilegible:** queda marcada como «no se pudo leer».
- **Cambiar un texto aprobado por el área:** las plantillas las corrige Yesid.
- **El 100 % de las glosas sin intervención humana.** La meta es nunca
  radicar algo falso, contestar solo lo mecánico y darle al auditor los
  hechos con folio para lo demás.

---

## 11. Costos

| Concepto | Costo | Fuente |
|---|---|---|
| IA de pago | **$0**: Anthropic bloqueado por la red, Gemini sin saldo | `bitacora/2026-10-07_1352…md` |
| Groq (hoy escribe todo) | Capa gratuita con límite por minuto. Sin resolver: el 10-09 se anotaron 8.000 tokens por minuto, pero las baterías sí corrieron 78 a 96 análisis seguidos. El plan de la cuenta: sin comprobar | `BITACORA.md:10147-10168` |
| Batería B / batería N | 39 a 47 min (96 análisis) / 25 min (78) | volcados |
| Repetición de glosas grabadas | $0, sin IA; duración sin medir | — |
| Muestra de 30 glosas por entidad (2.4) | 30 análisis con Groq por entidad; tiempo sin medir | `BITACORA.md:2415-2426` |
| Control local completo | Menos de 4 minutos según `CLAUDE.md`, cuando había unas 13.800 pruebas; con 16.980, sin medir (se anota la próxima vez que se corra) | `CLAUDE.md:250`, `:254` |
| Una corrida real de una glosa | Hasta 5 llamadas a la IA dentro del análisis; cuántas en promedio con solo Groq: sin medir | `glosa_service.py:14318-15279` |
| OCR local y su español | Gratis; 3 a 5 s por hoja; en el PC, unos 670 MB por lector (el bot reserva 700 MB); con 5 lectores terminó y con 7 se cayó | `bitacora/2026-10-06_1328…md:121-137`, `:155-157` |
| Modelo local (opcional) | Gratis; memoria del PC, sin comprobar si alcanza; varios GB de disco, sin comprobar cuántos | anexo E |
| Espacio en disco | Lo leído por OCR, el mapa y el modelo local: sin medir; se mide en el piloto de 3.3 antes de dejarlo prendido | `bitacora/2026-10-07_0937_espacio…md` |
| Revisiones de varias rondas en las sesiones de trabajo del repositorio | Lo más caro en tiempo de sesión: se avisa antes (mandamiento 4) | — |
| CI de GitHub | Hoy no corre: GitHub dice pagos fallidos o límite de gasto (no dice cuál); reactivarlo, sin comprobar | anotación de GitHub en el merge del #920 |

---

## 12. Riesgos y cómo se controlan

| Riesgo | Ya pasó | Cómo se controla |
|---|---|---|
| Se rompe algo que funcionaba | La ronda 3 confirmó 6 huecos (2 abiertos por el propio cambio) y se arreglaron los que no pedían decisión de Yesid (07-10) | Dorado ampliado, repetición automática, tope de redes, cambio mínimo |
| Llega código malo al PC | El CI no corre desde el 15-09 | VERIFICAR en VERDE antes de fusionar, sin excepción; prueba de salud (1.6) |
| El OCR lee mal un número | 46 autorizaciones con 1 o 2 cifras distintas (06-10; lo más probable, el OCR) | Dato de OCR marcado; plata y fechas piden confirmación |
| Se llena el disco C: | Pasó el 07-10: 0,81 GB libres; hoy 9,08 GB | Lo leído por OCR y el mapa de folios se guardan en D:, con un tope de tamaño; Diagnóstico avisa con menos de 5 GB libres en C: |
| Datos de pacientes fuera del PC | Un nombre en el historial de GitHub; un caso real en pruebas | El grabador quita el nombre; hechos y mapa en el PC; mediciones solo con números; D30, D31 |
| Se pierde la base o su historia | Copias en el mismo PC; registros que se borran a los 5 MB | D32; fase 8 |
| Groq cae o cambia su capa gratuita | Es el único que escribe; sin él solo queda el texto fijo | Las fases 5 y 6 quitan la dependencia |
| La batería no se parece a la realidad | 63 de 78 con «falta el soporte» entre los motivos (28 solo por eso) | Mandan los casos reales grabados; frenos aparte (2.1) |
| Las pruebas amarradas a funciones internas frenan el cambio | 166 funciones internas en 146 archivos | Se prueba el papel final |
| Cambia la contraseña de Windows de la cuenta del motor | Las tareas la guardan y dejan de correr sin avisar | Avisarlo en Diagnóstico (sin construir) |

---

## 13. Cómo se trabaja cada paso

1. Al empezar, leer `BITACORA.md` y `bitacora/`; releer lo compartido justo
   antes de escribir encima (mandamiento 5).
2. Un cambio pequeño por paso, en la rama de trabajo, con PR en borrador.
3. Primero, una prueba que muestre el defecto; después el arreglo, con casos
   borde (sin soportes, factura en cero, fecha al revés, PDF vacío,
   escaneado).
4. Si hace falta una red nueva, primero se busca un **dato**; si no, se
   retira otra en el mismo cambio y el tope (1.4) lo vigila.
5. `bash scripts/verificar.sh` (o `tools\VERIFICAR.cmd`) en VERDE. Si sale
   ROJO, no se fusiona. GitHub no es el control.
6. Piloto de una factura real en el PC (mandamiento 12) y el papel se graba
   (`python tools/grabar_caso_real.py "ruta\del\papel.pdf"`).
7. Bitácora en el archivo propio (`python tools/juntar_bitacora.py --nueva
   "tema"`), con fecha, PENDIENTE, LO QUE SIGUE y CHANGELOG; viaja con el
   siguiente cambio de código.
8. Lo clínico, legal, de plata o de plantillas: propuesta lista, decide
   Yesid. Lo caro (batería, revisión de varias rondas) se avisa antes.
9. Lo que se encuentre de paso y ayude al motor se le pregunta a Yesid como
   «encontré esto, ¿lo implemento?» (regla del 30-09). Los errores
   comprobados se arreglan con su prueba y se le cuentan.

---

## 14. Qué se necesita de Yesid esta semana

1. **Las decisiones del grupo A** (D1 a D5) y, si puede, D6 y D7.
2. **Repetir las glosas grabadas con el código del #920:** confirmar que el PC
   ya lo tiene y, con la sesión normal, desde `C:\motor-glosas\repo`, correr
   `.\tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01` y pegar el
   resumen.
3. **Mandar al chat los PDF de las corridas reales** para grabarlos: GL-4639
   a 4653, 4660 a 4662, 4668, 4669, 4675, 4677, 4679, 4680, 4681, 4683, 4684,
   4958 a 4967 (las que el PC todavía tenga en PDF; las que no, se dice cuáles
   se perdieron). Las de texto fijo y las de aceptación se graban cuando el
   grabador las reconozca (2.2); hasta entonces quedan anotadas. Si D30 dice
   que no van al repositorio, se guardan fuera de git (1.5).
4. **Las corridas reales que faltan** (gastan llamadas a Groq): el AU0601 de
   la 538275 dos veces (aceptando $80.000 y defendiendo); las GL-4961 a 4966;
   el caso 5 de POSITIVA y los casos 1, 2 y 4; una glosa «SOAT −X %» con
   RIPS; «Analizar todos» de la 549506 (el ecocardiograma debe dar $626.400).
   Son unas 10 corridas sueltas (10 análisis, hasta 50 llamadas a Groq,
   porque cada análisis hace hasta 5) más los 22 conceptos de la 549506 (22
   análisis más); cada papel se manda al chat para grabarlo.
5. **El 08-10 después de las 9:00:** ver que la copia escribió en D:. En
   PowerShell, sesión normal:
   `Select-String -Path C:\motor-glosas\repo\data\autodeploy.log -Pattern BACKUP | Select-Object -Last 5`.
6. **Lo suelto:** el registro del servidor de la tarde del 05-10 (comando en
   `BITACORA.md:23742`) y borrar las glosas de prueba GL-4685 a 4688: en la
   lista de glosas, menú de cada una, «Eliminar», con un usuario coordinador o
   administrador del motor (sesión normal de Windows).
7. **Para la fase 6:** la tarjeta de video del PC (anexo E).

---

## Anexo — Detalle técnico para las sesiones que siguen

### A. Archivos y funciones clave

| Qué | Dónde |
|---|---|
| El análisis | `app/services/glosa_service.py`, `GlosaService.analizar` (12213-18071) |
| Llamadas a la IA | `_llamar_ia` (20306; respaldo anthropic → groq → gemini), `_llamar_groq_con_retry` (19627), `_llamar_anthropic*` (19878, 20082, 20188); modelos de Groq en `config.py:142-145` |
| Frenos y voz del motor | `_MARCAS_DE_BLOQUEO` (3913-4016, 21 marcas), `_bloqueos_para_radicar` (4059-4094; suma el freno del revisor de citas, 4085), `_sin_la_voz_del_motor` (4905-4957) |
| Limpiezas copiadas a mano | 15070-15222 y 15296-15335 |
| Prompt | `glosa_ia_prompts.py`: `get_system_prompt`, `build_user_prompt` (3190-4455) |
| Revisor de citas | `citation_verifier.py`: `verificar_citas` (2816-3498) |
| Tarifa y contratos | `generador/tarifas.py`; `malla_contractual.py`: `vigente()` 573-595 (desempata por fecha, sin mirar el régimen); contratos de COOSALUD en 99-134; Dispensario hasta 2026-07-30 en 187-190 |
| Lectura de PDF | `pdf_service.py`: recorte 117-135; `extraer_con_ocr` 138 |
| Mapa de folios | `auditor_forense.py`, `forense_con_groq.py`, `ubicacion_soportes.py`, `extractor_folios.py` |
| Corpus de normas | `normativa_completa.py`: art. 57 de la Ley 1438 en 310-334 (20 días para glosar, 15 para responder y 10 para decidir); 1283-1304 es el art. 23 del Decreto 4747 |
| Excel y PDF | `app/utils/html_a_texto.py:68-80`; `excel_radicable.py:3-5` (formato de junio), `:13-16` (un renglón por concepto y el TOTAL GLOSADO), `:186-190` (`_DECISION_VALIDAR`), `:208-210` (regla de la confianza), `:217-219` (PENDIENTE); `dictamen_pdf.py:373`; navegador: `imprimirDictamen` |
| Radicación en portales | `radicacion_eps.py:53` (exige RESPONDIDA), `:179-188` (escudo 9: `auditar_dictamen`, solo hallazgos graves) |
| Grabadora y repetición | `grabadora_glosas.py` (120 días o 2 GB, sin copia), `repeticion_glosas.py` (avisos por texto exacto en 266-269; clave de los hallazgos en 354-355) |
| Juego dorado y batería | `tests/golden/casos_glosas.json`, `tools/grabar_caso_real.py` (`_ARRANQUE` en 46); `tools/probar_ia.py`, `tools/bateria_ia_casos*.json` |
| Despliegue | `tools/autodeploy_motor_local.cmd`; `tools/ARRANQUE_AUTOMATICO_MOTOR.cmd` (exige «Ejecutar como administrador») |
| OCR que ya corre en el PC | `tools/AUDITAR_DEV_EPS.cmd:36-68` |
| Importación masiva | `app/api/routers/glosas.py`: `_procesar_fila_en_background` (4807), `importar_glosas_masiva` (5163), `check_lote_duplicado` (5617) |

### B. El motor por dentro, en cifras (07-10, versión `40f87cf5`)

| Qué | Hoy | Antes | Fuente |
|---|---|---|---|
| Patrones de texto (`re.compile(`) en `glosa_service.py`; incluye los que solo leen o frenan | 250 | 207 el 17-09; 224 en la versión del plan | conteo en `9b8a5aca`, `4cafc6eb` y hoy |
| Reescrituras (`.sub`) en ese archivo | 237 | 204 el 17-09 | conteo con `grep` |
| Patrones nuevos con nombre desde el 17-09 | 44 entraron y 1 salió; de los 44, 7 se usan directamente para reescribir y 37 solo buscan o leen | — | análisis del código (AST) |
| Funciones que reescriben texto (con al menos un `.sub`) | 84 | 69 el 17-09 (entraron 16; una dejó de usar `.sub`, pero sigue en el archivo, renglón 5058) | `plan_octubre/subs_por_funcion.py` |
| Tamaño de `glosa_service.py` | 20.589 renglones | 17.033 (17-09); 18.548 (30-09) | `wc -l` |
| La función `analizar` | 5.859 renglones; 5 llamadas a la IA; el revisor de citas corre 4 veces | — | líneas 12213-18071 |
| Revisor de citas | 3.498 renglones | 1.342 (17-09) | `wc -l` |
| Frenos que dejan un escrito NO LISTO | 21 marcas (22 con el freno del revisor de citas) | 13 marcas el 17-09 (14 con el del revisor, que ya existía) | `glosa_service.py:3913-4016`; en `9b8a5aca`, 3403-3465 y 3494 |
| Prompt de la IA, sin soportes | 59.128 a 62.714 letras de instrucciones + 12.690 a 14.108 del caso (72.562 a 75.731 en total) | 30-09 (`4cafc6eb`, mismas 4 glosas): 58.823 a 62.310 + 12.673 a 14.089; creció unas 300 a 400 letras | 4 glosas inventadas, sin llamar a la IA (`plan_octubre/verif_prompt.py`, `verif_prompt_old.py`) |
| Órdenes absolutas en el prompt | 34 «NUNCA» y 38 «PROHIBIDO» en `glosa_ia_prompts.py`; en un prompt armado, 24 a 26 de cada uno | — | `grep`; `verif_prompt.py` |
| Texto que llega de un PDF de más de 4 páginas | 7.000 letras como máximo | — | `pdf_service.py:117-135` |
| Pruebas | 16.980; último control VERDE con 16.937 | «más de 13.800» en `CLAUDE.md` | `pytest --collect-only`; `bitacora/2026-10-07_1230…md:167` |
| Juego dorado | 22 papeles reales (21 de una factura), 16 casos, 11 dictámenes con errores | igual desde el 21-09 | `tests/golden/casos_glosas.json` |
| Patrones y reescrituras de los archivos de 1.4 | `glosa_service` 250 y 237; `citation_verifier` 42 y 12; `glosa_ia_prompts` 39 y 7; `acuerdo_de_voluntades` 10 y 1; `factura_de_compra` 20 y 9; `dictamen_postprocesor` 4 y 0; `html_a_texto` 6 y 12; `multi_codigo` 3 y 1. Suma: 374 y 279 | — | `grep -c` por archivo |

```
wc -l app/services/glosa_service.py                                       # 20589
grep -c 're\.compile(' app/services/glosa_service.py                       # 250
git show 9b8a5aca:app/services/glosa_service.py | grep -c 're\.compile('   # 207 (17-09)
git show 4cafc6eb:app/services/glosa_service.py | grep -c 're\.compile('   # 224 (plan, 30-09)
grep -cE '\.subn?\(' app/services/glosa_service.py                         # 237
git show 9b8a5aca:app/services/glosa_service.py | grep -cE '\.subn?\('     # 204 (17-09)
grep -oE 'PROHIBID[OA]S?' app/services/glosa_ia_prompts.py | sort | uniq -c  # 38 PROHIBIDO
grep -oE '\bNUNCA\b' app/services/glosa_ia_prompts.py | wc -l               # 34
python -m pytest --collect-only -q | tail -1                               # 16980
grep -rlnE 'api\.anthropic\.com|AsyncGroq|generativelanguage|api\.groq\.com' app/   # 11 archivos
grep -oE '#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}' static/index.html | wc -l        # 2397
grep -rln 'def _sin_tildes' app/ --include=*.py | wc -l                     # 12
```

Serie de `re.compile(` (último cambio de cada día): 17-09: 207 · 22-09: 208
· 24-09: 217 · 25-09: 220 · 29-09: 224 · 30-09: 228 · 01-10: 233 · 05-10: 238
· 06-10: 244 · 07-10: 250.

Con guiones de esta sesión (no versionados, en `plan_octubre/`): funciones
que reescriben (84 contra 69), pasos sobre el escrito en `analizar` (37
contra 34), el prompt con cuatro glosas inventadas (TA0201, SO3401, CL0101,
AU0101, sin IA), los frenos (21 contra 13), el revisor de hoy sobre las
baterías, con una base vacía (28, 38 y 22 escritos con hallazgo grave;
`medir/citas_hoy.py`), los motivos de NO LISTO partidos por punto y coma, y
las citas de la Ley 100 art. 2 (`medir/noverif.py`: 29 escritos;
`medir/patrones.py`: como regla de tarifas, 3, 11 y 7).

### C. Fuentes de la evidencia real

- Baterías: `bateria_b1_20260930`, `bateria_b1_20261005` y
  `bateria_real_b2_20261006` (`volcado.json` en la carpeta de trabajo de la
  sesión); `BITACORA.md:718-751`; `bitacora/2026-10-07_0846…md`.
- Repeticiones: `bitacora/2026-10-07_0927…md` y `bitacora/2026-10-07_1044…md`;
  `repeticion_20261007_1007/entradas.json` (73 hallazgos de cita literal
  falsa en 43 glosas).
- Ronda 3: `ronda3.json` (6 confirmados, 2 de ellos abiertos por el propio
  cambio; 0 refutados; 21 sin verificar); `bitacora/2026-10-07_1230…md`.
- Corridas reales: `BITACORA.md:2329-2343` (538275), `:2848-2867` (11 del
  28-09), `:1654-1722` (548749), `:269-429` (549506);
  `bitacora/2026-10-06_1449…md`, `_1514…md`, `_1609…md`, `2026-10-07_1352…md`.
- Plata: `BITACORA.md:1458-1546`. PC y OCR: `bitacora/2026-10-06_1328…md`,
  `bitacora/2026-10-07_0937…md`. NO LISTO sin guardar:
  `bitacora/2026-10-06_1404…md`.

### D. Módulos propuestos

```
app/services/lectura_local/   ocr_local.py · paginas.py · mapa_de_folios.py
app/services/hechos/          modelo.py (Hecho, CasoGlosa) · epicrisis.py · urgencias.py
                              quirurgico.py · factura.py · procedimientos.py (OPF, PDE, PDX)
app/services/generador/       tarifas.py (ya existe) · terminos.py · soportes.py
                              autorizacion.py · cantidades.py · cobertura.py
                              pertinencia.py · candado.py (verificar_que_no_agrega)
tools/                        MEDIR_LECTURA_LOCAL.cmd · INSTALAR_OCR_LOCAL.cmd
                              TABLERO_FIABILIDAD.cmd
tests/                        test_tope_de_redes.py (paso 1.4)
```

```python
@dataclass(frozen=True)
class Hecho:
    tipo: str        # "fecha_egreso", "triage", "dias_estancia"…
    valor: str
    documento: str   # "EPI_…pdf"
    pagina: int
    frase: str       # la frase literal del soporte

@dataclass
class Veredicto:     # pasos 1.1 y 7.4: se guarda con la glosa
    estado: str      # "LISTO", "REVISE", "DECIDE_EL_AUDITOR", "NO_LISTO"
    motivos: list[str]
    avisos: list[str]
```

### E. Comandos para el PC (PowerShell, sesión normal)

```
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores
Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM

.\tools\REPETIR_GLOSAS_GRABADAS.cmd --desde 2026-10-01
.\tools\CONTAR_GLOSAS_POR_FAMILIA.cmd
.\tools\PROBAR_IA_NUEVA.cmd
.\tools\VERIFICAR.cmd
Select-String -Path C:\motor-glosas\repo\data\autodeploy.log -Pattern BACKUP | Select-Object -Last 5
```

### F. La fuente de cada paso (sección 8 y regla 2)

| Paso | Fuente |
|---|---|
| Regla 2 (sección 6) | `glosa_service.py:3913-4016` (las 21 marcas); `:4905-4957` (`_sin_la_voz_del_motor`, que quita los avisos del motor antes de revisar las citas) |
| 1.1 | Veredicto sin guardar: `schemas.py:251`, nada en `app/models/db.py`. PDF limpio con NO LISTO: `dictamen_pdf.py:373`; `bitacora/2026-10-06_1404…md`. Radicación: `radicacion_eps.py:53`, `:179-188`; `bitacora/2026-10-07_0937_herramientas…md:104`; `bitacora/2026-10-07_1100…md:15`. Reanálisis en lote: `BITACORA.md:2973-2974`, `:23889-23891`. Excel: `excel_radicable.py:13-16`, `:217-219` |
| 1.2 | `app/utils/html_a_texto.py:68-80`; `excel_radicable.py:3-5`, `:186-190`, `:208-210` |
| 1.3 | `malla_contractual.py:573-595` (`vigente()`), contratos en `:99-134`; prueba del 07-10: `vigente('COOSALUD CONTRIBUTIVO', 2026-03-15)` → 68001S00060339-24 y `vigente('COOSALUD SUBSIDIADO', 2026-05-15)` → 68001C00060340-24; plata: `BITACORA.md:1474-1505` |
| 1.4 | conteos con `grep -c 're\.compile('` y `grep -cE '\.subn?\('` por archivo sobre `40f87cf5` (anexo B); `bitacora/2026-10-06_1609…md:171` (`partir_en_oraciones`, nueva, en `dictamen_postprocesor.py`) |
| 1.5 | `grabar_caso_real.py:43`; `autodeploy_motor_local.cmd:105-107` (sale si no hay código nuevo) y `:223` (`git reset --hard`) |
| 1.6 | `autodeploy_motor_local.cmd:278` (`pip install` sin revisar), `:329`, `:377`, `:385`; `BITACORA.md:26071-26074`; `test_la_regla_del_byte.py:37` |
| 1.7 | `glosa_service.py:10335` (aviso del Auditor Forense); `static/index.html:18838` (código interno del hallazgo) |
| 1.8 | `test_revisar_claves_iniciales.py`; `tools/servidor_motor_local.cmd:136`; `tools/VERIFICAR.cmd:66` |
| 1.10 | `bitacora/2026-10-07_1230…md:184-205`; `bitacora/2026-10-07_1044…md:87-89`; `bitacora/2026-10-07_0927…md:84-87`; `ronda3.json` (sin verificar n.º 1 y 9) |
| 2.1 | `tools/probar_ia.py:761` (grabación apagada), `:193`; motivos de NO LISTO de cada `volcado.json` |
| 2.2 | `tests/golden/casos_glosas.json`; `grabar_caso_real.py:24-29`, `:46`; corridas: `BITACORA.md:2474` (GL-4677), `:2429` (GL-4679), `:1725` (GL-4683), `:1654` (GL-4684), `:3675` y `:3767` (GL-4642 a 4647), `:2544` (SO4201); `bitacora/2026-10-07_1352…md` (GL-4967); `bitacora/2026-10-06_1449…md` (GL-4959 y 4960) |
| 2.3 | `repeticion_glosas.py:268-269` (avisos por texto exacto); `BITACORA.md:1559-1561` (dos nombres del Dispensario; «OTRA / SIN DEFINIR») |
| 2.4 | `BITACORA.md:2415-2426`, `:2933`, `:26076` |
| 3.1 | `bitacora/2026-10-06_1328…md:51-52` |
| 3.2 | `pdf_service.py:117-135`; lectura de PDF con PyMuPDF (ya instalado) |
| 3.3 | `pdf_service.py:138-198`; `analizar.py:443-453`; `bitacora/2026-10-06_1328…md:51` (3 a 5 s), `:121-125` (memoria en el PC y en el contenedor), `:136-137` (700 MB), `:155-157` (5 y 7 lectores), `:174-176` (46 autorizaciones), `:195-199` (ventana de error y español); `tools/AUDITAR_DEV_EPS.cmd:48-61`; `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md:185-187` (plan B) |
| 3.4 | `ubicacion_soportes.py` (desde el 27-10, MP-13: la búsqueda de P-117, con los 8 documentos del bot y 13 en la pantalla; antes, 11 títulos); `extractor_folios.py`; base local (SQLite) |
| 4.2 | el triage hoy solo es un freno: `glosa_service.py:6562` |
| 4.5 | `docs/PLAN_MOTOR_SIN_IA_DE_PAGO.md:224`; `BITACORA.md:24011-24013` |
| 5.1 | `normativa_completa.py:310-334` (art. 57); `plan_octubre/medir/patrones.py`, `noverif.py` |
| 5.2 | `bitacora/2026-10-07_0927…md:60-62` |
| 5.3 | `BITACORA.md:23827` |
| 5.4 | `BITACORA.md:4054-4066` |
| 5.8 | `glosa_service.py:17685`, `:17875` |
| 6.2 | anexo E; `bitacora/2026-10-07_0937_espacio…md:17`, `:51` |
| 6.3 | `glosa_ia_prompts.py` (conteo con `grep`, anexo B) |
| 7.1 | `glosa_service.py:9030-9176` (`_descomillar_citas_falsas`); los 8 archivos de prueba que la importan o la reemplazan: `test_ronda10_fixes`, `test_ronda26_produccion`, `test_la_peticion_y_el_silencio_administrativo`, `test_lo_que_mostro_la_bateria_nueva_del_06_10`, `test_la_cita_que_no_era_una_cita`, `test_estres_ronda2_fixes`, `test_lo_que_mostro_la_bateria_del_05_10`, `test_la_cita_con_la_referencia_detras`. Las 8 funciones: `_auditar_instrucciones_gestor`, `_es_sigla_o_codigo`, `_normalizar_mayusculas_sostenidas_legacy`, `_objecion_de_dinero_sin_resolver`, `_borrar_las_oraciones_marcadas`, `_descomillar_citas_falsas`, `_fecha_del_formulario`, `_extraer_codigo_glosa` |
| 7.2 | `glosa_service.py:15296-15335` |
| 7.3 | `grep -rln 'def _sin_tildes' app/` → 12 archivos (10 en `app/services`) |
| 7.5 | `imprimirDictamen` en `static/index.html` |
| Fase 8, pendientes sueltos | `BITACORA.md:23777-23780` (1 y 2), `:23867-23874` (3 y 4), `:24080-24081` (5), `:24051-24053` (6), `bitacora/2026-10-06_1636…md:51-54` (7), `BITACORA.md:1559-1561` (8) |
| 14.6 | `app/api/routers/glosas.py:3639` (borrar una glosa: coordinador o administrador) |
