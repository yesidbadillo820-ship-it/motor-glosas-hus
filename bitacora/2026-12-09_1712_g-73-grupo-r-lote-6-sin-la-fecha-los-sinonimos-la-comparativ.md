### G-73 grupo R lote 6: sin la fecha, los sinónimos, la comparativa, la causal del Manual, las resoluciones y el porcentaje de la malla (09-12)

Sexto lote del grupo R del informe. Yesid escribió el 09-12-2026: «R: de acuerdo con las
54. Hágalas con su prueba y en PR en borrador». Este lote hace P-71, P-86, P-121, P-55,
P-211 y P-120. P-189 cambia lo que recibe la IA y, como lo dejó la decisión, va en un
cambio aparte (lote 7). Rama `opencode/g73-grupo-r-lote-6`, PR en borrador contra
`motor-glosas`.

**P-71 · Sin la fecha del servicio, el párrafo no dice que el contrato no regía.** Con
solo la fecha de radicación, el párrafo de tarifa ya no dice que el plazo corrió ni que no
obraba adición vigente: dice «SIN LA FECHA DE PRESTACIÓN DEL SERVICIO NO SE SABE SI SU
PLAZO LA CUBRÍA NI QUÉ TARIFA REGÍA». Con la fecha del RIPS, como estaba. Una prueba de la
tanda 2 que fijaba el texto de antes («esa parte es P-71, que decide Yesid») se ajustó a la
decisión.

**P-86 · Preguntas a los PDF con otras palabras.** Lo que quedó: «Una lista corta de
sinónimos médicos, a la vista en el código». Doce grupos en `_SINONIMOS_MEDICOS`
(`app/services/consulta_soportes.py`): la vacuna antitetánica y el toxoide tetánico, la
vacuna y el «biológico», la transfusión y los hemocomponentes, el oxígeno, el
electrocardiograma, la tomografía y la escanografía, la glucometría y la glicemia, la
nebulización y la terapia respiratoria, la intubación y la ventilación mecánica, la
diálisis, el hemograma y el cuadro hemático, el uroanálisis y el parcial de orina. Lo que
la lista no tiene («Td adulto») lo sigue cubriendo el aviso de las páginas sin ver.

**P-121 · La radiografía comparativa va sumada a su región.** Lo que quedó: «Sumado al de
la región, con la cuenta a la vista: es lo que dice el texto del manual». El SOAT 21106
dice «Comparativas de las regiones anteriores; al valor de la región agregar». Ahora la
base SOAT del CUPS, el liquidador (la búsqueda por CUPS y lo pactado «SOAT ± %»), el escrito
y el cuadro del auditor la muestran sumada, con la cuenta:
- 873412, cadera: $84.900 (21105) + $45.200 = $130.100 en 2026; $124.000 en 2025;
- 873422, rodillas: $99.900 (21102) + $45.200 = $145.100; $138.500 en 2025;
- 873303, pies con apoyo: $99.400 (21103) + $45.200 = $144.600; $137.900 en 2025.

Los otros tres CUPS de la comparativa no dicen la región (cabe en la 21101 o en la 21102):
quedan sin base SOAT y el motor dice por qué, con los valores para sumar a mano. Esto
arregló además un aviso equivocado: el del SOAT sin contrato habría dicho que una
comparativa de cadera facturada en $130.100 pasaba el SOAT en $84.900.

**P-55 · El nombre de AU0102 y AU3803 como lo trae el Manual.** Lo que quedó: «Claude lo
busca en el Anexo 3 publicado y lo deja en el catálogo». Se leyó el PDF publicado de la
Res. 2284 de 2023 (Anexo Técnico No. 3):
- AU0102: «El servicio de internación donde se produjo la estancia no corresponde al
  autorizado».
- AU3803: «El traslado asistencial de pacientes no cuenta con la autorización»; la nota
  del AU38 dice «No aplica en el caso de traslado asistencial de pacientes en condición de
  urgencias».

Ninguno trae la urgencia en el nombre. Por MG-05, en «AU3803 - TRASLADO ASISTENCIAL DE
URGENCIA SIN AUTORIZACION» la urgencia la escribió la entidad y el art. 168 viene al caso.
La nota del Manual, copiada o resumida («no aplica en urgencias»), no cuenta.

**P-211 · Las resoluciones de tarifas del HUS, cada una con su vigencia.** Lo que quedó:
«Leer esa columna, y que rija la resolución vigente a la fecha del servicio (no solo la
más nueva)». El lector de tarifas lee «VALOR RESOLUCIÓN» (las hojas de 2022 a 2025 de
«RESOLUCIONES CONSOLIDADAS HUS» se perdían enteras). En un libro con hojas de varios años,
cada precio entra con la vigencia de su resolución: desde el 1.° de enero del año de su
hoja hasta el día antes de la siguiente que trae el código. El cargue guarda un renglón
por resolución, y el análisis escoge el que regía el día del servicio; sin fecha, el más
nuevo. Dos resoluciones seguidas con el mismo precio quedan en un solo renglón.
*Supuesto, sin el archivo real:* la resolución rige desde el 1.° de enero del año de su
hoja (P-317).

**P-120 · En el liquidador manda la malla.** Lo que quedó: «Manda la malla (como MG-28), y
la casilla «Entidad» llena sola el porcentaje del contrato vigente; si la tabla dice otra
cosa, se avisa». Lo pactado «SOAT ± %» usa el porcentaje del contrato que la malla da por
vigente en el año del servicio, y si la tabla cargada dice otro, la fila lo avisa: «La
tabla de tarifas cargada dice SOAT −10 % y la malla, SOAT −5 % (contrato S13103104958):
manda la malla». La pantalla trae la casilla «Entidad», con las de la malla: al escogerla,
el porcentaje se llena solo y dice de qué contrato sale. Si la malla no da porcentaje
(tarifas propias o pactadas, SOAT en salarios mínimos, sin contrato ese año), lo dice y no
toca la casilla. En el año en curso se mira el contrato de hoy; en uno pasado, el del 31
de diciembre.

**Cómo se comprobó.** Pruebas nuevas: 43 de P-86, 22 de P-121, 12 de P-55, 17 de P-211 y 15
de P-120, más las 11 de P-71. Las relacionadas de cada punto pasan: 624 de la consulta a
los PDF, 1.620 de tarifas y liquidador (P-121), 7.914 del art. 168 y el juego dorado
(P-55), 1.544 de tarifas (P-211), 1.544 del párrafo del contrato (P-71) y 6.518 del
liquidador y la pantalla (P-120). La batería completa va en el PR.

**La primera batería completa salió ROJA, con 2 fallas de este lote.** Las dos pruebas
miraban el código del texto fijo de tarifas con una ventana fija de letras:
- una, 1.500 antes de `tipo_glosa = "TA_TARIFA"`, para ver la condición del `elif`;
- la otra, 300 después de `generar_texto_injustificada(`, para ver `fecha_hecho`.

El dato de P-71 (`fecha_cierta`, con su comentario) empujó las dos cosas fuera de la
ventana, aunque seguían ahí. La condición estaba a 1.371 letras; con el dato de P-60 (lote
E3) quedaba a 1.462, y con el de P-71 a 1.521. Ahora las dos pruebas miran el bloque de
verdad: el `elif` con su llamada, y la llamada entera. Comprueban lo mismo de antes. Se
corrieron también con E3 y R6 juntos, y pasan las 810 pruebas de los dos lotes.

#### PENDIENTE
- **P-315 (decide Yesid):** la plantilla CO-G08 del banco cita la Res. 1043 de 2006, que
  no rige desde 2013. Desde el lote 7 está en el catálogo como derogada y el revisor de
  citas la frena.
- **P-316 (decide Yesid, es plata):** los tres CUPS de comparativas sin región, y los demás
  códigos SOAT que «se agregan» (21107, 21108, 21205, 21516, 21721, 21722, 31125).
- **P-317:** comprobar con el archivo real de «RESOLUCIONES CONSOLIDADAS HUS» desde cuándo
  rige cada resolución.
- **Visto y no tocado:** el motor llama «Res. 2641 de 2025» a la resolución de los CUPS
  en siete archivos (`homologador_cups.py`, la homologación de `tarifa_lookup_service`…).
  Es la Res. 2641 de 2024, y la reemplazó la Res. 2706 de 2025 desde el 01-01-2026.
- **En el PC:** abrir el liquidador, escoger «FAMISANAR» en «Entidad» y ver que el % se
  llena con −5; buscar el CUPS 873412 y ver la fila «21105 + 21106» en $130.100.

#### LO QUE SIGUE
- La batería completa del lote y el PR en borrador.
- Con el archivo real de las resoluciones en el PC, contar cuántos códigos quedan con más
  de una resolución y comprobar las fechas (P-317).

#### CHANGELOG
- `app/services/malla_contractual.py`, `app/services/glosa_service.py`: P-71
  (`_premisa_sin_la_fecha`, `premisa_contractual(fecha_cierta=…)`, el párrafo y su nota).
- `app/services/consulta_soportes.py`: `_SINONIMOS_MEDICOS` (P-86).
- `app/services/tarifas_oficiales.py`: `REGION_DE_LA_COMPARATIVA`, `comparativa_sin_region`,
  `_base_de_la_comparativa`; `base_soat_de_un_cups` suma la región (P-121).
- `app/services/ficha_liquidador.py`: `valor_soat_de_la_comparativa` (P-121) y
  `porcentaje_del_contrato` (P-120).
- `app/api/routers/tarifa_liquidador.py`: la fila «región + 21106» y la de sin región; lo
  pactado con la comparativa y con el % de la malla (`aviso_porcentaje`); rutas
  `/tarifa-liquidador/entidades` y `/tarifa-liquidador/porcentaje-del-contrato`.
- `app/models/liquidador.py`: `PorcentajeDelContrato`.
- `app/services/generador/tarifas.py`, `app/services/tarifa_lookup_service.py`: el escrito y
  el cuadro con la cuenta de la comparativa.
- `app/services/catalogo_glosas.py`: `NOMBRE_EN_EL_MANUAL`, `NOTA_EN_EL_MANUAL` (P-55);
  `app/services/glosa_ia_prompts.py`: `_sin_el_nombre_de_la_causal` los usa.
- `app/services/tarifas_excel_parser.py`: «VALOR RESOLUCIÓN», `_anio_de_cada_fila`,
  `_con_la_vigencia_de_su_resolucion` (P-211); `app/api/routers/tarifas_contratadas.py`:
  la vigencia de cada renglón; `app/services/tarifa_lookup_service.py`:
  `las_de_cada_vigencia`, `la_de_la_fecha_del_servicio`, `por_vigencia`.
- `static/index.html`: la casilla «Entidad» del liquidador y el aviso del porcentaje
  (P-120).
- Pruebas nuevas: `test_sin_la_fecha_no_se_dice_que_no_regia.py`,
  `test_los_sinonimos_medicos.py`, `test_la_comparativa_sumada_a_su_region.py`,
  `test_el_nombre_de_la_causal_en_el_manual.py`, `test_la_resolucion_vigente_a_la_fecha.py`,
  `test_el_porcentaje_lo_da_la_malla.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-315, P-316 y P-317 en la sección 7.
