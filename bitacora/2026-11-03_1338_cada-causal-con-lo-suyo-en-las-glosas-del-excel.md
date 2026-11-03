### Cada causal con lo suyo en las glosas del Excel (03-11)

Yesid: «dale, arregla también la parte del TA0301».

En la HUS0000569605 (lote del 03-11), el TA0301 es una **interconsulta de
anestesia** (890426) de **$1.779**. La entidad dice que la reconoce «A TARIFAS
SOAT UBV COD 39140 EN ATENCION SIN CONTRATO». El escrito, en cambio, lo
contestó como si fuera material de osteosíntesis:
- «FRENTE A LA GLOSA TA0301 POR $ 507.420», que es el valor de un pin;
- «LA ENTIDAD RECLAMA FACTURA DE COMPRA NO»;
- la Res. 194;
- el servicio «URGENCIAS ADULTOS 730102».

**La causa.** Con el texto que arma la importación del Excel («CONCEPTO n:
…»), el motor no lograba repartir el valor ni el texto por causal: cada código
aparece también dentro de su observación. El código principal leía la glosa
entera, con los siete renglones de osteosíntesis.

**Lo que quedó.** El texto de la importación ya trae cada causal en su bloque,
con su valor, y ahora se lee de ahí:
- la plata de cada causal (`valores_por_codigo`);
- el pedazo de texto de cada una (`tramo_del_codigo`);
- su código de servicio, si es uno solo (`cups_del_tramo`).

Si un bloque no trae su valor, no se reparte, como antes.

Probado con el motor completo y la forma real de la HUS0000569605: la parte del
TA0301 ya no dice nada de factura de compra, ni $507.420, ni urgencias, ni la
Res. 194. La sección SO4201 sale con el texto fijo (#1053).

#### PENDIENTE

- Las glosas ya escritas no cambian solas. Para rehacerlas: «Escribirlo en
  Analizar», o «Volver a escribirlo en Analizar».

#### CHANGELOG

- `app/services/multi_codigo.py`: `_bloques_del_lote`, usado en
  `valores_por_codigo`, `tramo_del_codigo` y `cups_del_tramo`.
- `tests/test_services/test_el_lote_reparte_cada_causal.py`: 5 pruebas.
