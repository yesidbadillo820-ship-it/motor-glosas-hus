### D.A.N.Y tapaba el aviso «Borrador no enviado» en «Analizar» (02-12)

**Lo que se vio.** Yesid mandó dos capturas del PC de cartera (3:21 p. m.), ya con el D.A.N.Y
de los dos brazos:

- En la primera, con un resultado abierto, el muñeco estaba al lado de la caja y no tapaba nada.
- En la segunda, estaba el aviso «Borrador no enviado. Hay un dictamen en progreso de hace 2 min.
  ¿Quiere restaurarlo?» encima de la caja. El muñeco se sentaba encima del aviso y le tapaba la
  letra.

**La causa.** D.A.N.Y escoge dónde sentarse (desde el 20-11): encima de la caja si cabe; si no,
al lado; y si tampoco, la caja baja lo justo. Pero «cabe» solo quería decir que no quedara cortado
por el borde de la pantalla: no miraba si encima había algo. El aviso del borrador va justo encima
de la caja (desde el 19-10). Ya pasaba con el D.A.N.Y plano, que también tapaba el aviso. Con el
muñeco de 130 puntos se notó más.

**El arreglo.** Antes de sentarse encima, D.A.N.Y mira lo que está pintado encima de la caja, en
la franja de su cuerpo: un aviso, una pastilla o una letra. Si algo le estorba, se sienta al lado.
En una pantalla angosta, donde al lado no cabe, la caja baja lo justo. No cuentan el blanco que
rodea el saludo, que va centrado, ni lo escondido. Cuando el aviso se va («Restaurar» o
«Descartar»), vuelve encima.

**Cómo se comprobó.** En el motor de prueba completo, con Navidad y un borrador de hace 2 minutos:

- antes del arreglo, el muñeco tapaba el aviso en toda su altura, como en la captura;
- con el arreglo, se sienta al lado y el aviso se lee completo. Con «Descartar», vuelve encima;
- con la pastilla larga del PC («En el hospital: 6.177 glosas con el plazo ya vencido · 175
  vencen en 3 días o menos») y sin aviso, sigue encima y no la tapa.

Las dos pruebas nuevas fallan con el código de antes: el D.A.N.Y plano tapaba 3.920 puntos del
aviso, y el muñeco 3D, 10.140.

Yesid fusionó el PR #1391 el mismo 02-12 (4:09 p. m.). El autodespliegue lo lleva al PC de
cartera.

#### PENDIENTE

- Que Yesid lo vea en el PC de cartera cuando el autodespliegue baje el cambio.

#### LO QUE SIGUE

- Nada más de este frente.

#### CHANGELOG

- `static/glosin.js`: `libreEncima()` y `pintaFondo()`. Para el sitio de encima, `acomodar()`
  toma lo menor entre el borde que recorta y lo primero pintado encima de la caja, en la franja del
  cuerpo de D.A.N.Y (del 20 % al 80 % de su ancho). Cuenta como pintado una caja con fondo, borde o
  sombra, y un renglón de letra (medido con `Range.getClientRects`). Recorre los hermanos de
  arriba de la caja y los de sus contenedores, hasta el que recorta. Salta lo de menos de 2 × 2
  puntos (la etiqueta para lectores de pantalla), lo invisible y lo transparente, y mira 400 cosas
  como mucho.
- `tests/test_frontend/test_glosin_el_robotcito.py`: `test_no_tapa_el_aviso_del_borrador`, con el
  aviso de verdad de la página de siempre (un borrador guardado en el navegador) y «Descartar».
- `tests/test_frontend/test_dany_en_3d.py`: `test_no_tapa_lo_que_esta_pintado_encima_de_la_caja`,
  con el muñeco de 130. Con el saludo centrado sigue encima; al llegar el aviso se sienta al lado sin
  taparlo; y cuando el aviso se va, vuelve encima.
