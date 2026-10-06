### El valor escrito con comas de miles y punto decimal sale en pesos colombianos (06-10)

Lo mostró el ensayo de la batería nueva de la IA en el PC (caso N17, 3 de 3
vueltas). La glosa decía «Valor objetado: $1,234,500.00» y el escrito salió con
«$ 1,234,500.00». Lo correcto es **$ 1.234.500**. No dependía de la IA: la
parte del motor que pasa el valor a pesos colombianos solo conocía las comas de
miles sin centavos («1,500,000») y dejaba tal cual todo lo demás.

Decisión de Yesid del 06-10: arreglarlo «sin adivinar».

- **Se convierte solo lo que no deja duda.** Son las comas de miles con punto
  decimal («1,234,500.00») y las cifras con punto decimal («1234500.50»). Un
  punto de miles siempre lleva tres cifras detrás, así que una o dos cifras
  después del punto son centavos.
- **Los centavos en cero se quitan; los demás se conservan,** con coma
  («$ 1.234.500,50»). Perder centavos es cambiar el valor: es la lección del
  21-08.
- **Lo que no se puede leer sin adivinar no se toca.** Es el caso de un valor
  como «1.234,567.00», que mezcla las dos formas de escribir. El escrito queda
  NO LISTO con el aviso «EL VALOR DE LA GLOSA NO SE PUEDE LEER SIN ADIVINAR», y
  el auditor pone la cifra.
- Una corrección a lo que se le dijo a Yesid en la pregunta: el ejemplo de
  valor dudoso, «1,234», estaba mal escogido. En plata no deja duda, porque los
  centavos tienen como mucho dos cifras: son mil doscientos treinta y cuatro
  pesos, y el motor ya lo leía así desde antes. Los dudosos son las mezclas
  como «1.234,567.00» o «1.500.00».

Pruebas: 30 nuevas (`tests/test_services/test_el_valor_con_comas_y_punto.py`),
dos de ellas con el motor completo y la IA de mentiras. 23 fallan con el código
de antes. Las 797 pruebas vecinas (valores, frenos, contradicciones, mesa de
conciliación) siguen pasando.

#### PENDIENTE

- Volver a correr el N17 en la batería de verdad, cuando el PC tenga el
  cambio, para confirmarlo con el escrito de la IA.

#### LO QUE SIGUE

- Seguir con las etapas 1, 2 y 5 del plan de estética.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - `_en_pesos_colombianos` convierte `d{1,3}(,ddd)+.dd` y `d+.dd`. Quita los
    centavos en cero y conserva los demás con coma.
  - Función nueva `_valor_sin_formato_claro`: devuelve la cifra si no encaja en
    ninguna forma colombiana; «$ 0.00» no cuenta como dudoso.
  - Freno nuevo (validación, no reescribe texto), junto al de «LA CIFRA DEL
    ESCRITO NO ES LA DE LA GLOSA», con su propio try/except.
  - Marca nueva en `_MARCAS_DE_BLOQUEO`: «El valor de la glosa no se puede leer
    sin adivinar».
- `tests/test_services/test_el_valor_con_comas_y_punto.py` (nuevo).
