### Los NO LISTO que quedaban: el segundo intento ve lo que bloquea (08-10, noche)

**La batería con el arreglo de la autocrítica** (`BATERIA_IA_20261008_b2_55f35501.xlsx`,
que mandó Yesid; código 55f35501, 78 escritos con Groq):

| | Con el segundo intento (14:01) | Con el arreglo de la autocrítica (#933) |
|---|---|---|
| NO LISTO | 45 | **16** |
| Escritos con citas graves | 35 | **5** |

- De los 16, 3 son de N26, que a propósito no trae entidad.
- Yesid decidió atacar los 13 restantes uno por uno y dejar en pausa el
  cambio grande («el motor pone las normas»). Ese trabajo quedó guardado
  fuera del repositorio.

**Qué tenía cada uno de los 13 (comprobado contra el escrito real):**
- **N02, las 3 vueltas: falso «responde a otra cosa».** La entidad volvía a
  describir el medicamento («DEXTROSA AL 10% (BXT) SOLUCIÓN INYECTABLE
  BOLSA…»). El freno exigía «SOLUCIÓN» e «INYECTABLE», que son la
  presentación, y el escrito sí contestaba la cobertura.
- **N23-3: falso hallazgo grave.** «LA ENTIDAD RECLAMA… NO SE EVIDENCIA
  EPICRISIS DE LA ESTANCIA» son las palabras de la glosa. Dos revisiones lo
  leían como si el hospital certificara lo que dice la epicrisis.
- **N16, N17 (2) y N25 (2): la tarifa «coincide» sin una sola cifra.** El
  freno no le devolvía el escrito a la IA: solo lo bloqueaba al final.
  - Causa de fondo: el prompt le da a la IA tres órdenes contrarias:
    - «PROHIBICIÓN ABSOLUTA — DINERO: no escribas ni una cifra, la cuenta la
      pone el motor» (01-09);
    - en tarifa, «LA CUENTA YA ESTÁ HECHA — ÚSALA… TIENE que escribir estas
      cifras» (15-09);
    - una red final que borra las cifras que la IA escriba y no salgan de la
      glosa.
  - En los tres casos el motor no tenía una cuenta propia que poner (solo la
    tarifa institucional, que va al prompt). **Esa contradicción no se tocó:
    es plata; ver PENDIENTE.**
- **N19-3: «LA EPICRISIS INDICA EGRESO AL TERCER DÍA»** sin un solo soporte
  adjunto. Es un defecto real, y tampoco volvía a la IA.
- **N08-3, N12-2 y N19-2: citas graves.** Sí volvían a la IA, pero la segunda
  respuesta se descartaba por empate. Por ejemplo: quitaba la cita inventada
  pero no nombraba el código, y quedaba con el mismo número de defectos.

**Otra cosa que no cuadraba, y que se arregló: el correo de Cartera.**
- El validador se lo exigía a la IA en **todo** escrito. Eso choca con:
  - la directiva de mayo, que lo pide solo en ratificadas y extemporáneas;
  - la regla dura del prompt («ni correos ni 10 días»);
  - el motor, que borra ese cierre en una defensa normal.
- Resultado: un segundo intento para pedir algo que después se borraba. Al
  repetir la batería salió en 43 de las 58 primeras respuestas con defectos,
  y en 24 era la única razón para gastar otra llamada.

**Lo que cambió:**
- **El segundo intento** también recibe:
  - la tarifa sin cifras;
  - la objeción que el escrito no contesta;
  - el hecho clínico sin soporte.
- **Cuándo se pide y con qué:**
  - Solo en una defensa: no en la auditoría previa.
  - La tarifa no se le pide a la IA si el párrafo que el motor pega trae por
    sí mismo la cuenta. Eso cuenta solo si la respuesta trae su
    `<argumento>`, porque a una respuesta cortada no se le pega el párrafo.
  - A la IA no se le piden cifras: se le pide quitar la afirmación y pedir
    la liquidación a la entidad.
- **Con qué respuesta se queda el motor:**
  - con la que deja menos defectos de los que dejan el escrito NO LISTO;
  - una respuesta sin escrito nunca le gana a una que sí lo trae;
  - si después del segundo queda uno de esos defectos (o la respuesta vino
    sin escrito), hay un tercero;
  - el tercer pedido lleva todo lo que se pidió antes más lo nuevo: la IA no
    ve sus respuestas anteriores, solo esa lista;
  - no hay tercero si el pedido sería idéntico al anterior, salvo que la
    respuesta haya venido sin escrito; nunca más de tres llamadas.
- **N02:** las palabras de presentación (solución, inyectable, tableta,
  ampolla…) ya no se exigen cuando la observación solo vuelve a describir el
  producto del renglón. Si discute la presentación («SE FACTURA DICLOFENACO
  TABLETA Y SE ADMINISTRÓ DICLOFENACO AMPOLLA»), se siguen exigiendo.
- **N23-3:** lo copiado de la glosa solo se perdona si se cumplen tres cosas:
  - trae el verbo de la afirmación;
  - conserva el «NO» de la glosa (hasta cuatro palabras antes);
  - llega hasta el final de la frase o del inciso.
  Ejemplos que se siguen marcando:
  - «LA EPICRISIS DE LA ESTANCIA REGISTRA QUE…», aunque «EPICRISIS DE LA
    ESTANCIA» venga de la glosa;
  - «LA EPICRISIS REGISTRA EGRESO EL DÍA 5», que copia el comienzo de la glosa
    y le cambia el dato.
- **El correo** solo se exige en ratificadas y extemporáneas.
- **El encabezado de Groq** ya no pide los 10 días. Los correos los pide solo
  en esos dos casos, y antes de la petición: lo que va después, el motor lo
  recorta.
- **La lista de chequeo del prompt** ya no pide «al menos 3 normas» (la
  regla dura dice máximo 3) ni «escalera procesal y contacto».
- **El bloque de la tarifa propia HUS** que lee la IA:
  - ya no dice «Factor: None SMDLV»;
  - escribe los pesos a la colombiana ($662.400 y no $662,400).
- **La batería** dice cuántas veces se pidió el segundo intento, en cuántas
  mejoró y con qué defectos venía cada respuesta.

**Comprobado sin IA**, repitiendo los 78 escritos de esa batería con el código
nuevo:

| | Código de hoy | Código nuevo |
|---|---|---|
| NO LISTO | 17 | **13** |
| Llamadas a la IA | 131 | **110** |

- **No se cuentan los arreglos de la IA:** la repetición le devuelve a la IA
  falsa el mismo escrito en cada intento.
- De los 13:
  - 3 son de N26, a propósito;
  - 1 (N24-1) es de la repetición, no de la batería: en la batería salió
    LISTO;
  - los otros **9** (5 de tarifa, 3 de citas y N19-3) ahora vuelven a la IA
    con la orden concreta.
- Cuántos de esos 9 arregla la IA de verdad solo lo dice la batería real.

**Revisión en contra:**
- 3 revisores y un verificador por hallazgo.
- Se confirmaron y se arreglaron, cada uno con su prueba:
  - tapar lo copiado de la glosa escondía afirmaciones inventadas;
  - las palabras de presentación aflojaban el freno cuando son la objeción;
  - el segundo intento en la auditoría previa;
  - una respuesta sin escrito ganaba y tumbaba el análisis;
  - la tarifa se le pedía a la IA aunque el motor pusiera la cuenta;
  - la sugerencia del hecho clínico llevaba a una frase que el mismo freno
    marcaba;
  - el tercer intento perdía la regla ④;
  - el tercer intento repetía el mismo pedido;
  - el correo con RE9602;
  - la batería contaba dos veces un fallo.
- **Lo que se deshizo:** el cambio a la línea PROHIBIDO del prompt («la cuenta
  del motor sí se escribe»). Contradecía la prohibición absoluta de dinero, y
  la red de valores inventados borraba esas cifras y dejaba «= EL VALOR
  OBJETADO CONSIGNADO EN EL EXPEDIENTE».
- Se ajustaron 13 pruebas viejas:
  - 12 contaban llamadas. En cada una, el escrito de prueba contesta la
    objeción o se apaga el freno que no es su tema; queda dicho en un
    comentario.
  - 1 esperaba los pesos «a la gringa».
- **Segunda revisión** (un revisor sobre los arreglos de la primera).
  Encontró y se arregló, con 11 pruebas que fallan con el commit anterior:
  - el tercer pedido todavía perdía lo pedido cuando la segunda respuesta se
    aceptaba;
  - dos respuestas sin escrito no abrían el tercer intento;
  - una respuesta cortada contaba con el párrafo del motor;
  - el «NO» a tres palabras del verbo;
  - el dato cambiado tras un verbo copiado;
  - la presentación discutida con el producto nombrado;
  - los correos de las ratificadas, que se recortaban;
  - la cuenta, que se perdía si fallaba el párrafo.
- Un error propio, que el control puso en ROJO: al pasar el párrafo de tarifa
  a una función común se perdió `_cuenta_tarifa`, que el motor lee más abajo
  para saber si la cuenta le da la razón a la entidad. Arreglado.
- **Control local VERDE** con todo: 17.284 pruebas.

**Pruebas:**
- 37 nuevas en `tests/test_services/test_los_13_que_quedaban.py`, más 1 en
  `test_validador_retry.py` y 1 en `test_probar_ia.py`.
- Las que prueban un cambio fallan con el código de antes, y las de la
  revisión fallan con el commit revisado. Las de control pasan en los dos.

#### PENDIENTE

- **Yesid:** correr la batería cuando el autodespliegue baje este cambio, en
  sesión normal: `cd C:\motor-glosas\repo` y luego
  `.\tools\PROBAR_IA_NUEVA.cmd`.
  - No hace falta `--corrida`.
  - Mandar el Excel.
- **Decisión de plata, de Yesid: ¿quién escribe la cuenta de la tarifa
  institucional del HUS?**
  - Hoy el prompt le dice a la IA las dos cosas: «no escribas ni una cifra»
    y «tienes que escribir estas cifras».
  - El motor solo pone la cuenta del anexo del contrato o de la tabla SOAT,
    no la de la tarifa propia HUS (Res. 054 y 124 de 2026).
  - Las salidas posibles:
    - que el motor la ponga, como hace con el anexo;
    - o quitarle a la IA la orden de escribirla.
- **Decisión de plata, de Yesid: qué tarifa rige en 4 CUPS.**
  - Para el **890202** (consulta de primera vez por otras especialidades), el
    motor le entrega a la IA la de una subespecialidad: «electrofisiología»,
    890202H1, $109.000.
  - El catálogo institucional (TARIFAS_HUS.xlsx) dice para el mismo CUPS
    «OTRAS ESPECIALIDADES MÉDICAS», 890202H, $254.500.
  - Pasa porque el buscador prueba los sufijos H1, H2 y H3 antes de mirar el
    catálogo.
  - Los otros 3:
    - 890302, la de control, con la misma diferencia;
    - 890402, interconsulta: $109.000 contra $103.900;
    - 908859, identificación de patógenos: $1.252.500 contra $1.330.700.
  - **No se tocó.**
- La red que comprueba que la cuenta del motor aparezca en el escrito la da
  por buena con cualquier número del bloque. Ahí entran el año (2026), los
  números de las resoluciones (054, 124) y el CUPS, así que un escrito que
  solo nombre el CUPS la pasa sin mostrar la cuenta.
- **Cierres que siguen chocando dentro de los módulos del prompt:**
  - tarifa: «SE RATIFICA EL VALOR FACTURADO»;
  - CL: «solicitando conciliación»;
  - FA: «SE ANEXAN…»;
  - ratificación: «De persistir…».
  - Todos chocan con la regla dura de cerrar con «SE SOLICITA EL
    LEVANTAMIENTO DE LA GLOSA.».
- Lo de las bitácoras anteriores que sigue abierto:
  - N13 («DE2008»);
  - la sección de la segunda causal (N24) no pasa por el segundo intento.

#### LO QUE SIGUE

- Con el Excel nuevo:
  - contar los NO LISTO (hoy 16) y las citas graves (hoy 5);
  - leer la columna «Segundo intento» para ver cuántos de los 9 arregló la
    IA.
- Con la decisión de Yesid sobre la tarifa institucional, cerrar los 5 de
  tarifa.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - R-CEREBRO:
    - `_defectos_que_bloquean` (tarifa_sin_cifra con
      `_parrafo_de_tarifa_previsto`, hecho_clinico_sin_soporte,
      no_contesta_la_objecion; solo en una defensa);
    - `_defectos_del_banco` (copia del Gold y regla ④, también en los
      reintentos);
    - `_peso` con tres niveles (sin escrito, bloqueantes, total);
    - el tercer intento con lo de las dos respuestas y sin pedido repetido;
  - `_parrafo_de_tarifa_del_motor` (función común para el párrafo de
    tarifa; devuelve el párrafo y la cuenta) y `_trae_una_cuenta` (la misma
    prueba del freno de la tarifa);
  - `_afirma_hechos_clinicos_sin_soporte` y `_avisos_de_soportes_no_leidos`
    reciben el texto de la glosa;
  - P4 del encabezado de Groq;
  - avisos «Retry mejoró / no mejoró» con las reglas.
- `app/services/extractor_folios.py`: `_sin_lo_que_dice_la_glosa` (verbo,
  negación y fin de frase), `_VERBO_EN_LO_COPIADO`, `_NEGACION`,
  `_CIERRA_LA_FRASE`, `_normal`.
- `app/services/lo_que_pide_la_entidad.py`: `_PRESENTACION`,
  `_nombra_el_producto` y `_SERVICIO_DEL_RENGLON`.
- `app/services/validador_dictamen.py`: `sin_email_contacto` solo con las
  banderas de ratificada o extemporánea.
- `app/services/glosa_ia_prompts.py`: dos renglones de la lista de chequeo.
- `app/services/tarifas_oficiales.py`: `contexto_tarifa_oficial` sin
  «Factor: None» y con `_pesos`.
- `tools/probar_ia.py`: `segundo_intento` con varios pedidos y sin restar
  dos veces un fallo.
- Pruebas:
  - `test_los_13_que_quedaban.py` (nuevo);
  - ajustes en `test_validador_retry`, `test_el_reintento_quita_las_citas_inventadas`,
    `test_la_plantilla_cl_con_la_razon_clinica`, `test_la_grabadora_de_glosas`,
    `test_la_gl4683_sin_soportes`, `test_multi_codigo`,
    `test_el_guion_especial_de_la_ia`, `test_tarifas_oficiales` y
    `test_probar_ia`.
