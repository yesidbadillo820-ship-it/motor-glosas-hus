### ADRES 31112: 35 de 37 completas y limpias, y las notas crédito contra la hoja de anuladas (17-11)

**Lo que pasó el 17-11-2026, hacia las 3:50 p. m.** Yesid corrió todo el
paquete con `--aplicar --publicar --limpiar` (versión `17-11-2026-D`) y pegó la
pantalla.

**El resultado, según la pantalla.**
- **35 de las 37 facturas quedaron completas, comprobadas y limpias**: en su
  carpeta de `4. SOPORTES` quedan solo los finales.
- **Pasaron las dos que faltaban**: la HUS461969 (37 + 5 páginas) y la
  HUS465872 (637 + 12). Eran las de las páginas que «no se veían igual».
- **Las 33 de antes no cambiaron.** Se cotejaron las páginas de cada folio con
  las de la corrida anterior, una por una: son las mismas. Ninguna repitió
  soportes.
- **La limpieza**: salieron 71 archivos sueltos en esta corrida y 9 en la
  prueba, 80 en total, a `4. SOPORTES - ANTERIOR 17-11-2026`. La cuenta de cada
  carpeta coincide con los sueltos que traía el inventario.
- **HUS461890 y HUS464163**: quedaron con la portada nueva en el folio de los
  soportes (45 y 73 páginas). Siguen pendientes por la factura.
- La HUS468465 armó otra vez su folio de factura, con las mismas 13 páginas,
  como se esperaba. Ya está corregido en la versión E (PR #1182).

**Lo que mostró la hoja «NUEVA - ANTIU».** Es la hoja del
`ReporteGlosasReclamPJ_PAQUETE 31112.xlsx` de la carpeta `SOPORTES` del
paquete: cada factura nueva con la factura anulada que reemplaza (38
renglones). Se cruzó con la nota crédito de cada folio:
- **En 31 facturas la nota del folio es la de su factura anulada.**
- **HUS462372 lleva la nota equivocada.** Su folio trae la nota de la
  HUS312780, que es la anulada de la HUS461861. La suya es la HUS325617, y
  ningún archivo del paquete la nombra. Así venía en el folio del gestor.
- **HUS464163**: la nota suelta `265326.pdf` nombra la HUS258036, que sí es su
  anulada. Es su nota. El bot no la metía porque no tenía cómo saberlo.
- **Tres folios de factura no llevan nota crédito**, porque el gestor no la
  dejó: HUS465452 (anulada HUS334390), HUS465590 (HUS251609) y HUS465872
  (HUS319308).
- **HUS468889**, aclarada: la nota de su folio (HUS252051) es la correcta.
  `CRRPNota.pdf` (HUS267378) no es de esta factura.
- La HUS461922 está en la hoja y no en los soportes: el ADRES la aprobó entera
  (bitácora del 12-11), por eso no tiene expediente.

**Lo que no está comprobado.** Si la HUS461969 y la HUS465872 pasaron por la
comprobación pieza por pieza o por la de siempre: la pantalla no lo dice; está
en las observaciones del control, que no se subió.

**Lo que se hizo** (`tools/expedientes_adres.py`, versión `17-11-2026-F`). El
bot lee esa hoja solo, de la carpeta `SOPORTES` del paquete (o con
`--anuladas`), y con ella decide la nota crédito de cada folio:
- la de su anulada, del folio del gestor o suelta en la carpeta, entra. Con
  esto la **HUS464163** queda completa: entra `265326.pdf`;
- la de otra anulada no entra. La **HUS462372** se arma otra vez sin la nota
  ajena, y su folio actual (con la nota de la HUS312780) pasa a la carpeta de
  lo anterior. Se avisa que falta la suya. Lo decidió Yesid: se le preguntó
  antes de subirlo, porque cambia un folio ya publicado, y escogió «Quitarle la
  nota ajena». Va con el pedido de la mañana: «No incorporar soportes de una
  factura a otra»;
- el folio sin nota se avisa y se cuenta en el resumen: «Sin la nota crédito
  de su factura anulada». Con la HUS462372 son cuatro;
- lo ya publicado y correcto no se arma ni se mueve (hay una prueba de eso).
Se comprobó que lee bien el Excel de verdad: 38 facturas, con los ceros
(«HUS0000464163»). El reporte original del ADRES, que no trae esa hoja, no da
nada. Pruebas del bot: de 179 a 189.

#### PENDIENTE

- **Correr la versión F** en el PC con el mismo comando. Debe decir al comienzo
  «Anuladas   : …ReporteGlosasReclamPJ_PAQUETE 31112.xlsx (38 facturas)». La
  HUS464163 debe quedar completa y la HUS462372 armarse de nuevo, sin la nota
  ajena.
- **Las cuatro sin nota** (HUS462372, HUS465452, HUS465590, HUS465872): Yesid
  decide si van sin nota o hay que conseguirlas. Si aparecen, se dejan en la
  carpeta de cada factura, con cualquier nombre, y se corre otra vez.
- **HUS461890**: volver a sacar el PDF de la factura; la hoja 2 es de la
  HUS461980.
- Yesid borra `4. SOPORTES - ANTERIOR 17-11-2026` cuando esté conforme. Ahí
  quedan también el folio viejo de la HUS462372 y la nota de la HUS468889 que
  no es suya.
- Sigue sin resolver: el FACOSTE aparte o dentro del folio, y los cuatro
  folios de OSCAR con soportes de más.

#### LO QUE SIGUE

1. Yesid fusiona el PR, actualiza el PC y corre el mismo comando.
2. Se revisa la pantalla: la HUS464163 completa y las cuatro sin nota avisadas.

#### CHANGELOG

- `tools/expedientes_adres.py` (`VERSION = "17-11-2026-F"`):
  - `leer_anuladas()` y `hallar_anuladas()`: la hoja de la factura nueva contra
    la anulada, del `SOPORTES\ReporteGlosasReclamPJ*.xlsx` o de `--anuladas`;
  - `Expediente.anulada` y `Expediente.sin_nota`; `Paquete.anuladas`;
  - `_extras_de_la_factura()`: la nota suelta de su anulada entra; la de otra
    factura se avisa y ya no deja la factura pendiente;
  - `planear_factura()`: la nota del folio del gestor que es de otra anulada no
    entra; el folio sin nota se avisa;
  - el resumen («Sin la nota crédito de su factura anulada»), el control, el
    inventario (`anuladas`, `factura_anulada`) y el LEEME.
- `tests/test_tools/test_expedientes_adres.py`: de 179 a 189 pruebas.
- `tools/README_expedientes_adres.md` y `docs/DECISIONES_DEL_AUDITOR.md` (AD-24).
