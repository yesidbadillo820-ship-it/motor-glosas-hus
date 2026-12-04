### El aviso «LA GLOSA SUPERA EL VALOR FACTURADO» ya no cruza los códigos (30-11)

**Qué pidió Yesid.** «Corregir el aviso falso de glosa mayor que lo facturado». Salió
al revisar el dictamen de la HUS0000577180 de SALUD MIA (glosa #9451 del motor).

**Qué estaba mal.** El aviso decía: «La entidad objeta $438.400 sobre una factura de
$202.775: son $235.625 por encima de lo cobrado». Era falso, porque la factura es de
$12.159.875.
- La glosa trae nueve conceptos en el mismo texto.
- El motor tomó el «facturado por $202.775» de la observación de la patología (FA0802).
- Lo comparó con los $438.400 objetados en la estancia (FA0101), que es otro concepto.

Se reprodujo con el motor de antes y una glosa inventada con la misma forma. Salió el
mismo mensaje del caso real.

**Qué se hizo:**
- **Con varios códigos, cada concepto se compara con sus propias cifras.** El facturado
  y lo objetado se leen del mismo concepto, nunca de dos. Si un concepto no trae las dos
  cifras, no se compara: no se adivina.
- **Cómo se reparte el texto en conceptos:**
  - en la glosa importada del DGH, cada «CONCEPTO 1, CONCEPTO 2…» es uno, aunque la
    observación repita el código;
  - en las demás, cada código va desde donde aparece hasta el siguiente código.
- **El encabezado** (lo que va antes del primer código) se compara aparte, con sus
  propias cifras: son las de la factura entera.
- **El recuadro dice de qué concepto es:** «En la causal SO0202, la entidad objeta
  $90.000 sobre un valor facturado de $50.000…». Si el exceso está en el encabezado,
  dice «sobre una factura de», como antes.
- **Con un solo código no cambia nada.** El caso de prueba de SUMIMEDICAL (SO0202,
  $1.850.000 sobre $1.500.000) sigue avisando.
- **El dato del servicio facturado en $ 0 que recibe la IA (P-183)** sigue la misma
  regla. Con varios códigos solo cuenta el cero del concepto que se contesta, no el de
  otro. Quedó anotado en P-183, marcado como propuesta de Claude.

**Lo que ya no sale.** Antes, el aviso podía comparar el valor de la factura del
encabezado con lo objetado en un concepto. Salía de casualidad, por el mismo cruce que
daba el aviso falso, y se quitó con él. Si aparece un caso real así, se agrega esa
comparación.

**Pruebas.** El archivo es `tests/test_services/test_el_aviso_de_lo_facturado_no_cruza_codigos.py`,
con 23 pruebas y glosas inventadas sin pacientes:
- la de SALUD MIA ya no avisa;
- un exceso real dentro de un concepto sigue avisando, con las cifras de ese concepto;
- el encabezado con el total de la factura;
- la glosa importada del DGH;
- a la IA ya no le llega el cero de otro concepto;
- el motor entero, con la IA falsa.

Las 3.393 pruebas de varios códigos y de estos avisos pasan. La batería completa
(`bash scripts/verificar.sh`) dio **VERDE**: 34.498 pruebas pasaron y 192 se saltaron.

#### PENDIENTE

- El caso real: cuando se fusione y el PC se actualice, volver a analizar la
  HUS0000577180 y mirar que ya no salga el aviso.
- Grabar ese papel en el juego dorado, en el PC con `--salida` (regla del 26-10). Después
  se sube al chat y se pasa con `--juntar`.

#### LO QUE SIGUE

- Corregir el resto del dictamen de la HUS0000577180 (ver
  `bitacora/2026-11-30_1418_salud-mia-por-correo-cuando-la-plataforma-no-deja.md`) y
  enviarlo por correo antes del 2-12-2026.

#### CHANGELOG

- `app/services/multi_codigo.py`: `renglones_de_la_glosa`. Da los renglones de una
  glosa de varios códigos, con el encabezado aparte (código ""). Con la glosa importada,
  sale un renglón por bloque «CONCEPTO n» (`_bloques_del_lote`).
- `app/services/glosa_service.py`:
  - `_cada_renglon_con_sus_cifras` y `renglon_que_supera_lo_facturado` (cada renglón con
    `_facturado_y_objetado`, `_excede_lo_facturado` y
    `_objeta_lo_que_se_facturo_en_cero`);
  - en `analizar`, el aviso tiene una rama para varios códigos, y el recuadro nombra la
    causal;
  - `dato_del_servicio_facturado_en_cero` recibe `codigos` y `codigo`. Con la glosa
    entera, solo mira el renglón del código; con el pedazo del código, lee como siempre.
- `docs/DECISIONES_DEL_AUDITOR.md`: la línea del 30-11 en P-183.
