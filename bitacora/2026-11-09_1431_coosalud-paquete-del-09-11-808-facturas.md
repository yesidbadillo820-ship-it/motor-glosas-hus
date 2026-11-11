### COOSALUD: paquete del 09-11-2026, 808 facturas (09-11)

Yesid subió `COOSALUD_9-11-2026.zip`, con dos carpetas de ZIP del portal VCO:
- «COOSALUD», con 457 facturas;
- «COOSALUD 2», con 351 facturas.

Los ZIP se llaman igual en las dos carpetas («COOSALUD 1.zip»…), pero no se
pisan: el organizador las ordena todas por número. Pidió trabajarlo sin agentes,
como dice G-38.

**Lo que trae:**
- 808 facturas, ninguna repetida, que quedan en 3 lotes de DGH: 300, 300 y 208.
- 36.732 glosas, con un valor glosado de $2.839.277.702 según las cabeceras de
  las facturas.
- Por tipo de glosa:
  - TARIFAS: 34.505;
  - FACTURACION: 1.046;
  - AUTORIZACION: 697;
  - CALIDAD: 261;
  - SOPORTES: 221;
  - COBERTURA: 2.
- Las glosas son del 04-10 al 04-11-2026; casi todas del 19 y el 20-10.
- Llegaron por fin las 3 que faltaban del LOTE 05: la HUS357770, la HUS364022 y
  la HUS364044.

**Plazos (CO-03), al 09-11:**
- **7 vencidas desde el 26-10**, con glosa del 04-10, por $154.562.514:
  - las 3 del LOTE 05;
  - la HUS549807, la HUS549859, la HUS549872 y la HUS554482.
- **488 vencen el 10-11**, por $1.746.749.239.
- **288 vencen el 11-11**, por $923.387.957.
- 25 vencen del 13 al 24-11.

**Lo que se le pidió al empezar (CO-01):**
- la hoja de Cartera GLOSAS_Y_DEVOLUCIONES que traiga estas facturas (CO-04).
  Con la radicación de VCO todas darían a tiempo (17 días hábiles como máximo),
  pero las 3 de 2025 están radicadas en VCO el 18-09-2026;
- la base de DGH, con `filtrar_base_dgh.py --buscar` y el TXT de las 808.

Se le entregó `PLAZOS COOSALUD 09-11-2026.xlsx` y `FACTURAS_808_PARA_BASE_DGH.txt`.

**La base de DGH (09-11, tarde).** Yesid corrió `filtrar_base_dgh.py --buscar`
y encontró 9 de las 808:
- las 3 del LOTE 05, en DGReport2025coosalud;
- la HUS423676;
- 5 en el DGReport del 15-09.

Las otras 799 (de la HUS558914 a la HUS571439, facturadas del 03-09 al
02-10-2026) no están en ninguna base del PC. Suman $2.678.917.122 glosados. Los
archivos «10-OCTUBRE … SERVICIOS FACTURADOS DGH» sí llegan a la HUS576013, pero
no traen la columna de código de servicio (SLNSERPRO_SERVICIO), así que no
sirven para el OBJECIONES.

**Lo que reclamó Yesid:** «porque no me esta sacando lo que me sacaba antes…
detalle de glosas la glosa masivos objecciones… desde cuando se pidio que se
trabajara de otra forma». Nadie cambió la forma de trabajar.
- **Lo que fue error de Claude:** el consolidado ya había sacado todo, pero en
  la primera respuesta solo se le mandaron los plazos y los pedidos, y no los
  consolidados de GLOSAS, DETALLE y FACTURAS, que no dependen de nada (CO-01:
  «lo demás se entrega igual»). Se le mandaron después, en
  `CONSOLIDADOS COOSALUD 09-11-2026.zip`.
- **Lo que sí espera, por dos reglas que él mismo pidió después de dos
  errores:**
  - la planilla de VCO espera la hoja de Cartera (CO-04, desde el 13-10, por
    el RE9901 que debió ser RE9502);
  - los OBJECIONES esperan la base de DGH (CO-16, desde el 22-09, por los
    1.124 renglones que DGH rechazó).

**¿La calidad queda por fuera del OBJECIONES? (09-11, noche).** Yesid lo
preguntó molesto: «porque ve cosas de calidad y me las estas dejando por
fuera desde el archivo de objecciones de recepcion». Se comprobó en los
OBJECIONES que armó el consolidado, y **no queda por fuera**:
- las 261 glosas de CALIDAD (260 servicios, $98.837.925) van con concepto CL;
- 72 facturas salen MIXTA (71) o MEDICA (1);
- NO_INCLUIDOS = 0.

Lo confundía el aviso de la consola «Glosas A TIEMPO que responde AUDITORÍA
MÉDICA (quedan sin código ni observación…)». Ese aviso salía justo debajo de
«generando OBJECIONES», pero era de la planilla de VCO. Ahora dice: «En la
planilla de VCO quedan sin código ni observación… En el OBJECIONES de DGH SÍ
van, con su concepto CL». Lo que dijo del MASIVO se anotó en CO-29 y responde
el primer punto de P-10: la calidad a tiempo va sin respuesta médica, y la
extemporánea con RE9502.

**La BD de octubre.** Para la radicación dio la ruta
`\\Prime\servidor_cartera_glosas\SERVIDOR GLOSAS\F\RECEPCIÓN DE GLOSAS (NO ELIMINAR
CARPETA)\DB GLOSAS Y RADICACION OCT 2026.xlsx`. Desde la nube no se ve.
- Se le mandó `sacar_de_bd_radicacion.py`, que saca a un CSV los renglones de
  las 808 facturas.
- Ahora el script vive en `tools/`, con sus pruebas: la del 19-10 se perdió
  con el contenedor.
- Ya no toma «Valor Factura» como número de factura, y dice en cada renglón si
  la columna FACTURA es la misma factura.

**La BD de octubre (09-11, noche).** Yesid corrió el script y salieron las
808 facturas.
- En la hoja CONSOL RADICACION hay un renglón de radicación por factura, de
  COOSALUD.
- En 778 la fecha es la misma de VCO. En 30 es anterior: las 3 de abril de
  2025, la HUS423676 (10-10-2025) y varias de septiembre de 2026.
- 29 de las 808 tuvieron antes una devolución (hoja DEVOLUCIONES).
- La BD no trae la recepción de estas glosas.

Ojo: el script marcó también 674 renglones de las series viejas «HUSE…» y
«EHUS…», que llevan el mismo número pero son de otras entidades (2011-2018).
En el análisis se quitaron, y el script quedó corregido, con su prueba.

**Lo que decidió Yesid.** Se le preguntó hasta qué fecha se cuentan los 20 días
hábiles, porque lo cambia todo:
- hasta el 09-11 salían 804 extemporáneas;
- hasta cada glosa salían 9.

Escogió **«Fecha de cada glosa»**. Quedó en CO-04 y en P-172.

**La planilla de VCO, entregada** (`ENTREGA VCO COOSALUD 09-11-2026.zip`):
- `RESPUESTAS GLOSAS COOSALUD 09-11-2026.xlsx`: 36.732 glosas.
  - 34.932 van con RE9901.
  - 1.549 van con RE9502, de 9 facturas: las 3 de 2025, la HUS423676 y 5 de
    septiembre. De ellas, 10 son de calidad.
  - 251 de calidad a tiempo van en blanco para las médicas.
- Se comprobó glosa por glosa contra los 808 archivos del portal. No hay
  ninguna repetida, que falte, que sobre o que sea distinta. El lector del bot
  la lee completa: 36.481 glosas a contestar, en 1.035 grupos.
- `CALIDAD PARA AUDITORIA MEDICA COOSALUD 09-11-2026.xlsx`: 251 glosas de 69
  facturas, por $90.804.340. La primera vence el 13-11.
- El piloto es la HUS559276. Las listas son:
  - 1: las 7 vencidas;
  - 2A y 2B: 244 y 243 que vencen el 10-11;
  - 3: 288 que vencen el 11-11;
  - 4: 25 que vencen después.
- Va también la lista de las 50 facturas con SOPORTES, el respaldo de la
  radicación y el LEEME, con los comandos de cada ventana. Se corre con
  `--incluir-calidad`, para que la calidad extemporánea salga con RE9502, y
  con `--evidencias` en `CIERRES VCO 09-11-2026`.

**El OBJECIONES para DGH y la carpeta (09-11, noche).** Yesid preguntó cuál
es el archivo para subir a DGH y pidió guardar todo en
`D:\USUARIO CARTERA\Documents\CONSOLIDADOS COOSALUD 09-11-2026`.
- Con la base que él subió salió `OBJECIONES COOSALUD 09-11-2026 LOTE 01.xlsx`.
  - Trae las 9 facturas que sí tienen base: 1.476 renglones por $160.360.580.
    Son justo las 9 extemporáneas.
  - El verificador dio VERDE con la base.
  - Cuadra con el portal factura por factura. Lo único distinto es la
    HUS549959, que baja $5.000 a lo que acepta DGH.
  - Hay 2 renglones COMPLETADOS (bisoprolol de la HUS554482) y 10 renglones CL
    en 3 facturas mixtas.
- Las 799 restantes van en lotes aparte cuando llegue la base (CO-21). Saldrán
  como LOTE 02 a 04, sin las 9 del LOTE 01.
- Todo se le entregó en un solo ZIP, `ENTREGA COMPLETA COOSALUD 09-11-2026.zip`,
  con los dos LEEME apuntando a esa carpeta.

**«Entrégueme todo completo» (09-11, noche).** Yesid se molestó porque el
OBJECIONES traía 9 de 808 facturas: «YA DESDE AHORA EN ADELANTE SI LE PIDO ALGO
ES PARA QUE ME LO ENTREGUE TODO PERO TODO COMPLETO». Quedó en G-27.
- Para completar las 799 con lo que ya había en el PC, se miró el archivo
  «10-OCTUBRE__23 … SERVICIOS FACTURADOS DGH». Trae el código de DGH, pero en
  una columna llamada «SERVICIOS DGH». Sus 3.686 facturas son de otras
  entidades: de las 808 no trae ninguna, aunque 677 caen en el mismo rango de
  números.
- La BD de octubre que señaló en Z: es la misma que ya se leyó por `\\Prime`.
  Sus 4 hojas son por factura: no traen los servicios con su código.
- Se arregló algo que habría vuelto a frenar el trabajo. Las tres herramientas
  de COOSALUD (el buscador de bases, el consolidado y el verificador) solo
  aceptaban la columna «SLNSERPRO_SERVICIO». Si Yesid baja de DGH el reporte
  con la columna «SERVICIOS DGH», lo habrían rechazado. Ahora usan la misma
  lista de nombres del motor común (`_cruce_dgh.py`). Se probó con el archivo
  real: lo reconoce y lo entrega con SLNSERPRO_SERVICIO.

**Los OBJECIONES de las 808 (09-11, noche).** Yesid bajó de DGH el
`DGReportcoosalud.xlsx` (38 MB) y corrió el `--buscar`: salieron 808 de 808
facturas, en 39.674 renglones.
- 804 salieron del DGReportcoosalud del 09-11, 3 del DGReport2025coosalud y 1
  (la HUS423676) del SERVICIOS FACTURADOS COOSALUD DGH. Cada factura sale de
  una sola base, y las 9 que están en dos bases vienen iguales en las dos.
- El consolidado sacó 3 lotes, los tres en VERDE con la base:
  - LOTE 01: 300 facturas, 17.628 renglones, $1.402.818.603;
  - LOTE 02: 300 facturas, 9.488 renglones, $813.439.015;
  - LOTE 03: 208 facturas, 7.586 renglones, $622.935.311.
- Van los 34.702 servicios glosados, y NO_INCLUIDOS = 0. La calidad va: 260
  renglones CL de 72 facturas.
- Se cuadró aparte, factura por factura, contra el portal y la base: 0 errores.
- COOSALUD glosó $2.839.277.702 y se objetan $2.839.192.929. Los $84.773 de
  diferencia son, en 6 facturas, la cuota moderadora del servicio glosado, que
  DGH no deja objetar (hoja VALOR_AJUSTADO).
- COMPLETADOS: 63 renglones de 11 facturas. El más raro es el de la HUS560886:
  el portal dice «SEROALBUMINA HUMANA IODADA», y en DGH es la albúmina humana
  al 20 %. Las dos tienen 9 renglones de $615.400 y 6 de $307.700.
- El LOTE 01 de 9 facturas queda reemplazado: el nuevo LOTE 01 trae esas 9 con
  los mismos 1.476 renglones. Por si ya lo había subido, se armó también un
  LOTE 01 sin las 9 (291 facturas, VERDE), en una carpeta aparte.
- Los consolidados salieron idénticos a los de la planilla de VCO, que no
  cambia.
- Todo se entregó en `ENTREGA COMPLETA COOSALUD 09-11-2026 (808 FACTURAS).zip`,
  con los dos LEEME al día.
- En el PC, el verificador volvió a dar VERDE en los 3 lotes, con las mismas
  cifras.
- **Ojo para las próximas entregas:** al bajarlo del chat, el zip perdió los
  paréntesis y quedó «ENTREGA COMPLETA COOSALUD 09-11-2026 808 FACTURAS.zip».
  Por eso falló el primer comando, que llevaba el nombre exacto. El comando
  para descomprimir tiene que buscar el zip por partes del nombre
  (`-Filter "*COOSALUD*808*.zip"`), y es mejor no ponerle paréntesis al
  nombre.

**El MASIVO para el Ing. Nelson (10-11).** Yesid subió los 3 OBJECIONES a DGH
y mandó el export de SEGUIMIENTO (`Document.xlsx`):
- trae la hoja `CRRPSEGUIMIENTORECEPCIONOBJECIO`, con las 34 columnas y el
  `ListadoConceptos.Oid`;
- son 30.483 conceptos de las 808 facturas, todos «Confirmado», con fecha
  09-11.

DGH tiene exactamente lo que se subió:
- las mismas 14.408 combinaciones de factura, concepto y servicio, con el
  mismo valor ($2.839.192.929);
- juntó en un solo concepto los renglones repetidos del mismo servicio, y por
eso los 34.702 renglones quedaron en 30.483.

`respuesta_tramites_dgh.py` armó el MASIVO con:
- la misma hoja de radicación de la BD de Cartera;
- `--fecha-cargue 10/11/2026`, el día en que se le manda al Ing., como en los
  MASIVO anteriores.

Salieron 3 archivos, `MASIVO COOSALUD 10112026 LOTE 01/02/03.xlsx`, con
400, 400 y 8 facturas:
- RE9502 en los 1.237 conceptos de las 9 extemporáneas (10 de calidad);
- RE9901 en 28.991;
- en blanco los 255 de CALIDAD a tiempo, de 69 facturas (CO-29), que quedan en
  el REVISAR con su Oid.

Se cuadró aparte, concepto por concepto, contra el export y la planilla de VCO:
- cada Oid está una sola vez y las 34 columnas van tal cual;
- los textos de RE9901 y RE9502 son los mismos de VCO;
- la fecha y el valor aceptado 0 están en todos.

La única diferencia: 162 conceptos de la HUS569778 traen Observaciones de más
de 32.767 caracteres, y quedan cortados en el tope de Excel, como ya avisa el
bot.

Se entregó `MASIVO COOSALUD 10112026.zip`, con:
- los 3 MASIVO y el REVISAR;
- el SEGUIMIENTO como respaldo;
- el LEEME;
- el correo de CO-30.

Al correo se le agregó una línea, que propuso Claude: los 255 ítems CL van
sin código porque los contesta auditoría médica. Así el Ing. sabe que el
blanco es a propósito. Las 7 mixtas del 22-09 quedaron en DGH con el texto de
tarifas, y no se sabe por qué (P-10).

**La calidad y la cuenta hasta la recepción (11-11).** Yesid pidió los números
de las facturas con calidad a tiempo, y se le mandaron en una tabla y en un
Excel de 69 renglones. Después mandó 72 facturas: las 69 y las 3 extemporáneas
que también tienen calidad. Sobre ellas dijo: «estas que le voy a enviar son
extemporáneas por ende todas llevan respuestas extemporaneas».

Mientras se armaba eso, escribió: «las unicas que no son extemporaneas son :
HUS0000569947 HUS0000569953 HUS0000569722 HUS0000570102 / esas de calidad todas
eran extemporaneas?».
- Esas 4 son justo las únicas que no pasan de 20 días hábiles contando desde la
  radicación de la BD hasta la recepción del paquete, el 09-11. Las 4 se
  radicaron el 08-10 y dan 20 días.
- Con esa cuenta, la calidad sí es toda extemporánea: las 69 dan de 23 a 25
  días. Hasta la fecha de cada glosa daban de 10 a 17, y por eso habían salido
  a tiempo.
- Quedó en CO-04 y en P-172.

Se rehízo todo con la hoja de radicación más una columna FECHA RECEPCION =
09-11 en 799 facturas. Las 9 de antes se dejaron sin ella, para que conserven
el texto que ya se usó en VCO.
- **Planilla de VCO** `RESPUESTAS GLOSAS COOSALUD 11-11-2026.xlsx`:
  - 36.628 glosas con RE9502 y 104 con RE9901 (las 4);
  - cuadra glosa por glosa con el portal;
  - el lector del bot no deja nada para las médicas;
  - las 9 de antes quedaron idénticas.
- **MASIVO** `MASIVO COOSALUD 11112026 LOTE 01/02/03.xlsx` (400, 400 y 8
  facturas):
  - 30.398 ítems con RE9502 y 85 con RE9901;
  - ninguno en blanco;
  - fecha 11/11/2026.

  Se cuadró aparte contra el export y la planilla, con 0 errores.
- Los OBJECIONES no cambian: salieron idénticos.
- Se entregó `ENTREGA COOSALUD 11-11-2026 - 804 EXTEMPORANEAS.zip`, con:
  - el correo de CO-30;
  - la hoja de radicación con la recepción;
  - el LEEME, con el piloto de VCO (HUS567341, solo calidad) y las 4
    ventanas, para lo que siga pendiente.
- Los MASIVO del 10-11 ya no se mandan.
- Antes de esa última aclaración se había armado un MASIVO solo con las 72 y
  otro con las 736 restantes. No se entregaron.
- Yesid descomprimió el zip en la carpeta, y los 6 archivos llegaron con el
  mismo tamaño. El mismo 11-11 dijo: «ya le envié los masivos al ing». Con
  eso queda hecho lo de DGH: los OBJECIONES se subieron el 09-11 y los 3
  MASIVO del 11-11 ya los tiene el Ing. Nelson.

**VCO con la planilla del 11-11, y el GI-33-5701-2026 (11-11, tarde).**
- El piloto HUS567341 salió OK: 4 glosas de calidad con RE9502, factura
  cerrada y `HUS567341_cierre.png`.
- La ventana 1 terminó la LISTA 4: 25 facturas en 7,9 minutos, 24 OK y 1
  NO_EN_BOLSA (`reporte_lista4_1111.csv`).
- Yesid dio el GI: «A ESTAS DE COOSALUD LE VAMOS A DEJAR EL GI-33-5701-2026
  PARA QUE DE UNA VEZ APENAS TERMINEN ME HAGA LAS CARPETAS». Va para las 808
  (CO-31).
- Las carpetas las arma `tools/armar_gi_notificacion.py`, el bot del 28-09:
  `D:\USUARIO CARTERA\Documents\GI-33-5701-2026\SOPORTES\` y
  `GI-33-5701-2026.pdf`. Ese bot pide un Excel con hoja INICIAL, y estas
  facturas no tienen consolidado de Cartera. Por eso se armó
  `808 FACTURAS COOSALUD 09-11-2026.xlsx`, con las columnas que el bot lee:
  - las facturas, las glosas y el código de respuesta, de la planilla del
    11-11 (36.732 glosas: 804 facturas con RE9502 y 4 con RE9901);
  - el valor glosado, de la cabecera de VCO: $2.839.277.702;
  - el consecutivo del trámite y el valor objetado, del SEGUIMIENTO de DGH:
    197350 a 198166, uno por factura, y $2.839.192.929;
  - la radicación, de la BD de octubre;
  - la lista del bot de VCO en que va cada una.

  La hoja LEEME del Excel lo explica. Lo armó
  `scripts_0911/gi_5701.py`, en la carpeta de trabajo de la sesión.
  - Ojo: sumar el valor glosa por glosa daba $3.035.382.583, porque varias
    glosas caen sobre el mismo servicio. Se usa el de la cabecera.
- Se probó con una carpeta simulada, con 805 pantallazos y 3 sin pantallazo:
  - 808 con el GI;
  - 805 con fecha y PLATAFORMA, y las 3 como SIN EVIDENCIA, de primeras en el
    control;
  - un pantallazo de 2025 de otro paquete no se usó;
  - la carpeta de otro GI no se tocó;
  - PDF de 806 hojas, con carátula.

  El bot y `evidencias_a_pdf.py` son los mismos de `motor-glosas`, los que
  tiene el PC.
- Se entregó `GI-33-5701-2026 COOSALUD 09-11-2026.zip`, con ese Excel y el
  LEEME con el comando.
- Yesid avisó que terminaron las 4 ventanas. El zip no llegó al PC: dos
  veces salió «NO ESTA EL ZIP EN DESCARGAS».
  - Para no depender de la descarga, se le dio un bloque de PowerShell que
    escribe un script en `%TEMP%` y arma el mismo Excel en el PC, con lo que
    ya está en `CONSOLIDADOS COOSALUD 09-11-2026`. Usa la planilla del 11-11,
    el SEGUIMIENTO de DGH que vino con el MASIVO del 10-11, los CONSOLIDADOS y
    las listas. Después corre el bot del GI.
  - Si falta alguno de esos archivos, menos la planilla, la columna queda
    vacía y lo avisa.
  - Se comprobó aquí, como lo escribe PowerShell en Windows: sale igual al
    del zip, 0 celdas distintas en las 808 filas. Con solo la planilla, el
    bot también arma la carpeta.
  - El script está en `gi_5701_pc/`, en la carpeta de trabajo de la sesión.
- **Resultado en el PC (11-11, noche).**
  - El Excel salió con 808 facturas y 36.732 glosas, sin ningún «OJO, no
    esta»: el PC tenía todos los archivos.
  - El bot del GI le puso el GI-33-5701-2026 a las 808. Quedaron 806 con
    evidencia, con fecha y PLATAFORMA, y 2 SIN EVIDENCIA.
  - En `D:\USUARIO CARTERA\Documents\GI-33-5701-2026\` hay 806 pantallazos
    en SOPORTES y el PDF, «OK: 806 paginas». Ninguna factura quedó marcada
    para revisar.
  - Recorrió `D:\USUARIO CARTERA\Documents` y las dos carpetas de los robots
    en el repo: 2.836 facturas de COOSALUD con pantallazo y 1.300 del
    Dispensario.
- Ojo con un caso que el bot no avisa. Toma el primer pantallazo desde la
  fecha de la glosa. Si una factura de este paquete se hubiera cerrado
  también en un paquete anterior, después de esa fecha, el bot tomaría ese
  pantallazo viejo. Se comprobó con un caso armado a propósito. Por eso se le
  dio un segundo bloque, que lee el control y:
  - cuenta los pantallazos por fecha;
  - señala los de antes del 09-11;
  - corre `tools/buscar_gi_facturas.py` con las SIN EVIDENCIA.

- **Revisión del control en el PC.**
  - Los 806 pantallazos son del 11-11. Ninguno es de antes del 09-11, ni de
    otras fechas, ni tiene observación.
  - O sea que la ronda del 09-11 no se corrió en VCO: todo el paquete se
    contestó el 11-11, con la planilla nueva.
  - **HUS559276: SIN RASTRO.** No tiene pantallazo ni aparece en ningún
    reporte. Era el piloto del 09-11, y no quedó en ninguna lista del 11-11,
    porque el piloto de ese día fue la HUS567341.
    - Error de la entrega del 11-11, que dio por hecho que el piloto del
      09-11 ya se había corrido.
    - Tiene 2 glosas por $297.510, las dos con RE9502, y venció el 10-11.
    - Se le dio el comando para correrla sola (CO-15).
  - **HUS570220: ERROR en la LISTA 3.** El bot dijo «El dropdown no ofrece el
    código RE9502».
    - Es 1 glosa TA2901, de $41.500, que vence el 11-11.
    - Es como la HUS555848 del 15-09 (P-09): no se escoge otro código. Se
      corre sola con `--log`, para ver qué códigos ofrece el portal, y decide
      Yesid.
- **Lección:** cuando se cambia de planilla, el piloto viejo va en las listas
  nuevas si no consta que se corrió. Lo que lo prueba es el reporte o el
  pantallazo.

#### PENDIENTE

- HUS559276: que Yesid la corra sola en VCO y suba la salida.
- HUS570220: correrla sola con `--log` y ver los códigos que ofrece el
  portal. Con eso Yesid decide qué código lleva (P-09). Vence el 11-11.
- Cuando cierren las dos, volver a correr el bot del GI-33-5701-2026, para
  que entren a SOPORTES y al PDF. Debe dar 808 con evidencia.
- La copia en Z: (P-12): falta la ruta del mes.
- **P-172:** si la cuenta hasta la recepción vale para los paquetes siguientes,
  y qué se hace con el MASIVO del LOTE 03.

#### LO QUE SIGUE

- Si el Ing. devuelve errores del MASIVO: el archivo de errores, y el lote
  COMPLETO otra vez. Si hay que cambiar la FECHA DE CARGUE, se rehace
  completo.

#### CHANGELOG

- `tools/consolidar_coosalud.py`: el aviso de CALIDAD a tiempo dice que es de
  la planilla de VCO y que en el OBJECIONES sí van.
- `tools/sacar_de_bd_radicacion.py`, nuevo en el repositorio:
  - lee `--lista` (TXT) en vez de las facturas escritas en el código;
  - no toma «Valor Factura», «Fecha Factura» ni «Total Factura» como número;
  - marca FACTURA_EN_SU_COLUMNA en cada renglón y dice cuáles no aparecen.
- `tests/test_tools/test_sacar_de_bd_radicacion.py`: 5 pruebas.
  - La trampa de la HUS520200, con un renglón de $520.200.
  - Las series viejas «EHUS…» y «HUSE…», que el script tomaba como si fueran
    la factura. Se corrigió después de la corrida real del 09-11: con el
    script anterior fallan 2 pruebas.
- `tools/README_consolidar_coosalud.md` y `docs/CONTEXTO_COOSALUD.md`: cómo se
  saca la radicación de la BD y la decisión «Fecha de cada glosa».
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - CO-29: lo que dijo el 09-11 de la calidad en el OBJECIONES y en el MASIVO;
  - P-10: el primer punto, respondido;
  - CO-04: la ruta de la BD de octubre y la decisión «Fecha de cada glosa»;
  - P-172: respondida en lo principal;
  - G-27: lo que dijo el 09-11 de entregar todo completo.
- `tools/_cruce_dgh.py`: `con_codigo_slnserpro()`, que le pone el nombre
  SLNSERPRO_SERVICIO a la columna del código, venga con el nombre que venga.
  La usan `filtrar_base_dgh.py`, `consolidar_coosalud.cargar_base_dgh()` y
  `verificar_objeciones_dgh.indice_desde_base()`.
- `tests/test_tools/test_base_dgh_con_servicios_dgh.py`: 4 pruebas con el
  encabezado real. Con el código anterior fallan las 4.
