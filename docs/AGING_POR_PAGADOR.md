# El aging de las glosas por pagador (F10 del plan único)

**Qué es.** Un informe de solo lectura que dice cuánta plata glosada de cada pagador hay
en cada tramo de días: 0 a 30, 31 a 60, 61 a 90 y más de 90. Separa la plata por etapa y
dice cuánta falta por cobrar. Con la relación de pagos de la Suite Cartera, cuenta además
los días hasta el pago. Lo saca `tools/aging_por_pagador.py`; en el PC se corre con
`tools\AGING_POR_PAGADOR.cmd`.

El plan: «tramos 0-30, 31-60, 61-90 y +90 por pagador, con el valor y el promedio de días
hasta el pago. Cuando no hay fecha de pago se marca «sin fecha», no se estima.»

## Cómo se corre

En el PC del motor, PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\AGING_POR_PAGADOR.cmd
```

Así sale el aging con corte a hoy, y no se guarda nada. Para otro corte, y para dejar el
CSV (separado por «;», listo para una tabla dinámica en Excel) y el JSON fuera del
repositorio:

```
.\tools\AGING_POR_PAGADOR.cmd --corte 2026-12-31 --guardar --salida "D:\USUARIO CARTERA\Documents\AGING"
```

Con los días hasta el pago, primero se consolidan los correos de pagos en la Suite Cartera
(botón 📧, «correos de pagos .msg → Excel»), y después:

```
.\tools\AGING_POR_PAGADOR.cmd --pagos "D:\USUARIO CARTERA\Documents\PAGOS\CONSOLIDADO_PAGOS.xlsx"
```

## Cómo se cuenta

- **Las glosas son las de la línea base.** Se usan el mismo día de llegada y las mismas
  glosas que cuentan (sin copias ocultas ni anuladas). El día de llegada es la fecha de
  recepción o, si no la tiene, el día en que se cargó, en hora de Bogotá.
- **El pagador** (P-299, resuelta el 03-12-2026):
  - es el nombre guardado de la entidad;
  - dos nombres que solo cambian en guiones, puntos o espacios son la misma entidad
    («ADRES-ACCIDENTES DE TRANSITO» y «ADRES ACCIDENTES DE TRANSITO»). Sale el nombre que
    más se usa;
  - un nombre genérico o cortado («DISPENSARIO MEDICO», «SIN ENTIDAD») toma el que muestra
    la Bandeja con el tercero de esa misma glosa. Sin tercero, se queda como está: no se
    adivina de quién es;
  - un nombre completo no se cambia por el de su contrato, para no partir una entidad en
    subsidiado y contributivo;
  - si el nombre trae algo con forma de dato personal, sale con el rótulo de la línea base.
- **La edad** son los días desde la llegada hasta el corte. Los tramos son de 0 a 30, de
  31 a 60, de 61 a 90 y de más de 90 días.
- **La plata** es el valor objetado, al centavo. Los tramos y los pagadores suman exacto
  el total. En pantalla cada celda se redondea al peso, así que la tabla de etapas puede
  diferir del total en un peso; el CSV lleva los centavos.
- **Las etapas:**
  - **sin contestar;**
  - **contestada, esperando a la entidad:** RESPONDIDA, o con la fecha en que se radicó
    ante la entidad (la regla de «respondida» de la línea base);
  - **con decisión de la entidad o cerrada:** levantada, ratificada, conciliada, aceptada,
    aceptada en parte, archivada o resuelta.

## El pendiente de pago (P-296, resuelta el 03-12-2026)

Es lo objetado menos lo que el HUS aceptó: la plata que el HUS no dio por perdida.

- No cuentan las glosas aceptadas, archivadas ni resueltas.
- Lo levantado sí cuenta: la entidad dijo que paga, pero el motor no sabe si ya pagó.
- Con `--pagos`, tampoco cuentan las glosas que la relación de pagos muestra pagadas.

## Los días hasta el pago (P-296)

El motor no guarda la fecha de pago (PU-30.4). La saca de la relación de pagos que
consolida la Suite Cartera:

- **El archivo:** la hoja CONSOLIDADO del Excel que deja el botón 📧 (o la primera hoja).
  La factura sale de la primera columna con «FACTURA» en el nombre que no sea una fecha ni
  un valor («NUM FACTURA»). La fecha sale de la primera columna con «FECHA» y «PAGO»
  («FECHA DE PAGO»). Si el Excel de la entidad no trae esa columna, se usa la fecha del
  correo (`_FECHA_ENVIO_CORREO`). El informe dice qué columna usó.
- **Qué glosas se buscan:** solo las levantadas. Una glosa se paga después de que la
  entidad la levanta; antes, un pago de esa factura es de otra parte de la factura.
- **Qué pago es el de la glosa:** el primer pago de su factura con fecha igual o posterior
  a la decisión de la entidad (o, si no tiene esa fecha, a la llegada de la glosa), y que
  no pase del corte. Las facturas se comparan por su número, sin el prefijo ni los ceros
  de la izquierda (`HUS0000495050` es `495050`).
- **Los días** van de la llegada de la glosa al pago. El promedio sale por pagador, por
  tramo y en total.
- **Sin relación de pagos, o sin pago en ella,** dice «sin fecha»: no se estima.

## Lo que no hace

- No escribe en la base: la abre en modo de solo lectura. La relación de pagos también se
  abre solo para leer.
- No lleva nombres, cédulas ni facturas: solo pagadores, tramos, conteos y plata. La
  factura solo se usa por dentro, para buscar el pago.
- No estima fechas de pago.

## Las pruebas que lo cuidan

`tests/test_tools/test_aging_por_pagador.py` falla si:
- un borde de los tramos (30 y 31, 60 y 61, 90 y 91 días) cae donde no es;
- se cuentan las copias ocultas, las anuladas, las de antes del rango o las de después
  del corte;
- una glosa radicada ante la entidad no se cuenta como contestada, o una archivada no se
  cuenta como cerrada;
- la misma entidad sale partida en dos nombres, un nombre cortado no toma el de la Bandeja,
  o un nombre completo se cambia por el de su contrato;
- el pendiente de pago cuenta lo aceptado o las cerradas;
- un pago de antes de la decisión de la entidad, de después del corte o de una glosa que
  no está levantada se toma como el pago de la glosa;
- la fecha del correo no se usa cuando falta la columna de fecha de pago;
- una relación de pagos sin factura, que no es Excel o que no está no se dice en claro;
- la plata no suma exacto en el CSV;
- sale el nombre de un pagador con un dato personal, o una factura en los archivos;
- la base cambia.
