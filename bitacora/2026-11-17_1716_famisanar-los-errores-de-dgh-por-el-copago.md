### FAMISANAR: los errores de DGH del lote del 11-NOV, por el copago (17-11)

**El pedido.** Yesid mandó `ERRORES_1.xlsx`, `FAMISANAR_11_NOV.xlsx` y
`SERVICIOS_FACTURADOS_DGH..xlsx`: «subi estas a el motor y me salieron estos
errores son de famisanar».
- El archivo de FAMISANAR trae 205 glosas de 16 facturas, por $9.806.562.
- El export del DGH trae esas 16 facturas: 389 renglones.
- DGH devolvió 10 errores, todos del documento 15, la HUS0000580335, y todos
  iguales: «El VALOR OBJECION no puede ser mayor al valor del servicio (V)».

**Lo que se encontró:**
- El OBJECIONES del botón se rehízo con los mismos dos archivos, porque Yesid no
  lo mandó. El documento 15 es la HUS0000580335, con 31 renglones por
  $992.590. Los 10 mensajes caen justo en sus servicios y en el orden del
  archivo.
- En esa factura ningún renglón pasa lo facturado. DGH mide contra lo que paga
  la EPS (DGH-14), y esa es la única factura del lote con copago: el saldo es
  $5.264.042 y lo facturado $5.637.742. En las otras 15 son iguales.
- Seis topes son el 88,5 % exacto de su línea (el paciente pagó el 11,5 %):
  - SONDA $1.200 → $1.062;
  - JERINGA 10 ML $3.000 → $2.655;
  - JERINGA 20 ML $4.800 → $4.248;
  - ATORVASTATINA $600 → $532;
  - QUETIAPINA 100 MG $4.436 → $3.926;
  - SULBACTAM $163.200 → $144.432.
- Los otros cuatro (CATÉTER $5.800, BURETROL $6.900, BOMBA $42.800 y DEXTROSA
  $5.100) son servicios de dos líneas. DGH junta los renglones del servicio y
  la causal y los reparte entre las líneas: una se paga completa, la otra con
  copago. Es la regla que se vio con AXA el 19-10 (P-82).

**Lo que se entregó** (en el chat, no en el repositorio):
- `OBJECIONES_FAMISANAR_11112026.xlsx`, el archivo COMPLETO para volver a subir
  (DGH-01): 16 facturas, 205 renglones, $9.749.507, fechas del 17/11/2026.
  - Solo cambian 10 valores de la HUS0000580335, cada uno con su texto en el
    CRDOBSERV. Las otras 15 facturas salen iguales, celda por celda.
  - La HUS0000580335 baja de $992.590 a $935.535: son $57.055 menos que lo
    que objetó FAMISANAR (DGH-09).
- `CRUCE_FAMISANAR_11112026.xlsx`, con la hoja VALOR_AJUSTADO: el antes y el
  después de los 10, el mensaje de DGH, las líneas del servicio y hasta dónde
  podría llegar cada tope.

**Cómo se puso el tope** (lo propuso Claude, P-241):
- La línea del mensaje vale lo que dice DGH.
- Las demás líneas del código, lo mínimo que paga la EPS: el 88,5 % por
  unidad, hacia abajo.
- Así DGH no lo rechaza, pero puede quedar corto, hasta $36.670, casi todo en
  el SULBACTAM ($28.152). Con la factura de la entidad en DGH de esa cuenta
  (FCRPFacturaEntidad, el mismo reporte de AXA) sale exacto.

**Comprobado:** `verificar_objeciones_dgh` da ROJO, pero no por los topes. Lo
da por la HUS0000577597: FAMISANAR objeta cuatro interconsultas de $159.900
con la misma causal (FA0201), y la factura tiene dos de ese valor. DGH no la
rechazó en este cargue, y se dejó como está (regla 5; dato en P-161).

#### PENDIENTE
- P-241 (era P-225; ese número lo usó otro chat): si se pide la factura de DGH
  cada vez que haya copago, o se sube con
  el 88,5 %.
- El resultado del nuevo cargue. Si DGH rechaza la HUS0000577597 al grabar,
  se ajusta con ese archivo de errores y se entrega otra vez completo.
- **Cerrado el 23-11:** P-241 y P-161 los decidió Yesid (OT-11 y DGH-19). Este
  lote se rehízo y se juntó con el del 18-NOV en un solo archivo,
  `OBJECIONES_FAMISANAR_23112026.xlsx`. El detalle está en
  `bitacora/2026-11-23_1108_famisanar-errores-del-lote-del-18-nov-por-el-copago.md`.

#### LO QUE SIGUE
- Proponerle a Yesid que el botón avise de una vez cuando una factura tiene
  copago (el saldo menor que lo facturado), y que acepte el archivo de
  errores de DGH para poner el tope solo.
- El arreglo de este lote se hizo con un guion de trabajo, fuera del
  repositorio: el motor no cambió.
