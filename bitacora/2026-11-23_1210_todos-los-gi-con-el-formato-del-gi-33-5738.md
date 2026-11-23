### Todos los GI con el formato del GI-33-5738-2026 (23-11)

**Lo que pidió Yesid el 23-11-2026.** Subió el GI-33-5738-2026.pdf y escribió:
«que todos los GI que saquemos ya sean por comandos o por el motor que es lo que
vamos hacer ahora, tenga asi este mismo formato que se vean asi, con caractula
con numero de factura asi bien organizado».

**Cómo es el 5738** (se abrió el PDF para mirarlo):
- 57 hojas, carta horizontal;
- la primera es la carátula: el GI, «EVIDENCIAS DE RESPUESTA EN EL PORTAL», el
  hospital, «56 pantallazos de cierre, uno por factura» y la fecha;
- en cada hoja, al pie, el GI y la factura a la izquierda
  («GI-33-5738-2026 · HUS571284») y «Página 1 de 56» a la derecha.

Lo arma `tools/evidencias_a_pdf.py` con `--gi`, y es el que usa
`armar_gi_notificacion.py`.

**Quién arma un GI y cómo quedó cada uno:**

| Quién lo arma | Antes | Ahora |
|---|---|---|
| `armar_gi_notificacion.py` (GI de la notificación, Dispensario y COOSALUD) | `<GI>.pdf` con carátula y pie | Igual: de ahí salió el 5738. No se tocó. |
| El robot del lote del Dispensario (`bot_lote_dispensario.py`) | `<GI>_EVIDENCIAS.pdf`, sin carátula ni pie | `<GI>.pdf`, como el 5738 |
| El GI del motor («Centro de robots» → «Carpeta del GI o del GR», `carpeta_gi_gr.py`) | Ningún PDF: los trámites de DGH sueltos en SOPORTES | Además, `<GI>_SOPORTES.pdf`: los trámites en un solo PDF, con carátula y pie |

**Los dos nombres los escogió Yesid** ese mismo día, cuando se le preguntó:
- para el del motor, «GI-…_SOPORTES.pdf (Recomendado)», porque el oficio ya se
  llama `<GI>.pdf` y no deben chocar;
- para el del Dispensario, «GI-….pdf, como el 5738 (Recomendado)». Así queda
  resuelta la pregunta abierta P-27.

Quedó anotado como G-53 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Cómo queda el PDF del motor (`<GI>_SOPORTES.pdf`):**
- Va al lado del oficio, en la carpeta del GI. Si se pide `--copiar`, también
  llega a Z:, y allá no reemplaza nada, como todo lo de ese robot (OT-10).
- La carátula tiene el tamaño de la primera hoja. Dice «SOPORTES DE LA
  RESPUESTA A LAS GLOSAS», cuántas facturas y cuántos folios trae.
- Cada hoja del trámite se achica lo justo para dejar libre la franja del pie.
  Así, el GI y la factura no tapan nada del documento.
- Las facturas van en el orden de la lista que se le dio al robot.
- Un trámite dañado no tumba el paquete. Queda por fuera, y el informe del
  robot dice cuál fue.
- En `--ensayo` solo avisa cuántos trámites llevaría, y no escribe nada.

Lo de las tres últimas viñetas lo propuso Claude.

**Lo que no se tocó:** el Word de pantallazos de COOSALUD
(`tools/evidencias_a_word.py`) sigue igual. No es el PDF del GI. Si Yesid quiere que
también lleve carátula, es otro cambio.

**Qué se probó (en la nube, con datos inventados):**
- `test_carpeta_gi_gr.py`: 26 pruebas, todas pasan. 4 son nuevas: la carátula
  y el pie; el ensayo, que no escribe; que con `--copiar` llegue a Z:; y que un
  trámite dañado se avise y no tumbe el paquete. Para eso, las pruebas ahora
  arman PDF de verdad, en vez de archivos que solo decían «%PDF».
- `test_bot_lote_dispensario.py`: 18 pruebas, todas pasan. 2 son nuevas:
  - el PDF se llama `<GI>.pdf` y trae la carátula y el pie. Solo entran los
    pantallazos de hoy y de esas facturas. Esta prueba falla con el código de
    antes;
  - sin pantallazos de hoy, no hay PDF.
- Las vecinas: `test_evidencias_a_pdf.py`, `test_armar_gi_notificacion.py`, el
  catálogo de robots y el lote sin contrato. En total, 306 pruebas pasaron.
- Se armó a mano un `_SOPORTES.pdf` de prueba y se miró cómo quedaba: la
  carátula derecha, como la del 5738, y el pie «GI-33-5679-2026 · HUS554729 …
  Página 1 de 4».

#### PENDIENTE
- Probarlo con un GI de verdad en el PC de cartera (punto 12: una prueba
  sintética no basta). El primer GI que se arme con el motor o con el robot del
  Dispensario se abre y se compara con el 5738.
- El Word de COOSALUD (`evidencias_a_word.py`): si debe llevar carátula, lo
  decide Yesid.

#### LO QUE SIGUE
- Seguir con el bloque 1 del encargo del 23-11 (`opencode/visual-premium`).

#### CHANGELOG
- `tools/evidencias_a_pdf.py`:
  - `_caratula()` recibe el título y el renglón de detalle;
  - `_pie()` escribe «GI · factura»;
  - `consolidar_pdfs()` es nueva: une PDF con PyMuPDF, con la carátula de
    reportlab del tamaño de la primera hoja, cada hoja achicada con
    `show_pdf_page` y el pie con `insert_text`. Devuelve
    `(hojas, dañados)`.
- `tools/carpeta_gi_gr.py`: `armar_pdf_de_soportes()` se llama después de
  `armar()`. En ensayo no escribe, y si falta una librería lo dice. Además,
  agrega el PDF al plan, para que `--copiar` lo lleve.
- `tools/glosas_dispensario/bot_lote_dispensario.py`: `evidencias_a_pdf()` usa
  `consolidar()` de `tools/evidencias_a_pdf.py` (antes, Pillow) y escribe
  `<GI>.pdf`.
- `app/services/bots_hus.py`: el texto del robot «carpeta-gi-gr» nombra
  `<GI>_SOPORTES.pdf`.
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: el paso 7 dice el nombre nuevo.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-53 nueva, y P-27 resuelta.
- Pruebas: `tests/test_tools/test_carpeta_gi_gr.py` (PDF de verdad, más 4
  nuevas) y `tests/test_tools/test_bot_lote_dispensario.py` (2 nuevas).
