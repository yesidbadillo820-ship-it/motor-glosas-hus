### Al marcar radicada el motor pide el GI y arma su carpeta (24-11) (Claude Code)

**Lo que pidió Yesid.** Dio el GI de la HUS0000574344 (PROTEGER),
**GI-33-5751-2026**, y enseguida: «PERO LA IDEA ES QUE EL MOTOR PIDA ESE DATO
CUANDO YA RADIQUE LA RESPUESTA ANTE LA ENTIDAD Y TENGA LA CARPETA CON LOS SOPORTE
DE EVIDENCIA TAL CUAL SE LOS PASAMOS EN EL FORMATO QUE SACO LO DE LOS
DISPENSARIO». Quedó como G-58 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Cómo quedó (va en el mismo PR #1275):**
- En la Bandeja nueva, «Marcar radicada» trae al final la caja «Carpeta del GI»:
  - el consecutivo del GI o del GR, como lo dio el gestor;
  - lo que se radicó: el pantallazo del portal o del correo, el PDF de la
    respuesta, el ZIP, el JSON…
  Si se llena, al registrar la radicación el motor arma la carpeta y la baja en un
  ZIP. Si todavía no hay GI, se deja vacía.
- Las ya radicadas tienen el botón **«Carpeta del GI»**, para cuando el GI llega
  después, o para agregar otra cosa.
- La carpeta es la del Dispensario (G-53):
  - `<GI>\SOPORTES\HUS574344_<fecha>_<hora>_<n>_<nombre>`: lo que se subió, tal
    cual;
  - `<GI>\<GI>.pdf`: carátula («EVIDENCIAS DE LA RADICACIÓN ANTE LA ENTIDAD»,
    cuántas facturas y folios) y, al pie de cada hoja, «GI · HUS574344» y
    «Página N de M». Un pantallazo va en una hoja carta horizontal, como en el
    GI-33-5738-2026.
- Queda en `D:\USUARIO CARTERA\Documents\<GI>` del PC donde corre el motor, y
  baja también en un ZIP.
- Otra factura con el mismo GI se agrega a la misma carpeta, y el PDF se vuelve a
  armar con todo. El PDF anterior se aparta como «<GI> (anterior …).pdf», y nada
  se pisa (PN-04).
- El consecutivo no se inventa ni se corrige a ojo. «gi 33 5751 2026» pasa como
  GI-33-5751-2026; «5751» no pasa, y el motor dice cómo se escribe.
- El GI queda en la observación de la radicación y en la auditoría (CARPETA_GI).
- La pieza que arma el PDF es la misma del robot del GI
  (`tools/evidencias_a_pdf.consolidar_pdfs`). Ahora la carátula puede contar
  facturas y no documentos: en la primera prueba decía «2 facturas» para una sola
  factura con dos documentos. Se vio al mirar el PDF en imagen.

**Comprobado:**
- `test_la_carpeta_del_gi_al_radicar.py` (30 pruebas):
  - el consecutivo;
  - la carpeta, con la carátula y el pie leídos del PDF;
  - la hoja carta horizontal;
  - otra factura del mismo GI;
  - que no se pise nada;
  - el ZIP;
  - un pantallazo dañado;
  - lo que no sirve;
  - la ruta: 409 sin radicar, 400 con un GI mal escrito, 403 con la de otro
    gestor, 404, y la auditoría;
  - la pantalla.
- La prueba en contra: sin la regla de «primero radicada», o sin apartar el PDF
  anterior, falla su prueba.
- Pasan las 80 del GI, `evidencias_a_pdf` y `carpeta_gi_gr`.
- El PDF se miró en imagen, hoja por hoja.

**Lo que no se probó:** en el PC, con el pantallazo de verdad de GENESIS. Se ve
al radicar la HUS0000574344.

#### PENDIENTE
- La página de siempre («Mis glosas» de `static/index.html`) marca radicada con
  ventanitas de texto, y por ahí no se pueden adjuntar archivos: no pide el GI.
  La carpeta se arma desde la Bandeja nueva.
- «Ya la radiqué a mano», en «Radicar respuestas», es otro camino (la cola del
  robot) y tampoco pide el GI.
- Llenar el control del mes con el GI sigue con «Carpeta del GI o del GR» del
  Centro de robots (OT-10).

#### LO QUE SIGUE
- PROTEGER: después de fusionar, «Marcar radicada» en la HUS0000574344 con el
  número que dé GENESIS, el GI-33-5751-2026 y el pantallazo de GENESIS más el PDF
  y el ZIP que se subieron.

#### CHANGELOG
- `app/services/carpeta_del_gi.py` (nuevo): `consecutivo_valido`,
  `agregar_a_la_carpeta`, `armar_el_pdf`, `zip_de_la_carpeta`,
  `raiz_de_las_carpetas` (`CARPETA_DE_LOS_GI` la cambia).
- `app/api/routers/glosas.py`: `POST /glosas/{id}/carpeta-gi` (multipart: consecutivo y
  archivos), que devuelve el ZIP.
- `static/v2/v2-bandeja.js`: `camposDelGI`, `datosDelGI`, `armarCarpetaDelGI` y
  `carpetaDelGI`; el botón «Carpeta del GI» de las radicadas.
- `tools/evidencias_a_pdf.py`: `consolidar_pdfs(…, cuantas_facturas=, que_trae=)`.
  Sin esos dos, todo queda igual.
- `tests/test_services/test_la_carpeta_del_gi_al_radicar.py` (nueva).
- `docs/DECISIONES_DEL_AUDITOR.md`: G-58.
