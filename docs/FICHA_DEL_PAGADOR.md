# La ficha del pagador (F3 del plan único)

**Qué es.** En la ficha de cada glosa, en la Bandeja de la página nueva, debajo de «El
caso», sale la tarjeta **«Lo que exige la entidad»**. Dice cinco cosas de la entidad de
esa glosa: el **formato**, los **soportes**, el **canal**, el **plazo** y la
**cláusula**. Debajo de cada dato va, en letra pequeña, el archivo de donde salió.

Lo pide el plan único del 01-12-2026 (F3): «un endpoint de lectura y una tarjeta con qué
exige esa entidad: formato, soportes, canal, plazo y cláusula, con el archivo de donde
salió cada dato. Entidad sin perfil dice «sin ficha», no tarjeta vacía ni error.»

La tarjeta solo lee. No cambia nada de la glosa ni de la entidad.

## De dónde sale cada dato

La tarjeta no tiene datos propios. Lee los registros que el motor ya tenía, y por eso no
puede decir algo distinto de lo que dicen ellos:

| Campo | Qué dice | De dónde sale |
|---|---|---|
| Formato | Cómo se entrega la respuesta (por correo, en lote o en el portal) y cómo se arma el paquete de la factura | `app/data/correo_de_respuesta_de_glosas.json` (la plantilla de correos), `app/services/perfiles_lote.py` (el robot que carga el Excel del lote), `app/services/radicacion_eps.py` (el robot que escribe la respuesta en el portal) y `data/perfiles_radicacion.json` (el paquete de la factura) |
| Soportes | Los obligatorios para radicar la factura, los que pide además esa entidad y los que se esperan según los servicios | `data/perfiles_radicacion.json`, el mismo que usa `tools/radicar_facturacion.py`. Los nombres de los soportes son los del Anexo Técnico 2 de la Res. 2284 de 2023 |
| Canal | Por dónde se contesta: portal con robot, portal que radica una persona, plataforma, correo, FTP o físico, con la dirección web y los correos | `tools/suite_cartera_hus/config/entidades.json` (la ficha de entidades de Cartera, sacada de RADICAR_FACTURAS_ENTIDADES.xlsx), por medio de `radicacion_entidades.canal_de`, el mismo de la ventana de «Marcar radicada» |
| Plazo | Radicar la factura: 22 días hábiles. Responder la glosa: 15 días hábiles. Son los mismos para todas las entidades | `app/services/plazo_radicacion.py` y `app/services/vencimiento_dinamico.py`, los mismos números del reloj de F1 |
| Cláusula | El contrato de la malla que regía en la fecha, su tarifa, sus exclusiones y su observación; lo que confirmó coordinación en «Contratos y tarifas»; y las cláusulas cargadas en el motor, con su página | `app/services/malla_contractual.py` (la malla de contratación del 18-11-2026), la tabla de contratos confirmados (MG-13) y las cláusulas cargadas: `data/clausulas_contrato_base.json` o el PDF del contrato subido en «Contratos y tarifas» |

**Con qué fecha se mira el contrato.** La de radicación de la factura; si la glosa no la
tiene, la de recepción, y si tampoco, la de hoy. Es la misma regla del expediente.
Ninguna de esas fechas es la del servicio (P-45), y la tarjeta lo dice.

**Con qué nombre se busca la entidad.** Con los mismos de la ventana de «Marcar
radicada»: el que muestra la ficha, el de la glosa y el del tercero, con el NIT del
pagador. El contrato se busca con el nombre de la glosa, como el expediente y el
dictamen.

## Lo que nunca muestra

Ni usuarios ni claves. Del canal solo salen el medio, la dirección web sin claves y las
direcciones de correo. Las observaciones de la ficha de entidades no salen: en algunas
entidades traían el usuario y la clave del portal.

## Cuando el motor no conoce a la entidad

Si ningún registro la conoce, la tarjeta dice **«Sin ficha»** y en qué registros buscó.
Si un registro conoce a la entidad y otro no, el campo que no tiene dato dice por qué
(por ejemplo, «No está en los perfiles de radicación de facturas»).

Si un registro no se puede leer, su campo lo dice, y el error queda en el registro del
motor. La tarjeta no se cae por eso.

## Cómo se corrige un dato

En el registro de donde salió, el que dice la tarjeta debajo del dato. Así se corrige en
todas partes a la vez: en la tarjeta, en la ventana de «Marcar radicada», en «Radicar
respuestas» y en el dictamen.

## La ruta

`GET /bandeja-glosas/{id}/ficha-del-pagador`, de solo lectura, para cualquier usuario
que haya entrado. La arma `perfil_pagador.ficha()`: vive en el perfil único del pagador
y no es un servicio nuevo (PU-04).

**Los cinco servicios de pagador.** PU-04 dice: «La auditoría encontró cinco servicios de
pagador: la ficha los usa, no crea el sexto.» La lista no quedó escrita en el
repositorio. Claude tomó los cinco cuya descripción habla del pagador:
- `perfil_pagador.py`;
- `perfil_eps.py`;
- `pagador_normalizer.py`;
- `perfiles_lote.py`;
- `catalogo_eps.py`.

La ficha vive en el primero y usa el cuarto. Los otros tres no le dan ninguno de los
cinco datos. *Lo propuso Claude.*

## Las pruebas

- `tests/test_services/test_la_ficha_del_pagador.py`: los cinco campos con su archivo,
  «Sin ficha», los plazos del reloj, los soportes iguales a los del robot de radicación,
  sin claves (con una ficha inventada y con las 146 reales), el FTP, la plantilla, la
  fecha del contrato, las cláusulas cargadas y un registro que falla.
- `tests/test_api/test_la_ficha_del_pagador_en_la_bandeja.py`: la ruta.
- `tests/test_frontend/test_la_ficha_del_pagador_se_ve.py`: la tarjeta en la ficha.
