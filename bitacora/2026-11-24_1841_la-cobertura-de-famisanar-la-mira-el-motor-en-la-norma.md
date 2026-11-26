### La cobertura de FAMISANAR la mira el motor, en la norma (24-11, noche) (Claude Code)

**El encargo.** En la medición del libro del 17-11, FAMISANAR tenía 239 grupos de
CO0701 (medicamentos) y CO0601 (dispositivos) «no incluidos en la respectiva
cobertura». Todos iban a la IA, y la IA escribía «el servicio está incluido en el
Plan de Beneficios» sin haberlo mirado. Yesid, 24-11 (G-60): «si claro revisar en
normatima que todo tenga la cobertura».

**Lo que objeta FAMISANAR.** Lo más corriente de una hospitalización:
- **medicamentos:** omeprazol, acetaminofén, solución salina, lactato de Ringer,
  enoxaparina, tramadol, ondansetrón;
- **insumos:** jeringas, catéteres, sondas, equipos de bomba de infusión, vendas.

La observación copia la definición del Manual y nombra el producto: «SERVICIO SIN
COBERTURA OMEPRAZOL (FC) CAPSULA 20 MG CÓDIGO U41072-10».

**Lo que se hizo:**
1. **La norma, entera y del original.** Se bajó la Resolución 2765 de 2025: el
   escaneo firmado con sus cuatro anexos (151 hojas, normograma.com), cotejado con
   la transcripción del normograma de la JEP. Es el plan de beneficios que rige
   desde el 1-1-2026 (art. 113).
2. **El Anexo 1 como datos del motor** (`app/data/pbs_res2765_2025_anexo1.json`):
   las 1.225 filas, sin huecos en la numeración.
   - **A1:** 1.132 principios activos, por su nombre.
   - **A2:** 79 subgrupos ATC, revisados uno por uno contra la imagen de cada
     página.
   - **A3 y B.**

   Lo que el escaneo leyó mal y se corrigió mirando la página queda anotado con la
   página donde se vio (en la 55, por ejemplo, «□COCAÍNA» era LIDOCAÍNA).
3. **El código ATC de cada medicamento, del INVIMA.** La sección A2 no nombra los
   medicamentos: dice «todos los del subgrupo ATC A02BC».
   - El código de la factura del HUS es el CUM: «41072-10» es el expediente 41072.
   - El INVIMA publica el ATC de cada expediente en datos.gov.co, en los cuatro
     conjuntos del CUM (vigentes, vencidos, en renovación y otros estados),
     actualizados el 16-11-2026.
   - Quedó en `app/data/atc_cum_invima.json.gz`: 36.180 expedientes.
4. **El escrito lo arma el motor, sin la IA** (`app/services/cobertura_pbs.py`).
   - **Cada medicamento con su fila del Anexo 1.** Por ejemplo, el omeprazol va al
     n.° 1134, subgrupo ATC A02BC, inhibidores de la bomba de protones.
   - **Cada insumo con el art. 53.** Los dispositivos no van en un listado: la EPS
     debe garantizar todos los necesarios, «sin excepción», salvo excepción
     expresa. Para jeringas, equipos y catéteres va además el parágrafo del art. 40
     (dispositivos para administrar medicamentos).
   - **Cita los artículos 14, 33, 50, 53 y 40, entre comillas y al pie de la
     letra.** Se cargaron en la biblioteca de normas, y el control de citas los da
     por buenos.
   - **Se defiende el 100 %** (MG-25).
5. **Solo se afirma cuando se puede.** Si no, escribe la IA, como antes:
   - con una EPS del régimen de salud, no con la Policía, el Dispensario, el
     FOMAG, el PPL, una ARL, una aseguradora del SOAT ni el ADRES;
   - con el servicio de 2026 según el RIPS. Para 2025 rige la Res. 2718 de 2024,
     que no está cargada;
   - con una observación que habla solo de la cobertura. «Incluidos en la tarifa
     integral de la estancia» (SALUD TOTAL) no es esto;
   - con cada medicamento en una fila sin condiciones, letra por letra, y con la
     sal cuando la fila la exige (art. 33, parágrafo 2). La «CEFTRIAXONA (SAL
     SÓDICA)» se afirma porque el INVIMA la registra como disódica.

**Con los 239 grupos reales del libro:**
- el motor arma 236 escritos, y todos pasan el control de citas sin un solo
  reparo;
- los 3 que deja a la IA son, a propósito:
  - el bicarbonato, cuya fila financia solo las formas «no efervescentes»;
  - la «DEXTROSA A.D.», que no coincide letra por letra con «DEXTROSA EN AGUA
    DESTILADA»;
  - los «DERECHOS DE SALA DE YESOS», que es un procedimiento y no un insumo.
- Revisé uno por uno los 51 medicamentos distintos con su fila, y todas las
  asignaciones son correctas.

En la prueba con el motor completo salió un tropiezo, y se arregló: «(PÁGINA 70)»,
la página de la fila, la leía el control de folios como un folio del expediente que
no existe, y dejaba el escrito NO LISTO. La página quedó solo en la nota para el
auditor.

**La batería** dio primero ROJO, con 2 fallas, y eran efecto del cambio. La N01 de
la batería del 14-10 (la cánula nasal de FAMISANAR), con el RIPS de 2026, ya la
contesta el motor y no llega a la IA. Las dos pruebas que miran lo que recibe la IA
pasaron a la N02, una dextrosa que el motor no puede afirmar, y una prueba nueva deja
dicho el cambio. Después dio **VERDE** sobre `cbea37e0`: 32.787 pruebas, 0 fallas.

#### PENDIENTE
- **Que Yesid confirme cómo quedó** (anotado en G-60 como «lo propuso Claude»).
- **Los servicios de 2025.** Rige la Res. 2718 de 2024 y su anexo, que no están
  cargados. Esos grupos siguen con la IA.
- **La medición del libro sin el expediente** no ve el cambio: sin el RIPS no se
  sabe el año del servicio. En el PC, con Y:, sí.
- **El módulo de la IA para la cobertura** sigue diciendo «el servicio está
  incluido en el Plan de Beneficios». Cuando el motor no puede afirmarlo, podría
  decirle a la IA lo que encontró (la fila con condiciones, el nombre que no
  coincide), en vez de dejarla afirmar sin mirar. Toca el prompt de todas las
  glosas CO: quedó como pregunta para Yesid, **P-253**.
- **Las ratificaciones de POSITIVA que solo traen la fórmula** («…ha sido
  ratificado… entra al PROCESO DE CONCILIACIÓN»), sin motivo: van a la IA por la
  regla de las aseguradoras (25-08), y la IA no tiene qué refutar. Son 12 grupos
  del libro ($ 4.687.471). Quedó como pregunta, **P-254**.

#### LO QUE SIGUE
- Yesid revisa y fusiona el #1277 si la batería da VERDE, y corre el autodespliegue.
- La primera glosa de FAMISANAR de 2026 que se analice en el PC es la prueba real:
  hay que mirar el escrito y la fila que nombra.

#### CHANGELOG
- `app/services/cobertura_pbs.py` (nuevo): la búsqueda en el Anexo 1 (por nombre y
  por ATC), los insumos, la observación y el escrito.
- `app/data/pbs_res2765_2025_anexo1.json` y `app/data/atc_cum_invima.json.gz`
  (nuevos), con su fuente y su fecha adentro.
- `app/services/glosa_service.py`: el escrito de cobertura en la cadena de textos
  fijos (`CO_PLAN_DE_BENEFICIOS`, defender el 100 %, sin retocar las citas).
- `app/services/normativa_completa.py`: la Res. 2765 de 2025 con los arts. 3
  (num. 1), 14, 33, 40, 50, 53 y 113, y su último artículo.
- `tests/test_services/test_la_cobertura_del_plan_de_beneficios.py`: 37 pruebas,
  incluido el motor completo con la IA de mentira. Sin el módulo fallan 7.
- `docs/DECISIONES_DEL_AUDITOR.md`: cómo se hizo, bajo G-60.
