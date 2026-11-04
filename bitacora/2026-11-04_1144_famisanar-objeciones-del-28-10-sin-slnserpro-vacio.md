### FAMISANAR: el OBJECIONES del 28-10 sin ningún SLNSERPRO vacío, y la Ó dañada (04-11)

**El pedido.** Yesid mandó `OBJECIONES_2.xlsx` y `SERVICIOS_FACTURADOS_DGH_19.xlsx`:
«este trabajo es de famisanar».
- Es el OBJECIONES del lote del 28-10, ya armado por el botón «Objeciones DGH».
- Trae 760 renglones de 22 facturas, por $87.466.639.
- Las 22 facturas están en el export de DGH.
- `verificar_objeciones_dgh` lo daba ROJO por una sola cosa: **62 SLNSERPRO
  vacíos**. DGH rechaza el archivo así (DGH-06).

**La causa.** En parte de los renglones, el texto de FAMISANAR llegó con la letra
con tilde perdida: «C DIGO», «OBJECI N», «est n». El bot buscaba «CÓDIGO» o
«CODIGO» y no veía ni el código ni el nombre del servicio. Por eso los dejó vacíos,
aunque el texto nombraba el servicio («CLORURO DE SODIO … C DIGO P29523-05»).
Por el mismo defecto, el botón había cruzado otros renglones solo por el valor, y
algunos quedaron con otro servicio.

**La pregunta.** «¿Las celdas llenas las llenó usted o salieron del botón?» Yesid
escogió «Salieron del botón: cruzar todo» (OT-11).

**Lo que se entregó** (en el chat, no en el repositorio):
- `OBJECIONES_FAMISANAR_28102026.xlsx`:
  - 760 renglones, $87.466.639, ningún SLNSERPRO vacío;
  - fuera de SLNSERPRO no cambió ninguna celda;
  - las fechas siguen del 28/10/2026, como venían.
- `CRUCE_FAMISANAR_28102026.xlsx`, con la hoja REVISAR (56 renglones).
- **Las 62 que venían vacías:**
  - 30 cruzaron en ALTA al leer bien el texto;
  - 32 se completaron con un servicio de su misma factura, en BAJA: estancias
    (a la internación), días de habitación (SALA ESPECIAL, que vale el doble
    exacto: 2 días), jeringas de 50 cc, CPAP, guantes (uno por talla) y
    IOBITRIDOL.
- **Cambiaron 13 que ya venían llenas**, todas en REVISAR con lo que traían:
  - el TRAMADOL estaba en la DEXAMETASONA;
  - la METOCLOPRAMIDA BSN estaba en la VIT;
  - CLORURO y LACTATO estaban cruzados entre sí;
  - dos laboratorios estaban en el CALCIO;
  - la 129A02 pasó a 129A02H, la forma que usa el DGH.
- **En 6 el cruce no identificó el servicio** y se dejó lo que traían (REVISAR).
- **Comprobado:** ningún grupo de código y causal pasa lo que el DGH tiene
  facturado. Antes eran 3: FMQ0179, DEXAMETASONA y METOCLOPRAMIDA.
- **Queda un aviso de `verificar_objeciones_dgh`.** En la HUS0000573073,
  FAMISANAR glosa dos veces las EMISIONES OTOACÚSTICAS ($131.500), una por CL0801
  y otra por SO0801. El verificador suma por código; DGH, por lo que se vio con
  AXA, junta por código y causal. No se cambió la plata: va a REVISAR, y la
  pregunta quedó en P-161.

#### PENDIENTE
- Que Yesid confirme lo que propuso Claude en OT-11: con `--recruzar`, dejar lo
  que traía la celda cuando el cruce no identifica el servicio.
- P-161: la doble glosa de la HUS0000573073, ¿se sube así o se ajusta?
- El resultado del cargue en DGH. Si sale con errores, se corre otra vez con lo
  que diga DGH y se sube el archivo COMPLETO (DGH-01).

#### LO QUE SIGUE
- La regla 3 todavía falta en MUTUAL, SALUD TOTAL, CAPITAL, SANITAS, SAVIA,
  CAJACOPI, Dispensario, VCO y EMSSANAR (DGH-06). Se pone con el próximo lote
  real de cada uno.
- `verificar_objeciones_dgh` no lee el export de servicios del DGH (pide
  `SLNSERPRO_SERVICIO` y este trae `SERVICIOS DGH`). Se probó con una copia que
  le cambiaba el nombre a esa columna.

#### CHANGELOG
- **`tools/organizar_objeciones_famisanar.py`**:
  - `_CODIGO`: «CÓDIGO» con la Ó, la O, un espacio o «�», en todos los lectores
    del texto;
  - regla 3: `completar_con_la_factura` (por puntos: lo nombra, vale lo mismo,
    estancia; entre iguales, donde quepa lo objetado y el libre) y
    `completar_vacios`, que se usan también en el camino normal;
  - `--completar`: llena los SLNSERPRO vacíos de un OBJECIONES ya armado sin tocar
    lo lleno; lo que no cuadra en lo lleno va a REVISAR (`revisar_lo_que_venia`);
  - `--recruzar`: cruza otra vez todo y dice qué cambió;
  - `_avisar_doble_glosa`.
- **`tests/test_tools/test_organizar_objeciones_famisanar.py`**: 10 pruebas
  nuevas. Dos viejas pasan de «la celda queda vacía» a la regla 3.
- **`tools/README_organizar_objeciones_famisanar.md`**: la regla 3, la Ó dañada
  y la sección 3 bis. `CTNCENCOS` ya no aparece como llenada por el cruce.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-11, P-161; DGH-06 cuenta a FAMISANAR
  entre los que ya cumplen.
- Después de fusionar el #1064, `verificar.sh` dio ROJO en
  `test_objeciones_dgh_service.py`: la prueba del botón esperaba la regla vieja
  (la SO0101 sin servicio, vacía y «SIN CRUCE»). Pasa a la regla 3: va en BAJA,
  con un servicio de la factura, a REVISAR. El porqué del relleno ya no dice
  «alcanza para lo objetado» cuando no alcanza.
