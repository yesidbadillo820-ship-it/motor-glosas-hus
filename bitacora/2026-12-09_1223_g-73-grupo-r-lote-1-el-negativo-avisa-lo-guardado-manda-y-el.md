### G-73 grupo R, lote 1: el negativo avisa, lo guardado manda y el DGH sin las NO LISTO (09-12)

Del grupo R del informe (los 54 que resuelve Claude), Yesid escribió el 09-12-2026:
«R: de acuerdo con las 54. Hágalas con su prueba y en PR en borrador». Se repasaron los
54:
- 23 no piden obra. 18 dicen «se queda así» y 5 más lo dicen con otras palabras (P-51,
  P-65, P-69, P-155 y P-157). Esos quedan cerrados como están.
- Los otros 31 piden cambios. Este primer lote hace tres, de pantalla y de plata, sin
  tocar las redes del texto del dictamen. Rama `opencode/g73-grupo-r-lote-1`, PR en
  borrador contra `motor-glosas`.

**P-143 · Un valor objetado negativo avisa.** «Valor objetado: -$ 45.000» se analizaba como
$ 45.000 y nada lo decía. La importación de la recepción sí avisa (PN-59). Ahora la vista
previa de «Analizar glosa» lo dice en el mismo recuadro del aviso del valor bajo: «la glosa
lo trae negativo (-$ 45.000). El motor lo analiza como $ 45.000 y no cambia la cifra».
Como en la importación, solo se avisa. Un paréntesis en un texto libre («valor objetado
($ 45.000)») no cuenta como negativo: casi siempre es solo un paréntesis.

**P-89 · Lo guardado manda, y se avisa.** Al re-analizar, si la glosa guarda $ 40.000
objetados y el texto dice $ 804.000, manda lo guardado. Es lo que va al Excel del DGH, y
el papel se arma con esa cifra. El motor ya lo sabía y no lo decía. Ahora «Re-analizar»
pone arriba del resultado una tarjeta, «Lo objetado», con las dos cifras y cuál mandó.
Al abrir otra glosa se quita, como la de los soportes.

**P-98 · El Excel del DGH deja por fuera las NO LISTO.** Antes las que traían instrucciones
del motor ya no iban. Ahora tampoco va la glosa que el motor dejó NO LISTO por cualquier
otro motivo, por ejemplo una partición por dosis sin confirmar, como en el radicable
(PN-74). La descarga dice cuántas y de qué facturas: «el motor las dejó NO LISTO (su
escrito trae instrucciones del motor o le falta algo)».

No cuenta el veredicto de un escrito que cambió después de calificarlo, porque ya no es
el escrito de hoy. Tampoco cuenta la glosa vieja que nunca se calificó: esas siguen
saliendo como antes.

#### PENDIENTE
- **Los 28 de R con obra que faltan, en los lotes que siguen.** Primero los de pantalla y
  datos:
  - P-114, la caja de comentarios en «Herramientas»;
  - P-208, Diagnóstico sin el nombre del modelo para coordinación;
  - P-91, restaurar una versión con el freno de la plata;
  - P-194, el contestado automático;
  - P-73, la casilla de aseguradora por el NIT;
  - P-85 y P-87, la IA de pago solo en lo complejo.

  Después los del texto del dictamen, con la regla de las redes: P-49, P-54, P-56, P-59,
  P-61, P-63, P-66, P-67, P-70, P-71, P-173, P-141, P-101, P-121, P-211, P-189, P-55,
  P-86 y P-120.
- **P-100 y P-104** (el salario mínimo 2026 con su decreto) piden cotejar la cifra con la
  norma publicada, y no se adivina.
- **Con P-98, el Formato DGH puede salir con menos glosas que antes.** Las NO LISTO hay que
  corregirlas para que entren.

#### LO QUE SIGUE
- En el PC, después de fusionar:
  - el primer Formato DGH: si sale el aviso de las NO LISTO, corregirlas y volver a bajar;
  - en «Analizar glosa», pegar una glosa con el valor en negativo y mirar el aviso.
- Grupo R, lote 2.

#### CHANGELOG
- **P-143.** `app/services/tarifas_oficiales.py`: `aviso_valor_objetado_negativo` y
  `_RE_OBJETADO_NEGATIVO`. En `app/api/routers/analizar.py`, la vista previa lo avisa
  primero.
- **P-89.**
  - `app/api/routers/analizar.py`: `_plata_del_escrito` devuelve `aviso_objetado`, con
    `aviso_de_otra_cifra_en_el_texto`.
  - `app/api/routers/glosas.py`: «Re-analizar» lo devuelve.
  - `static/index.html`: `paNotaDeLoObjetado`. Las dos notas se separan con
    `data-objetado`, y `paOlvidarLaGlosaAnterior` las quita todas.
- **P-98.**
  - `app/services/exportar_dgh.py`: `motivos_de_no_listo`, y `generar_filas_dgh` la deja
    en `fuera`.
  - `app/api/routers/exportar.py`: el renglón del registro.
  - `static/index.html`: el aviso de la descarga.
- **Pruebas nuevas:**
  - `tests/test_api/test_el_objetado_negativo_avisa.py` (12);
  - `tests/test_api/test_lo_guardado_manda_y_avisa.py` (6);
  - `tests/test_services/test_el_dgh_sin_las_no_listo.py` (4).
- **Pruebas ajustadas a lo que decidió Yesid:**
  - `test_revision_d_factura.py`: las cinco que esperaban ver en el DGH una glosa NO
    LISTO. Siguen probando que sea un solo renglón; ahora ese renglón queda por fuera y
    se cuenta.
  - `test_reanalizar_por_detras.py`: la llave nueva del resultado.
  - `test_reanalizar_por_detras_pantalla.py`: la tarjeta de lo objetado.
