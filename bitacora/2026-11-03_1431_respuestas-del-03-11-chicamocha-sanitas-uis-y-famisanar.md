### Las carpetas de respuesta del 03-11: los cinco consecutivos listos para enviar, con su trámite de DGH (03-11, noche)

**Lo que pidió Yesid.** Armar las carpetas de respuesta, con la entidad, sus
soportes y su GI, y buscar en recepción cómo llegó cada glosa. Dio los
consecutivos, que se usaron tal cual (G-19):

| Consecutivo | Entidad | Facturas | Valor |
|---|---|---|---|
| GR-33-2275-2026 | SANITAS, ratificada | HUS0000552338 (vence 03-11) y HUS0000554623 | $450.900 |
| GR-33-2276-2026 | UIS, ratificada | HUS0000550157 | $207.300 |
| GI-33-5663-2026 | CLINICA CHICAMOCHA, inicial | 30 facturas | $93.622.499,98 |
| GI-33-5664-2026 | SANITAS contributivo, inicial | HUS0000557819 (vence 03-11) | $6.710.046 |
| GI-33-5665-2026 | FAMISANAR, inicial | HUS0000557569 (vence 03-11), 566599, 566602 y 569053 | $3.854.380 |

Mandó cuatro archivos: la ratificada de SANITAS (`SANITAS_7.58.xlsx`), dos
ejemplos de cómo llegan las glosas (`SANITAS_9.27_OK.zip` y
`FAMISANAR_8.10-.zip`) y el reporte de DGH de Chicamocha
(`CRRPSeguimientoTramiteObjecion.pdf`, 62 páginas). Lo que dijo de las
carpetas quedó en OT-10.

**Lo que se entregó** (en el chat, no en el repositorio: trae datos de
pacientes): `RESPUESTAS GLOSAS 03-11-2026.zip`, con la forma de `RESPUESTA
GLOSAS (GI-GR-DEV)`.
- **GI-33-5663-2026 (Chicamocha), listo.**
  - El reporte de 62 páginas se partió en 30 PDF, uno por factura. En las
    páginas compartidas se borró de verdad lo de la factura vecina.
  - Comprobado: las 30 objeciones (196756 a 196785) y los valores son los de la
    tabla de Yesid. Son 376 conceptos por $93.622.499,98, con RE9901, aceptado
    $0 y todo «Confirmado». Es lo mismo que el MASIVO del 28-10, así que el
    pendiente de la HUS0000461740 se cerró: entró, con fecha de documento
    28-10.
  - Lleva el GI en Word con el membrete, su PDF y `SOPORTES.zip`.
- **GR-33-2275-2026 (SANITAS) y GR-33-2276-2026 (UIS), en borrador.**
  - Cada uno lleva su GR y un Excel «RESPUESTAS PARA DGH» con 17 conceptos:
    el Oid, RE9901, aceptado 0 y el texto.
  - Los textos mantienen la no aceptación de la inicial y no afirman contrato
    ni tarifa, porque el motor no tiene el de SANITAS ni el de UIS. Piden el
    levantamiento o la conciliación y siguen MG-02, MG-06, MG-07 y MG-17.
  - SANITAS, HUS0000552338: se usa que la misma entidad aceptó glosas de tarifa
    en la HUS554623 («se realizará el pago de acuerdo con la diferencia en la
    tarifa»).
  - SANITAS, HUS0000554623: se acepta la revisión conjunta que ella misma
    propone.
  - UIS: se dice que la causal SO4201 (falta lista de precios) no corresponde a
    lo que la entidad discute, que es la tarifa SOAT UVB.
- **GI-33-5664-2026 y GI-33-5665-2026:** carpetas vacías, esperando el detalle.
- `CORREOS PARA ENVIAR 03-11-2026.txt` y el LEEME.
- **El comando `traer_glosas_03112026.py`**, de solo lectura de Z:, en 4
  pasos:
  1. el detalle de DGH de las 8 objeciones (hojas I y R del 26-10 y del 03-11);
  2. las respuestas iniciales de SANITAS y el `900006037.xls` de la GR-19-2236;
  3. el correo al que se le ha contestado a Chicamocha;
  4. la búsqueda en recepción, mirando el contenido de Excel, ZIP, TXT y
     correos de septiembre a noviembre, y en los demás meses solo los nombres.

  Deja `TRABAJO GLOSAS 03-11-2026.zip`. Se probó con carpetas de ensayo.

**Lo que no cuadra y se le dijo:**
- **HUS0000554623.**
  - En `SANITAS_7.58.xlsx`, SANITAS acepta los 11 renglones de tarifa y deja
    «no acordado» 3 eritrosedimentaciones y la inserción de catéter yugular
    AU5801: $278.300.
  - En DGH, la ratificada de esa factura (objeción 196671) quedó por $295.800,
    en 3 PCR (CL0801).
  - Pueden ser dos archivos de SANITAS, y el de $278.300 no estaría registrado
    en DGH.
- **El renglón «TOTALES TRAMITE» del reporte de DGH** muestra el valor de un
  solo concepto, no el total. En la HUS0000461709 dice $208.728, y lo objetado
  suma $1.669.824.
- **Chicamocha** vencía el 21-10, según la entrega.
- **El formato viejo del GI** trae «se dará por levantada la objeción» y cita
  la Res. 3047 de 2008, que está derogada. En los documentos nuevos no va.

**Segunda vuelta (03-11, tarde): con lo que trajo el comando.** Yesid subió
`TRABAJO GLOSAS 03-11-2026.zip`. El comando corrió en 141 segundos y revisó
85.381 archivos de recepción.
- **Detalle de DGH:** las 8 objeciones salieron con sus 34 columnas y su Oid.
  Los conceptos y los valores son los de las entregas.
- **Chicamocha:** se le responde a `serviciosadscritos@clinicachicamocha.com`,
  desde `radicadevoluciones@sinacsc.com`, según las GI-19-5314 y GI-22-5049.
- **Se redactaron los 116 conceptos.** Todos van con RE9901 y aceptado 0, y en
  cada uno queda lo que el auditor debe verificar.
  - **HUS0000557819 (SANITAS):** SO3601, toda la factura, porque falta la
    superación del tope SOAT. Se respondió con la regla que el motor ya tenía:
    Decreto 780 de 2016 (SOAT, después ADRES, después EPS), y el hospital aporta
    la factura al SOAT y el certificado de agotamiento. Las objeciones
    adicionales (oxígeno, terapias, órtesis, férula y otras) se contestan una
    por una.
  - **FAMISANAR (39 conceptos):** las tarifas propias del hospital se comprobaron
    con `app/data/tarifas_propias_hus.json.gz`. La colonoscopia no cuadra: se
    facturó en $2.199.800 y la tarifa propia es $1.760.000.
  - **UIS:** reconoce exactamente el SOAT UVB 2026 pleno. Se comprobó con
    `soat_uvb_2026.json.gz` (Circular 047 de 2025, UVB $12.110). Si no hay
    contrato, UIS tiene fundamento, y eso lo decide Yesid.
- **Se armaron:**
  - los 3 MASIVO para el Ing. (SANITAS 66 conceptos, UIS 11 y FAMISANAR 39),
    con `escribir` y `comprobar` de `tools/masivo_tramites_dgh.py`, que
    salieron OK, y el correo para el Ing. (CO-30);
  - los archivos de SANITAS con la respuesta:
    - la inicial, con 70 renglones;
    - la ratificada de la HUS552338, con las columnas ACEPTO, NO ACPETO y
      OBSERVACION;
    - la ratificada del 29-10 de la HUS554623;
  - los GI-33-5664 y GI-33-5665, el GR-33-2276 con la referencia a la carta
    7388 de UIS, los correos y el LEEME en versión 2.
- **Lo que no cuadra:**
  - la carta 7388 de UIS suma $219.700, y en DGH quedó por $207.300: falta la
    LDL (903817, $12.500) y los triglicéridos quedaron en $7.200, cuando UIS dice
    $7.100;
  - la ratificada de SANITAS del 29-10 de la HUS554623 ($278.300) no está en
    DGH;
  - la del 23-10, que sí está en DGH (3 PCR), no apareció como archivo en
    recepción.

**UIS, decidido por Yesid (03-11):** «la de UIS no se acepta nada». La
GR-33-2276-2026 queda con RE9901 y aceptado $0, como estaba redactada. Solo
cambió la nota del Excel y el LEEME, que quedó en versión 3. El ZIP se volvió
a mandar como `RESPUESTAS GLOSAS 03-11-2026 v3.zip`. La versión 2 no se había
alcanzado a descargar: en el PC se había descomprimido la primera, con
3.226 y 4.947 bytes, que no son los de la versión 2.

**Tercera vuelta (03-11, noche): las carpetas finales, con lo que Yesid ya
cargó en DGH.** Yesid cargó él mismo las respuestas en DGH (elaboró y confirmó
BPY) y subió los trámites impresos: los de SANITAS, uno por factura, y los
reportes de FAMISANAR y de Chicamocha. Pidió: «ayudame ahora si a organizar las
carpetas bien». Se entregó `RESPUESTAS GLOSAS 03-11-2026 v4.zip`, con 58
archivos.
- **Comprobado en los PDF.** Los 37 trámites están «Confirmado», con RE9901 y
  aceptado $0, y traen los mismos conceptos y valores de la glosa, al peso:
  - Chicamocha: 30 facturas, 376 conceptos, $93.622.499,98. El reporte que
    volvió a subir es el mismo archivo de la vez pasada.
  - SANITAS: trámites 196103 (HUS557819, 60 conceptos), 196104 (HUS552338) y
    196105 (HUS554623, la ratificada del 23-10 con 3 PCR).
  - FAMISANAR: trámites 196099 a 196102. El reporte de 39 páginas se partió por
    factura. Traía también la HUS0000566819 (otra objeción, en estado
    «Registrado», 355 conceptos por $33.327.644), que no es de este lote y quedó
    por fuera.
- **Lo que cargó Yesid.** En FAMISANAR cargó los textos que se le prepararon.
  En SANITAS usó otros:
  - en las dos ratificadas, el texto estándar de ratificada: mantiene la
    respuesta de la inicial y pide la conciliación;
  - en la HUS557819, un solo texto para los 60 conceptos: el del SOAT.
- **Cómo quedaron las carpetas.** Se hizo como en Z:.
  - El trámite va en SOPORTES con el nombre corto de la factura
    (`HUS552338.pdf`), como en las GI-19-5558 y GI-19-5580 de octubre.
  - Los dos `900006037.xlsx` de SANITAS se rehicieron con el texto que quedó en
    DGH.
  - El GI-33-5664 ya no habla de «objeciones adicionales» y dice «aportará».
  - En tres oficios el «Atentamente» quedaba en una hoja y la firma en la otra.
    Ya van juntos.
  - Los Word, lo pendiente y la versión de la HUS557819 renglón por renglón
    quedaron en «TRABAJO (no va a Z)».
  - Se retiraron los MASIVO de SANITAS y FAMISANAR, el correo del Ing. y los
    Excel «RESPUESTAS PARA DGH» de lo ya cargado: mandarlos cargaría todo dos
    veces.
- **Lo que no cuadra y se le dijo:**
  - en 24 renglones de la HUS557819 ($2.472.640) SANITAS objetó también
    pertinencia o valor, y en DGH solo se contestó lo del SOAT;
  - no llegó el trámite de UIS.
- **UIS, el mismo día.** Yesid subió después el trámite: 196106, «Confirmado»,
  RE9901, aceptado $0. Son los mismos 11 conceptos por $207.300, con el texto
  estándar de ratificada de SANITAS. Quedó en SOPORTES como `HUS550157.pdf`.
  Como ya está cargado, se retiraron el MASIVO de UIS y su correo para el Ing.
  Se entregó `RESPUESTAS GLOSAS 03-11-2026 v5.zip`, con 57 archivos: los cinco
  consecutivos quedan listos para enviar.
- **Los correos, para enviar ya.** Yesid pidió: «SACAME EL ARCHIVO Y DAME LOS
  CORREOS PARA ENVIAR Y A QUE CORREOS ENVIARLOS». Antes de dárselos se revisaron
  contra los comprobantes reales:
  - el de Chicamocha estaba mal armado. Se corrigió con el de la GI-19-5314
    (21-08): asunto «NOTIFICACION RESPUESTA GLOSA INICIAL CLINICA CHICAMOCHA
    GI-…» y texto «Cordial saludo, Señores CLINICA CHICAMOCHA, De acuerdo al
    asunto me permito remitir…»;
  - FAMISANAR va con el GI y SOPORTES.zip, sin Excel, como la GI-19-5615 y la
    GI-30-5637 de octubre.
  - Ningún oficio sale con algo entre corchetes. El GI-33-5664 ya no nombra en
    los anexos el papel del SOAT, que todavía no está (DGH dice «aportará»).

#### PENDIENTE
- HUS557819 (SANITAS): conseguir la factura al SOAT y el certificado de
  agotamiento. Sin eso, la respuesta no se sostiene. Yesid decide si contesta
  también las objeciones adicionales de los 24 renglones; si lo hace, el mismo
  texto va en DGH.
- UIS: la LDL ($12.500) sigue sin registrar en DGH. Cuando recepción la
  registre, se carga con el Excel de «TRABAJO (no va a Z)». Los triglicéridos
  quedaron en $7.200, y UIS dice $7.100.
- HUS554623: que recepción registre en DGH la ratificada del 29-10 ($278.300).
  Después se carga y se le da su GR. Su archivo de SANITAS lleva textos propios:
  si en DGH se carga el estándar, hay que igualarlo.
- Después de enviar, guardar el PDF de cada correo en su carpeta y subirlo a
  DGH como evidencia (OT-10).

#### LO QUE SIGUE
- Enviar los cinco correos. Después, guardar la evidencia de cada uno y subirla
  a DGH.
- Si partir el reporte de DGH por factura se vuelve a pedir, proponerle a Yesid
  volverlo un bot con su prueba (`tools/partir_tramites_dgh.py`). Hoy el script
  vive solo en el chat.
