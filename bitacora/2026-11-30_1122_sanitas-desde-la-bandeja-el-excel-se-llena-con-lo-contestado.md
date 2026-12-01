### SANITAS desde la Bandeja: el Excel se llena con lo contestado (30-11) (Claude Code)

Yesid, el 30-11-2026, después de ver lo de Salud Total: «este mismo sistema se podria
implementar con sanitas que es por correo y toca reponder el excel que ellos envian voy
a pasarle un excel de ejemplo». Escogió dos cosas (PN-91):
- para ACEPTA y NO_ACEPTA, «Le paso uno respondido». Mandó el de la HUS557819;
- en OBSERVACIONES_RESPUESTA_GLOSA, **el escrito entero**, el mismo del PDF.

Va en el mismo PR que lo de Salud Total (rama `opencode/salud-total-bandeja`), porque
usa la misma ventana y el mismo cruce.

**Lo que mostró el Excel respondido** (HUS557819, 70 renglones, todos SO3601,
$ 6.710.046):
- ACEPTA va en 0, como número;
- NO_ACEPTA lleva lo glosado de cada renglón, como número, aunque SANITAS manda el
  valor glosado como texto;
- OBSERVACIONES_RESPUESTA_GLOSA lleva el mismo escrito en los 70, en un solo renglón
  (587 letras).

**Lo que se hizo:**
- **La ventana de «Marcar radicada» de SANITAS llena el Excel.** Trae «El Excel para
  SANITAS»: se sube el `900006037.xlsx` que mandó SANITAS, «🔎 Revisar qué va» dice
  factura por factura si se llena y qué falta, y «⬇ Descargar el archivo» baja el mismo
  Excel, con el mismo nombre, lleno. Se adjunta al correo de la respuesta.
- **Solo se llenan las tres columnas**, con la respuesta del grupo de cada renglón en la
  Bandeja: lo aceptado, lo no aceptado y el escrito entero. El cruce es el de Salud
  Total: el código de glosa y la observación de SANITAS, que llega sin espacios
  («SEOBJETAGLUCOMETRIA…»).
- **No toca nada más:** ni renglones, ni valores, ni lo que ya esté escrito en esas tres
  columnas.
- **No sale a medias:** si un renglón no tiene una respuesta segura, el Excel no se
  llena y la ventana dice cuál falta (lo propuso Claude).
- **Comprobado contra el Excel real:** con el respondido de la HUS557819 en blanco y un
  libro simulado como lo deja el bot de OBJECIONES, el motor lo devolvió igual: 70
  renglones llenos y 0 celdas distintas de 4.686, ni en valor ni en tipo. El Excel real
  no entra al repositorio, porque trae datos de pacientes.
- La ventana quedó con una sola sección para las dos entidades (`ARCHIVO_DE_LA_ENTIDAD`
  en `static/v2/v2-bandeja.js`). Lo de Salud Total funciona igual.

#### PENDIENTE
- **Lo decide Yesid:** lo que propuso Claude en PN-91:
  - el Excel no se llena a medias, ni siquiera si trae varias facturas y una sola está
    incompleta;
  - un renglón en $ 0 sin grupo en el libro queda sin respuesta;
  - el archivo sale con el mismo nombre con que llegó.
- **Probarlo en el PC** con un Excel nuevo de SANITAS y su factura contestada en la
  Bandeja.

#### LO QUE SIGUE
- **Que el correo del motor lleve el Excel lleno adjunto.** Hoy, en «Marcar radicada»
  de SANITAS, el Excel se baja y se adjunta a mano. El envío del motor
  (`enviar_la_respuesta`) todavía no recibe adjuntos aparte del PDF.

#### CHANGELOG
- `app/services/sanitas_desde_la_bandeja.py` (nuevo): `armar` lee el Excel por el
  nombre de sus columnas, cruza cada renglón con la Bandeja y llena las tres columnas;
  `es_de_sanitas` deja fuera a COLSANITAS; `ExcelMalo` dice por qué un archivo no es el
  de SANITAS.
- `app/services/salud_total_desde_la_bandeja.py`: `_parecidas` compara sin espacios y
  admite el servicio delante de la observación; `responder` recibe `texto` («corta» o
  «entero») y `plantilla`; `glosa_del_libro` recibe la entidad.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/sanitas/excel` (revisa o, con
  `?descargar=1`, baja el Excel; 409 si no se llenó).
- `app/models/schemas.py`: `ExcelDeSanitasOut` y `FacturaDelExcelDeSanitasOut`;
  `CanalDeLaVentanaOut` con `sanitas`.
- `app/services/bandeja_glosas.py`: el canal de la ventana dice `sanitas`.
- `static/v2/v2-bandeja.js`: `ARCHIVO_DE_LA_ENTIDAD`, `archivoDeLaEntidad`,
  `pasosDelArchivo`, `prenderElArchivo` y `resumenDelArchivo`, para Salud Total y
  SANITAS.
- Pruebas: `tests/test_services/test_sanitas_desde_la_bandeja.py` (13, con un Excel
  inventado de 66 columnas y sin pacientes) y
  `tests/test_frontend/test_salud_total_en_marcar_radicada.py` (5, ahora para las dos
  entidades).
- `docs/SALUD_TOTAL_DESDE_LA_BANDEJA.md`: sección SANITAS; `docs/DECISIONES_DEL_AUDITOR.md`:
  PN-91.
