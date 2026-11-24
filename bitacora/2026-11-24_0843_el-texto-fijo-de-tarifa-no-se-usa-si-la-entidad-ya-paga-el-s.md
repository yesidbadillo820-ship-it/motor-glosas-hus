### El texto fijo de tarifa no se usa si la entidad ya paga el SOAT pleno (24-11) (Claude Code)

**De dónde salió.** Es la primera de las 15 facturas del 17-11, la HUS0000574344
(PROTEGER, TA0101, sin contrato, vence el 26-11). Yesid: «prueba, error,
corrección, implementación». Antes de que la corriera en el PC, se probó aquí con
el texto de la glosa.

**Lo que dice la glosa.** El hospital no es de la red de PROTEGER. PROTEGER paga
el día de cuidado intermedio pediátrico a «manual tarifario UVB pleno»,
$ 1.216.300, y glosa la diferencia con lo cobrado: $ 337.500 por día, por 3 días,
$ 1.012.500.
- **Comprobado:** $ 1.216.300 es el código SOAT 38625, «Cuidado intermedio –
  Unidad de quemados»: 100,44 UVB × $ 12.110 = $ 1.216.328, a la centena
  $ 1.216.300 (`app/data/soat_uvb_2026.json.gz`, Circular 047 de 2025). Los 3
  renglones del DGH son del centro de costo 732501 QUEMADOS.
- El hospital cobró $ 1.553.800 el día con su código propio 106M02. Ese código
  no está en el catálogo de tarifas propias del motor, que de estancias solo trae
  2 códigos.

**El error.** Sin contrato, el motor contestaba con su texto fijo de tarifa
(`generar_texto_injustificada`). Corrido con esta glosa, dice:
- «LA FACTURACIÓN SE REALIZÓ BAJO TARIFA SOAT PLENA»: falso, el hospital cobró
  por encima del SOAT pleno;
- «LA GLOSA CARECE DE EVIDENCIA DE UNA TARIFA DISTINTA»: falso, la glosa dice cuál
  y cuánto;
- pide «EL RECONOCIMIENTO ÍNTEGRO DEL VALOR FACTURADO CONFORME AL MANUAL
  TARIFARIO SOAT», que es lo que PROTEGER ya pagó.

El escrito ya salía NO LISTO, pero por otra razón: «LA RESPUESTA DE TARIFA NO TRAE
UNA SOLA CIFRA… Agregue la cuenta antes de radicar». Y esa cuenta le da la razón
a PROTEGER.

**El arreglo** (rama `claude/fix-import-audit-issues-xRJw7`):
- `app/services/soat_pleno_reconocido.py` (nuevo) lee la glosa, no el escrito.
  Dice si la entidad reconoce, paga o liquida el servicio a la tarifa SOAT o UVB
  plena.
  - No cuenta «IPS FACTURA A SOAT PLENO», que es lo que cobró el hospital.
  - Tampoco cuenta un SOAT con descuento («SOAT −20 %»): ahí el texto fijo dice
    lo cierto, que sin contrato no cabe el descuento.
- Con eso, el texto fijo no se usa. Escribe la IA, que lee el motivo, como en las
  glosas de pertinencia de OT-003.
- El motor recomienda REVISAR con un recuadro que dice que la diferencia solo se
  defiende con la tarifa propia del hospital para ese servicio, y que si no la hay
  se usa «✓ Aceptar 100%». Son dos recuadros:
  - **El catálogo del motor no trae la tarifa propia** (es el caso del 106M02):
    «⚠ LA ENTIDAD YA RECONOCE LA TARIFA SOAT PLENA: LO DECIDE EL AUDITOR». Su
    título es una marca de `marcas_de_bloqueo` y el escrito queda NO LISTO: no
    tiene con qué defender la diferencia.
  - **El catálogo la trae:** «⚠ LA ENTIDAD PAGA EL SOAT PLENO Y EL HOSPITAL COBRA
    SU TARIFA PROPIA: LO DECIDE EL AUDITOR». Solo REVISAR, como los demás avisos
    de tarifa. El escrito la puede citar como referencia (MG-06).
  - Por qué dos: el veredicto guardado relee el escrito con todo y avisos, y
    «Refinar» cambia el escrito pero deja los avisos. Con un NO LISTO siempre, el
    que decide defender la tarifa propia y corrige con «Refinar» quedaba trancado.
  - Ninguno de los dos viaja en el papel que se radica: los quita
    `quitar_cuadros_de_trabajo`, por la marca o por el apellido «LO DECIDE EL
    AUDITOR».
- Con «Aceptar 100%», o con una parte aceptada, no sale.

**Comprobado:**
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py`: 28 pruebas.
  - La glosa de PROTEGER, con los saltos de renglón con que viene en el libro,
    cuenta, y las otras formas de decirlo también.
  - El SOAT con descuento, lo que cobró el hospital y la negación no cuentan.
  - Los dos recuadros salen del papel que se radica, y solo el primero deja NO
    LISTO.
  - En el motor completo, con la IA de mentira:
    - PROTEGER ya no sale con el texto fijo;
    - recomienda REVISAR y queda NO LISTO;
    - con un código que sí está en el catálogo (876802H, mamografía), solo
      REVISAR;
    - con «Aceptar 100%» sale la plantilla de aceptación, sin el aviso;
    - el control, una glosa con SOAT −20 %, sigue con el texto fijo.
- Las 1.818 pruebas de los 43 archivos que leen las marcas de NO LISTO, más el
  juego dorado y las nuevas.

#### PENDIENTE
- **P-247, lo decide Yesid:** sin contrato, si la entidad ya paga el SOAT pleno y
  el HUS cobró su tarifa propia, más alta, ¿se defiende o se acepta? Mientras
  tanto, el motor recomienda REVISAR en cada factura.
- **La tarifa del 106M02.** Yesid dice que las tarifas están en el ZIP de la
  Resolución 124 de 2026, en `\\Prime` (68 MB, no se pudo subir). Lo abrió en el
  PC con el comando que se le dio:
  - trae las resoluciones 054, 100, 120, 124 y 283 de 2026, cada una con su PDF, y
    cuatro Excel;
  - **el 106M02 no está en ningún Excel.** Las hojas de la 054 son las mismas 4
    con que se armó el catálogo del motor;
  - la única pista era el PDF de la Resolución 054, página 17: «Unidad de
    QUEMADOS Y CIRUGIA PLÁSTICA, creadas en razón a que la tarifa definida en
    los…».
  - **Leído el 24-11 en el PC:** el PDF de la 054 tiene 71 páginas, todas con
    texto. Lo de la página 17 son **curaciones** de la unidad de quemados
    (869501H, H1 y H2: $ 412.600, $ 152.900 y $ 109.100), no estancias. En la 054
    no aparecen ni «106M02» ni «INTERMEDIO». En estas resoluciones no hay una
    tarifa propia que sostenga los $ 1.553.800 del día. Puede que el texto
    escaneado tenga errores de lectura; eso no se ha descartado.

#### LO QUE SIGUE
- Que Yesid fusione el PR y corra `tools\autodeploy_motor_local.cmd YA`.
- PROTEGER: con la tarifa del 106M02 y su resolución, decidir si se defiende o se
  acepta, y radicar a más tardar el 26-11.
- Si el Excel de la Resolución 124 llega, cargar las estancias al catálogo
  (`tools/generar_tarifas_propias_hus_json.py`).

#### CHANGELOG
- `app/services/soat_pleno_reconocido.py` (nuevo):
  `la_entidad_reconoce_el_soat_pleno(texto_glosa)`,
  `recuadro(con_tarifa_propia=False)` y `TITULO_CON_TARIFA_PROPIA`.
- `app/services/marcas_de_bloqueo.py`: `MARCA_SOAT_PLENO_RECONOCIDO` y
  `MOTIVO_SOAT_PLENO_RECONOCIDO`, en `MARCAS_DE_BLOQUEO`. Es un defecto, no un
  dato que falta.
- `app/services/glosa_service.py` (`GlosaService.analizar`):
  - la condición del texto fijo `TA_TARIFA` lleva
    `not la_entidad_reconoce_el_soat_pleno(texto_base)`;
  - después del aviso de la tarifa de referencia va el recuadro, con
    `accion_ia = "REVISAR"`. Cuál de los dos lo dice
    `_frase_de_la_tarifa_institucional(texto_base)`.
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py` (nuevo).
- `docs/DECISIONES_DEL_AUDITOR.md`: la nota bajo MG-06 y P-247.
