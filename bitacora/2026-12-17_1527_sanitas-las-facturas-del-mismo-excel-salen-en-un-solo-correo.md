### SANITAS: las facturas del mismo Excel salen en un solo correo, y «Enviar igual» llena el Excel (17-12)

**Lo que pasó.** Yesid: «vamos con sanitas» (HUS0000585496, $ 18.992.698, venció el
16-12).
- El PDF de su respuesta, que subió al chat, está completo:
  - 19 hojas, 9 conceptos y 22 renglones, todos con RE9901 y $ 0 aceptado;
  - sin la sección de «conceptos que este documento no responde»;
  - los SO2103 contestan la autorización con el registro del RIPS y las páginas de los
    soportes.
- Pero el motor no podía enviarlo, por dos razones:
  1. El `900006037.xlsx` que mandó SANITAS trae 56 renglones de **dos facturas**: 39 de la
     HUS585496 y 17 de la **HUS581265**. El motor contestaba «Ese Excel trae también la
     HUS581265… Bájelo lleno y envíe el correo usted». Es el camino a mano que Yesid no
     acepta.
  2. Con el escrito NO LISTO, el Excel no se llenaba aunque el gestor oprimiera «Enviar
     igual» (G-79): esa decisión no llegaba al paso del Excel.

**Lo que se hizo.**
- Desde «Marcar radicada» de una factura de SANITAS, las demás facturas del mismo Excel que
  están en la Bandeja salen en **el mismo correo**:
  - el mismo GI;
  - un PDF por factura, con el número de la factura por nombre (dos no pueden llamarse
    como el GI);
  - el Excel lleno con todas;
  - todas quedan radicadas con el GI.
  - Es el paquete de PN-87, que ya existía para «Radicar respuestas por entidad»; ahora
    también lleva el Excel.
- Si una factura del Excel no está en la Bandeja, o le falta respuesta, no sale nada y el
  aviso dice cuál. Ya no dice «envíe el correo usted».
- **«Enviar igual» llena el Excel** aunque el escrito esté NO LISTO. Un renglón sin
  respuesta sí frena: lo que no se contesta, la entidad lo da por aceptado.
- Si el freno es un NO LISTO de otra factura del mismo Excel, la ventana pregunta ahí
  mismo si se envía igual.

#### PENDIENTE
- En el PC, después de fusionar y del autodespliegue:
  - Bandeja → **HUS0000581265** (SANITAS): que esté y que esté contestada («Analizar
    todos»).
  - Bandeja → HUS0000585496 → «Marcar radicada» → el GI → «El Excel para SANITAS»: subir
    el `900006037.xlsx` → «🔎 Revisar qué va» → «Enviar a SANITAS», o «Enviar igual a
    SANITAS» si sale NO LISTO.

#### LO QUE SIGUE
- Salud Mía 586304 y 586319, por correo, desde «Marcar radicada».

#### CHANGELOG
- `app/services/sanitas_desde_la_bandeja.py`: `facturas_del_excel()` nueva.
- `app/services/envio_de_la_respuesta.py`:
  - `_con_las_otras_del_excel()` nueva, y `enviar_la_respuesta` la usa;
  - `_el_excel_de_la_entidad` acepta varias facturas y `aunque_no_listo`;
  - `armar_el_correo_del_paquete` lleva `otros` (el Excel).
- `static/v2/v2-bandeja.js`:
  - el aviso antes de enviar dice que las del mismo Excel salen juntas;
  - con un freno NO_LISTO, ofrece enviar igual.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: SANITAS con varias facturas.
- Pruebas: `tests/test_services/test_sanitas_dos_facturas_en_un_excel.py` (10).
