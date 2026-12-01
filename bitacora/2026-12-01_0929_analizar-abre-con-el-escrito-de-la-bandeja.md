### «Analizar» abre la glosa con el mismo escrito que muestra la Bandeja (01-12)

**Lo que pasó.** Con la HUS0000577048 (PPL), Yesid abrió la glosa desde la Bandeja con
«Abrir en Analizar» y le salió el letrero «GLOSA REQUIERE SOPORTES — pendiente de
análisis con IA», con el botón «Analizar ahora». En la Bandeja la misma glosa salía
«Listo para radicar», con el escrito completo. Sus palabras: «SI YO YA LA TENGO
CONTESTADA PORQUE CUANDO SE ABRE EN ANALIZAR SALE SIN EL CONTENIDO QUE YA TRAE DESDE
BANDEJA DE GLOSAS».

**La causa.** La factura tiene una glosa «del libro» (la #9458) y seis conceptos. Las
respuestas, entre ellas los textos de la médica que se pegaron esa mañana, están en los
conceptos.
- La glosa del libro guardó como escrito propio el letrero de «requiere soportes»,
  porque pasa de $ 2 millones.
- La ficha de la Bandeja ya sabía que en ese caso el escrito es el de los conceptos
  (PN-82), y lo decía: «La glosa no tenía el escrito a la mano: este es el de los
  conceptos de la glosa».
- «Analizar» pintaba solo el escrito propio de la glosa, o sea el letrero.

**Lo que se hizo.** «Analizar» usa ahora la misma regla de la ficha, con el mismo código.
- Si la glosa del libro no tiene un escrito propio al día, pinta el de sus conceptos (o
  su última versión guardada) con el título «📜 Dictamen ya generado».
- Debajo dice de dónde salió: «este es el de los conceptos de la glosa, el mismo de la
  Bandeja».
- Ahí no se ofrece «✍ Corregir a mano», porque cada concepto se corrige en su renglón.
  Sí están «📋 Respuesta de DGH» y «Copiar texto».
- Lo guardado en la glosa no se toca: es solo lo que se ve al abrirla.

**Prueba.** `tests/test_api/test_analizar_abre_el_escrito_de_la_bandeja.py`, con 5 pruebas
que fallan sin el arreglo:
- con el letrero y los conceptos contestados, la ruta trae el escrito de los conceptos;
- con un escrito propio más nuevo, no trae otro;
- sin conceptos contestados, queda el letrero;
- la pantalla pinta ese escrito y no ofrece corregirlo a mano.

#### PENDIENTE
- **Verlo en el motor del hospital** con la HUS0000577048, después del autodespliegue.
- **«⚡ Analizar todos» vuelve a pasar por la IA los conceptos que ya tienen la respuesta
  de la médica**, y la cambia por un escrito de la IA. La ventana de confirmar no lo
  avisa. Se le preguntó a Yesid si «Analizar todos» debe saltarse esos renglones. Lo
  de antes no se pierde: queda en las versiones, y se puede volver a subir el trámite
  con «📋 Respuesta de DGH».

#### LO QUE SIGUE
- La respuesta de Yesid sobre «Analizar todos».

#### CHANGELOG
- `app/services/bandeja_glosas.py`: `escrito_de_la_ficha(db, glosa)`, que usa
  `_escrito_guardado`, la misma regla de la ficha.
- `app/api/routers/glosas.py` (`GET /glosas/{id}`) y `app/models/schemas.py`
  (`GlosaExpedienteOut`): `escrito_guardado` y `escrito_fuente`. El contrato pasa de 38 a
  40 campos (`tests/test_api/test_contratos_de_respuesta.py`).
- `static/index.html`:
  - `responderGlosa` pinta `escrito_guardado` cuando viene `escrito_fuente`;
  - `_respuestaDGHAlDia` vuelve a leer ese escrito después de guardar desde la tarjeta.
