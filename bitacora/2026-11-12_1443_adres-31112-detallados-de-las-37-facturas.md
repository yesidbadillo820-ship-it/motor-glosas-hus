### ADRES 31112: los detallados de las 37 facturas (12-11)

Yesid pidió empezar «todo el trabajo de siempre» del ADRES con el paquete
**31112** (Septiembre 18), primero los **detallados** de 37 facturas, y después
los valores aceptados y los PDF. Subió `DETALLADOS_PARA_COOSALUD.xlsx` (export
de DGH con 498 facturas; el nombre dice COOSALUD, pero trae las del ADRES) y
dio la ruta del paquete:
`\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\1-INFORMACION GESTORES\00.00PROYECTO ADRES ADRES\2026\7.PAQUETE 31112-  Septiembre 18`.

**Lo que hay en esa carpeta** (listado del PC, 12-11-2026):
- `1.NOTIFICACION ADRES\`: el `ReporteGlosasReclamPJ_PAQUETE 31112.xlsx` original
  del ADRES (19-10, 1.761 filas, 38 facturas), el
  `ReporteReclamacionesPersonasJuridicas_PAQUETE 31112.xlsx` (27-10: la cifra
  oficial por factura) y las `INCONSISTENCIAS`.
- `SOPORTES\`: una copia del reporte hecha por el equipo (12-11, hoja `GLOSA`,
  con TIPO GLOSA, AUDITOR y TECNICO). **No trae los renglones que el ADRES
  aprobó**: para los detallados no sirve. Trae también la hoja
  `NUEVA - ANTIU` (factura nueva contra la anulada del paquete 30121).
- `INCONSITENCIAS DIEGO\` y `5.FURIPS 1 Y 2\`.

**Las cifras del ADRES.** Las 37 facturas valen $274.112.351. El ADRES aprobó
$12.301.100, solo en dos: HUS462372 ($305.880) y HUS466438 ($11.995.220). Las
otras 35 son glosa total. Glosado oficial: **$261.806.946**. La HUS461922 está
en el paquete pero el ADRES la aprobó entera ($758.200): por eso no iba en la
lista.

**El «Glosado» de la página de Glosas ADRES no sirve para cuadrar.** En 21 de
las 37 dice más de lo que vale la factura (HUS461890: vale $604.200 y la página
dice $1.208.400), porque el reporte repite renglones por causal y trae la glosa
a toda la reclamación aparte.

**Se entregó** `DETALLADOS_ADRES_31112_12-11-2026.zip`:
- 37 Excel, uno por factura, solo con lo que sigue glosado;
- el `CUADRE_DETALLADOS_31112.xlsx` (factura por factura contra la cifra del
  ADRES, y la hoja REVISAR con 64 renglones);
- la bitácora del ajuste y el LEEME.

Cada detallado sale con el título DETALLADO DE FACTURA, sin membrete, sin total
en letras y sin el pie legal, y con la numeración corrida, como el modelo
HUS311371 del 31078. Suman **$261.809.069**: 32 cuadran exacto con el ADRES y 5
quedan con $2.123 de más:

| Factura | De más |
|---|---|
| HUS462496 | $1.800 |
| HUS465452 | $194 |
| HUS462678 | $97 |
| HUS468782 | $31 |
| HUS466916 | $1 |

Son servicios que el ADRES registró a la centena y que su reporte repite por
causal; el detallado deja el valor de la factura. La HUS465452 quedó explicada
al peso:
- velocidad de sedimentación: $7.860 contra $7.800;
- radiografía de mano: $139.312 contra $139.200;
- consulta de urgencias: $81.422 contra $81.400.

La HUS462496 no se pudo atribuir a un renglón.

**Lo que se le arregló al bot** (`tools/ajustar_detallado_glosas.py`). Corrido
sobre el 31112, el documento que salía no cuadraba solo en tres cosas:
1. **La cirugía no bajaba con su desglose.** El ADRES pone la cirugía en $0 y
   glosa sus componentes redondeados (al cirujano de $346.565 lo reclama por
   $346.500). El bot bajaba el componente y el subtotal, pero la cirugía
   impresa arriba seguía en su valor: los renglones numerados sumaban $65 más
   que el subtotal en la HUS462319 y $578 más en la HUS465452. Ahora la cirugía
   baja lo mismo.
2. **El subtotal contaba mal los ítems.** Decía 13 donde había 10 renglones
   numerados. Ahora cuenta los numerados, como el sistema.
3. **La numeración quedaba salteada** al quitar lo aprobado (2, 3, 6, 9, 47…).
   Ahora queda corrida; `--conservar-numeracion` la deja como venía. En el
   export de DGH ese número va en letra blanca y no se ve al imprimir.

Además, el VR UNIT sigue al valor nuevo cuando el ajuste es solo de tarifa
(1 x $346.500).

**Y al verificador** (`tools/verificar_detallado_ajustado.py`), que no conocía
las cirugías de encabezado. Con el bot de antes ya daba 11 fallas falsas sobre
las 37 facturas. Ahora da SIN FALLAS.

**Corrección de un dato que se le dio mal en este chat.** Cuando Yesid pidió
consultar el estado de las reclamaciones en el SIA, se le pidió subir
`BOT_ESTADO_RECLAMACIONES_ADRES.zip` como si el bot no estuviera en el
repositorio. Sí está desde el 04-11 (AD-20): `tools\ABRIR_CHROME_ADRES.cmd` y,
en el motor, Centro de Automatización → «Estado de las reclamaciones (SIA
ADRES)». Se le corrigió en el chat.

**Lo que decidió Yesid después de la entrega** (12-11, quedó en el registro):
- los $2.123 de las 5 facturas: «déjelas con el valor de la factura» (AD-23).
  Los detallados entregados quedan como están;
- los aceptados: «toca esperar que contesten todas las glosas para saber que se
  va a colocar» (en AD-07).

El PR #1144 (el arreglo del bot) lo fusionó Yesid ese mismo día.

#### PENDIENTE

- HUS466438: el hemograma 19304 queda «3 x $34.300 = $200». Es una glosa de
  tarifa ($100 en cada uno de dos hemogramas); así lo deja el bot desde el 31068.
- 12 facturas siguen abiertas en la página (11 en proceso y la HUS461980
  pendiente). Lo aceptado espera a que se contesten todas.

#### LO QUE SIGUE

- Cuando Yesid avise que ya están contestadas todas las glosas, con el Excel
  del motor del paquete 31112 sacado ese mismo día (AD-07), quitarle a cada
  detallado lo aceptado y pasarlos a PDF
  (`tools\DETALLADOS SIN ACEPTADO Y PDF.cmd`). Después vienen las respuestas
  por factura, los folios, el trámite en DGH y la radicación.
- Mejora propuesta (falta que Yesid la apruebe): que el bot no cuente dos veces
  el mismo servicio cuando el reporte lo repite por causal. Así las 5 facturas
  quedarían exactas con el ADRES sin bajarlas a mano. Toca el motor de cruce
  que comparten el descontador y el cruce con la macro: va con sus pruebas, no
  a ciegas.

#### CHANGELOG

- `tools/ajustar_detallado_glosas.py`:
  - `ItemDetallado` guarda `celda_consecutivo` y `celda_vr_unit`;
  - funciones nuevas `_tarifa_exacta()`, `_poner_tarifa()` y `_renumerar()`;
  - en `procesar_factura()`: la cirugía de ENCABEZADO toma el valor de su
    desglose vivo (solo si era la suma de su desglose; si no, REVISAR), el
    conteo del subtotal es de renglones numerados, la numeración queda corrida
    (parámetro `renumerar`, opción `--conservar-numeracion`), y el VR UNIT
    sigue al VR ENT en los ajustes de tarifa exacta.
- `tools/verificar_detallado_ajustado.py`: no descuenta del reporte la cirugía
  de ENCABEZADO, y cuenta renglones numerados con el mismo criterio de
  `leer_bloques`.
- Pruebas: `TestDocumentoQueCuadra` (8) y `TestVerificadorConCirugias` (2) en
  `tests/test_tools/test_ajustar_detallado_glosas.py`. El archivo pasa de 55 a
  65 pruebas. Las 19 que tocan ADRES y detallados: 460 pasan y 2 se saltan.
- `tools/README_ajustar_detallado_glosas.md`: lo nuevo, la corrida del 31112 y
  los comandos desde `C:\motor-glosas\repo`.
