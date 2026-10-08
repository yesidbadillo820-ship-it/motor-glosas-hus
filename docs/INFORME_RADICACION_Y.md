# Informe de lo radicado en el servidor de radicación (Y:)

**Qué es.** Un Excel que dice qué facturas se radicaron entre febrero y octubre de 2026, a qué entidad, quién las radicó y por cuánto. También dice si los soportes están bien nombrados según la norma y qué de eso se ha glosado, ratificado o devuelto.

**Dónde se saca.** En el motor: **Radicar en portales → «📊 Lo radicado en el servidor (Y:)» → «Generar informe»**. Hace falta perfil de auditor o superior.
- Tarda unos minutos y trabaja en segundo plano; la pantalla dice por dónde va.
- Al terminar aparece **«Descargar el Excel»**.
- Si el motor se reinicia a mitad, se vuelve a pedir.
- En el PC quedan guardados los últimos 10 informes, en `data/informes_radicacion_y/`.

## Cómo está armado el Excel

Se rehízo el 08-10-2026, después del primer informe real, para que se lea sin ruido. Cada cifra de glosa sale **una sola vez**: la de las notificaciones de `Z:`. Si `Z:` no se pudo leer, sale la cargada en el motor y el RESUMEN lo dice.

| Hoja | Qué trae |
|---|---|
| **RESUMEN** | Una pantalla con siete cifras: facturas, valor, glosado, ratificado, devuelto, radicadas tarde y con soportes mal nombrados. Debajo: las 10 entidades de mayor valor, quién radicó, lo que hay que revisar y de dónde sale cada número. |
| **POR_ENTIDAD** | Una fila por entidad. Arriba va el TOTAL. |
| **POR_QUIEN** y **POR_MES** | Primero el subtotal de la persona o del mes, que dice «(todas)», y debajo cada entidad. |
| **FACTURAS** | Una fila por factura, con lo esencial a la vista. El detalle técnico (envío del DGH, cifras del motor, carpeta…) está plegado: se abre con el **«+»** de arriba de las columnas. Los ceros no se escriben. |
| **SOPORTES_MAL_NOMBRADOS** | Solo los archivos que **no cumplen**, con un motivo corto, ordenados por quién radicó. Las observaciones menores (el `.PDF` en mayúscula) se cuentan en NORMA_Y_FUENTES, no se listan. |
| **GLOSAS_Y_DEVOLUCIONES** | Solo las facturas con glosa, ratificación o devolución. |
| **PARA_REVISAR** | En una sola lista, lo que no cruza: <ul><li>radicada en el DGH sin carpeta en `Y:`;</li><li>en `Y:` sin dato en el DGH;</li><li>fechas al revés;</li><li>notificada sin carpeta;</li><li>fuera de las carpetas de mes;</li><li>carpeta que no se pudo leer.</li></ul> |
| **NORMA_Y_FUENTES** | Las 16 abreviaturas del Anexo 2 con cuántos archivos tiene cada una, el patrón, lo obligatorio, las causales de devolución y el plazo. |

Todas las hojas se imprimen horizontales, a una página de ancho y con el encabezado en cada página.

## De dónde sale cada número

| Dato | Fuente |
|---|---|
| Factura, mes, entidad, quién radicó, envío | La ruta del archivo en `Y:` (`\\Prime\radicacion_2026`), tomada del índice de soportes que el motor rehace cada noche. |
| El nombre de cada soporte | Se lista la carpeta de cada factura en el momento del informe. |
| Valor, fecha de la factura, fecha de radicación, entidad oficial | La fuente DGH «Radicación de Cuentas» que se carga en Pre-auditoría. |
| Glosado, ratificado y devuelto (notificado) | Los Excel de notificaciones de `Z:` (`\\Prime\servidor_cartera_glosas\…\01. NOTIFICACION GLOSAS Y DEVOLUCIONES\2026`), hojas INICIAL, RATIFICADA y DEVOLUCIONES. |
| Glosado y devuelto (motor) | Lo que se haya cargado al motor (recepción de glosas y paquetes del ADRES). |

Si las notificaciones están en otra carpeta, se escribe la ruta en `config/notificaciones_glosas_root.txt`: una sola línea, archivo local que no se versiona.

## Cómo se leen las carpetas

- **El mes** es el de la carpeta, que es el mes en que se radicó.
- **Quién radicó** es la carpeta que está entre la entidad y el envío. Ejemplo:

  ```
  8. AGOSTO 2026 - SOPORTES RADICACION\NUEVA EPS\KARIN\ENV-231356-OK-C-DGH\…
  ```

- **La carpeta compartida de Facturación** («1. COMPARTIDA FACTURACION», «1.DD FACTURACION») no dice persona y sale así en el informe.
- **Cuando la carpeta no dice nada**, por ejemplo en FAMISANAR, que usa carpetas por fecha, sale «(NO CONSTA EN LA CARPETA)».
- **La entidad** de los totales es la del DGH. Si la factura no está en el DGH, se usa la de la carpeta, y los nombres que solo cambian en espacios («ASMET SALUD», «ASMETSALUD») se juntan.
- **Una carpeta que es entidad en algún mes no se toma como persona.** Por ejemplo, SOS o ECOPETROL debajo de «SOLICITUD CARTERA».
- **Septiembre no trae el año en la carpeta.** Para ordenar se le da el año de los demás meses. En el informe sale «SEPTIEMBRE (sin año)».
- **Fuera de las carpetas de mes** («Con inconvenientes», «Radicacion Digital»…):
  - esas facturas no se suman en los totales;
  - van en la hoja PARA_REVISAR («Fuera de las carpetas de mes»);
  - ahí no se saca persona.
- **Archivos sin número de factura:**
  - son de la factura si están en su carpeta (`HUS…\FACTURA.pdf`);
  - también si están en un envío de una sola factura que no tiene subcarpeta propia;
  - los certificados, constancias, capturas y correos en la raíz del envío son del envío y no se juzgan como soportes;
  - `Thumbs.db`, `desktop.ini` y los `~$…` de Office no cuentan.

## La norma de los nombres

Res. 2284 de 2023, Anexo Técnico 2: `ABREVIATURA_NIT_FACTURA.pdf`, con el NIT 900006037 y una de estas 16 abreviaturas:

HEV, EPI, PDX, DQX, RAN, CRC, TAP, TNA, FAT, FMO, OPF, LDP, HAU, HAO, HAM, PDE

La hoja NORMA_Y_FUENTES del Excel trae el nombre de cada una.

- **No cumple:**
  - sin abreviatura (`FACTURA.pdf`, `HISTORIA CLINICA.pdf`);
  - con espacios;
  - con otro NIT o con otro número de factura;
  - un soporte que no es PDF;
  - más de 1 GB;
  - RIPS en TXT del formato viejo.
- **Con observación:** la extensión en mayúscula (`.PDF`), porque el ejemplo de la norma la trae en minúscula.
- **No lo regula el Anexo 2** (y no se cuenta como error):
  - la factura (XML o PDF);
  - el RIPS;
  - el CUV;
  - el FURIPS;
  - los comprimidos;
  - la nomenclatura del ADRES.
- **Lo único obligatorio siempre** es la factura en XML, el RIPS y el CUV. La columna dice lo que **no se encontró en las carpetas de la factura**. Los RIPS en TXT del formato viejo viven por envío en otra carpeta (`1. RIPS\POLICIA\ENV-234197-OK\AF234197.TXT`) y no se ven desde ahí. Los demás soportes dependen del contrato (art. 3 de la Res. 2284). Si uno que falta era exigible, lo decide el auditor con el contrato.

## Cómo se cuentan las glosas y las devoluciones

**En las notificaciones de `Z:`:**
- Cada documento del DGH (consecutivo) se cuenta una vez, aunque venga en varias entregas.
- El tipo de hoja se decide por su nombre, por su título («ENTREGA GLOSA INICIAL») o por sus columnas.
- Una fila de INICIAL que dice «GLOSA RATIFICADA» cuenta como ratificada, con el mismo criterio de la recepción del motor.
- De la ratificada vale la ronda más reciente, porque la 2.ª y la 3.ª son la misma plata. El número de rondas queda en su columna.
- La causal de la devolución se toma de la hoja de detalle D, porque la hoja DEVOLUCIONES no la trae. Los valores del detalle no se suman.
- **Lo que no se pudo leer se dice en el RESUMEN:** hojas sin encabezado reconocible, renglones sin número de factura y archivos que no aportaron nada.

**En lo cargado en el motor:**
- Se cuenta por documento del DGH: la fila de la recepción y las de cada concepto analizado son la misma plata.
- La ratificada se reconoce por la marca que deja la recepción, no por el estado, que cambia al responderla.
- La devolución vale la factura una vez.

**Días hábiles de la radicación a la notificación:** se cuentan contra la primera notificación posterior a la radicación vigente del DGH. Si todas son anteriores, la celda queda vacía y la columna «¿Notificada antes…?» dice SÍ. Si la fecha de la factura es posterior a la de radicación, sale «REVISAR: FECHAS AL REVÉS».

## Lo que el informe no hace

- No corrige ni mueve nada en `Y:` ni en `Z:`: solo lee.
- No decide si un soporte faltante era exigible ni si una glosa procede.
- No cuenta las facturas cuyos archivos no traen el número de factura en el nombre ni en la carpeta.
- Si un archivo nombra dos facturas («DEV HUS1 - HUS2.pdf»), el índice del motor lo guarda solo con la primera.
- Si el motor se reinicia mientras arma el informe, la pantalla dice que se cortó y quién lo había pedido; hay que volver a generarlo.
- **Las devoluciones:** solo se cuentan las que trae la hoja DEVOLUCIONES y las de la columna «DEVOLUCION S/N». Una devolución con una causal que no sea DE16, DE44, DE50 o DE56 se señala aparte, porque la Res. 2284 no la contempla.

## Para quien mantiene esto

- El servicio: `app/services/informe_radicacion_y.py`.
- Las rutas: `app/api/routers/informe_radicacion_y.py`.
- La pantalla: `static/index.html` (`radYCargar`).
- Las pruebas:
  - `tests/test_services/test_informe_radicacion_y.py`;
  - `tests/test_api/test_informe_radicacion_y_api.py`.

  Sus carpetas copian la forma de las rutas reales vistas el 08-10-2026, con números inventados.
