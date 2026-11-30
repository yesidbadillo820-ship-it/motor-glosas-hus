### Aseguradoras sin extemporaneidad (MG-30) y los días hábiles de antes de 2025 (30-11)

**El pedido.** Yesid subió al motor la glosa #9445 de Seguros Comerciales
Bolívar (SOAT) a la factura HUS0000220099. Salió con el texto fijo de
extemporánea, el código RE9502 y «NO LISTO PARA RADICAR». Escribió: «LA SUBI AL
MOTOR PERO QUE PASA NO ME SALE COMO LISTA, RECORDAR LA REGLA QUE TENIAMOS QUE
PARA ASEGURADORAS NO APLICABA EXTEMPORANEADAD DEBEN SALIR COMO TEXTO NORMAL».

**Por qué salió «NO LISTO».** Por tres cosas:

1. El motor la contó como extemporánea y le puso el texto fijo de extemporánea.
2. El revisor de citas encontró 3 hallazgos graves en el escrito:
   - dos frases de la aseguradora entre comillas, como si fueran norma;
   - una frase del art. 57 de la Ley 1438 que quedó pegada a la Resolución 2284.
3. Le falta el soporte que pide la causal FA0101: la factura electrónica o los
   RIPS. El servidor no tiene soportes de esa factura.

**La regla en el motor.** Quedó anotada como MG-30 en
`docs/DECISIONES_DEL_AUDITOR.md`, con su frase. En ese registro no estaba
escrita: solo DS-13, para las ratificadas de aseguradora. A una aseguradora o una
ARL ya no se le alega la extemporaneidad en ninguna parte:

- **«Analizar glosa».** Los términos dicen «ASEGURADORA: NO SE LE ALEGA
  EXTEMPORANEIDAD (N DÍAS HÁBILES)», en gris. El escrito lo hace el motor, como
  cualquier glosa. La IA no recibe los días, para que no hable de plazos.
- **La importación del libro de recepción.** La glosa entra RADICADA, para el
  motor, y no EXTEMPORANEA con el texto fijo.
- **«⚡ Preparar el día» (texto fijo en lote).** No le pone el texto de
  extemporánea.
- **El revisor del dictamen y el aviso de «dictamen viejo».** Ya no le piden el
  texto de extemporánea. Tampoco a la glosa que el técnico marcó «NO APLICAR
  EXTEMPORANEIDAD»: a esa el aviso le quedaba para siempre.
- **La validación antes de radicar.** No avisa que falta argumentar la
  extemporaneidad.

Quién cuenta como aseguradora es la misma lista de las ratificadas (DS-13), en
una sola regla (`es_aseguradora_o_arl`). Eso lo propuso Claude. Son las
compañías de seguros y las ARL. No cuentan el Dispensario, Sanidad, la Policía
ni el Magisterio.

**Un arreglo de paso.** Una EPS cuyo nombre lleva una palabra de esa lista seguía
contando como aseguradora: «EPS SURAMERICANA» lleva SURAMERICANA, y «SALUD
BOLIVAR EPS» lleva BOLIVAR. Ahora sigue siendo EPS, también para sus
ratificadas.

**Los días hábiles.** El motor mostró 724 días hábiles del 19/12/2023 al
10/11/2026, y son 707. «Analizar» y la importación contaban con una lista fija
de festivos que solo trae de 2025 a 2028. A las fechas de 2023 y 2024 les
contaban como hábiles los 17 festivos de entre semana: el 25/12/2023 y 16 de
2024. Ese número va escrito en el oficio de extemporánea que recibe una EPS.
Ahora los dos cuentan con el calendario calculado (`festivos_colombia`), el mismo
que ya usaba el texto fijo en lote. De 2025 a 2028 la cuenta no cambia: la lista
y el calendario coinciden día por día, y se comprobó.

**Cómo se probó.** Con la prueba
`tests/test_services/test_aseguradora_sin_extemporaneidad.py`, de 35 casos:

- corre «Analizar» con el caso real de la #9445 (fechas, texto de la glosa y
  entidad);
- importa un libro con la fila de Bolívar y una de NUEVA EPS;
- prueba el texto fijo en lote, los dos revisores y las dos cuentas de días.

Contra el código de antes fallaban once, y se vio. Las demás son de control: las
EPS, el Dispensario y la marca del técnico siguen igual. Las 561 pruebas que ya
tocaban estas partes del motor pasan.

**El semáforo y la unión con `motor-glosas` (PR #1327).**

- **La primera corrida dio ROJO**, 1 de 32.808, por algo que no era de este
  cambio. En la descripción de la habilidad `oficios-sinac`, la frase del 27-11
  sobre el acta (MC-25) llevaba «: », y el encabezado dejó de leerse
  (`test_el_encabezado_se_lee_como_yaml`). Ese cambio era solo de documentos y
  no había pasado por la batería. Se arregló en un commit aparte.
- **GitHub marcó el PR con conflicto.** Otra sesión ya había usado MG-26 a MG-29
  y P-255 a P-274 en el registro. La regla quedó como **MG-30** y lo pendiente
  como **P-275**, y esta nota cambió de nombre. La MG-26 y la P-255 de la otra
  sesión no se tocaron.
- **La segunda corrida**, sobre la rama ya unida, dio **VERDE**: pasan 34.497
  pruebas y se saltan 193, en 14 minutos y 40 segundos. Yesid fusionó el PR a
  las 20:24, antes de que terminara. El código fusionado es el mismo que se
  probó.
- **El CI de GitHub no corrió.** La cuenta tiene un pago fallido («recent
  account payments have failed»). El autodespliegue del PC trata esos trabajos
  como «NOCORRIO» y aplica igual (decisión de Yesid del 24-09-2026).

**La lista de la base del PC (30-11, por la tarde).** Yesid corrió el comando
de solo lectura que lista las glosas de aseguradora que siguen como
EXTEMPORANEA. Salieron 41:

- **39 son de aseguradoras de verdad**, por $188.905.942 objetados (cuenta hecha
  con un script sobre la lista que pegó):
  - AXA Colpatria: 20, por $114.951.806;
  - Mundial: 10, por $42.483.453;
  - Bolívar: 3, por $11.544.055, con la #9445;
  - La Previsora: 2, por $11.963.414;
  - Sura SOAT: 2, por $2.390.526;
  - Positiva: 1, por $2.982.608;
  - Sura ARL: 1, por $2.590.080.
- **2 son de MUTUAL SER EPS**: la #6953 (HUS0000513550) y la #6970
  (HUS0000562049). Eso era un error de la regla del #1327. La razón social de
  Mutual Ser, como viene en sus libros, es «ASOCIACION MUTUAL SER EMPRESA
  SOLIDARIA DE SALUD ESS». Lleva SOLIDARIA, que está en la lista por
  Aseguradora Solidaria. La razón social de esas dos glosas no se miró en el
  PC: se dedujo de los libros, pero es la única que explica que salieran.
  Arreglado el mismo día: una Empresa Solidaria de Salud (ESS) cuenta como EPS.
  Así a Mutual Ser se le sigue alegando la extemporaneidad. Con Emssanar pasaba
  lo mismo. Aseguradora Solidaria sigue siendo aseguradora. Prueba:
  `test_una_empresa_solidaria_de_salud_es_eps` y la de Mutual Ser en el texto
  fijo. Las tres fallaban antes del arreglo.

**Lo que no cuadra y no se tocó (P-275).** La ratificada de una aseguradora se
analiza en «Analizar» y «Re-analizar» (DS-13). Pero la importación del libro y
«⚡ Preparar el día» le escriben la plantilla de ratificada. Lo decide Yesid.

#### PENDIENTE

- Que el motor del PC se actualice: lo hace solo el autodespliegue, o al
  instante con `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`. Después,
  volver a analizar la glosa #9445 y anexarle la factura electrónica o los RIPS
  con «+».
- P-275: si la importación y el lote dejan para el motor la ratificada de una
  aseguradora.

#### LO QUE SIGUE

- Las 39 glosas de aseguradora que siguen como EXTEMPORANEA llevan todavía el
  texto fijo de la importación (RE9502). Hay que ver cuáles ya se radicaron.
  Las que no, se vuelven a analizar: primero la #9445 como piloto, y después las
  demás. Cada una llama a la IA.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `es_aseguradora_o_arl`: la regla común, que descarta las EPS con nombre de
    aseguradora;
  - `_ratificada_va_al_analisis` la usa;
  - en «Analizar», `_sin_extemporaneidad`: en las dos cuentas de
    `es_extemporanea`, en el camino que la deduce del texto y en los días que van
    a la IA;
  - `_va_por_texto_fijo_de_seguro`: la de una aseguradora va al análisis y se
    leen los soportes;
  - `validar_pre_radicacion` ya no avisa la extemporaneidad;
  - `_calcular_dias_habiles` cuenta con `festivos_colombia.dias_habiles_entre`.
- `app/services/texto_fijo_detector.py`: `no_se_le_alega_extemporaneidad(glosa)`
  junta la marca del técnico y la regla de aseguradora, con la entidad guardada
  o el tercero de la factura.
- `app/services/recepcion_service.py`:
  - la regla entra en `skip_extemporaneidad`;
  - `_dias_habiles` cuenta con el calendario calculado.
- `app/services/auditor_dictamen.py` y `app/services/dictamen_stale.py`: usan
  `no_se_le_alega_extemporaneidad`.
- `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`: la regla en C2 y en su
  recorrido.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-30 y P-275.
- Prueba nueva: `tests/test_services/test_aseguradora_sin_extemporaneidad.py`.
- `.claude/skills/oficios-sinac/SKILL.md`: la descripción sin «: », para que se lea como YAML.
- `app/services/glosa_service.py` (`_NOMBRE_DE_EPS`): una Empresa Solidaria de Salud (ESS) cuenta como EPS.
