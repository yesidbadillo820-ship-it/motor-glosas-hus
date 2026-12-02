# El aging de las glosas por pagador (F10 del plan único)

**Qué es.** Un informe de solo lectura que dice cuánta plata glosada de cada pagador hay
en cada tramo de días: 0 a 30, 31 a 60, 61 a 90 y más de 90. Además separa la plata por
etapa. Lo saca `tools/aging_por_pagador.py`; en el PC se corre con
`tools\AGING_POR_PAGADOR.cmd`.

El plan: «tramos 0-30, 31-60, 61-90 y +90 por pagador, con el valor y el promedio de días
hasta el pago. Cuando no hay fecha de pago se marca «sin fecha», no se estima.»

## Cómo se corre

En el PC del motor, PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\AGING_POR_PAGADOR.cmd
```

Así sale el aging con corte a hoy, y no guarda nada. Para otro corte, y para dejar el CSV
(separado por «;», listo para una tabla dinámica en Excel) y el JSON fuera del
repositorio:

```
.\tools\AGING_POR_PAGADOR.cmd --corte 2026-12-31 --guardar --salida "D:\USUARIO CARTERA\Documents\AGING"
```

## Cómo se cuenta

- **Las glosas son las de la línea base.** Se usan el mismo día de llegada y las mismas
  glosas que cuentan (sin copias ocultas ni anuladas). El día de llegada es la fecha de
  recepción o, si no la tiene, el día en que se cargó, en hora de Bogotá. El pagador sale
  con el mismo nombre de la línea base, y si el nombre trae algo con forma de dato
  personal, sale con el rótulo de la línea base.
- **La edad** son los días desde la llegada hasta el corte. Los tramos son de 0 a 30, de
  31 a 60, de 61 a 90 y de más de 90 días.
- **La plata** es el valor objetado, al centavo. Los tramos y los pagadores suman exacto
  el total.
- **Las etapas.** Sirven para leer el informe sin que el motor decida qué es «pendiente de
  pago»:
  - **sin contestar;**
  - **contestada, esperando a la entidad:** RESPONDIDA, o con la fecha en que se radicó
    ante la entidad (la regla de «respondida» de la línea base);
  - **con decisión de la entidad o cerrada:** levantada, ratificada, conciliada, aceptada,
    aceptada en parte, archivada o resuelta.

## Los días hasta el pago: «sin fecha»

El motor no guarda la fecha de pago (PU-30.4, la misma regla del reloj de F1). Por eso
esa columna dice «sin fecha» en todos los pagadores, y no se estima nada.

Para que salga el promedio de días hasta el pago, alguien tiene que traerle al motor la
fecha de pago. Eso, y qué cuenta como pendiente de pago, lo decide Yesid (P-296).

## Lo que no hace

- No escribe en la base: la abre en modo de solo lectura.
- No lleva nombres, cédulas ni facturas: solo pagadores, tramos, conteos y plata.
- No estima fechas de pago.

## La prueba que lo cuida

`tests/test_tools/test_aging_por_pagador.py` falla si:
- un borde de los tramos (30 y 31, 60 y 61, 90 y 91 días) cae donde no es;
- se cuentan las copias ocultas, las anuladas, las de antes del rango o las de después
  del corte;
- una glosa radicada ante la entidad no se cuenta como contestada, o una archivada no se
  cuenta como cerrada;
- la plata no suma exacto en el CSV, o falta el «sin fecha»;
- sale el nombre de un pagador con un dato personal;
- la base cambia, o sale un dato personal en los archivos.
