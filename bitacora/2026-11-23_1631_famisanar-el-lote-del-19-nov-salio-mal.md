### FAMISANAR: el lote del 19-NOV salió mal del botón (23-11)

**El pedido.** Yesid mandó `OBJECIONES_5.xlsx` (lo que le dio el botón),
`SERVICIOS_FACTURADOS_DGH_23.xlsx` y `FAMISANAR_19_NOV.xlsx`: «subi otro de
famisanar y me salio mal».
- El lote son 6 facturas, 77 glosas, $6.277.000.
- El OBJECIONES del botón traía 75 renglones por $5.887.700, y
  `verificar_objeciones_dgh` lo daba ROJO.

**Lo que se encontró** (todo en la HUS0000583140):
1. **El cruce se equivocó.** Tres glosas sin código de servicio decían «SE
   GLOSA ESTANCIA HOSPITALARIA NO PERTIENENTE … POR INOPORTUNIDAD EN VALORACION
   POR PSIQUIATRIA…»: la CL0101 por $1.315.200, y la CL0201 y la SO0201 por
   $85.500 cada una.
   - El botón las completó las tres en la VALORACION POR PSICOLOGO (890208S1),
     de $35.500, porque compartían la palabra «VALORACION». Ese es el ROJO:
     $1.486.200 en un servicio de $35.500.
   - Eran 3 días de la INTERNACION 129A02H ($438.400 por día; la glosa dice
     23, 24 y 25 de octubre) y la CONSULTA DE URGENCIAS 890750S1 ($85.500).
     El código de cada glosa ya lo decía: CL01 es estancia, CL02 y SO02 son
     consulta.
2. **La regla de los dobles sacó glosas con códigos distintos.** FAMISANAR
   glosó las EMISIONES OTOACÚSTICAS ($131.500) y el TAMIZAJE NEONATAL
   ($257.800) por CL0801 y por SO0801, cada uno por el valor completo, y cada
   estudio está facturado una vez. El botón sacó las SO0801: por eso faltaban
   $389.300. Con el cruce arreglado, también salía la SO0201 de la consulta, y
   faltaban $474.800.

**Lo que decidió Yesid.** Se le preguntó si dejar las dos glosas o sacar la
segunda, y escogió «Dejar las dos glosas (Recomendado)». Con códigos
distintos, DGH mide cada glosa por separado contra el servicio (P-82), y cada
una cabe. Quedó en el registro (DGH-19).

*Corregido el 25-11-2026: no es así. DGH suma los códigos de un servicio (lo
devolvió en el lote del 20-NOV). El lote del 19-NOV se volvió a armar con una
glosa por servicio y la nota, y lo de la otra se completó en la estancia de la
misma factura: 76 renglones, $6.277.000. Ver
`bitacora/2026-11-25_1520_famisanar-dgh-suma-los-codigos-de-un-servicio.md`.*

**Lo que se arregló en el motor:**
- La glosa sin código se completa primero con un servicio de la clase que
  dice su código (01 estancia, 02 consulta, 06 dispositivo, 07 medicamento).
  En la clase pesa tanto que valga lo mismo como que el texto lo nombre. Lo
  propuso Claude.
- La regla de los dobles solo saca la glosa repetida cuando es del mismo
  código.
- `verificar_objeciones_dgh` mide el tope por factura, servicio y glosa, como
  DGH.
- El aviso de la pantalla, cuando las glosas repetidas son de códigos
  distintos, dice que cada una cabe.
- Con los lotes del 11 y del 18-NOV no cambia nada: dan lo mismo que lo
  entregado.

**Lo que se entregó** (en el chat): `OBJECIONES_FAMISANAR_19112026.xlsx`, con 6
facturas, 77 renglones y $6.277.000, igual a FAMISANAR factura por factura.
Lleva fechas del 23/11/2026 (G-01; el de Yesid traía el 19/11) y sale VERDE.
Va con `CRUCE_FAMISANAR_19112026.xlsx`, con las tres hojas de siempre.

**Un aviso que queda.** La HUS0000585524 tiene $5.000 entre lo facturado y el
saldo (parece una cuota moderadora). Si DGH la devuelve, se vuelve a armar con
el archivo de errores en la casilla 3.

#### PENDIENTE
- El resultado del cargue en DGH del lote del 19-NOV. Es lo que confirma que
  DGH recibe las dos glosas de códigos distintos en el mismo servicio.
- Que Yesid confirme lo que propuso Claude: la clase de la glosa para
  completar.

#### LO QUE SIGUE
- En el PC de cartera el arreglo llega solo cuando se fusione el PR, o ya
  con `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión
  normal, sin bots corriendo).

#### CHANGELOG
- `tools/organizar_objeciones_famisanar.py`:
  - `clase_de_la_glosa()` y `es_de_la_clase()`;
  - `completar_con_la_factura(..., codigo_glosa=)` escoge primero entre los
    renglones de la clase, y en ella el valor igual vale 2 puntos;
  - `completar_vacios` le pasa el código.
- `tools/_topes_dgh.py`: `aplicar_dobles` agrupa también por la glosa.
- `tools/verificar_objeciones_dgh.py`: el tope de DGH, por (factura, servicio,
  glosa).
- `tools/_cruce_dgh.py`: `avisos_de_valor` dice cuándo las glosas repetidas
  son de códigos distintos y cada una cabe.
- Guías: `docs/OBJECIONES_DGH_WEB.md` y
  `tools/README_organizar_objeciones_famisanar.md`.
- Pruebas:
  - `tests/test_tools/test_famisanar_la_clase_de_la_glosa_manda.py` (11, nueva);
  - casos nuevos en `test_topes_dgh.py`, `test_verificar_objeciones_dgh.py` y
    `test_cruce_dgh.py`.
