### Glosas de cobertura: el escrito tiene que nombrar el producto que objeta la entidad (09-10)

**Lo que pasaba (batería 71cab92a, casos N01 y N02).** La entidad objeta la
cobertura de un producto concreto: la cánula nasal para oxígeno neonatal
(N01) o la dextrosa al 10 % (N02). La plantilla de cobertura del banco HUS
(CO-G01) dice «el ítem facturado corresponde a un servicio incluido en el
plan de beneficios», sin decir cuál. Cuando la IA la copia al pie de la
letra, el escrito no nombra el producto. Aun así el motor lo daba por
contestado, porque solo le exigía la palabra «cobertura», y la plantilla la
trae («…por razones de cobertura»).

**El arreglo.** Si la observación de la entidad solo repite el producto del
renglón, ahora el escrito tiene que nombrar ese producto. Con una de sus
palabras basta («la cánula», «la dextrosa»).
- Si no lo nombra, se le devuelve a la IA en el segundo intento, con la
  frase «faltan DEXTROSA» (o «faltan CANULA, NASAL…»).
- Si después del segundo intento sigue sin nombrarlo, el caso queda
  **NO LISTO, a la vista**. Antes pasaba sin que nadie lo notara.
- A la IA le llega como «LO QUE LA ENTIDAD OBJETA EN ESTE SERVICIO». Ese
  aviso es el que le permite agregar, antes del cierre de la plantilla, un
  párrafo corto que conteste la objeción.
- No se agregó ninguna «red» sobre el texto, y no se tocó el texto de
  ninguna plantilla.
- **Solo en la causal de cobertura** (o cuando la causal no trae fórmula).
  La revisión en contra encontró que la primera versión también actuaba en
  otras causales; en esas manda la fórmula de la causal, como antes. Hay una
  prueba de control con una AU0101.

**Comprobado:**
- De las 58 glosas de las dos baterías, solo cambia lo que se exige en N01
  y N02. Las 27 del juego dorado quedan igual.
- En los 12 escritos de N01 y N02 (corridas b938 y b1009), el motor ahora
  coincide con lo que marcó la batería en los 12. Antes coincidía en 5.
- Caso real, c05 de la HUS0000549506: el papel que salió sin la cánula
  ahora queda «no contesta». Los papeles reales de la dextrosa (c11 a c15)
  la nombran y siguen pasando.
- Cuando lo que discute la entidad es la presentación («se facturó bolsa y
  se administró ampolla»), se sigue exigiendo la presentación. El producto
  no la reemplaza.

#### PENDIENTE
- **Para Yesid:** el NO LISTO de las glosas de cobertura puede subir. Cada vez que la IA copie la plantilla de cobertura sin el producto,
  aun después del segundo intento, el caso va a quedar NO LISTO en vez de
  pasar callado.
- Ponerle a la plantilla CO-G01 un espacio para el producto. Es el otro
  arreglo de la batería, el N0102-1. Cambia un texto que aprobó el área
  jurídica, así que lo decide Yesid.

#### LO QUE SIGUE
- Volver a correr la batería y ver N01 y N02.

#### CHANGELOG
- `app/services/lo_que_pide_la_entidad.py`:
  - se añadió el ayudante `_palabras_del_producto(cabeza)`. Sale del mismo
    `_SERVICIO_DEL_RENGLON` y quita las palabras de relleno y las de
    presentación;
  - `_nombra_el_producto` ahora lo usa y devuelve las palabras del producto
    que la observación nombra;
  - en `_por_observacion`, cuando la observación solo nombra el producto y
    su presentación, esas palabras pasan a ser las claves, con `minimo` 1.
    Antes las claves quedaban vacías y mandaba la fórmula de la causal,
    cuya única clave era COBERTURA;
  - se actualizó el docstring del módulo.
- Prueba nueva: `tests/test_services/test_la_cobertura_nombra_el_producto.py`,
  con 9 casos. 5 fallaban con el código de antes.
- `tests/test_services/test_los_13_que_quedaban.py`:
  - la prueba del segundo intento de N02 ahora espera «(faltan DEXTROSA)»,
    en lugar del mensaje viejo «la respectiva cobertura… no lo nombra». Su
    intención sigue igual: la objeción no contestada vuelve a la IA;
  - la de la auditoría previa ahora mira las dos formas del aviso. Así no
    pasa sin probar nada.
