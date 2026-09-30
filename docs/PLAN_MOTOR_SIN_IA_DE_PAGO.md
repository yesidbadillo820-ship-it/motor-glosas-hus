# Plan: el Motor de Glosas funcionando sin pagar IA

Escrito el 30-09-2026, después de la prueba de cinco casos difíciles
(GL-4685 a GL-4688). Lo pidió Yesid:

> «haz un plan detallado, muy pero realmente muy completo que nos ayude a
> solucionar desde acá y con códigos … ¿para qué me dices que aparte de los
> $200 dólares que te pago a ti tengo que pagar dinero por tokens u otras IA?»

Este documento es el camino que siguen todas las sesiones desde hoy. Cada
paso se marca en `BITACORA.md` cuando queda hecho **y probado**.

---

## 1. En diez líneas

1. **Leer un PDF no necesita IA de pago.** El motor ya saca el texto de los PDF
   con programas gratuitos (pdfplumber y PyPDF2), sin llamar a nadie.
   Comprobado en `app/services/pdf_service.py`.
2. Solo los PDF **escaneados** (una foto del papel) se mandaban a Anthropic o
   Gemini. Eso se reemplaza con un **lector de imágenes gratuito que corre en
   el PC** (Tesseract, en español).
3. **El problema de fondo no es la plata: es quién escribe el escrito.** Hoy lo
   escribe una IA gratuita (Groq) a partir de un prompt de 60.000 letras. El
   motor lo corrige después con 207 reglas que se pisan entre ellas. Por eso
   arreglar una cosa rompe otra, y por eso los cinco casos salieron mal.
4. **El cambio:** el escrito lo arma el motor, pieza por pieza, con **datos
   comprobados** y los **textos aprobados** del banco HUS. La IA, si la hay, solo
   pule la redacción y nunca pone un dato.
5. **Los datos salen de los soportes con programas, no con IA:** fechas,
   diagnósticos, triage, días de estancia, cantidades, medicamentos, materiales.
   Cada dato lleva el documento y la página de donde salió.
6. **Lo que el motor no pueda saber, no lo inventa:** le entrega al auditor
   las dos salidas (defender con esto, o aceptar con esto) para que decida.
7. Se hace **por familia de glosa, empezando por donde está la plata**
   (se mide primero con una herramienta que no saca datos del PC).
8. **Costo en IA: cero.** Lo que usted me paga cubre este trabajo de construir
   y arreglar el código. No está hecho para que el motor lo use en cada glosa
   del hospital. Por eso el plan quita esa dependencia.
9. Lo que se instala en el PC es gratuito: Tesseract, una vez. Hay que decir
   con qué permisos, y el bot lo dice.
10. Cada paso va con sus pruebas, la verificación local en VERDE y **un caso
    real**. Nada se da por bueno sin eso.

---

## 2. Lo que mostraron los cinco casos (30-09-2026)

| Caso | Qué pasó | De dónde viene |
|---|---|---|
| 1. Dispensario, estancia sin soportes (GL-4685) | Presentó lo que alegaba la entidad («según la nota de evolución…») como razón del hospital, y se inventó una «cláusula primera» del contrato | La IA escribe libre; nadie le dio los hechos |
| 2. FAMISANAR, dos causales (GL-4686) | Al TA0801 le puso el valor del SO0801 ($384.000 en vez de $96.000), y con eso el cuadro de tarifa concluyó «defender 100 %» | **Dato mal leído** (no es de la IA): el valor se toma de todo el texto, no de cada código |
| 3. Ratificación, fechas al revés | El motor la rechazó bien, pero en inglés técnico | Mensaje de error sin traducir (**ya arreglado**, commit `e736a4f4`) |
| 4. ADRES, factura de compra (GL-4687) | La plantilla SO del banco afirmó nueve soportes que nadie vio | **Texto aprobado** que afirma cosas que solo son ciertas si los soportes están |
| 5. POSITIVA (ARL), cobertura y doble cobro (GL-4688) | Contestó con «plan de beneficios» y citas «textuales» inventadas; defendió un cobro repetido | Dos partes del motor le ordenan normas del régimen de salud a una ARL (**verificado** en el prompt) |

**Lo que sí funcionó:** los frenos. Ninguno de los cinco salió «listo para
radicar». El motor ya no deja pasar un escrito malo como bueno. Pero el escrito
sigue malo, y eso no se arregla con más reglas encima: se arregla cambiando
quién lo escribe.

**Lo que no alcanzó a medirse:** los arreglos del 30-09 (el aviso «sin soportes
a la vista», un solo encabezado, las fechas) no estaban en el PC cuando se
corrieron los casos.

---

## 3. Qué hace hoy la IA en el motor, y qué la reemplaza

Comprobado en el código el 30-09-2026 (módulos que llaman a Anthropic, Gemini
o Groq):

| Para qué se usa la IA | Dónde | Hoy | Con este plan (costo $0) |
|---|---|---|---|
| Sacar el texto de un PDF con texto | `pdf_service.extraer` | **No usa IA** (pdfplumber / PyPDF2) | Igual, y se agrega PyMuPDF (ya instalado) para leer página por página |
| Leer un PDF escaneado | `pdf_service.extraer_con_ocr` | Anthropic → Gemini; sin ellos no lee nada | **Tesseract en el PC** (fase 1) |
| Mapa de folios («auditor forense») | `auditor_forense`, `forense_con_groq` | Anthropic/Gemini leen el PDF; si fallan, Groq con el texto | **Mapa de folios local**: página, tipo de documento, fechas, secciones (fase 1) |
| Sacar los datos clínicos del caso | Lo hace la IA al escribir, sin que nadie lo compruebe | IA | **Extractores por tipo de documento** con documento y página (fase 2) |
| Escribir el escrito | `glosa_service._llamar_ia`, `multi_codigo`, `quality_gate_adapter` | Groq (gpt-oss-120b); antes Anthropic/Gemini | **Generador único**: plantilla aprobada + datos comprobados (fase 3) |
| Reintentar cuando el escrito sale mal | `glosa_service` (reintento) | IA otra vez | Se vuelve innecesario: el generador no produce esos defectos (fase 3) |
| Refinar con IA (botón) | `glosa_service` (refinamiento) | IA | Opcional, con candado «sin datos nuevos» (fase 4) |
| Auditor pre-IA (`MULTI_AGENT_HABILITADO`) | `multi_agent` | Apagado por defecto | Se reemplaza por los extractores (fase 2) |
| Leer cláusulas de un contrato en PDF | `extractor_clausulas_contrato` | IA | Lectura con programa + revisión del auditor (fase 7, baja prioridad) |
| Asistente, búsqueda semántica, pre-auditoría clínica | `asistente_maestro`, `busqueda_semantica`, `preauditoria_cruce_clinico` | IA | Fuera del camino de la glosa; se apagan si no hay IA, sin romper nada |

---

## 4. La regla que cambia todo

> **El motor arma el escrito. La IA, si existe, solo lo pule.**

Hoy el camino es:

```
texto de la glosa + soportes  →  prompt de 60.000 letras  →  IA escribe  →  207 reglas corrigen  →  frenos
```

Con este plan:

```
texto de la glosa ──┐
soportes (PDF) ─────┼→ DATOS COMPROBADOS (cada uno con documento y página)
contrato y tarifa ──┤
RIPS y factura ─────┘
            ↓
   REGLAS POR FAMILIA (TA, SO, FA, AU, CO, CL…) → qué se contesta y con qué
            ↓
   PLANTILLA APROBADA del banco HUS + los datos en sus casillas
            ↓
   ESCRITO ARMADO POR EL MOTOR  (cada frase sabe de dónde salió)
            ↓
   [opcional] IA pule la redacción → CANDADO: si agrega un dato, se descarta
            ↓
   frenos de siempre (los que hoy funcionan)
```

Tres consecuencias:

- **No hay dato inventado posible.** Un número, una fecha, un código o una norma
  que no esté en los datos no entra al escrito.
- **No hacen falta las 207 reglas que corrigen después.** Se retiran familia por
  familia, cuando el generador las vuelve innecesarias (regla del proyecto: «no
  se agrega una red sin retirar otra»; aquí se retiran).
- **Sin IA el motor sigue funcionando.** La redacción queda más seca, pero es
  correcta y verificable.

---

## 5. Las fases

Cada fase se entrega en cambios pequeños. Cada uno lleva sus pruebas, la
verificación local en VERDE (`bash scripts/verificar.sh`), la entrada en la
bitácora y un caso real corrido en el PC.

### Fase 0 — Ya mismo: cerrar lo abierto y medir

| # | Qué | Estado |
|---|---|---|
| 0.1 | PR del 30-09: el aviso «sin soportes a la vista», un solo encabezado con plantilla, fechas en español | **Hecho:** PR #844, fusionado el 30-09 |
| 0.2 | **Cada causal con su propio valor** en una glosa de varios códigos (caso 2) | **Hecho:** PR #846, fusionado el 30-09 |
| 0.3 | **A una ARL no le llegan normas del plan de beneficios.** Eran cuatro caminos, comprobados en el prompt real del caso 5: el bloque «AGENTE JURÍDICO» (Res. 5269/2017 y art. 168), tres plantillas del banco en modo copia (CO-G01, CO-G02, CO-G03), dos respuestas tipo (BDUA/ADRES y pago global) y la lista de soportes («norma de inclusión PBS») | **Hecho en la rama** (PR del 30-09, tarde) |
| 0.4 | El revisor de citas repite el mismo aviso (5 veces en el caso 5) | **Hecho en la rama:** un aviso por hallazgo, con «aparece N veces»; las cifras no cambian |
| 0.5 | **Medir dónde está la plata:** `tools\CONTAR_GLOSAS_POR_FAMILIA.cmd` (sesión normal) cuenta glosas y valor por familia, entidad y quién escribió el escrito. No saca datos del paciente | **Hecho el 30-09** (resultado abajo) |
| 0.6 | **Que el motor sepa qué se contestó por los bots.** La cola de recepción muestra 862 glosas «pendientes» ($2.763M), 470 con la fecha VENCE ya pasada. Pero COOSALUD (528 de ellas) se contesta en su portal con el bot, y el bot no le avisa al motor | **Descartado por Yesid el 30-09:** «necesito que este motor esté 100 % funcional». Lo que se le pregunta es «encontré esto que ayuda al motor, ¿lo implemento?» |
| 0.7 | **Las citas «textuales» inventadas con la referencia detrás** («“…” (ART. 2 LEY 1751 DE 2015)»): el revisor no las veía; las tres del caso 5 pasaron sin aviso | **Hecho en la rama:** hallazgo grave y «NO LISTO», solo en la revisión final (ninguna red borra ni reescribe por ella) y sin marcar lo que se transcribe de la glosa. En los 22 papeles reales marca una más (la c15), inventada |
| 0.8 | **Batería de prueba de la IA** (la pidió Yesid el 30-09: «hasta saber en qué cosas siempre falla»). Unos 30 casos inventados, uno por cada punto débil conocido; un bot de doble clic los corre con el motor del PC varias veces cada uno, revisa cada escrito solo y entrega un Excel con «falla X de N» por tipo de falla | **En curso** |

**Resultado de la medición del 30-09** (últimos 90 días, `data\motorglosas.db`
del PC; detalle en `BITACORA.md`):

- **La cola de recepción** (renglones del Excel de recepción, sin código de
  glosa) tiene 1.429 conceptos y $6.858M:
  - **EXTEMPORÁNEAS:** 512 ($3.772M), que ya llevan su texto fijo, sin IA;
  - **RADICADAS pendientes:** 862 ($2.763M), 470 con VENCE pasado ($2.698M);
  - **RATIFICADAS:** 30 ($88M), también con texto fijo.
  - Solo 10 renglones ($120M) son de facturas que ya tienen conceptos
    analizados. No hay doble cuenta que importe.
- **Lo analizado por conceptos** suma $822M:
  - el 85 % de TA ya sale sin IA;
  - lo que Groq escribe con más plata es SO ($251M) y luego AU ($173M);
  - CL es el 0,7 % ($22M).
- **Orden del generador (fase 3):** SO → AU → CO → la parte de TA que escribe
  Groq → FA → CL.

Decisiones de Yesid que siguen abiertas (ver `BITACORA.md`, PENDIENTE):

- el «vicio de ausencia de concepto técnico especializado»;
- el art. 17 de la Ley 23/1981 en la plantilla CL;
- la plantilla CO con la Res. 2641/2024 (derogada desde el 01-01-2026, según el corpus del motor);
- las 14 plantillas del banco que afirman soportes (casi todas las SO);
- la HUS0000548749, que vence el 02-10.

### Fase 1 — Leer todos los soportes sin IA

**1.1 OCR local para los escaneados.**
- **Qué:** Tesseract con el idioma español. Cada página escaneada se convierte en
  imagen (PyMuPDF, a 300 puntos por pulgada) y Tesseract la lee.
- **Dónde:** dentro de `pdf_service.extraer_con_ocr`, **antes** de Anthropic y
  Gemini, que quedan como opción apagada.
- **Memoria:** cada archivo leído se guarda por su huella (hash), así el mismo
  PDF no se vuelve a leer. El OCR local es lento: unos segundos por página.
- **Instalación en el PC:** una sola vez, con un bot de doble clic. Si el
  instalador de Tesseract pide administrador, el bot lo dice antes y se corre
  con «Ejecutar como administrador». Lo demás corre con la sesión normal.
- **Plan B**, si la calidad en español no alcanza: PaddleOCR con su modelo
  «latin» (también gratis y local). Se decide con la medición del paso 1.3,
  no antes.

**1.2 Mapa de folios local** (reemplaza el del «auditor forense»).
- Por cada soporte de la factura, página por página, guarda:
  - el tipo de documento: por el nombre del archivo (FEV, HEV, EPI, HAU, HAM,
    DQX, OPF, PDE, PDX…), que el motor ya reconoce, y por el contenido;
  - las fechas y horas;
  - las secciones: EPICRISIS, EVOLUCIÓN, PLAN, DIAGNÓSTICO, NOTA DE
    ENFERMERÍA, DESCRIPCIÓN QUIRÚRGICA, TRIAGE…;
  - los códigos que aparecen: CUPS, CIE-10, medicamentos, materiales.
- Se guarda en el PC (SQLite), nunca en GitHub, porque lleva datos clínicos
  (Ley 1581/2012).

**1.3 Medición en el PC, sin sacar datos.**
- `tools\MEDIR_LECTURA_LOCAL.cmd` (sesión normal) recorre una muestra de
  facturas reales.
- Solo dice números: cuántas páginas tenían texto, cuántas eran escaneadas,
  cuántas leyó el OCR y cuántas quedaron vacías. Ningún texto clínico sale del
  PC.

**Cuándo está lista:** en la muestra real, el 95 % o más de las páginas tienen
texto (propio u OCR) y el mapa de folios sale sin llamar a ninguna IA. Si no
se llega, se dice cuánto falta y por qué.

### Fase 2 — Sacar los hechos de los soportes

Los soportes del HUS salen del mismo sistema (Dinámica Gerencial) con el mismo
formato. Eso permite leerlos con reglas fijas, como se leen los RIPS (el motor
ya lo hace en `rips_fechas_atencion`).

| Documento | Hechos que se sacan |
|---|---|
| Epicrisis (EPI) | fecha y hora de ingreso y egreso, diagnósticos (CIE-10), motivo, conducta, estado al egreso |
| Historia clínica / evoluciones (HEV) | cada evolución con fecha y hora, profesional, plan, órdenes |
| Hoja de urgencias (HAU) | triage, hora de llegada, motivo de consulta |
| Hoja de administración de medicamentos (HAM) | medicamento, dosis, fecha y hora de cada aplicación |
| Descripción quirúrgica (DQX) y registro de anestesia | procedimiento, hallazgos, materiales usados, horas |
| Soportes de procedimientos, estancia y diagnóstico (OPF, PDE, PDX) | procedimiento, días, resultados |
| RIPS (JSON) | servicios, fechas y cantidades (ya se lee) |
| Factura (FEV / XML) | renglones facturados: código, cantidad, valor |

Cada hecho queda así (**trazable**: se comprueba sin fe ciega):

```python
@dataclass(frozen=True)
class Hecho:
    tipo: str          # "fecha_egreso", "triage", "dias_estancia", "cantidad_facturada"…
    valor: str         # "12/08/2026", "III", "3", "10"…
    documento: str     # "EPI_900006037_HUS548749.pdf"
    pagina: int        # 2
    frase: str         # la frase literal del soporte de donde salió
```

**Cuándo está lista:** con las facturas reales que ya conocemos (548749,
411355, 538275, 549506, 541440), los hechos clave salen con su documento y su
página. Se comprueba en el PC con un bot que compara contra lo que el auditor
confirma.

### Fase 3 — El generador único, familia por familia

**3.1 Los datos del caso** se arman sin IA:

```python
@dataclass
class CasoGlosa:
    codigo: str                 # "TA0801"
    valor_objetado: int         # el de ESTE código (arreglo 0.2)
    servicio: str               # "ECOCARDIOGRAMA TRANSTORACICO"
    cups: str | None            # "881202"
    entidad: str                # "FAMISANAR EPS"
    regimen: str                # "EPS", "ARL", "SOAT/ADRES", "ESPECIAL (DISPENSARIO)"…
    contrato: Contrato | None   # número, vigencia, factor/tarifa (malla contractual)
    fecha_servicio: date | None # del formulario o del RIPS
    observacion: str            # lo que objeta la entidad, en sus palabras
    hechos: list[Hecho]         # de la fase 2
```

**3.2 Las reglas por familia.** Qué se contesta sale de los datos; el texto, de
las plantillas aprobadas. Orden propuesto (se ajusta con la medición 0.5):

- **TA (tarifas).**
  - Si facturado ≤ pactado, se defiende con la cuenta a la vista (valor,
    factor y cláusula de la malla contractual).
  - Si facturado > pactado, **aceptación parcial** con la diferencia exacta.
  - Si no hay contrato vigente para la fecha del servicio, se liquida al SOAT
    del manual y **se avisa al auditor**. Nunca se escribe «tarifa pactada»
    sin el renglón del contrato.
- **SO (soportes).**
  - Se busca en el mapa de folios el documento que exige la causal.
  - Si está, se nombra con archivo y página.
  - Si no está, no se afirma que se aportó: se ofrece y se exige que la entidad
    precise cuál echa de menos.
  - La factura de compra: el texto del 17-09 para el Dispensario; para el ADRES,
    la práctica de anexarla.
- **FA, IN, ME (facturación, insumos, medicamentos).**
  - Se comparan los renglones de la factura contra la hoja de medicamentos, la
    descripción quirúrgica o el RIPS.
  - Un doble cobro real **se acepta**, y uno que no lo es se defiende con los
    renglones.
- **AU (autorización).** Con el triage de la hoja de urgencias se decide si fue
  atención inicial de urgencias. El art. 168 solo va si aplica.
- **CO (cobertura).** Según el **régimen** del pagador: la ARL con su régimen,
  sin plan de beneficios; el SOAT/ADRES con el suyo; el Dispensario con el
  Decreto 1795/2000.
- **CL (pertinencia).** Es la más difícil, y va de última.
  - El párrafo «FRENTE A LA GLOSA…» se arma con los hechos: días, triage,
    evoluciones, egreso.
  - Si los hechos coinciden con lo que alega la entidad (por ejemplo, egreso el
    mismo día esperando paraclínicos), el motor **no concluye que era
    pertinente**: se lo marca al auditor.

**3.3 «Decide el auditor».** Cuando los datos no alcanzan o le dan la razón a la
entidad, el motor no adivina. Entrega:

- las dos salidas armadas: defender con los hechos X, o aceptar con el valor Y;
- lo que falta para decidir (un documento, una fecha).

Así se cumple el mandamiento 9: lo que compromete plata del hospital lo decide
una persona.

**3.4 Un solo sitio.** El escrito se arma en un solo lugar y nada lo reescribe
después. Es la «Fase 1» de `MASTER_IMPROVEMENT_PLAN.md`, hecha de verdad.

**Cuándo está lista cada familia:** en las glosas grabadas (la grabadora del
28-09 las repite sin costo), el porcentaje de conceptos «listos» sin IA llega a
la meta que se fije con la medición 0.5. Y ningún dato del escrito queda sin su
fuente.

### Fase 4 — La IA, opcional y con candado

- **Qué hace la IA:** solo mejora la redacción del escrito ya armado.
- **El candado** (`verificar_que_no_agrega`): todo número, fecha, código,
  norma, artículo y documento del texto de la IA tiene que estar en el
  borrador del motor. Si agrega uno, se descarta su versión y queda la del
  motor. Esto hace imposible, por construcción, lo que hoy corrigen muchas de
  las 207 reglas: normas inventadas, citas «textuales», soportes que nadie
  vio.
- **Quién pule:**
  1. Groq, mientras siga respondiendo (si es la capa gratuita, tiene límites de
     uso);
  2. o un modelo local en el PC (Ollama, con un modelo de 7 u 8 mil millones de
     parámetros). Es gratis, pero necesita memoria. Antes se miran las
     características del PC (comando en el anexo).
- **Anthropic y Gemini** quedan apagados. Si algún día se pagan, entran por el
  mismo candado.

### Fase 5 — Retirar las redes

Por cada familia que pasa al generador, se apagan las reglas de reescritura que
ya no hacen falta. Una prueba demuestra que el generador no las necesita. El
número de reglas (207 hoy) se anota en la bitácora cada vez que baja.

### Fase 6 — Medir siempre, sin costo

- **Tablero semanal**, con la grabadora y el juego dorado: por familia y
  entidad, cuántos conceptos salieron «listos» sin IA, cuántos marcó «decide
  el auditor» y cuántos corrigió el auditor a mano.
- **Cada caso real se graba** en el juego dorado
  (`python tools\grabar_caso_real.py "ruta\del\papel.pdf"`), como ya es regla.
- **Los cinco casos del 30-09** quedan como pruebas fijas.

### Fase 7 — Lo demás (baja prioridad)

Leer contratos en PDF, el asistente y la búsqueda semántica: funcionan con IA
si la hay, y si no se apagan sin romper la glosa.

---

## 6. Lo que el motor NO va a hacer solo (dicho de frente)

- **El juicio clínico fino** (por qué una estancia era necesaria, más allá de lo
  que dicen los documentos). El motor saca los hechos con su folio y los
  ordena; la conclusión clínica, cuando no es evidente, es del auditor o del
  auditor médico.
- **Decidir aceptar o defender** cuando los hechos le dan la razón a la entidad.
- **Suplir un soporte que no está.** Si la historia clínica no está en el
  servidor, el motor lo dice y pide anexarla; no escribe como si estuviera.
- **Leer letra a mano ilegible.** El OCR lee lo impreso y lo escaneado con
  calidad razonable. Lo manuscrito queda marcado como «no se pudo leer».
- **El 100 % de las glosas sin intervención humana.** La meta real es otra:
  nunca radicar algo falso, contestar solo lo mecánico (tarifas, soportes,
  cantidades) y darle al auditor los hechos con folio para lo demás.

---

## 7. Costos

| Concepto | Costo |
|---|---|
| IA de pago (Anthropic, Gemini) | **$0**: apagadas |
| Tesseract (OCR) | Gratis, se instala una vez en el PC |
| PyMuPDF, pdfplumber, PyPDF2 | Gratis, ya instalados |
| Groq | Lo que hoy cueste: si es la capa gratuita, $0 con límites. El plan no depende de él |
| Modelo local (opcional) | Gratis; usa memoria y tiempo del PC |
| Tiempo del PC | El OCR local tarda unos segundos por página escaneada; se guarda para no repetir |

---

## 8. Riesgos y cómo se controlan

| Riesgo | Cómo se controla |
|---|---|
| El formato de los PDF de Dinámica cambia | Los extractores avisan cuando no reconocen un documento, y la medición semanal lo muestra |
| El OCR lee mal un número | Un dato de OCR se marca como tal, y en plata o fechas pide confirmación del auditor |
| Se rompe algo que hoy funciona | Juego dorado, grabadora y verificación local en cada cambio. Las familias se migran una a una y las demás siguen como hoy |
| El escrito queda más seco sin IA | Se acepta: correcto y verificable vale más que bonito. La fase 4 lo pule si hay IA |
| Datos clínicos fuera del PC | El mapa de folios y los hechos viven en el PC (SQLite, `.gitignore`). Las herramientas de medición solo dan números |

---

## 9. Cómo se trabaja cada paso (reglas del repo)

1. Un cambio pequeño por paso, en la rama de trabajo, con PR en borrador.
2. Pruebas de `pytest` con casos borde: sin soportes, factura en cero, fecha al
   revés, PDF vacío, escaneado.
3. `bash scripts/verificar.sh` en VERDE. Si sale ROJO, no se fusiona.
4. Un caso real corrido en el PC antes de dar el paso por bueno (mandamiento
   12), sin sacar datos del paciente.
5. Bitácora al cerrar cada frente, en lenguaje claro.

---

## 10. Qué se necesita de Yesid

1. ~~**Fusionar el PR del 30-09** y confirmar que el PC lo tiene.~~ **Hecho:**
   #844 y #846 fusionados el 30-09. Falta el PR de la tarde (caso 5).
2. ~~**Correr `tools\CONTAR_GLOSAS_POR_FAMILIA.cmd`** y pegar el resumen.~~
   **Hecho el 30-09** (resultado en la fase 0). Para volver a correrla: desde la
   carpeta donde corre el motor (`C:\motor-glosas\repo`), con doble clic
   (sesión normal), o en PowerShell con `.\` delante:
   `.\tools\CONTAR_GLOSAS_POR_FAMILIA.cmd`. Desde otra copia del repositorio
   cuenta otra base, y la herramienta lo avisa.
3. Cuando esté el bot de la fase 1, **correr la medición de lectura local**
   (sesión normal) y pegar los números.
4. Cuando esté la batería (paso 0.8), **correrla en el PC** (sesión normal) y
   mandar el Excel. Solo tiene casos inventados: no lleva datos de pacientes.
5. **Las decisiones abiertas** (sección 5, fase 0).
6. Para la fase 4 opcional: las características del PC (anexo).

---

## Anexo — Detalle técnico para las sesiones que siguen

**Módulos nuevos (propuestos):**

```
app/services/lectura_local/
    ocr_local.py          # ocr_pdf(bytes) -> list[PaginaLeida]; Tesseract "spa"; caché por hash
    mapa_de_folios.py     # mapa_de_la_factura(numero_factura) -> list[Pagina] (tipo, fechas, secciones)
app/services/hechos/
    modelo.py             # Hecho, CasoGlosa, Contrato
    epicrisis.py          # extraer(paginas) -> list[Hecho]
    evoluciones.py
    urgencias.py          # triage, hora de llegada
    medicamentos.py
    quirurgico.py         # DQX + anestesia
    factura.py            # renglones del FEV/XML
app/services/generador/
    armar.py              # armar_escrito(caso) -> Escrito  (el único sitio)
    tarifas.py            # responder_ta(caso) -> Parrafos
    soportes.py           # responder_so(caso)
    cantidades.py         # FA/IN/ME
    autorizacion.py       # AU
    cobertura.py          # CO, por régimen
    pertinencia.py        # CL
    candado.py            # verificar_que_no_agrega(texto_ia, escrito) -> list[str]
tools/
    CONTAR_GLOSAS_POR_FAMILIA.cmd / contar_glosas_por_familia.py   (hecho)
    MEDIR_LECTURA_LOCAL.cmd / medir_lectura_local.py               (fase 1)
    INSTALAR_OCR_LOCAL.cmd                                          (fase 1)
```

**El escrito sabe de dónde sale cada frase:**

```python
@dataclass
class Frase:
    texto: str
    fuente: str   # "plantilla SO-G03", "hecho EPI p.2", "contrato S-13-1-03-1-04958", "norma corpus"

@dataclass
class Escrito:
    frases: list[Frase]
    decision: str         # "DEFENDER", "ACEPTAR_PARCIAL", "DECIDE_EL_AUDITOR"
    valor_aceptado: int
    avisos: list[str]     # lo que el auditor debe mirar
```

**Características del PC para la fase 4** (PowerShell, sesión normal):

```
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores
Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM
```
