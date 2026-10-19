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

**LOTE 04 entregado (19-10).** Yesid pidió «todo el trabajo completo» con
las 21 facturas que quedaban. Mandó `CRUCE_21_PARA_EL_CHAT.zip`:
- los archivos del portal VCO de 18 de las 21;
- la base de DGH de 20, sacada de `DGReport2025coosalud.xlsx`, el export del
  23-09.

Con eso salió `OBJECIONES COOSALUD 09-10-2026 LOTE 04.xlsx`:
- 9 facturas, 24 renglones y $2.508.829, fecha 19/10/2026. Son las del grupo
  3 y cuadran al peso con lo glosado en VCO.
- Las 9 son administrativas (TA y AU).
- La HUS350375 se objeta en $67.974, que es lo que vale la factura. VCO la
  glosó en $88.274; la diferencia es el copago.
- El verificador dio VERDE, revisado contra la base, el modelo y los errores
  del 09-10.

Estas 9 ya las rechazó DGH el 22-09 con «no se encontraron servicios
seleccionables». Si vuelve a salir ese error, se digitan a mano (DGH-14). Por
eso el REVISAR trae la hoja `GUIA_A_MANO_EN_DGH`, renglón por renglón.

Quedaron por fuera, cada una con lo que le falta en el LEEME:
- las 8 con saldo $0: en la base del 23-09 siguen en $0;
- la HUS356346: no está en ninguna base de DGH;
- la HUS357770, la HUS364022 y la HUS364044: falta su ZIP de VCO.

**El MASIVO de trámites de los lotes 03 y 04 todavía no se puede armar.**
Faltan dos cosas:
- los Oid, que DGH pone al recibir las OBJECIONES;
- la radicación del hospital. Ninguna de esas 32 facturas está en la hoja
  `GLOSAS_Y_DEVOLUCIONES_13_OCTUBRE`. Las 32 son las 11 del LOTE 03 y las 21
  del CRUCE, contando una sola vez la HUS356346, que estaba en los dos.

Se le pidió el export de SEGUIMIENTO y una hoja del día que las traiga.

#### PENDIENTE

- **LOTE 03 y LOTE 04:** que Yesid los suba a DGH, o digite a mano las 9 si
  sale «no se encontraron servicios seleccionables». Después:
  - el export de SEGUIMIENTO;
  - la hoja GLOSAS_Y_DEVOLUCIONES que traiga estas facturas.
  
  Con eso se arma el MASIVO para el Ing. Nelson.
- **LOTE 05:** la HUS356346, que hay que bajar de DGH por su número, y las 3
  sin ZIP de VCO (HUS357770, HUS364022 y HUS364044).
- **Grupo 2:** que Yesid mire en DGH el saldo de las 8. Con la base del 23-09
  siguen en $0.

#### LO QUE SIGUE

- Armar el LOTE 05 apenas lleguen el export de DGH de la HUS356346 y el ZIP
  de VCO de las 3.
- Armar el MASIVO de los lotes 03 y 04 apenas lleguen el SEGUIMIENTO y la
  hoja.
