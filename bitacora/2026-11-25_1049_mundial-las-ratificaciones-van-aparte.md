### MUNDIAL: el lote del 19-11, y las ratificaciones van aparte (25-11)

**El pedido.** Yesid mandó `LIQ-20261119014286.pdf` (14 páginas) y
`SERVICIOS_DE_FACTURAS_DGH....xlsx`: «vamos hacer esta de mundial».

**Lo que traía el PDF:** 4 reclamaciones.
- Dos son glosas nuevas:
  - la HUS0000575593, por $1.570.200;
  - la HUS0000569913, que reclamó $11.995.014, con $4.497.092 objetados.
- Dos son **ratificaciones**: la HUS0000556325 y la HUS0000555686, $79.100
  cada una, la consulta 39143. MUNDIAL escribe «9991 >> El prestador … informa
  que la objeción o devolución no ha sido aceptada» y «SE RATIFICA OBJECION».
  - Esa hoja no trae «Valor objetado». Trae «Valor Objetado Anterior» y
    «Valor Objetado Actual», y la tabla dice «Objetado Inicial» y «Objetado
    Actual». Por eso el botón paraba todo con «no se encontró el «Valor
    objetado»».
  - La HUS0000555686 es la glosa #5119 (SO0201), que ya se había contestado
    con el motor (MG-18).

**Lo que decidió Yesid** (preguntas con opciones, 25-11):
1. Las ratificaciones: «No, aparte (Recomendado)». No van en el OBJECIONES.
2. Las causales 3022 y 3033, que no estaban en la tabla: «SO0201 y SO0301».
   Es la cuenta de siempre, sin mirar el servicio. MUNDIAL las puso sobre la
   sangre de la HUS0000569913: dos renglones de la unidad de sangre, de
   $591.800 cada uno, con la 3022, y la aplicación de $122.300 con la 3033. Claude había recomendado SO2301, y él
   escogió la otra.

Las dos quedaron en el registro (OT-07).

**Lo que se arregló en el motor:**
- El bot lee la ratificación. Lo que sigue objetado es el «Actual», y así
  cuadra al peso con sus renglones.
- La ratificación no entra al OBJECIONES:
  - sale en el aviso del lote;
  - sale en «Para revisar» y en la hoja REVISAR, con el objetado inicial y el
    actual y la observación de MUNDIAL.
- Si el PDF solo trae ratificaciones, no se entrega OBJECIONES, y el aviso
  dice por qué.
- La 3022 va con SO0201 y la 3033 con SO0301, y ya no van a REVISAR.

**Lo que se entregó** (en el chat):
- `OBJECIONES_SEGUROS MUNDIAL_19112026.xlsx`: 2 facturas, 26 renglones,
  $6.067.292. Es lo que objetó MUNDIAL en las dos nuevas, factura por factura.
  - Ningún código de glosa ni de servicio va vacío.
  - Lleva fechas del 25/11/2026 (G-01). El nombre lleva la fecha del lote
    (DGH-11).
- `CRUCE_SEGUROS MUNDIAL_19112026.xlsx`, con 8 renglones en REVISAR:
  - las 2 ratificaciones;
  - las 2 FA5801 de la causal 1231, que no tiene equivalente claro (P-124);
  - 3 insumos en confianza MEDIA (las jeringas y la bureta);
  - 1 jeringa en BAJA.

**Lo que dice el verificador.** `verificar_objeciones_dgh` lo da ROJO por los
16 renglones que van con el código SOAT que nombra MUNDIAL (31301, 30105…), por
$6.002.400, porque el export del DGH trae el código del hospital. Es lo mismo
del lote del 11-11, y es lo que dicen P-80 y P-124. Si DGH contesta «la cuenta
por cobrar no tiene asociado el servicio», se vuelve a armar con ese archivo de
errores.

#### PENDIENTE
- El resultado del cargue en DGH. Es lo que confirma el SOAT en los
  procedimientos de MUNDIAL (P-124).
- Las dos ratificaciones ($158.200) se trabajan como ratificadas. El motor no
  las contesta.
- Siguen sin confirmar las causales 1231, 2072, 6062 y 6082 (P-124).

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/organizar_objeciones_mundial.py`:
  - `_TOTALES_RATIFICACION`: los totales «Valor Objetado Anterior» y
    «Actual»;
  - `leer_liquidacion()` marca la ratificación (`ratificada`), y su
    `t_objetado` es el «Actual»;
  - `leer_liquidaciones(..., ratificadas=)` la aparta, sin repetirla, y suma
    el aviso (`aviso_de_ratificadas()`);
  - `trazas_de_ratificadas()`: los renglones para REVISAR;
  - `CODIGO_DE_CAUSAL` y `CAUSALES_CONFIRMADAS`: 3022 → SO0201 y
    3033 → SO0301;
  - `main()` lleva las ratificadas al cruce (`fuera=`) y, si no hay glosas
    nuevas, lo dice.
- `app/services/objeciones_dgh_service.py`:
  - `_filas_mundial(..., fuera=)`;
  - `CON_FUERA = {"famisanar", "mundial"}`: lo que no va en el archivo sale en
    «Para revisar»;
  - si el PDF solo trae ratificaciones, sale un error claro.
- Pruebas: 10 casos nuevos en `tests/test_tools/test_organizar_objeciones_mundial.py`
  (página de ratificación armada a propósito, con la forma de la real).
- Guías: `docs/OBJECIONES_DGH_WEB.md` (fila de MUNDIAL) y
  `docs/DECISIONES_DEL_AUDITOR.md` (OT-07 y P-124).
