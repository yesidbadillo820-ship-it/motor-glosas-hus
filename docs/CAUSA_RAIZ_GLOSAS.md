# Las causas que más plata cuestan (F4 del plan único)

**Qué es.** Un informe de solo lectura que muestra, mes a mes, las tres causas de glosa
que más plata objetada suman, con el área del HUS que debe corregirlas. Cada mes lleva
además una fila «Las demás», para que sume su total. Lo saca
`tools/causa_raiz_glosas.py`; en el PC se corre con `tools\CAUSA_RAIZ_GLOSAS.cmd`.

El plan: «informe mensual con las tres causas que más plata cuestan y el área que debe
corregirlas. La suma de las filas tiene que dar exacto el total del CSV congelado.» Es el
indicador 7 de la línea base («top 3 con área responsable»), que en F0 quedó «pendiente
del informe de causa raíz (F4)».

## Cómo se corre

En el PC del motor, PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\CAUSA_RAIZ_GLOSAS.cmd --linea-base data\linea_base\linea_base_glosas_2026-01-01_a_2026-12-02.csv
```

Así sale el informe del rango de la línea base, comparado con su total. No guarda nada.

Para el informe de un mes, guardado fuera del repositorio:

```
.\tools\CAUSA_RAIZ_GLOSAS.cmd --desde 2026-12-01 --hasta 2026-12-31 --guardar --salida "D:\USUARIO CARTERA\Documents\CAUSA RAIZ"
```

Deja dos archivos, `causa_raiz_glosas_<desde>_a_<hasta>.csv` (separado por «;», para
Excel) y el `.json` con lo mismo.

## Cómo se cuenta

- **Las glosas son las de la línea base.** Se usan el mismo día de llegada y las mismas
  glosas que cuentan: sin copias ocultas ni anuladas. El programa reusa las piezas de
  `tools/linea_base_glosas.py`, así que no hay dos formas de contar.
- **La plata es el valor objetado, repartido por los ítems.** La glosa del libro casi
  nunca trae código propio: su causa vive en sus ítems, que son los conceptos del DGH.
  Cuando los ítems suman el valor de la glosa, la plata se reparte entre sus causas. Si
  no tiene ítems, o no suman, va entera a la causa de la glosa, y a «SIN CODIGO» si no
  trae ninguna (o trae «N/A»). En la línea base congelada (renglones «cuadre 2» del CSV):
  - 6.565 glosas tienen ítems que suman su valor;
  - 0 tienen ítems que no suman;
  - 1.035 no tienen ítems.

  Sin el reparto, el 95 % de la plata ($18.753.933.660 de $19.681.236.106) saldría «SIN
  CODIGO» (renglón «por_causal · SIN CODIGO» del mismo CSV).
- **La suma da exacto.** Cada glosa suma su valor al centavo (si sobra un centavo, va al
  último ítem). Cada mes suma su total, y todos los meses suman el total del rango.
- **El código va limpio**, como en los bots de OBJECIONES: «TA08 01 TARIFAS…» queda
  «TA0801». Si solo trae el concepto general («TA08»), queda así: no se le inventa el
  resto.

## Contra la línea base congelada

Con `--linea-base`, el informe toma de ese CSV tres cosas:

- **el rango**, del 01-01-2026 al 02-12-2026 (no se usan `--desde` ni `--hasta`);
- **la hora del corte**, el 02-12-2026 a las 8:21 a. m.: solo cuentan las glosas que ya
  estaban cargadas a esa hora, porque lo que entró después no estaba en la foto;
- **el total de registros**: 7.600 glosas y $19.681.236.105,59.

Si el informe no da ese total, lo dice y no guarda nada. Eso pasa cuando una glosa
cargada antes del corte cambió después: se ocultó, se anuló, o le cambió el valor o la
fecha de recepción.

## Las devoluciones

Lo pidió Yesid en el plan: «Si por causal DE sale mucha más plata que por la hoja, eso es
un hallazgo para F4 y lo quiero en el reporte.» El informe pone las dos cifras:

- la plata de la causal DE, repartida por los ítems;
- la plata de la hoja DEVOLUCIONES (`es_devolucion = '1'`).

Si la causal DE suma más, lo dice como hallazgo, con la diferencia. En el CSV van al final,
en dos filas «aparte», después del TOTAL: no entran en la suma de los meses.

## El área

Sale de `app/data/area_por_causal.json`: un área por familia de causa (las dos letras del
código) y, si hace falta, una por código, que manda sobre la de su familia. **La confirmó
Yesid el 02-12-2026: «sí a las áreas» (PU-34).** Si una causa debe ir a otra área, se le
pone su línea en «por_codigo». Si algún día la tabla vuelve a ser una propuesta
(«confirmada»: false), el informe lo dice en cada corrida.

| Familia | Área |
|---|---|
| FA | Facturación |
| TA | Facturación y Contratación (tarifas pactadas) |
| SO | Facturación y Archivo clínico (soportes de la cuenta) |
| AU | Autorizaciones (referencia y contrarreferencia) |
| CO | Contratación (plan de beneficios y contrato) |
| CL | Auditoría médica y servicios asistenciales |
| SA | Contratación (seguimiento de acuerdos) |
| DE | Facturación y Radicación |

Lo que no tiene familia conocida sale «Sin área: por definir».

## Lo que no hace

- No escribe en la base: la abre en modo de solo lectura.
- No lleva nombres, cédulas ni facturas: solo códigos, áreas, conteos y plata.
- No cambia ninguna glosa ni decide nada: dice dónde se va la plata.

## La prueba que lo cuida

`tests/test_tools/test_causa_raiz_glosas.py` falla si:

- se cuentan las copias ocultas, las anuladas o las de otro rango;
- la glosa del libro no se reparte por sus ítems, o el reparto no suma exacto;
- un mes no suma su total, o falta la fila «Las demás»;
- con la línea base, se cuenta lo cargado después del corte, o no se dice que no cuadra;
- se guarda algo cuando no cuadra;
- faltan las devoluciones o su hallazgo;
- el área no sale de la tabla confirmada, o una tabla sin confirmar no lo dice;
- la base cambia o sale un dato personal en los archivos.

Una de las pruebas lee el CSV congelado de verdad (`data/linea_base/`): sus 7.600 glosas,
su total, su rango y su hora de corte.
