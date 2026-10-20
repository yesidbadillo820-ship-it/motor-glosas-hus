### El CUPS de una fila pegada de Excel salía del consecutivo, no del servicio (20-10)

Yesid pegó una FA5802 de FAMISANAR como una fila de Excel («mira el cups que
colocó») y el panel «Lo que el motor leyó» mostraba **CUPS 1512177**, que
además se metía en el escrito que va a la EPS: «CÓDIGO DE OTRO SISTEMA
1512177». El código real del servicio es **039101H**.

**La causa.** La fila trae las columnas separadas por tabulador:

    FA5802 ⇥ 1512177 ⇥ «Se facturan separadamente…» ⇥ 039101H ⇥
    INYECCIÓN DE ANESTESIA EN CANAL ESPINAL ⇥ $ 1.738.100 ⇥ …

El lector de CUPS tomaba el PRIMER número de la fila. La 2.ª columna
(1512177) es el consecutivo de la glosa, no un CUPS, pero venía seguida de
«Se facturan…» (con la S en mayúscula), y el patrón se conformaba con eso.
Nunca llegaba a la 4.ª columna (039101H), que es la que va pegada al nombre
del servicio.

**El arreglo** (`app/utils/parsers_glosa.py`, en `_extraer_cups_servicio`):
cuando la glosa es una fila pegada (columnas por tabulador), el CUPS se toma
de la columna que tiene forma de CUPS y que está en la secuencia **código →
nombre del servicio (en mayúsculas) → valor en pesos**. Esa secuencia es
específica: el consecutivo no la cumple (su columna siguiente es el concepto,
en minúsculas) ni el grupo del final (no va seguido de servicio y valor). El
texto corrido (sin columnas) sigue igual que antes. Se probó con la fila real
de Yesid: ahora toma 039101H.

#### PENDIENTE

- **Visto en su pantalla, sin tocar (sigue pendiente de la bitácora del
  20-10):** el aviso «Ya hay una glosa guardada sin factura con este mismo
  texto: GL-6415». Para rehacerla conviene abrir la de Mis glosas y
  Re-analizar; si quedaron dos, una va a la papelera (la manda un
  coordinador).

#### LO QUE SIGUE

- En el PC, tras el autodespliegue: volver a pegar esa FA5802 y confirmar que
  el panel y el escrito dicen **039101H**, no 1512177.

#### CHANGELOG

- `app/utils/parsers_glosa.py`: paso «0b» en `_extraer_cups_servicio` para
  filas pegadas de Excel (código→servicio→valor); helpers
  `_columna_parece_nombre_de_servicio`, `_columna_parece_plata` y la forma
  `_FORMA_DE_CUPS_EN_COLUMNA`.
- Pruebas: `tests/test_services/test_cups_de_la_fila_pegada.py` (nueva, con la
  fila real de la FA5802).
