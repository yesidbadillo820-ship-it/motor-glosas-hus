### Cruce de 58 facturas COOSALUD que no están en DGH (15-10)

Yesid mandó `CRUCE.xlsx`, con 58 facturas que están en VCO y no en DGH. Pidió
revisarlas y volver a generar el OBJECIONES y el archivo para el Ing. Nelson.
Suman $95.492.149 glosados, igual que el CRUCE. Se le entregó
`REVISION CRUCE 58 FACTURAS NO SUBIDAS A DGH 15-10-2026.xlsx`, factura por
factura, con el motivo y lo que hace falta:

| Grupo | Facturas | Glosado | Qué hace falta |
|---|---|---|---|
| 1. Sin base de DGH (paquete 09-10, LOTE 03) | 12 | $76.680.863 | Que suba `BASE_DGH_12_FACTURAS.xlsx`. La HUS356346 hay que bajarla de DGH por su número |
| 2. Saldo $0 en DGH (paquete 09-10) | 8 | $8.870.835 | Mirarlas en DGH: en la base, todos sus renglones tienen SALDO_FACT = 0, y DGH no recibe objeción así |
| 3. DGH no deja seleccionar los servicios (paquete 22-09) | 9 | $2.508.829 | Hacerlas a mano en la pantalla de DGH (DGH-14) |
| 4. Glosa nueva, sin paquete (radicado del 18-09) | 3 | $7.431.622 | El ZIP de VCO de la HUS357770, la HUS364022 y la HUS364044 |
| 5. Sin glosa | 26 | $0 | Nada que subir |

El archivo para el Ing. (MASIVO de trámites) de estas facturas no se puede
armar todavía. Necesita el `ListadoConceptos.Oid`, y ese número lo pone DGH
cuando recibe las OBJECIONES. Ninguna de las 58 está en la recepción de DGH
(CO-26: los Oid nunca se inventan).

**LOTE 03 entregado (15-10).** Yesid subió
`BASE_DGH_FACTURAS_12_SIN_BASE_DGH.xlsx`: 11 de las 12, sacadas del export de
DGH del 13-08-2026. Con eso se armó el `OBJECIONES COOSALUD 09-10-2026 LOTE
03.xlsx`, con el consolidado solo para esas facturas:
- 11 facturas, 490 renglones y $50.360.041. Cada factura cuadra al peso con el
  glosado del CRUCE.
- Fecha 15/10/2026.
- 3 REUBICADOS de paracetamol para confirmar.
- La HUS356346 quedó por fuera (52 servicios): no está en ninguna base.
- El verificador dio VERDE, revisado contra la base, el modelo y los errores
  del 09-10.

#### PENDIENTE

- Grupo 1: que Yesid suba el LOTE 03 a DGH. Después, el export de SEGUIMIENTO
  y la hoja GLOSAS_Y_DEVOLUCIONES que traiga estas facturas, para armar su
  MASIVO.
- La HUS356346: hay que bajarla de DGH por su número.
- Grupo 2: que Yesid confirme en DGH el saldo de las 8.
- Grupo 3: las 9 a mano en DGH.
- Grupo 4: el ZIP de VCO de las 3.

#### LO QUE SIGUE

- Armar el OBJECIONES LOTE 03 en cuanto llegue la base.
