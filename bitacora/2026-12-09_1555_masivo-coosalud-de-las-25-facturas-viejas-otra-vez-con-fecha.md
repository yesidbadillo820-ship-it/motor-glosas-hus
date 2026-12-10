### COOSALUD: el MASIVO de las 25 facturas viejas, otra vez, con la fecha de hoy (09-12)

**09-12-2026.** Yesid mandó 25 facturas: «tengo estas facturas porque estan sin
registrar en DGH algunas de estas ya se las habiamos enviado al ING, busca lo que
tengas y si algo armamos un archivo para que el ing las suba, hazlo lo mas rapido
que puedas».

- **Son las mismas 25 del 19-11, sin una de más ni de menos.** Ese día se armó
  `MASIVO COOSALUD 19112026.xlsx`, en VERDE: 90 ítems, todos con RE9502, valor
  aceptado 0 y $7.448.708. Ver `bitacora/2026-11-19_1043_masivo-coosalud-de-25-…`.
- Según esa nota, algunas ya habían ido antes al Ing.:
  - la HUS385734 y la HUS388436 iban en el MASIVO del 22-09;
  - de la HUS347898 y la HUS355572 se cargaron a mano en DGH las objeciones
    del 24-09.
  Coincide con lo que dice Yesid.
- **Lo que se entregó.** Un bloque de PowerShell que se corre con la sesión
  normal y no necesita el export de DGH:
  - busca el MASIVO del 19-11 en
    `D:\USUARIO CARTERA\Documents\MASIVO COOSALUD 25 FACTURAS 19-11-2026`. Si no
    está ahí (se ha venido reorganizando Documentos), lo busca en
    `D:\USUARIO CARTERA` y avisa cada 5.000 carpetas que sigue buscando. Si
    encuentra dos copias distintas, no escoge ninguna;
  - antes de tocar nada, revisa que sean las 25, sin Oid repetidos, todo con
    RE9502 y valor aceptado 0;
  - deja al lado `MASIVO COOSALUD 09122026.xlsx`, que solo cambia la FECHA DE
    CARGUE a 09/12/2026 (G-01). Lo compara celda por celda con el del 19-11, y
    debe dar 0 diferencias fuera de la fecha;
  - deja el correo de CO-30, `CORREO PARA EL ING. NELSON 09-12-2026.txt`, con el
    mismo texto que arma el motor.
- *Lo propuso Claude:* no se volvió a correr el bot del MASIVO. Habría pedido el
  export de DGH y los archivos de VCO del 22-09, y el bot solo pone la fecha en
  esa columna. Con la misma copia, todo lo demás queda igual al que ya se revisó
  el 19-11.
- **Cómo se probó.** Con un MASIVO de ensayo de 25 facturas y 90 ítems:
  - lo encontró por búsqueda dentro de una carpeta `_AGRUPADO`;
  - salió en VERDE, con 0 celdas distintas, el mismo encabezado, la misma hoja y
    los decimales iguales;
  - al correrlo otra vez dio lo mismo;
  - con un archivo que no era el de las 25, no armó nada y dijo por qué.

**Lo que dio en el PC (09-12).** Yesid corrió el bloque y dio **VERDE**.
- El MASIVO del 19-11 ya no estaba en `Documents\MASIVO COOSALUD 25 FACTURAS
  19-11-2026`. La búsqueda recorrió más de 65.000 carpetas de
  `D:\USUARIO CARTERA` y lo encontró en
  `D:\USUARIO CARTERA\Documents\_AGRUPADO\02_COOSALUD\MASIVO COOSALUD 25 FACTURAS
  19-11-2026\`. Había una sola copia.
- Ahí quedaron:
  - `MASIVO COOSALUD 09122026.xlsx`: 25 facturas y 90 ítems, todos con RE9502,
    valor aceptado 0, $7.448.707,70 y fecha de cargue 09/12/2026. Comparado
    con el del 19-11, tiene 0 celdas distintas fuera de la fecha;
  - `CORREO PARA EL ING. NELSON 09-12-2026.txt`.
- **Ojo con las rutas.** Documentos se reorganizó en `_AGRUPADO`, y lo de
  COOSALUD está en `_AGRUPADO\02_COOSALUD`. Los bloques del informe del 04-12
  usan las rutas viejas:
  - el del GI-33-5595-2026 (`GI-33-5595-2026`, `CIERRES VCO 09-10-2026`);
  - los comandos de la HUS559276 y la HUS570220 (`CONSOLIDADOS COOSALUD
    09-11-2026`, `CIERRES VCO 09-11-2026`).

  Si esas carpetas también se movieron, esos bloques dicen que no ven la
  carpeta y no hacen nada. Hay que darles la ruta nueva.

**El Ing. no las puede cargar por plano (respuesta del 09-12, 18:43).** Nelson
Sanguino: «las facturas enviadas no es posible cargarlas por plano ya que
presentan con el mismo no de Glosa (Anulada y Confirmada) estas se deben cargar
manualmente a DGH». Ya se sabía desde el 30-09: el 193050 está anulado para la
HUS385734 y sigue vigente para la HUS388436.

**10-12-2026.** Yesid: «hagame un excel con la respuesta misma que se subio al
portal y dejar como nota que esas facturas se subieron al portal colocndo la
fecha en que se subieron el septiembre nueve creo».
- Se le dio un bloque que solo lee y deja, al lado del MASIVO,
  `25 FACTURAS COOSALUD - PARA CARGAR A MANO EN DGH 10-12-2026.xlsx`.
  - Lleva un renglón por cada uno de los 90 conceptos de DGH: factura,
    consecutivo, concepto, servicio, valor y Oid, y el código y el texto que
    se subieron a VCO. Esos salen de la planilla de respuestas del 22-09
    (COD RESPUESTA GLOSA y OBSERVACION RTA GLOSA) y se amarran por factura y
    código de glosa; si hay varias, por el texto de la glosa y el valor.
  - Trae el valor aceptado en 0 y la fecha en que se subió a VCO, que es la
    del pantallazo de cierre de cada factura.
  - En la columna NOTA va «Esta factura se respondio en el portal VCO de
    COOSALUD el …». En TEXTO PARA DGH van la nota y la respuesta juntas, por
    si se digita así.
  - Lo que no encuentra lo deja en blanco y marcado en REVISAR. No escoge un
    texto de otra glosa.
- **La fecha.** Él cree que fue el 9 de septiembre. Según la nota del 19-11,
  las 25 se cerraron en VCO el 22-09-2026 (pantallazos en
  `COOSALUD 22-09-2026\EVIDENCIA`). El bloque pone la fecha de cada
  pantallazo, y se le dijo en una línea.
- **El código.** En DGH va el código que se subió a VCO, como él pidió. Si
  fue RE9901, no es el RE9502 de extemporánea que llevaba el MASIVO (CO-04).
  Se le avisó en una línea.
- Se probó con datos armados: 90 conceptos, una planilla del 22-09 y
  pantallazos. Una glosa sin par en VCO y una factura sin pantallazo salieron
  en REVISAR, sin inventar nada.

**Lo que dio en el PC (10-12).** Dio **VERDE**, sin nada por revisar.
- El Excel quedó en `D:\USUARIO CARTERA\Documents\_AGRUPADO\02_COOSALUD\MASIVO
  COOSALUD 25 FACTURAS 19-11-2026\25 FACTURAS COOSALUD - PARA CARGAR A MANO EN DGH
  10-12-2026.xlsx`.
- Lleva 90 conceptos de 25 facturas, por $7.448.707,70.
- La respuesta salió de una sola planilla, `COOSALUD 22-09-2026\CARGUE MASIVO
  COOSALUD 22SEP\RESPUESTAS GLOSAS COOSALUD 22-09-2026.xlsx`. Trae 133 glosas
  de estas facturas, porque DGH junta en un concepto las glosas del mismo
  servicio.
- En VCO se subió RE9901 («Respuesta a glosa dentro de los términos
  establecidos por la Ley») en los 90. No es el RE9502 del MASIVO.
- Todas se subieron a VCO el **22/09/2026**, según el pantallazo de cierre de
  cada factura. No fue el 09-09.

**El texto como lo quiere Yesid (10-12).** Pegó un ejemplo: «pero quiero que
quede algo asi», con la respuesta de tarifas y debajo «NOTA:» y «RESPUESTA
RADICADA EN EL PORTAL VCO DE COOSALUD EL 22/09/2026.». Después subió al chat el
Excel del PC.
- Ahí mismo se rehízo la columna TEXTO PARA DGH en los 90 conceptos: la respuesta
  de VCO, y debajo esas dos líneas. La columna NOTA quedó con la segunda línea.
  Se le devolvió el Excel.
- Hay dos textos: 49 conceptos de autorización (AU0202) y 41 de tarifas (TA2901
  y TA0701).
- El de tarifas es su ejemplo, con dos diferencias:
  - VCO dice «E.S.E. HUS» y el ejemplo «ESE HUS». Se dejó como está en VCO;
  - al de VCO le faltaba el punto final y se le puso, como en el ejemplo.
- Quedó como decisión en el registro (CO-33).
- Aviso que se le dio: si al pegar en DGH salen comillas, se copia desde la
  barra de fórmulas. Es lo que hace Excel con una celda de varios renglones.

**«dejalo con ESE HUS sin puntos» (10-12).** En TEXTO PARA DGH, los 90 textos
empiezan ahora con «ESE HUS». Los 41 de tarifas quedaron iguales a su ejemplo,
letra por letra. Ese ejemplo deja con puntos el «E.S.E. HUS» de en medio («…
RESOLUCIÓN INTERNA DE LA E.S.E. HUS»), y así se dejó. La columna con lo que se
subió a VCO no se tocó. Se le devolvió el Excel y quedó en CO-33.

**«dejalo asi, el del medio tambien sin puntos» (10-12).** Se cambiaron los 41
«E.S.E. HUS» que quedaban en medio de los textos de tarifas. Ya no queda ningún
«E.S.E.» en el texto para DGH de los 90 conceptos. La columna de VCO sigue igual.
Se le devolvió el Excel.

#### PENDIENTE

- Que Yesid digite a mano en DGH los 90 conceptos con el Excel del 10-12, el
  último que se le devolvió: RE9901, valor aceptado 0, «ESE HUS» sin puntos y la
  nota de que se subieron a VCO el 22/09/2026.
- Si el Ing. dice que alguna ya tenía trámite, o DGH da error: el archivo o el
  pantallazo, y se rehace el MASIVO COMPLETO sin esas (DGH-01).

#### LO QUE SIGUE

- Con la confirmación del cargue, anotar las 25 como cerradas en DGH.

#### CHANGELOG

- Sin cambios de código. El script vive en el chat, porque lleva los números de
  las 25.
