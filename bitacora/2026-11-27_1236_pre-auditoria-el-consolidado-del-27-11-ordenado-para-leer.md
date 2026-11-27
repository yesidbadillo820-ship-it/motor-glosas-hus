### Pre-auditoría: el consolidado del 27-11, ordenado para leer (27-11)

**Qué pidió Yesid:** «ayudame a organizar bien este consolidado que sea mas
entendible y facil de leer sin quitar numeros o datos importantes». Mandó el
`CONSOLIDADO_PRE_AUDITORIA_27-11-2026.xlsx` que exportó el motor ese día a las
12:08: 3.269 facturas por $14.467.849.424.

**Qué se le entregó:** `CONSOLIDADO_PRE_AUDITORIA_27-11-2026_ORGANIZADO.xlsx`,
por el chat. No va al repositorio porque lleva las facturas reales. Tiene las
mismas siete hojas, con estos cambios:

- **FACTURAS:**
  - las columnas van en seis bloques de colores: la factura, el resultado, de
    dónde viene, quién la trabajó, los plazos y lo que escribió el gestor;
  - la factura, la entidad y el valor quedan fijos a la izquierda;
  - arriba dice cuántas facturas y cuánta plata se ven con el filtro puesto.
- **Una sola columna de observación.** «Lo que escribió el gestor» y
  «Observaciones» traían el mismo texto. En 578 facturas la primera venía vacía
  y la segunda decía, casi siempre, «SOPORTES OK»: quedó ese texto.
- **Los plazos:** el estado (VENCIDA, VIGENTE, A TIEMPO, TARDÍA) y los días van
  en columnas aparte, para filtrar con un clic.
- **El nombre corto de la entidad** (ADRES, LA PREVISORA…), sin quitar la razón
  social ni el NIT. El motor no tenía una lista de nombres cortos para estas
  aseguradoras: se hizo una para este archivo.
- **RESUMEN:** se agregaron los plazos y las facturas devueltas al menos una vez.
  El gráfico pasó de torta a barras.
- **POR GESTOR y POR ENTIDAD:** con pendientes y fila de total, para que cuadren
  con el RESUMEN.
- **DEVUELTAS AL DETALLE:** cada fila tiene el alto de su texto.
- **CÓMO LEER:** explica las hojas, los bloques, los colores, los estados del
  sistema (en las palabras del motor), lo que cambió y lo que no cuadra.

**Cómo se comprobó:** se recalcularon los dos archivos y se compararon.
- Las 3.269 facturas, en el mismo orden.
- Cada columna del original, igual en el nuevo. Los plazos se rearman con el
  estado y los días.
- Todos los totales: los del RESUMEN y los de cada causa, gestor y entidad.
- Resultado: 50 comprobaciones sin ninguna falla, y 315 fórmulas sin error.

**Lo que salió a la vista** (cifras nuevas del RESUMEN):
- **296 facturas vencidas para radicar** (más de 22 días hábiles desde la
  factura), por $1.437.281.492: 282 devueltas y 14 pendientes.
- **1.681 facturas (51,4 %) se devolvieron al menos una vez.** Hoy están
  devueltas 319 (9,8 %).
- **1.442 llegaron tarde de Facturación** (más de 12 días hábiles). Si se cuentan
  solo las recibidas desde el 23-09-2026, cuando se acordó ese plazo, son 541 de
  1.550 (34,9 %).

**Lo que no cuadra en los datos del sistema** (se avisó en el archivo; no se
corrigió):
- «Auditor Principal» (5 facturas) parece una cuenta del sistema;
- 91 facturas no tienen gestor en «Auditó»;
- la Aseguradora Solidaria aparece con dos nombres y el mismo NIT;
- 20 oficios tienen el número escrito de otra forma (100 facturas): un 1 donde
  va la I, FHUT en vez de FHUS, el año con tres cifras o sin año;
- un oficio de devolución tiene una cifra de más (DEV-PRE-AUD-00103-2026);
- en el Excel del motor, POR ENTIDAD dice «las 25 con más facturas» y son 13;
- y la tasa de devolución dice «de cada 100 facturas revisadas», pero cuenta las
  pendientes en el total.

**La gestora con dos nombres.** En el archivo salían VANESA OSPINA (596
facturas en «Auditó») y VANESSA OSPINA (49). Se le avisó y contestó: «es la
misma». Se volvió a armar el archivo con una sola, VANESA OSPINA, el nombre de
su usuario en el motor (lo propuso Claude). Queda con 645 facturas: 615 listas
para radicar y 30 devueltas (4,7 %), por $2.375.212.471. Se volvió a comprobar
contra el original, sumando las dos formas, y sigue sin fallas. Quedó en el
registro de decisiones como PA-03. La base del motor todavía guarda la doble S
en los registros de julio y agosto: corregirla es el P-266.

**El programa que lo armó** quedó en la carpeta de trabajo del chat
(`ordenar_consolidado.py`, con `verificar_ordenado.py`). Lee solo la hoja
FACTURAS del export y arma el libro de nuevo. No está en el repositorio: si
Yesid quiere que el motor lo saque así, el cambio va en el generador.

#### PENDIENTE

- Que Yesid diga si el botón «Exportar Excel» de la pre-auditoría debe sacar el
  consolidado así de una vez (P-265). Si dice que sí, se pasa a
  `app/services/preauditoria_excel.py`, con sus pruebas y con los dos textos del
  motor corregidos («las 25» y la tasa). Ojo con lo del 22-09: las columnas de
  FACTURAS no se habían movido «para no descuadrar a nadie».
- Revisar con él la Solidaria con dos nombres y los oficios mal escritos, que se
  corrigen en la página.
- Si quiere que el motor también junte a la gestora en todo lo que exporta, hay
  que corregir los registros viejos en la base (P-266).

#### LO QUE SIGUE

- Con su respuesta, cambiar el export del motor o dejarlo como está.
