### CLINICA CHICAMOCHA: el MASIVO de trámites para el Ing., con una sola respuesta (28-10)

**El pedido.** Yesid mandó `CLINICA_CHICAMOCHA.xlsx`, el export de SEGUIMIENTO
de DGH. Pidió el MASIVO de trámites para el Ing., «como los de coosalud», con:
- la fecha 02/10/2026;
- el código RE9901;
- la observación «ESE HUS NO ACEPTA GLOSA» y la causal.

**El export.** Trae las 34 columnas, con el `ListadoConceptos.Oid` en todos
los renglones:
- 376 conceptos de 30 facturas y 30 trámites, por $93.622.499,98;
- todos TA0801, «Confirmado» y Glosa_Inicial, con FechaObjecion 01/10/2026;
- ninguno anulado.

**Lo que se entregó** (en el chat, no en el repositorio):
- `MASIVO CLINICA CHICAMOCHA 02102026.xlsx`:
  - la misma hoja y el mismo encabezado que el de COOSALUD (CO-26);
  - FECHA DE CARGUE 02/10/2026, RE9901, valor aceptado 0, y en la
    OBSERVACION «ESE HUS NO ACEPTA GLOSA TA0801 - LOS CARGOS POR APOYO
    DIAGNÓSTICO…» en los 376;
  - comprobado contra el export: las 34 columnas iguales, los Oid en el mismo
    orden y la plata cuadrando al centavo.
- El correo para el Ing. Nelson (CO-30).

**Lo que no cuadraba y se dijo:**
- La fecha que pidió va en FECHA DE CARGUE. La FechaObjecion del export
  (01/10) no se toca, porque las 34 columnas van tal cual.
- La HUS0000461740 (14 conceptos) tiene el trámite con fecha de documento
  28/10/2026; las otras 29 lo tienen del 01/10. Una respuesta del 02/10 en un
  trámite documentado el 28/10 puede no pasar en DGH.

#### PENDIENTE
- Que Yesid confirme lo que propuso Claude en OT-09: la fecha en FECHA DE
  CARGUE y «el causal» como el código y el nombre del concepto.
- El resultado del cargue del Ing., sobre todo en la HUS0000461740.

#### LO QUE SIGUE
- Si el Ing. devuelve errores, se rehace el archivo COMPLETO (DGH-01) con
  `tools\masivo_tramites_dgh.py`.

#### CHANGELOG
- **`tools/masivo_tramites_dgh.py`** (nuevo): el MASIVO de trámites cuando todo
  el paquete lleva la misma respuesta (RE9901 o RE9502, valor aceptado 0).
  Hace lo mismo que el de COOSALUD: las anuladas no van, máximo 400 facturas
  por archivo y el correo para el Ing. Al terminar relee lo escrito.
- **`tests/test_tools/test_masivo_tramites_dgh.py`**: 11 pruebas con un export
  armado a propósito.
- **`docs/DECISIONES_DEL_AUDITOR.md`**: OT-09.
