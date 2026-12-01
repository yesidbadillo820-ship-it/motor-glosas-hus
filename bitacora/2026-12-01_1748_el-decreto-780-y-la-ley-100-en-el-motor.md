### El Decreto 780 y la Ley 100 en el motor (01-12)

**El pedido.** Yesid, sobre los dos pendientes que dejó la Fase 1 de la normativa
(MG-36): «dale, arranca lo del decreto 780 y la ley 100».

**El número con puntos del Decreto 780.** El revisor de citas leía «EL ARTÍCULO
2.5.3.4.10 DEL DECRETO 780 DE 2016» como «artículo 2», sin la norma. Esa cita no se
revisaba contra nada. Ahora lee el número entero, también cuando se citan dos artículos
juntos («ARTS. 2.5.3.4.4.2 Y 2.5.3.4.4.3»). Los numerales de un artículo («6.1»,
«9.1.3») siguen como estaban.

**Los artículos del 780 que se citan, literales.** Se cargaron 28 artículos del 780. El
texto de cada uno salió del normograma de la Supersalud, con su título y para qué sirve.
Con los dos que ya estaban son 30. Los principales:

- 2.5.3.4.4.1: los soportes de cobro; no se pueden exigir soportes adicionales;
- 2.5.3.4.4.2 y 2.5.3.4.4.3: la aceptación tácita de la glosa y de la factura;
- 2.5.3.4.4.4: la factura aceptada es título valor;
- 2.5.3.4.5.7: los intereses de mora, también por glosas infundadas;
- 2.5.3.4.5.8: los reconocimientos económicos por acciones dilatorias;
- 2.5.3.4.7.4: la atención integral sin autorización;
- 2.5.3.1.1: la verificación de derechos, que es el art. 11 del Decreto 4747;
- 2.5.3.2.2 y 2.5.3.2.3: la atención inicial de urgencias es obligatoria, y qué es;
- 2.5.3.6.1: las tarifas SOAT, que es el Decreto 887 de 2001;
- 2.5.3.8.4.2.7: la junta directiva aprueba las tarifas.

A los dos que ya estaban no se les tocó la ficha. El 2.5.3.4.10 y el 2.5.3.4.12 no
existen hoy en el decreto: son de la numeración de antes del Decreto 441 de 2022.

Ninguna familia de glosa recibe un artículo del 780 que antes no le llegara. La IN sigue
con los mismos dos. Darle a cada familia los suyos es la Fase 2.

**Un artículo que no existe.** El motor citaba el art. 2.2.1.2.1.5.7 del Decreto 1082 de
2015 para el proveedor exclusivo, en el prompt del sistema y en la defensa del implante
coclear. Ese artículo no existe: la subsección termina en el 2.2.1.2.1.5.6. El que lo
dice es el 2.2.1.2.1.4.8, «Contratación directa cuando no exista pluralidad de
oferentes». Se cambió en los tres sitios y se cargó su texto.

Si el Decreto 1082 le aplica al HUS lo dice Jurídica: las ESE contratan por el derecho
privado (Ley 100, art. 195, num. 6).

**La Ley 100.** El art. 177 de la Ley 100, que dice qué es una EPS, le llegaba a la IA en
toda glosa AU, en toda devolución y en la SA, solo por ser el segundo artículo del
catálogo. Y el 178 le llegaba en la AU que no habla de autorización. Ahora solo le llega
el 168, cuando la urgencia viene al caso, en cualquier familia.

Para eso hubo que cambiar también el orden en que se escogen los artículos: primero la
familia y después lo que está fuera de tema.

**Lo que no cuadra, para Jurídica (P-285).** Ninguna de estas plantillas se tocó.

- Las plantillas SO-G03 y CO-G02 del banco citan el art. 2.5.3.2.6 del 780 para decir que
  la urgencia no requiere autorización. Ese artículo obliga a informar el ingreso a
  urgencias en 24 horas. La obligatoriedad está en el 2.5.3.2.2, y la definición en el
  2.5.3.2.3.
- La plantilla FA-G09 cita «el art. 2.5.3.4.5.8 del Decreto 441 de 2022». Ese número es
  del 780, en el capítulo que sustituyó el 441. El revisor la avisa en «baja».

**Cómo se probó.**

- **Pruebas nuevas:** 67, en `tests/test_services/test_el_decreto_780_y_la_ley_100.py`.
  Con el código de antes fallan 49. Las 18 que pasan cuidan que lo de antes siga igual.
- **Juego dorado:** da lo mismo, 27 papeles, 76 hallazgos y 26 con hallazgo grave. Los 11
  dictámenes con defectos tampoco cambian.
- **Los 282 escritos y plantillas del repositorio:**
  - salen 2 avisos nuevos en «baja», los dos ciertos. Uno es el de la plantilla FA-G09,
    por el 441. El otro, un escrito viejo del banco de rendimiento que cita el
    2.2.1.2.1.5.7;
  - las citas del 780 de las plantillas TA-G01, SO-G03, CO-G02 y FA-G09 ya se revisan
    contra el texto del artículo, y pasan.
- **Lo que recibe la IA, en 12 glosas de muestra:** cambia solo en las 6 de AU,
  devolución y SA, a las que ya no les llega el 177 o el 178. Las demás quedan igual.
- **Pruebas viejas actualizadas:** dos.
  - Una usaba de relleno «el art. 2.5.3.4.1.1 regula la facturación», y ese artículo no
    dice eso.
  - La otra, la de la Fase 1, tenía la lista de familias sin la SA (seguimiento de
    acuerdos), que también es del Manual Único.
- **Biblioteca de normas:** los artículos del 780 salen después de la ley que manda.
  «Plazo para formular una glosa» sigue trayendo el art. 57 de la Ley 1438.
- **Batería, primera corrida: ROJO, con una falla, y era cierta.** Al patrón nuevo del
  número con puntos le puse un nombre que el archivo ya usaba más abajo para otra cosa,
  la referencia con que empieza una cita literal. Esa definición tapaba la mía en la
  mitad del archivo. Las tres formas de atribución y la lista de artículos citados juntos
  estaban usando el patrón viejo, que también toma los numerales («6.1») como artículo.
  La prueba que no deja definir dos veces un nombre lo pilló.
  - Se le cambió el nombre (`_NUMERO_DEL_ARTICULO_CITADO`) y se agregaron dos pruebas:
    las atribuciones leen el número con puntos y no toman un numeral por artículo.
  - La medición del revisor dio lo mismo después del arreglo.
- **Batería, segunda corrida: VERDE.** 35.385 pruebas pasaron y 193 se saltaron, en 12 min
  25 s.

#### PENDIENTE

- **Verlo en el PC,** cuando se fusione el PR de esta tanda y se despliegue. Una glosa AU
  sin urgencia ya no trae el art. 177 de la Ley 100 en el material de la IA. (La Fase 1
  ya está fusionada: PR #1367.)
- **P-285, para Jurídica,** tiene tres cosas nuevas:
  - si el Decreto 1082 le aplica a una ESE;
  - las plantillas SO-G03 y CO-G02, que citan el 2.5.3.2.6;
  - la plantilla FA-G09, que cita el 441.
- **La SA se queda sin artículos literales.** Lo único que le llegaba era el 177. Lo suyo
  son los acuerdos de voluntades, los arts. 2.5.3.4.x del 780, y eso es de la Fase 2.
- **P-284** sigue esperando: quién valida el plan y en qué orden van las familias.

#### LO QUE SIGUE

- La Fase 2, el mapa de defensa por familia, cuando Yesid diga quién lo valida (P-284).
  Los artículos del 780 ya están cargados para conectarlos.

#### CHANGELOG

- `app/services/citation_verifier.py`:
  - `_NUMERO_DEL_ARTICULO_CITADO`, el número de cuatro a siete partes, en `PAT_ARTICULO`,
    `PAT_ARTICULO_DESPUES`, las tres `PAT_ATRIBUCION_*`, `_RE_LISTA_DE_ARTICULOS`,
    `_RE_OTRO_ARTICULO` y `_otros_articulos_citados`;
  - el aviso ATRIBUCION_FALSA dice «del decreto», no «de la decreto».
- `app/services/normativa_completa.py`:
  - 28 artículos nuevos del Decreto 780 y el 2.2.1.2.1.4.8 del 1082, literales;
  - familia IN en los dos del 780 que ya estaban;
  - familias en el art. 168 de la Ley 100.
- `app/services/glosa_ia_prompts.py`:
  - la familia se mira sobre todos los artículos de la norma, y lo que está fuera de tema
    se quita después;
  - el 2.2.1.2.1.5.7 del 1082 pasa a ser el 2.2.1.2.1.4.8 en `SYSTEM_BASE`.
- `app/services/defensa_clinica.py`: el mismo cambio, en la defensa `implante_coclear`.
- **Pruebas:**
  - nueva: `tests/test_services/test_el_decreto_780_y_la_ley_100.py`;
  - actualizadas: `tests/test_services/test_articulos_sin_texto.py` y
    `tests/test_services/test_la_fase_1_de_la_normativa.py`.
- **Documentos:** `docs/DECISIONES_DEL_AUDITOR.md` (MG-36 y P-285),
  `docs/PLAN_NORMATIVA_DEL_MOTOR.md` (sección 13) y `PROYECTO.md`.
