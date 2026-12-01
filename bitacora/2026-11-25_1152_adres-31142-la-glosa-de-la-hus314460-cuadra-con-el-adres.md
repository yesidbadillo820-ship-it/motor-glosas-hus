### ADRES 31142: la glosa de la HUS314460 cuadra con el ADRES (25-11)

**El pedido.** Yesid mandó la foto de la factura HUS314460 (paquete 31142) en la
pantalla «Glosas ADRES» y los dos archivos del ADRES: el
`ReporteGlosasReclamPJ_PAQUETE_31142.xlsx` y el
`Reporte_DetalleReclamaciones_PAGOS_PAQUETE_31142.xlsx` (la «Lupa al giro»).
Escribió: «necesito que me cuadre», y después: «deberian ser 1.126.808,50».

**Lo que decía la pantalla:**

- «Valor glosado»: $1.168.742;
- el aviso rojo: «El ADRES dice que esta factura tiene glosado $1.923.804, pero
  el detalle del reporte suma $1.168.742».

**Por qué no cuadraba.** Las cifras salen de los dos archivos que mandó:

| | Pesos |
|---|---|
| Glosa del ADRES (Lupa, hoja 1) | **1.126.808,50** |
| Suma de los 35 renglones glosados del reporte | 1.923.804,50 |
| Renglones repetidos: 4 ERTAGRAM de $185.271 y 4 CLENOX de $13.978, cada uno con las causales 3107 y 4307 | 796.996 |
| Lo que mostraba el motor | 1.168.742 |

El reporte abre un renglón por cada causal del mismo servicio. Las cuatro
parejas de ERTAGRAM vienen seguidas, y el motor las juntaba. Los ocho CLENOX
llegan regados entre las filas 31 y 72. El motor solo juntaba renglones
seguidos, así que juntó una pareja de las cuatro y contó tres CLENOX de más
(3 × $13.978 = $41.934). Los 50 centavos son un renglón de ERTAGRAM que el
ADRES aprobó por $185.270,50: queda glosado en $0,50, y el cargue deja por
fuera lo de menos de un peso.

El «$1.923.804» del aviso no era del ADRES. Era la suma del mismo reporte, con
los repetidos, que entró como «cifra oficial» al cargar el paquete. Lo más
probable es que fuera una tabla dinámica del reporte; el archivo no se vio.

**Otro defecto, que salió con el mismo archivo.** El libro trae, además de la
hoja del ADRES, otras tres: «GLOSA», «Hoja3» y «ASIGNACION». El motor las leía
todas, con las columnas de la primera. De «Hoja3» salían 1.090 renglones de
facturas «0», «1», «2», «4», «5» y «10», con el código del servicio como valor
glosado. No se sabe si el paquete del PC se cargó con este libro o con el
original del ADRES.

**Lo que se cambió:**

- **El servicio se reconoce aunque sus renglones lleguen salteados.** Cuentan
  los renglones de una sola causal, tantos como servicios de verdad. Es la
  misma cuenta que desde el 15-09 pone el tope de lo aceptado, así que el
  glosado y el aceptado salen de una sola regla. Las facturas CERRADAS
  conservan la cuenta con la que se respondieron.
- **Lo ya cargado se arregla solo.** Al arrancar, el motor vuelve a sacar la
  cuenta de las facturas abiertas, sin recargar el paquete. También lo hace
  cuando se reabre una factura.
- **El botón «Cifra oficial del ADRES»**, en la barra del paquete. Sube la
  Lupa a un paquete ya cargado. Cambian solo las facturas que vienen en el
  archivo: el detalle de pagos no trae las glosadas completas, porque el ADRES
  no les pagó nada. Al terminar dice cuántas cuadran y cuáles no.
- **La tarjeta y la lista muestran la cifra del ADRES con sus centavos**
  cuando el detalle cuadra con ella: $1.126.808,50.
- **El cargue lee una sola hoja**: la primera que trae el encabezado del ADRES.
- El cuadro de cargue dice qué archivo sirve como cifra oficial: la Lupa, o el
  archivo de facturas del paquete. Una tabla dinámica del reporte no sirve.

**El texto de «Ver respuesta para el ADRES» no cambia:** sale de lo aceptado
($19.904 en la foto), no del glosado.

**Cómo se probó:**

- **Con los dos archivos reales del 31142**, en una base de prueba:
  - el cargue da 4.596 renglones y 197 facturas, sin ninguna factura «0»;
  - la HUS314460 da $1.126.808 sin la Lupa, y con ella $1.126.808,50, sin aviso;
  - de las 141 facturas que trae la Lupa, cuadran 136 (antes 122);
  - ninguna queda por debajo del ADRES;
  - las 5 que no cuadran son HUS418129, HUS421555, HUS423752, HUS425801 y
    HUS474516. Son renglones que el ADRES repite con la misma causal (la
    HUS474516 trae cuatro veces el mismo 21101, todos con la 3209), y eso no
    lo puede deducir ninguna regla: el aviso rojo lo sigue diciendo. La
    HUS423752 ya no cuadraba con la regla vieja, y con la nueva se aleja más:
    del 21708 ($678.700) contaba 3 de los 4 renglones y ahora cuenta los 4. Lo
    más probable es que el ADRES reconozca 2, porque la diferencia es justo
    2 × $678.700, pero no se comprobó renglón por renglón.
- **36 pruebas nuevas** en
  `tests/test_services/test_adres_hus314460_cuadra_con_el_adres.py`, con los 35
  renglones reales de la factura (sin datos del paciente).
- **11 sabotajes**, uno por cada cosa cambiada, y todos los atajaron las
  pruebas.
- Las 262 pruebas que ya tenía el ADRES siguen pasando.
- **Semáforo completo** (`bash scripts/verificar.sh`), con `motor-glosas`
  fusionado:
  - el primero dio **ROJO**, con 18 fallas. 16 eran pruebas de la pantalla que
    no conocían la tarjeta con centavos, y se pusieron al día. Las otras 2 eran
    de la página «Glosas a tiempo», que ya fallaban en `motor-glosas` (ver su
    nota de bitácora del mismo día);
  - el segundo dio **VERDE**, con 32.751 pruebas que pasaron y 167 saltadas, en
    18 minutos.

Entró con el PR #1284, que Yesid fusionó el 25-11 a la 1:02 p. m. El CI de
GitHub se cayó otra vez sin máquina (`runner_id: 0`); se dejó dicho una vez en
el PR.

#### PENDIENTE

- **Subir la Lupa del 31142 con el botón** cuando corra el autodespliegue. Hasta
  entonces, el aviso rojo de la HUS314460 sigue diciendo $1.923.804,50.
- **Las 56 facturas del 31142 que la Lupa no trae** (las glosadas completas, sin
  pago) se quedan con la cifra que entró al cargar el paquete, que en la
  HUS314460 era la suma del reporte. Su cifra del ADRES estaría en el
  `ReporteReclamacionesPersonasJuridicas` de `1.NOTIFICACION ADRES` (AD-22).
  No se ha visto ese archivo; si trae la columna de factura y la de glosado,
  entra por el mismo botón.
- **Mirar si la lista del 31142 tiene facturas «0», «1», «2», «4», «5» o «10».**
  Si las tiene, el paquete se cargó con el libro de cuatro hojas, y esas
  facturas son basura. Se quitan recargando el paquete con el arreglo, con su
  bitácora y su reparto.
- El bot de consola `tools/glosas_adres_por_factura.py`, el que arma un Excel
  por factura, sigue juntando solo los renglones seguidos. No se cambió porque
  no se ha usado en los últimos paquetes.

#### LO QUE SIGUE

- Con el autodespliegue hecho, subir la Lupa del 31142 y abrir la HUS314460:
  debe decir $1.126.808,50, sin aviso rojo.

#### CHANGELOG

- `tools/glosas_adres_por_factura.py`: `marcar_conteo_por_servicio(claves,
  causales)`, que agrupa por servicio sin depender del orden y cuenta con
  `items_reales`. `marcar_conteo` sigue igual, para las facturas cerradas.
- `tools/preauditar_glosas_adres.py`: `_hoja_del_reporte()`. `leer_reporte` lee
  solo la primera hoja que trae el encabezado.
- `app/services/preauditoria_adres.py`:
  - en el cargue, la marca `cuenta_valor` de las facturas abiertas sale de
    `marcar_conteo_por_servicio`, con la clave `_clave_item`. Las que ya
    estaban CERRADAS siguen con `marcar_conteo`;
  - `recalcular_conteo(db, paquete_id=, factura_clave=)`: vuelve a sacar la
    marca de las facturas abiertas y devuelve cuántos renglones cambió. Va un
    paquete a la vez y no carga los renglones de las facturas cerradas. Escribe
    lo pendiente antes de leer, porque la sesión no lo hace sola;
  - `importar_cifras_oficiales(db, contenido, paquete_id=)`;
  - `_glosado_para_mostrar()`, en la tarjeta (`valor_glosado_adres`) y en la
    lista (`valor_glosado`);
  - `_pesos_exactos()`, en el aviso de descuadre;
  - `cambiar_estado_factura`: al reabrir, `recalcular_conteo` de esa factura.
- `app/main.py`: al arrancar, `recalcular_conteo(db)`. Si cambia algo, deja un
  aviso «MIGRACIÓN».
- `app/api/routers/glosas_adres.py`: `POST /glosas-adres/importar-cifra-oficial`.
- `static/index.html`:
  - el botón «Cifra oficial del ADRES» y `gaCargarCifraOficial()`;
  - la tarjeta y la lista con `_paPesos`, que muestra los centavos;
  - el texto del cuadro de cargue.
- `docs/GLOSAS_ADRES_WEB.md`: los puntos 2, 7 y 10.
- `docs/DECISIONES_DEL_AUDITOR.md`: AD-27.
- `tests/test_services/test_adres_hus314460_cuadra_con_el_adres.py`: nuevo, 36
  pruebas.
- `tests/test_frontend/test_glosas_adres_cantidades.py`: el banco que ejecuta
  `gaPintar` en node trae `_paPesos`.
- `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_glosas_adres.py`: la
  tarjeta usa `_paPesos(gaValorGlosadoAdres(r))`.
