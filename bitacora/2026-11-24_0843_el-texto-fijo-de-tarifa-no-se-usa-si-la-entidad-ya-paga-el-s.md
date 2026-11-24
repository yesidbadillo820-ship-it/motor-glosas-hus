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
- El motor recomienda REVISAR y deja el escrito NO LISTO con el recuadro «⚠ LA
  ENTIDAD YA RECONOCE LA TARIFA SOAT PLENA: LO DECIDE EL AUDITOR». El recuadro
  dice que la diferencia solo se defiende con la tarifa propia del hospital para
  ese servicio, y que si no la hay se usa «✓ Aceptar 100%».
  - Su título es una marca de `marcas_de_bloqueo`: no viaja en el papel que se
    radica.
- Con «Aceptar 100%», o con una parte aceptada, no sale.

**Comprobado:**
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py`: 23 pruebas.
  - La glosa de PROTEGER, con los saltos de renglón con que viene en el libro,
    cuenta, y las otras formas de decirlo también.
  - El SOAT con descuento, lo que cobró el hospital y la negación no cuentan.
  - En el motor completo, con la IA de mentira:
    - PROTEGER ya no sale con el texto fijo;
    - recomienda REVISAR y queda NO LISTO;
    - con «Aceptar 100%» sale la plantilla de aceptación, sin el aviso;
    - el control, una glosa con SOAT −20 %, sigue con el texto fijo.
- Las 1.813 pruebas de los 43 archivos que leen las marcas de NO LISTO, más el
  juego dorado.

#### PENDIENTE
- **P-247, lo decide Yesid:** sin contrato, si la entidad ya paga el SOAT pleno y
  el HUS cobró su tarifa propia, más alta, ¿se defiende o se acepta? Mientras
  tanto, el motor recomienda REVISAR en cada factura.
- **La tarifa del 106M02.** Yesid dice que las tarifas están en el ZIP de la
  Resolución 124 de 2026, en `\\Prime` (68 MB, no se pudo subir). Se le dio el
  comando para abrirlo en el PC y buscar el 106M02 y las estancias de cuidado
  intermedio. El catálogo del motor se armó con 4 hojas de ese Excel, y la de
  estancias no estaba entre ellas.

#### LO QUE SIGUE
- Que Yesid fusione el PR y corra `tools\autodeploy_motor_local.cmd YA`.
- PROTEGER: con la tarifa del 106M02 y su resolución, decidir si se defiende o se
  acepta, y radicar a más tardar el 26-11.
- Si el Excel de la Resolución 124 llega, cargar las estancias al catálogo
  (`tools/generar_tarifas_propias_hus_json.py`).

#### CHANGELOG
- `app/services/soat_pleno_reconocido.py` (nuevo):
  `la_entidad_reconoce_el_soat_pleno(texto_glosa)` y `recuadro()`.
- `app/services/marcas_de_bloqueo.py`: `MARCA_SOAT_PLENO_RECONOCIDO` y
  `MOTIVO_SOAT_PLENO_RECONOCIDO`, en `MARCAS_DE_BLOQUEO`. Es un defecto, no un
  dato que falta.
- `app/services/glosa_service.py` (`GlosaService.analizar`):
  - la condición del texto fijo `TA_TARIFA` lleva
    `not la_entidad_reconoce_el_soat_pleno(texto_base)`;
  - después del aviso de la tarifa de referencia va el recuadro, con
    `accion_ia = "REVISAR"`.
- `tests/test_services/test_la_entidad_ya_paga_el_soat_pleno.py` (nuevo).
- `docs/DECISIONES_DEL_AUDITOR.md`: la nota bajo MG-06 y P-247.
