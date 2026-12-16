### Glosas aceptadas de NOVIEMBRE 2026 por ítem: hoja «FORMATO» (16-12)

**Qué pidió Yesid:** con «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_NOV_2026.xlsx»
y la «CIRCULARIZACIÓN DE GLOSAS 2026» nueva: «necesito que me ayudes a hacer el
trabajo con este archivo excel». Es el trabajo de cada mes.

**Qué traía el archivo (comprobado):**
- Una sola hoja, «FORMATO», visible y activa. Tiene el mismo diseño por ítem de
  la «FORMATO (2)» de octubre: la V es el servicio, la X la respuesta, la Y la
  observación de la nota y la Z el número de la nota.
- 498 filas (8 a 505) y el total en la Q506 (`=SUM(Q8:Q505)`), que se conservó.
  Valor de las notas: **$112.097.383**. La Q viene como valor, no como fórmula, y
  en todas las filas es igual a O − P.
- **37 filas de actas**, todas con la respuesta vacía y una fila por factura:
  - 918: 22 filas, del Dispensario;
  - 922: 5, de FIDEICOMISOS PPL;
  - 924: 4, de COMPENSAR;
  - 896: 4, de COMFAORIENTE;
  - 920: 1, del Hospital Naval;
  - 921: 1, de POSITIVA.
- **461 filas de trámites** (103 notas), con la respuesta ya puesta. 101 son del
  ADRES.
- La circularización nueva trae 17 actas más que la del 25-11. Entre ellas está
  **la 896, que faltaba en octubre**. La 914 sigue sin aparecer, pero no está en
  este mes.

**Lo que se hizo y se entregó:**
- «GFI-CAR-FO-18_FORMATO_GLOSAS_ACEPTADAS_POR_NOTAS_CREDITO_NOV_2026 - DILIGENCIADO.xlsx»:
  - las 37 actas quedaron con respuesta, gestor (BA) y novedad (BB);
  - los gestores son Iván Arciniegas, Johan Acuña, Edwin David Vargas Sogamoso y
    Karen Lorena Ortiz;
  - solo cambiaron la X de las actas, la X451, la BA y la BB, comprobado celda
    por celda contra el original.
- **Un trámite corregido**, en naranja y explicado en la BB. Es la fila 451,
  HUS0000585944: la respuesta decía $88.110, y la nota 278116 y el valor de la
  fila dicen $888.110.
- «GFI-CAR-FO-18 NOV 2026 - REVISAR.xlsx», con tres hojas:
  - REVISAR, con 11 puntos;
  - ACTAS, que compara cada acta con la circularización;
  - TRÁMITES, con el resultado de cada una de las 103 notas.

**Qué se revisó y qué salió:**
- **Actas 918, 920, 921 y 922: cuadran completas.** Cada factura con valor
  aceptado en la circularización tiene su nota en este formato, por el mismo
  valor.
- **Acta 924:**
  - en HUS0000470191, el acta acepta la glosa total por $873.193 y la nota
    278121 acreditó $873.139. Faltan $54: las dos últimas cifras quedaron al
    revés;
  - el formato y las notas dicen que el acta es del 26/11 y la circularización
    dice 27/11;
  - las filas 496 a 498 traen #N/A en M, N, T, U y W. Esos datos salen de DGH; la
    circularización dice FA2702.
- **Acta 896:**
  - la circularización la registra el 01/12/2026, después de sus propias notas
    (30/10 y 26/11), que dicen 01/10/2026. La fecha mal puesta es la de la
    circularización;
  - de sus 11 facturas, 3 tienen nota en octubre y 4 en noviembre. Las otras 4
    no aparecen en ninguno de los dos formatos: HUS0000411631, HUS0000519831,
    HUS0000535043 y HUS0000541154, por $8.774.572.
- **Acta 918, fila 504:** el texto del acta tiene $1 de más en tres renglones,
  por redondeo. La nota cuadra con los valores.
- **Trámites:** 98 de las 103 notas cuadran en número y fecha del trámite,
  valor y servicio. Las otras 5:
  - una es la corregida (fila 451);
  - tres son para confirmar (filas 19, 51 y 152);
  - una es solo un aviso: en la fila 113, el error de fecha está en el texto de
    la nota, no en el formato.
- No hay notas ni facturas repetidas con el formato de octubre.

#### PENDIENTE
- **Fila 19, HUS0000465872, trámite 197467:** la nota 277311 acreditó $3.000
  por portátiles, pero la respuesta dice «SE SUBSANA». O falta el texto de una
  aceptación parcial por MVC, o la nota acreditó $3.000 de más.
- **Fila 51, HUS0000462496, trámite 197444:** la nota 277294 acreditó $1.600
  por la cuchilla No. 15, pero la respuesta dice «SE OBJETA, NO SE ACEPTA LA
  GLOSA 4010». La observación de la nota solo acepta la No. 20.
- **Fila 152, HUS0000571906, trámite 196177:** el texto dice $39.900 y la nota
  acreditó $39.000. Si lo aceptado era $39.900, faltan $900.
- **Acta 924:** decidir qué se hace con los $54 de HUS0000470191. Confirmar la
  fecha (26/11 o 27/11) y llenar desde DGH las columnas con #N/A de las filas
  496 a 498.
- **Acta 896:** corregir la fecha en la circularización a 01/10/2026. Confirmar
  si las 4 facturas sin nota ya la tienen de otro mes.
- Siguen abiertos los pendientes de octubre, septiembre, agosto y julio, y las
  ofertas del informe del 04-12, entre ellas pasar la revisión por ítem de los
  trámites a la herramienta.

#### LO QUE SIGUE
- Que Yesid o el área confirmen los puntos de arriba. Con eso se cierran en el
  formato, que se entrega otra vez completo.
- La revisión de trámites por ítem se hizo otra vez con un guion aparte. Si
  Yesid lo pide, se pasa a la herramienta con sus pruebas. Este mes encontró
  dos defectos que la herramienta no ve:
  - respuestas negativas («SE SUBSANA», «NO SE ACEPTA») en filas que la nota
    acredita;
  - cifras mal digitadas en el texto.

#### CHANGELOG
- Sin cambios de código. La herramienta
  (`tools/completar_tramite_glosas_aceptadas.py`) se corrió tal cual sobre la
  hoja «FORMATO». La revisión de trámites y el armado de los entregables se
  hicieron con guiones del chat, que no se versionan.
