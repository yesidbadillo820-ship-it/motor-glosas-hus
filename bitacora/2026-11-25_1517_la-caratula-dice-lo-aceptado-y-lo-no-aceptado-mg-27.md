### La carátula dice lo aceptado y lo no aceptado, en la respuesta y en el GI (MG-27) (25-11) (Claude Code)

**Lo que pidió Yesid el 25-11-2026** (MG-27): «la idea es que se vayan con el pdf del
MOTOR DE GLOSAS para todas las entidades hasta las de correo, al principio de la
respuesta llevar como una caratula con los valores aceptados y no, porque si tenemos
una factura con 1000 items y de igual el del GI al principio tenga en su caractula
las facturas lo que se acepto com un resumen pequeño contable del envio».

**Lo que quedó hecho:**

1. **La carátula del PDF de la respuesta.**
   - Su ficha dice tres valores: lo que el documento responde, lo aceptado y lo no
     aceptado (lo objetado menos lo aceptado).
   - Con 25 conceptos o menos, los lista uno por renglón: código, objetado,
     aceptado, no aceptado, respuesta y consecutivo, con el total.
   - Con más de 25, los agrupa por código de glosa: cuántos renglones son, lo
     objetado, lo aceptado, lo no aceptado y las respuestas, con el total.
   - Así, una factura de 1.000 renglones cabe en la carátula: se probó, y es una
     hoja.
   - Si una hoja junta varios renglones con la misma respuesta (MG-24), la ficha
     dice cuántos renglones responde.
2. **El consolidado del lote ya no se corta en 50 conceptos.**
   - Ahora acepta hasta 1.500. Una factura de SALUD TOTAL contributivo trae
     1.328 renglones.
   - Pasado el tope, lo dice en una frase: «Son 1.501 conceptos y el consolidado se
     arma con máximo 1.500 por vez».
3. **La carátula del PDF del GI** («Carpeta del GI» en la Bandeja).
   - Primero va un cuadro con los totales del envío: facturas, objetado, aceptado y
     no aceptado. Siempre cabe en la primera hoja.
   - Debajo va el detalle por factura. Si son muchas, sigue en otra hoja con sus
     títulos, y las hojas de la carátula no cambian la numeración de las demás.
   - Las facturas son la que se está radicando y las que ya llevan ese GI. El dato
     sale de la observación de la radicación, donde lo anota «Carpeta del GI».
   - Lo que el motor no sabe sale «sin dato» y no en cero. Pasa en dos casos:
     - una factura que se marcó radicada sin respuesta en el motor (P-238);
     - una factura que tiene soportes en la carpeta, pero que en el motor no está
       con ese GI.
   - **Sin párrafo de notas debajo del cuadro.** La primera muestra traía tres
     renglones que explicaban de dónde salen los valores, qué es «sin responder» y
     qué es «sin dato». Yesid los vio y dijo: «quitale este parrafo». Quedó en el
     registro, dentro de MG-27.
   - Si el resumen no se puede armar, la carpeta igual se arma. La Bandeja avisa
     que el PDF salió sin el resumen.
   - Los demás GI no cambian: el de `tools/carpeta_gi_gr.py` y el robot del
     Dispensario.

**Cómo se comprobó:**
- 33 pruebas nuevas. Contra el motor de antes (`859f8f8c`) fallan 31; las otras 2
  cuidan lo que no debía cambiar. Una de las 33 comprueba que el párrafo de notas no
  vuelve a la carátula del GI.
- Se miraron con los ojos las carátulas de 4 conceptos, de 66 conceptos y del GI con
  3 y con 60 facturas.
- Antes de quitar el párrafo, pasaban las 3.091 pruebas de los 112 archivos que
  tocan estos módulos. La batería completa se corrió después, sobre el último
  cambio (el resultado está en el PR).

**En el registro** (`docs/DECISIONES_DEL_AUDITOR.md`):
- MG-26: la respuesta de la médica en las CL, también en el MASIVO;
- MG-27: esto mismo;
- P-160: la confirmación de SANITAS;
- PRI-26: el plan de las entidades por correo;
- PRI-27: primero las EPS, y SURA para después.

#### PENDIENTE
- **Que Yesid vea las dos carátulas en un PDF de verdad.** Puede ser una factura de
  FAMISANAR (la respuesta) y la Carpeta del GI de la próxima radicación. El arreglo
  del formato (uno por renglón hasta 25, por código desde 26, el cuadro del GI) lo
  propuso Claude.
- **MG-26:** recibir en el motor el trámite de la médica de una CL (el PDF o el
  Excel de DGH), con el aviso de datos de terceros y de códigos que no cuadran.
  SURA queda para después (PRI-27).

#### LO QUE SIGUE
- FAMISANAR ×2, que vence el 27-11: «Analizar todos» y la salida, y el canal (correo
  con el oficio del GI o SIIFA).
- Después: SALUD MIA, SALUD TOTAL subsidiado, SANITAS por correo (PRI-26) y SALUD
  TOTAL contributivo.

#### CHANGELOG
- `app/services/dictamen_pdf.py`:
  - `_portada_del_consolidado`: la ficha con lo aceptado y lo no aceptado, y los
    renglones;
  - el índice uno por renglón hasta `LIMITE_DEL_INDICE` (25), y por código de glosa
    después;
  - los números con punto de miles (`_miles`).
- `app/api/routers/glosas.py`:
  - `/lote/consolidado.pdf`: el tope es `TOPE_DEL_CONSOLIDADO` (1.500), y pasado el
    tope lo dice en una frase;
  - `/{id}/carpeta-gi`: le manda a la carátula las filas del GI
    (`filas_del_gi`). Si fallan, la carpeta igual se arma y devuelve la cabecera
    `X-Sin-Resumen-GI`.
- `app/services/carpeta_del_gi.py`: `FilaDelGI`, `filas_del_gi` y
  `resumen_del_envio`; `armar_el_pdf` y `agregar_a_la_carpeta` reciben `resumen`.
- `tools/evidencias_a_pdf.py`: `ResumenDelEnvio` y `_caratula_con_resumen`;
  `consolidar_pdfs` recibe `resumen`. Sin él, la carátula es la de siempre.
- `static/v2/v2-bandeja.js`: el aviso de `X-Sin-Resumen-GI`.
- `tests/test_services/test_la_caratula_lleva_lo_aceptado.py`: 33 pruebas.
