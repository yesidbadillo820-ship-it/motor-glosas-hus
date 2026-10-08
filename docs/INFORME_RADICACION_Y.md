# Informe de lo radicado en el servidor de radicación (Y:)

**Qué es.** Un Excel que dice qué facturas se radicaron entre febrero y octubre de 2026, a qué entidad, quién las radicó y por cuánto. También dice si los soportes están bien nombrados según la norma y qué de eso se ha glosado, ratificado o devuelto.

**Dónde se saca.** En el motor: **Radicar en portales → «📊 Lo radicado en el servidor (Y:)» → «Generar informe»**. Hace falta perfil de auditor o superior.
- Tarda unos minutos y trabaja en segundo plano; la pantalla dice por dónde va.
- Al terminar aparece **«Descargar el Excel»**.
- Si el motor se reinicia a mitad, se vuelve a pedir.
- En el PC quedan guardados los últimos 10 informes, en `data/informes_radicacion_y/`.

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
- **La entidad** de los totales es la del DGH. Si la factura no está en el DGH, se usa la de la carpeta.

## La norma de los nombres

Res. 2284 de 2023, Anexo Técnico 2: `ABREVIATURA_NIT_FACTURA.pdf`, con el NIT 900006037 y una de estas 16 abreviaturas:

HEV, EPI, PDX, DQX, RAN, CRC, TAP, TNA, FAT, FMO, OPF, LDP, HAU, HAO, HAM, PDE

La hoja NORMA del Excel trae el nombre de cada una.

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
- **Lo único obligatorio siempre** es la factura en XML, el RIPS y el CUV. Los demás soportes dependen del contrato (art. 3 de la Res. 2284). Si uno que falta era exigible, lo decide el auditor con el contrato.

## Lo que el informe no hace

- No corrige ni mueve nada en `Y:` ni en `Z:`: solo lee.
- No decide si un soporte faltante era exigible ni si una glosa procede.
- No cuenta las facturas cuyos archivos no traen el número de factura en el nombre ni en la carpeta.
- **Las devoluciones:** solo se cuentan las que trae la hoja DEVOLUCIONES y las de la columna «DEVOLUCION S/N». Una devolución con una causal que no sea DE16, DE44, DE50 o DE56 se señala aparte, porque la Res. 2284 no la contempla.

## Para quien mantiene esto

- El servicio: `app/services/informe_radicacion_y.py`.
- Las rutas: `app/api/routers/informe_radicacion_y.py`.
- La pantalla: `static/index.html` (`radYCargar`).
- Las pruebas:
  - `tests/test_services/test_informe_radicacion_y.py`;
  - `tests/test_api/test_informe_radicacion_y_api.py`.

  Sus carpetas copian la forma de las rutas reales vistas el 08-10-2026, con números inventados.
