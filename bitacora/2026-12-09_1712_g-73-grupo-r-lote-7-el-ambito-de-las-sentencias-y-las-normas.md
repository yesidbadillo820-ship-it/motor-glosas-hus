### G-73 grupo R lote 7: el ámbito de las sentencias y las normas que hacían falta (09-12)

Séptimo lote del grupo R del informe: P-189. Yesid escribió el 09-12-2026: «R: de acuerdo
con las 54. Hágalas con su prueba y en PR en borrador». Lo que quedó: «Las carpetas se
quedan (funcionan); Claude verifica y carga las normas que hagan falta y corrige el ámbito
de las sentencias en un cambio aparte, con la batería». Por eso va solo, en su rama
`opencode/g73-grupo-r-lote-7` y su PR en borrador: cambia lo que recibe la IA.

**Las carpetas.** `soportes_mesa`, `recepcion` y `contratos` se quedan en el servidor de
radicación, como están. No se tocó nada.

**El ámbito de once sentencias.** El 24-08-2026 se verificaron las sentencias contra la
relatoría de la Corte y se les corrigió el título, la regla y a qué aplican, pero once
quedaron con el «ámbito» de antes. Ese dato le llega a la IA y a «las normas que más se
citan» de Inicio. Ahora cada una dice de qué trata, con su título verificado:
- T-385 de 2023: decía «Defensa de prestadores frente a EPS»; es un caso de nacionalidad
  de una niña en riesgo de apatridia, materia ajena a las glosas;
- T-024 de 2009 (custodia de un menor), T-117 de 2013 (tutela contra una providencia
  penal), T-307 de 2017 (pensión de sobrevivientes), T-126 de 2018 (violencia sexual en el
  conflicto) y SU-1023 de 2001 (mesadas pensionales): todas materia ajena, y ahora lo dicen;
- T-744 de 2009, T-940 de 2009, T-401 de 1994, T-1198 de 2003 y T-076 de 2008: el tema real
  de cada una (persona privada de la libertad, hemodiálisis sin contrato, consentimiento,
  continuidad del servicio, derecho al diagnóstico).

La biblioteca sigue sin mostrar ese campo en las sentencias, como desde el 11-11.

**Las normas que hacían falta.** De las 132 entradas de la lista retirada el 11-11, 15 son
tarjetas de códigos de glosa y de respuesta, que no son normas. De las 117 normas, 72 ya
estaban en el catálogo, varias con otro nombre (la Circular 047 de 2025, el Acuerdo 002 de
2001, las Res. 054 y 124 de 2026, la Circular 030 de 2013, los arts. 1602 y 1603 del Código
Civil y el 871 del de Comercio). Hacían falta las que el motor le pide citar a la IA y la
biblioteca no tenía:
- el art. 29 de la Constitución (debido proceso): lo pide el prompt de tarifas, la tarjeta
  de objeción y el mapa de defensa;
- el art. 617 del Estatuto Tributario (requisitos de la factura de venta): lo pide el
  prompt de facturación y el banco de ejemplos.

Los dos se cargaron con su texto, copiado de la página de la Secretaría del Senado, sin
las notas editoriales.

**La Res. 1043 de 2006.** El mapa de defensa decía «no está en el catálogo: hay que
comprobar si rige». No rige: la derogó el art. 19 de la Res. 1441 de 2013 (Diario Oficial
48.787 del 11-05-2013), según la nota de vigencia del normograma de la Supersalud; la 1441
la derogó a su vez la 2003 de 2014, y hoy rige la 3100 de 2019. Quedó en el catálogo como
derogada. La cita la plantilla CO-G08 del banco: con esto, un escrito que la copie sale NO
LISTO, como ya pasa con la Res. 3047 de 2008 en SO-G01. Qué citar en su lugar lo decide
Yesid (P-315, en el registro desde el lote 6).

**Cómo se comprobó.** 21 pruebas nuevas en `test_las_normas_que_hacian_falta.py`. Una de la
biblioteca exigía que el ámbito de una sentencia no apareciera en ninguna parte de su
ficha; ahora que es el título verificado, sí aparece (en el título), y se ajustó a lo que
cuida: que la ficha no lo ponga en «de qué trata». Las 4.753 pruebas de las normas, la
biblioteca, el mapa de defensa y el revisor de citas pasan. La batería completa va en el PR.

#### PENDIENTE
- **P-315 (decide Yesid):** qué norma cita la plantilla CO-G08 en lugar de la Res. 1043 de
  2006.
- **Visto y no tocado:** de las 117 normas de la lista retirada quedan 42 sin cargar. El
  motor no cita 39 de ellas en ninguna parte, y no se cargaron: no hacen falta, y ninguna
  se ha verificado contra su fuente. Las otras tres: la «Res. 2284 de 2024» (el revisor de
  citas ya la cambia por la 2284 de 2023), la Res. 2640 de 2005 (el motor la nombra solo
  para decir que es de trasplantes y no aplica) y la «Res. 2641 de 2025», que es el año
  equivocado de la Res. 2641 de 2024 de los CUPS (anotado en la bitácora del lote 6).

#### LO QUE SIGUE
- La batería completa y el PR en borrador.

#### CHANGELOG
- `app/services/normativa_completa.py`: el ámbito de once sentencias de `JURISPRUDENCIA`;
  `CONSTITUCION POLITICA - ARTICULO 29` y `ESTATUTO TRIBUTARIO - ARTICULO 617` en
  `CODIGOS`; `RESOLUCION 1043 DE 2006` (derogada) en `RESOLUCIONES`.
- `app/services/mapa_de_defensa.py`: la CO-G08 pasa a «DEROGADA» y lo que falta cargar ya
  no dice que la 1043 no está.
- `app/services/biblioteca_normas.py`: el comentario de `_ambito`.
- Pruebas: `test_las_normas_que_hacian_falta.py` (nuevo); `test_biblioteca_normas.py`
  (una prueba ajustada).
