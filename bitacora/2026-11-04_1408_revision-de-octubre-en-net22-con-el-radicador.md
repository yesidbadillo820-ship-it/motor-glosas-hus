### Revisión de las facturas de octubre en net22 con el radicador (04-11)

Yesid corrió la prueba de solo lectura de `tools/radicar_facturacion.py` sobre
`\\172.16.32.83\factura_electronica_net22\202610\FACTURAS_SALUD` y subió
`revision_octubre.csv`, de 27.936 filas.

**Lo que mostró de verdad.**
- **Hay 14.458 facturas, no 27.936.** El radicador cuenta como otra factura la
  subcarpeta `RIPS` de cada una (`HUS571114\RIPS`).
- **No resolvió ninguna entidad:** las 27.936 filas dicen «ENTIDAD_NO_RESUELTA».
  En net22 las carpetas van por factura, sin la EPS. La entidad está en el XML de
  la factura.
- **Lo marcó todo «sin tipificar» y «faltan FEV, RIPS y CUV» sin que faltaran.**
  En net22 los archivos llevan los nombres de la DIAN y del validador:
  - `fv….pdf` y `fv….xml`: la factura;
  - `ad….xml`: el documento adjunto que se le envía a la entidad;
  - `ar….xml`: la respuesta de la DIAN;
  - en la subcarpeta RIPS, el JSON del RIPS, `EnvioDoker…json` y
    `ResultadosDoker…json`, que es el resultado del validador (el CUV, igual que
    lo reconoce el informe de Y:).

  El radicador espera los nombres del ADRES (`FEV_`, `RIP_`).

**Lo que sí sirve.** Juntando cada factura con su subcarpeta RIPS:
- 14.458 facturas de octubre (HUS571114 a HUS585610), por $53.479.794.974 según el
  RIPS;
- **981 sin la subcarpeta RIPS:** sin RIPS ni CUV no se pueden radicar;
- 6 con RIPS y sin el resultado del validador;
- 25 sin el PDF de la factura;
- 27 sin el documento adjunto de la DIAN;
- 1 (HUS571133) solo con el XML: sin la respuesta de la DIAN.

Se le entregó a Yesid `REVISION_FACTURAS_OCTUBRE_NET22.xlsx`, con una hoja por
caso y la carpeta de cada factura. Es un dato de trabajo y no está en el
repositorio.

**La ruta de los PDF (RF-08).** Después, Yesid dio la ruta donde Facturación deja
los PDF: `\\172.16.32.83\factura_electronica_net22\pdf\2026\01` a `…\11`, una
carpeta por mes. Se le pidió un listado de solo lectura de octubre, para ver
cómo se llaman y qué son, antes de leerlos en el informe.

#### PENDIENTE
- El listado de `…\pdf\2026\10`, que lo corre Yesid.

- Que Facturación revise las 981 sin RIPS ni CUV y las demás del Excel.
- Que Yesid confirme qué quiere decir «OK» en el envío (P-169).
- Probar el informe de Y: con lo pendiente (#1067) contra las carpetas reales.

#### LO QUE SIGUE

- **El informe completo con net22.** Lo propuso Claude; falta el visto bueno de
  Yesid, porque tarda en el PC.
  - Que el informe lea también net22, cada factura con su subcarpeta RIPS, y los
    nombres de la DIAN y del validador.
  - Que saque la entidad del XML de la factura y la cruce con la ficha de 146
    entidades por NIT.
  - Que diga qué facturas expedidas todavía no llegan a Y:.
  - Así queda el recorrido entero: expedidas (net22) → en la carpeta de
    Facturación (Y:) → radicadas → glosadas, ratificadas o devueltas.
- **Después, los paquetes por entidad.**

#### CHANGELOG

- Sin cambios de código: análisis del CSV y un Excel entregado fuera del
  repositorio.
