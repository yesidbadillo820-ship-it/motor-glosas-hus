### SALUD TOTAL: los 15 errores del cargue del 13-10 y el archivo corregido (19-10)

**Lo que pasó.** Yesid subió a DGH el OBJECIONES de SALUD TOTAL del 13-10
(`OBJECIONES_1.xlsx`: 225 renglones, 5 facturas, $103.235.947). DGH devolvió
15 errores, todos con el mensaje «la cuenta por cobrar no tiene asociado el
servicio».

**La causa.** El archivo llevaba el CUPS sin el sufijo que tiene el servicio
en DGH: 129A02 en vez de 129A02H, 903883 en vez de 903883H, 890475 en vez de
39140H-11.

El export de ese día (`SERVICIOS_FACTURADOS_DGH_18`) nombra la columna del
código «SERVICIOS FACTURADOS DGH». El lector no conocía ese nombre y se fue por
el CUPS: es el caso de la regla DGH-13. Se agregó el nombre, sin quitar los
viejos. El mismo día había pasado con «SERVICIO DGH» en el export de AXA.

**Lo que se entregó.** `OBJECIONES_SALUDTOTAL_13102026.xlsx` es el mismo
archivo que subió Yesid, completo (DGH-01), y su LEEME. Solo cambian 16 celdas
de SLNSERPRO:

- **Los 15 códigos rechazados.** Cada uno se cambió por el código real del
  servicio en el export de su factura, y cada CUPS tenía uno solo.
- **La fila 89, de $1.** SALUD TOTAL glosa $1 a una «consulta de urgencias»
  que no está en el DGH de la factura HUS0000561525. El archivo lo había puesto
  en el oxígeno (V03AN01), que ya estaba objetado completo, así que quedaba $1
  por encima del valor del servicio: DGH lo habría rechazado en el paso
  siguiente. La factura está glosada completa, y el único servicio con cupo
  era el FMQ0535 (BURETROL): ahí va el $1, marcado para confirmar.

**Lo que no se tocó.** Lo demás que ya estaba en el archivo de Yesid quedó
igual: los códigos de glosa de 6 caracteres, las 2 celdas de SLNSERPRO que el
bot deja vacías y él llenó, las fechas del 13-10 y el CDCONSEC. No se rehízo
con el bot, porque se habrían pisado celdas que él ya había llenado.

#### PENDIENTE

- **Confirmar la fila 89** (el $1 en el BURETROL) antes de subir.
- **SALUD TOTAL ahora manda el código de glosa de 4 caracteres** (TA02, SO34,
  CO07). El archivo de Yesid los lleva completados con «01» (TA0201, SO3401),
  pero el bot de SALUD TOTAL los pasa tal cual: si se arma desde el botón,
  salen de 4. Queda como pregunta (P-81). Mientras tanto, revisar esa columna.

#### LO QUE SIGUE

- Que Yesid vuelva a subir `OBJECIONES_SALUDTOTAL_13102026.xlsx` completo. Si
  DGH devuelve errores otra vez, pasar el archivo de errores nuevo.

#### CHANGELOG

- **`tools/_cruce_dgh.py`**: alias «SERVICIOS FACTURADOS DGH» de la columna
  del código.
- Prueba en `tests/test_tools/test_organizar_objeciones_axa.py`: el lector
  conserva el sufijo con «SERVICIO DGH» y con «SERVICIOS FACTURADOS DGH».
- **`docs/DECISIONES_DEL_AUDITOR.md`**: P-81.
