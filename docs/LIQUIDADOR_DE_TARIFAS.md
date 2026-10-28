# Liquidador de tarifas SOAT y tarifas propias del HUS

Pantalla «Consulta Normativa» del Motor de Glosas (`static/index.html`, panel
`p-consulta-normativa`). La rehízo Claude el 27-10-2026, a pedido de Yesid, con la
estructura de la página «Calculadora de tarifas SOAT 2026» de Arkangel que él mostró:
datos clave, calculadora, paso a paso, tarifas más consultadas, topes, UVB y UVT,
errores frecuentes, qué incluye, preguntas y fuentes. Él escogió: «Rehacer el
Liquidador», «solo SOAT y propias» (sin manuales ISS) y 2025 al lado de 2026, sacado de
las fuentes oficiales.

**Ninguna cifra de esa pantalla se copió de Arkangel ni va escrita en el HTML.** Todas
llegan del servidor, cada una con su fuente.

## De dónde sale cada cosa

| Qué | Dónde vive | Fuente |
|---|---|---|
| Tarifas 2026 en UVB (1.509 códigos, con el 21403) | `app/data/soat_uvb_2026.json.gz` | Circular Externa 047 de 2025, MinSalud |
| Tarifas 2025 en UVB (1.509 códigos: 1.507 leídos, el 21403 y el 19646) y el valor que imprime la Circular, que es el que se usa | `app/data/soat_uvb_2025.json.gz` | Circular Externa 025 de 2024, MinSalud |
| UVB 2026 = $12.110 y UVB 2025 = $11.552 | `app/services/uvb.py` (`UVB_POR_VIGENCIA`, `FUENTE_UVB_POR_VIGENCIA`) | Res. MinHacienda 3488 de 2025 y 3914 de 2024, citadas por MinSalud (Circular 048 de 2025, pág. 4; «Cuotas moderadoras y copagos 2025», págs. 2-3) |
| UVT y topes del SOAT (701,68 / 263,13 / 8,77 UVT) | `app/services/ficha_liquidador.py` (`UVT_POR_VIGENCIA`, `TOPES_UVT`) | Decreto 2644 de 2022; Res. DIAN 000238 de 2025 y 000193 de 2024 |
| Textos, pasos, errores, preguntas, fuentes | `app/services/ficha_liquidador.py` | cada texto lleva su fuente |
| Grupos quirúrgicos (cinco componentes) | `app/services/liquidador_cirugias.py` | Circular 047, págs. 41 a 44 |

## Las rutas

- `GET /tarifa-liquidador/ficha`: todo lo que rodea la calculadora (modelo
  `FichaLiquidador`, `app/models/liquidador.py`). No toca la base de datos ni la IA.
- `GET /tarifa-liquidador/grupo?grupo=08&pct=-5&anio=2026`: un grupo quirúrgico,
  2026 y 2025 lado a lado (modelo `LiquidacionGrupo`). Un grupo que no existe da 422.
  `norma` trae el nombre de la circular, no la clave interna.
- `GET /tarifa-liquidador/info-unidades?anio=2025`: la UVB, el SMDLV y el marco de ese
  año. Trae `tabla_cargada`; sin la tabla de 2025, `marco_soat` dice que falta.
- `GET /tarifa-liquidador/buscar`: la de siempre. Desde el 27-10 trae además
  `anios_comparados` y, en cada fila SOAT, `por_anio` (el valor del otro año) y
  `seccion` (el título de la tabla de la Circular). Con `anio=2025` liquida con la tabla
  de 2025, nunca con la de 2026.

### Lo que la pantalla puede leer de `/buscar` (revisión en contra del 27-10-2026)

- `smdlv_propio` (arriba, en las filas de tarifas propias, en las de «sin tarifa local»,
  en `/liquidar-manual` y en `/info-unidades`): `true` solo si el SMDLV es de ese año.
  `smdlv_vigente` se queda por compatibilidad: con 2025 trae el de 2026.
- `por_anio`: en cada fila SOAT, en cada cirugía y, desde esta revisión, en cada pactada
  «SOAT ± %» con un solo código SOAT. Trae primero el año pedido, con `estado`
  (`verificado`, `difiere_de_la_circular`, `sin_codigo` o `no_verificado`), `valor_pesos`
  (el que se usa), `valor_formula` (la cuenta con la UVB), `valor_circular` y
  `valor_circular_con_porcentaje`. En las pactadas, cada año trae además
  `vigencia_del_contrato`. Desde el 28-10 también la pactada de valor fijo: la cifra del
  contrato en cada año que cubre (vacía en el que no cubre), con `estado: "pactado"`.
- `valor_formula` en cada fila SOAT, de cirugía y pactada: la cuenta con la UVB del año.
  En 2026 es igual a `valor_pesos`. En 2025 puede diferir $100 (ver «El valor de 2025»).
- `estado` en cada fila SOAT y de cirugía: el del año pedido. Sin la tabla del año
  cargada y comprobada, la fila sale con `valor_pesos` vacío, `estado: "no_verificado"`
  y `modalidad: "SOAT_NO_VERIFICADO"`.
- `anio_del_valor` en las tarifas propias: 2026. Con otro año pedido, la fórmula dice que
  es la de 2026, como referencia. Desde la segunda revisión también en las pactadas: el
  año de la tabla SOAT con que se calculó una «SOAT ± %», el año pedido en una de valor
  fijo, y vacío si el contrato no cubre ese año.
- En las pactadas: `vigencia_desde` y `vigencia_hasta` (AAAA-MM-DD, o vacías),
  `vigencia_del_contrato` (`todo_el_anio`, `parte_del_anio`, `fuera_del_anio`,
  `sin_vigencia` o, desde el 28-10, `fechas_al_reves`) y `aviso_vigencia`. Ver «La
  vigencia del contrato».
- `CUPS_SIN_BASE_SOAT` (28-10-2026): el CUPS cuya equivalencia SOAT descartó el auditor
  (hoy solo el 877831, ver «Cambio en el dictamen»). Sale sin cifra, con la razón en
  `formula`, y no se cuenta en `total_resultados`.
- `norma`: el nombre de la circular («Manual Tarifario SOAT 2025 (Circular 025 de 2024)»),
  no la clave interna.

## Qué se hace con cada año

| Año pedido | Tarifas SOAT | Tarifas propias del HUS |
|---|---|---|
| 2026 | Circular 047 de 2025 y UVB $12.110 | valor oficial de las resoluciones de 2026 |
| 2025, con su tabla cargada y comprobada | Circular 025 de 2024 y UVB $11.552 | el valor oficial de 2026, como referencia; nunca se recalcula con el SMDLV de 2026 |
| 2025, sin su tabla (o con un código «sin comprobar») | sin cifra, «no verificado»; el valor de 2026 va en su columna | igual que arriba |
| otro año (2024…) | en la búsqueda, la tabla y la UVB de 2026 con el aviso; en el grupo quirúrgico, sin cifra | igual que arriba |

El control es uno solo, `tabla_soat_cargada` (`app/services/tarifas_oficiales.py`), y lo
usan la ficha, la búsqueda, el grupo y lo pactado. La relación «año → circular» también
es una sola, `circular_soat_del_anio`. Un grupo sin ningún componente tiene total vacío,
nunca $0.

Lo pactado «SOAT ± %» se calcula sobre la tarifa SOAT plena del año pedido
(`base_soat_de_un_cups`): el CUPS 906223 (SOAT 19547) a −5 % da $156.700 en 2026
($164.900 × 95 % = $156.655 → $156.700) y $149.500 en 2025 (lo impreso, $157.400 × 95 % =
$149.530 → $149.500). La cuenta con la UVB de 2025 va al lado: $157.300 × 95 % = $149.435
→ $149.400.

## El valor de 2025 (decisiones de Yesid del 27-10-2026, registro del auditor P-122)

- **Un código:** en 416 de los 1.508 códigos de 2025 con UVB, la Circular 025 imprime un
  valor que difiere $100 de UVB × $11.552 a la centena (233 con $100 menos y 183 con $100
  más). Se usa el valor impreso; la cuenta va al lado, en `valor_formula` y en el texto:
  «Se usa el valor impreso en la Circular 025 de 2024 (decisión del auditor del
  27-10-2026); la cuenta con la UVB da $X». Ejemplo, la consulta de urgencias 39145:
  $85.900 (pág. 34); la cuenta da $85.800. Con −5 %: $85.900 × 95 % = $81.605 → $81.600
  (la cuenta, $81.500). En los demás códigos lo impreso y la cuenta coinciden.
- **El estado `difiere_de_la_circular`** (el sello «Impreso distinto de la cuenta» de la
  pantalla) sale solo cuando la cifra que se cobra (`valor_pesos`) no es la de la cuenta
  (`valor_formula`). Desde el 28-10-2026 se mide con la cifra que se muestra, no con el
  valor pleno: con el % del contrato, a la centena, la diferencia de $100 a veces se va.
  El 19039 (pág. 4) a −5 %: $59.100 × 95 % = $56.145 → $56.100, y la cuenta, 5,11 ×
  $11.552 = $59.030,72 → $59.000 × 95 % = $56.050 → $56.100: sin sello. Al 0 % sí lo
  lleva ($59.100 y $59.000). La nota «la Circular 025 imprime $X» se queda en los dos
  casos.
- **Con porcentaje:** el % se aplica al valor impreso con la regla del 05-10 (a la centena).
- **Una cirugía:** la Circular imprime el valor de cada componente pero no el total. Cada
  línea es lo impreso, con el % del contrato a la centena, como un código suelto, y el total
  es la suma de las líneas: cuadra peso a peso. La cuenta con la suma de las UVB va al lado
  (`total_con_la_uvb`). El estado del total es `difiere_de_la_circular` (el sello) solo si
  `total_pesos` ≠ `total_con_la_uvb` **y** algún componente difiere de su cuenta: el sello
  es del impreso de la Circular (regla del 28-10-2026, la propuso Claude y no cambia
  ninguna cifra; antes bastaba con que difiriera un componente, y en la primera revisión,
  con que difiriera el total). Cada línea dice si ella difiere. Grupo 03 al 0 %: $260.100 +
  $155.400 + $110.200 + $99.300 = $625.000, y la cuenta, 54,1 × $11.552 = $624.963,2 →
  $625.000: el total va sin sello, aunque el 39205 y el 39301 sí lo llevan.
- **Total distinto sin ningún componente distinto:** si cada línea es igual a su cuenta y
  el total cambia solo por redondear cada línea a la centena, va sin sello y la nota da
  las dos cifras: «La suma de las líneas, cada una redondeada a la centena, da $X; las UVB
  sumadas por $11.552 dan $Y» (con el % del contrato: «…por $11.552, con SOAT −5 %, dan
  $Y»). Grupo 04 al 0 %: $331.100 + $187.700 + $135.000 + $186.200 = $840.000 (39206,
  39002, 39102 y 39302, págs. 32 a 34, cada una igual a su cuenta), y 72,72 × $11.552 =
  $840.061,44 → $840.100. Con −5 %: $798.000 y $798.100. Pasa en 43 de las 224
  combinaciones de 16 grupos × 14 porcentajes (entre ellas los grupos 04, 13 y 20 al 0 %).
  Ejemplos con sello, apendicectomía 471102 (grupo 07):
  al 0 %, $735.300 + $391.700 + $103.300 + $230.900 + $432.000 = $1.893.200 (la cuenta,
  $1.893.100); a −16 %, $617.700 + $329.000 + $86.800 + $194.000 + $362.900 = $1.590.400
  (la cuenta, $1.590.200). Cesárea (grupo 08): $2.080.800 al 0 % y $1.976.800 a −5 %.
- **2026 no cambia:** la Circular 047 no imprime pesos; el valor es la cuenta, y el total
  de una cirugía sale de la suma de las UVB (FAMISANAR: cesárea $2.072.200 y
  apendicectomía $1.885.300 a −5 %).
- **El 19646** «Leucocitos, recuento total» (Circular 025, pág. 11): la UVB se ve «0,72»
  con un «1» debajo y no se puede leer. Va sin UVB y con el valor impreso, $8.300; no hay
  cuenta con la UVB.
- **Datos clave, «Redondeo» de 2025:** «A la centena más próxima (el medio sube)», sin
  sello (es la regla de la norma, no una cifra), con la nota «en 416 de los 1.508 códigos
  con UVB legible la Circular 025 imprime un valor que no sale de esta fórmula». Son 1.508
  y no 1.509 porque el 19646 no tiene UVB legible.

## La vigencia del contrato (regla MG-06)

Sin un contrato que cubra la fecha del servicio, nunca se llama pactada. El liquidador
solo sabe el año del servicio, y la vigencia se compara con ese año, no con hoy:

| La vigencia… | Qué sale |
|---|---|
| cubre todo el año | `PACTADO`, como siempre |
| cubre parte del año | `PACTADO` con la cifra y el aviso «el contrato rige solo desde/hasta …: revise la fecha del servicio». El aviso va solo en `aviso_vigencia` (la pantalla lo pone junto a la cifra); desde el 28-10 la fórmula ya no lo repite |
| no se cruza con el año (terminó antes) | `CONTRATO_VENCIDO`, sin cifra de ese año: «no cubre un servicio prestado en …» |
| no se cruza con el año (empieza después) | `CONTRATO_NO_VIGENTE`, sin cifra de ese año. La cifra de los años que cubre va en `por_anio`: la «SOAT ± %» y, desde el 28-10, también la de valor fijo, que además dice su valor en el texto |
| no está registrada | `PACTADO`, como antes |
| está al revés («desde» posterior a «hasta») | `CONTRATO_FECHAS_AL_REVES` (28-10-2026), con el aviso «las fechas del contrato están al revés: revise el contrato» solo en `aviso_vigencia` (la fórmula no lo repite). No es pactado ni vencido, y no lleva cifra en ninguna columna: `por_anio` va sin cifras, ni en el valor, ni en la cuenta, ni en el impreso, ni en la fórmula o la nota de cada año. Un contrato de un solo día (desde = hasta) no está al revés |

Los contratos que no cubren el año y los de fechas al revés van después de los
resultados SOAT; `total_contratos_vencidos`, `total_contratos_no_vigentes` y
`total_contratos_fechas_al_reves` los cuentan.

## Lo que se ve en la pantalla

La pantalla no escribe cifras ni decide estados: pinta lo que manda el servidor.

- **El sello «Impreso distinto de la cuenta»** (amarillo) va junto a una cifra de 2025
  cuando el servidor dice `difiere_de_la_circular`: la cifra es la que imprime la Circular
  025 (con el % del contrato) y la cuenta con la UVB da otra; la cuenta va en la misma fila.
  Antes decía «Difiere de la Circular», junto a una cifra que es justamente la de la
  Circular. Desde el 28-10 no sale cuando las dos cifras dan lo mismo (ver «El valor de
  2025»), ni en la fila «Redondeo» de Datos clave, que no es una cifra, ni en el total de
  una cirugía en que ningún componente difiere de su cuenta: ahí la nota explica que la
  diferencia sale de redondear cada línea a la centena (grupo 04 al 0 %: $840.000 y
  $840.100).
- **La frase de la decisión** («Se usa el valor impreso en la Circular 025 de 2024…; la
  cuenta con la UVB da $X») sale una sola vez por fila, la del servidor.
- **Los contratos.** La etiqueta de la columna «Catálogo» dice qué es cada uno:
  - «PACTADO · EPS»: el contrato cubre el año pedido;
  - «NO VIGENTE EN <año> · EPS»: el contrato todavía no regía ese año. Sin cifra de ese
    año; la del otro año va en su columna si el contrato lo cubre;
  - «CONTRATO VENCIDO · EPS»: ya había terminado;
  - «FECHAS AL REVÉS · EPS» (28-10): «desde» es posterior a «hasta». Dice «Las fechas del
    contrato están al revés: revise el contrato» una sola vez, en la columna del año
    pedido (antes salía tres veces en la fila), y no lleva cifra en ninguna columna; la del
    otro año queda en «—».
  En la columna de un año que el contrato no cubre sale «El contrato no cubre un servicio
  prestado en <año>», también sin la tabla de 2025 (la vigencia manda sobre «No
  verificado»). El resumen de arriba cuenta las pactadas, los contratos que no cubren el
  año y los de fechas al revés.
- **«Rige solo parte del año»**: el sello y el aviso del servidor («El contrato rige solo
  desde el 01-07-2025: revise la fecha del servicio») van junto a la cifra, una sola vez por
  fila. En la columna del otro año, si también lo cubre en parte, va el sello con «Revise la
  fecha del servicio».
- **La pactada de valor fijo** pone su cifra en la columna de cada año que el contrato
  cubre (antes la otra columna quedaba en «—»). Ningún texto dice ya «el contrato no trae
  una cifra para ese año».
- **Sin la tabla de 2025**, todo lo de 2025 dice «No verificado» y no lleva cifra: las filas
  SOAT, la cirugía y sus líneas, el modo «Grupo quirúrgico», «Tarifas más consultadas» y,
  desde el 28-10, también las pactadas «SOAT ± %» de 2025 (antes decían «sin una sola
  cifra: ver la fórmula», como si el CUPS tuviera varias equivalencias). El aviso de
  vigencia sale igual junto a «No verificado».
- **El 877831** sale con la etiqueta «CUPS · sin base SOAT», sin cifra y con la razón (la
  decisión del 28-10). No sale la fila del 21403 por ese CUPS. Una pactada «SOAT ± %» de
  ese CUPS dice en la columna del valor «Sin cifra: el auditor descartó la equivalencia
  SOAT de este CUPS» (`motivo_sin_cifra`; antes, «sin una sola cifra: ver la fórmula»), y
  su fórmula ya no remite a «los valores SOAT de abajo», que no hay.
- **En el celular** (390 × 844), cada fila de la búsqueda, del modo «Grupo quirúrgico» y de
  «Tarifas más consultadas» es una tarjeta: el código o el componente arriba, enseguida el
  valor de cada año con su nombre, y debajo las UVB y la descripción. Nada se desliza de
  lado: la primera cifra queda en x = 47, dentro de la caja (de 36 a 354). Antes, en el
  grupo y en las frecuentes, la primera cifra quedaba en x = 419 y en x = 444. Las celdas
  llevan `role` y su nombre en `data-col`, para que el lector de pantalla siga viendo una
  tabla. El botón «Buscar y liquidar» va junto al campo.

## Cambio en el dictamen

Con el 119547 corregido a 19547 y el 37104 que faltaba, `base_soat_2026_de_un_cups` (la
que usa el dictamen en los contratos «SOAT −X %», `tarifa_lookup_service.py`) ya da
cifra para dos CUPS que antes no tenían base: **906223** (SOAT 19547, $164.900) y
**962301** (SOAT 37104, $80.200). Desde la segunda revisión, con el 21403 cargado,
también el **877871** (uretrografía retrógrada, SOAT 21403): 15,90 UVB × $12.110 =
$192.549 → $192.500. Lo fijan las pruebas de
`test_soat_uvb_2025_y_las_correcciones_2026.py` (clase `TestLaBaseSoatDelDictamen`).

**El 877831 no lleva la base 21403** (decisión de Yesid del 28-10-2026: «Quitárselo al
877831 (Recomendado)», registro del auditor P-123). El homologador del hospital empareja
con el 21403 también el CUPS 877831 «Ureterografía retrógrada a través de catéter o
ureterostomía», que es del uréter y no de la uretra: otro examen. Solo el **877871**
queda con base 21403; el **877831** vuelve a salir sin tarifa SOAT de base, como antes
del 27-10, en el dictamen, en lo pactado «SOAT ± %» y en la búsqueda del liquidador (que
lo muestra sin cifra y con la razón). En el recuadro del dictamen, desde la segunda
revisión del 28-10, un contrato «SOAT −X %» de ese CUPS ya no dice «el CUPS no tiene un
solo código SOAT… Hágala a mano antes de radicar» (eso invitaba a liquidarlo con el
21403), sino la razón del dato: el auditor descartó esa equivalencia el 28-10-2026 y no se
liquida con el 21403 hasta que se sepa el código SOAT de este CUPS. Se hace con un dato,
`EQUIVALENCIAS_SOAT_DESCARTADAS` en `app/services/tarifas_oficiales.py` (el par CUPS →
SOAT que no se usa, con su texto para Cartera); el homologador no se toca. Así, los
CUPS con base nueva frente al commit anterior son tres: 906223, 962301 y 877871. Lo fijan
`test_el_877831_no_lleva_la_base_21403` y las pruebas del 877831 en la búsqueda y en lo
pactado. La
huella SHA-256 de las 1.509 UVB de 2026 y de los 1.509 códigos de 2025 se cae si una
sola cambia. Otras dos huellas comprueban que los 1.508 de 2026 y los 1.507 de 2025 de
antes no cambiaron.

## Cómo se regeneran las tablas (en la copia de desarrollo, no en `C:\motor-glosas\repo`)

```
python tools/generar_soat_uvb_2026_json.py "ruta\Circular_Externa_047_2025.pdf"
python tools/generar_soat_uvb_2025_json.py "ruta\Circular_Externa_025_2024.pdf"
python tools/verificar_catalogos_soat.py
```

Primero el de 2026: el de 2025 lo usa para comprobar. El de 2026 aplica las
correcciones de `tools/correcciones_circular_047_2025.json` (el 119547 que es el 19547,
el 37104 que faltaba, 116 descripciones y los títulos de sección), cada una comprobada
en la imagen de su página el 27-10-2026, y carga el renglón «24,2» como 21403
(`codigos_por_decision`, decisión de Yesid del 27-10-2026). Si lo que lee ya no es lo que
la corrección espera, se detiene. Ninguna corrección cambia una UVB.

El de 2025 carga el «24,2» como 21403 y el 19646 sin UVB, solo si el renglón leído es el
esperado (página, UVB y pesos), y pone el texto de la Circular 025 en 8 descripciones que
la 047 trae mal (`_DESCRIPCIONES_DE_LA_025`, vistas en la imagen de la 025).

Dos descripciones no se corrigen porque así las imprime la imagen: el 19145
«(neutrafización)» en la Circular 047 (la 025 dice «(neutralización)», y en 2025 va esa)
y el 31211 «venose de MMII» en las dos circulares (la capa de texto de la 025 dice
«venosa», pero la imagen no).

## Lo que no está verificado o decide el auditor

- El valor de 2025 y el total de una cirugía de 2025 ya los decidió Yesid el 27-10-2026
  (ver «El valor de 2025»).
- El renglón «Uretrografía retrógrada» (15,90 UVB), que las dos circulares imprimen con
  el código «24,2», se carga como 21403 por decisión de Yesid del 27-10-2026: lo trae el
  homologador del hospital y el Decreto 2423 de 1996 (pág. 96). El PDF de la Circular no
  lo prueba.
- El CUPS 877831 (ureterografía) queda sin base SOAT por decisión de Yesid del
  28-10-2026, hasta que se sepa su código SOAT: ese código está por averiguar.
- El cotejo dejó dudosas, sin tocar, las descripciones 2026 del 22107 («TI y Te»), el
  22101 y el 22110 («lodo»), el 25133 («Arterioctomía») y el 19088: hace falta mirar la
  imagen.
- Las resoluciones de MinHacienda no se pudieron leer en su sitio (pide un captcha): la
  UVB se verificó en los documentos de MinSalud que las citan.
- Los topes siguen en UVT según el texto vigente del decreto; hay un proyecto de decreto
  de 2026 sobre ese artículo que no se encontró expedido.
- La lista de «Tarifas más consultadas» la propuso el motor, sin decisión del auditor.

## Las pruebas

- Servidor: `tests/test_services/test_ficha_liquidador.py`, `test_liquidar_por_grupo.py`,
  `test_soat_uvb_2025_y_las_correcciones_2026.py`;
  `tests/test_api/test_la_ficha_del_liquidador.py`,
  `test_liquidador_vigencia_del_contrato.py`, `test_liquidador_tarifa_pactada.py`,
  `test_liquidador_puente_cups.py` y `test_tarifa_liquidador.py`. El recuadro del dictamen
  para el 877831: `tests/test_services/test_la_cuenta_soat_con_la_tabla_oficial.py`
  (clase `TestLaUreterografia877831`).
- Pantalla, sin navegador: `tests/test_frontend/test_la_ficha_del_liquidador.py` (lo que
  se lee del HTML) y `tests/test_frontend/test_el_liquidador_se_ejecuta.py`, que corre con
  Node las funciones de verdad de la página: con respuestas copiadas del servidor y, en las
  clases que usan el fixture `motor`, con las que da el servidor de verdad (base en
  memoria, contratos de prueba inventados).
- Pantalla, con navegador: `test_todo_se_lee_y_se_entra_sin_estorbos.py::
  test_la_pantalla_de_verdad` mide que se lea en claro y en oscuro, y en el celular que el
  botón quede junto al campo y que la búsqueda, el grupo quirúrgico y las tarifas más
  consultadas muestren una cifra sin deslizar la tabla de lado
  (`tests/test_frontend/navegador/pantalla.js`).
