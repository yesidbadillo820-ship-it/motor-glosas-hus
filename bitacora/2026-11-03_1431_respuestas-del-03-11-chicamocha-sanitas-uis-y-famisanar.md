### Las carpetas de respuesta del 03-11: Chicamocha lista, las ratificadas de SANITAS y UIS en borrador (03-11)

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

#### PENDIENTE
- Que Yesid corra el comando y suba `TRABAJO GLOSAS 03-11-2026.zip`. El
  `DETALLE_DGH_03112026.xlsx` se puede subir apenas diga «PASO 1 LISTO».
- Con el detalle:
  - las respuestas de la HUS0000557819 (60 conceptos) y de las 4 de FAMISANAR
    (39 conceptos);
  - los GI-33-5664 y GI-33-5665;
  - el MASIVO para el Ing. con todos los conceptos (CO-26), si Yesid prefiere
    que no los cargue a mano;
  - el archivo de SANITAS con la respuesta.
- El correo de glosas de Chicamocha. La ficha solo tiene el de radicación.
- Que Yesid revise los borradores de las ratificadas y decida si acepta algo.
  Si acepta, va RE9702 con el valor y se rehace el GR.
- Aclarar los $278.300 de la HUS0000554623.

#### LO QUE SIGUE
- Las respuestas de las iniciales que vencen hoy (HUS0000557819 y HUS0000557569)
  apenas llegue el detalle.
- Si partir el reporte de DGH por factura se vuelve a pedir, proponerle a Yesid
  volverlo un bot con su prueba (`tools/partir_tramites_dgh.py`). Hoy el script
  vive solo en el chat.
