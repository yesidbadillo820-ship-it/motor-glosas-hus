### La aceptación parcial lleva su defensa, y la IA recibe el dato del material (06-10)

Son las dos decisiones de Yesid del 06-10, después de la prueba de la
HUS0000538275: el AU0601 de $804.000 del Dispensario, un drenaje de silicona
X 19 FR. La bitácora de esa prueba está en
`2026-10-06_1449_prueba-de-la-hus538275-aceptar-y-defender.md`.

**1. «La IA defiende solo el resto».**
- **Lo que pasaba:** aceptó $80.000 y el papel decía que los $724.000
  restantes «SE SUSTENTA[N] EN LA ARGUMENTACIÓN TÉCNICA Y JURÍDICA QUE SE
  ANEXA», pero esa argumentación no iba:
  - con el campo «Valor aceptado», la defensa que escribía la IA se botaba;
  - con el botón «◐ Aceptar parcial», ni siquiera se le pedía: salía un texto
    fijo que remitía a «la respuesta principal», que no existe.

  Radicado así, la entidad ratifica la diferencia sin discutirla.
- **Ahora**, por los dos caminos:
  - se le dice a la IA cuánto aceptó el auditor y que defienda solo la
    diferencia, empezando por «ESE HUS NO ACEPTA LA DIFERENCIA DE $724.000…» y
    pidiendo el levantamiento por $724.000, nunca por el valor íntegro;
  - el papel lleva arriba el párrafo de la aceptación, que es el texto del
    área. Ahora termina en «…LA DIFERENCIA DE $724.000 NO ES ACEPTADA, POR LAS
    RAZONES QUE SE EXPONEN A CONTINUACIÓN», y debajo va la defensa de la IA.
    Todo en el mismo papel, con el código RE9801;
  - la ruta ya no reemplaza ese papel por la plantilla. Si alguna vez llega
    una parcial sin defensa, sigue saliendo «NO LISTO», como se dejó en el
    #896;
  - el botón ahora guarda en la base el valor aceptado. Antes guardaba $0 y
    el estado de una defensa.

**2. El dato del material quirúrgico.**
- En la defensa (GL-4958) la IA había leído «19 FR» como «DIECINUEVE
  FRANJAS» y presentado el FMQ943 como «MAMOPLASTIA DE REDUCCIÓN BILATERAL».
- **Ahora**, cuando el código del renglón es FMQ o FMO, se le dice a la IA:
  - que es material quirúrgico (o de osteosíntesis), no un procedimiento;
  - que «19 FR» es el calibre French del dispositivo, no una cantidad.
- No es una red: es un dato que el motor ya tenía y no le pasaba.

**Dos redes chocaban con la parcial, y se arreglaron desde la causa.**
- **La red de las cifras inventadas** cambiaba $80.000 y $724.000 por «el
  valor objetado consignado en el expediente», también en la defensa de la
  IA. Ahora recibe esas dos cifras como legítimas: las dio el auditor. Es la
  misma lista de excepciones que ya tenía para la factura, el contrato y la
  cuenta de tarifa.
- **La red que quita el código de la glosa cuando parece código del servicio**
  borraba «EL CÓDIGO AU0601» de «BAJO EL CÓDIGO AU0601». El párrafo ahora nombra
  «LA GLOSA AU0601», como el resto de los escritos de la casa.
- Las dos salieron en la prueba con el motor completo. Sin esa prueba, el
  papel habría quedado dañado sin que nadie lo viera.

**Comprobado** con el motor completo y una IA de mentiras que obedece la
instrucción (`tests/test_services/test_la_parcial_lleva_su_defensa.py`, 27
pruebas, los dos caminos):
- la IA recibe los dos datos;
- el papel trae la aceptación arriba y la defensa debajo, con las cifras
  intactas y RE9801;
- la ruta no lo reemplaza y guarda los $80.000.

Con el código de antes, esas pruebas ni siquiera cargan.

#### PENDIENTE

- **La corrida real en el PC.** La IA de mentiras obedece siempre; hay que ver
  si la de verdad defiende solo los $724.000, abre con «ESE HUS NO ACEPTA LA
  DIFERENCIA…» y deja de escribir «franjas» y «mamoplastia». Se prueba
  volviendo a correr el AU0601 de la HUS0000538275 dos veces: una con
  «Valor aceptado» = 80000 y otra defendiendo. Cuesta dos llamadas a la IA.
- **Grabar en el juego dorado el papel de esa corrida,** con
  `python tools/grabar_caso_real.py "ruta\del\papel.pdf"`.
- **Si la IA no obedece** y pide el valor íntegro o vuelve a aceptar, se
  mira con el papel en la mano. No se agrega una red sin retirar otra.

#### LO QUE SIGUE

- La corrida real y, con lo que salga, ajustar el dato que recibe la IA.

#### CHANGELOG

- `app/services/glosa_service.py`:
  - funciones nuevas: `aceptacion_parcial_pedida`,
    `parrafo_aceptacion_parcial`, `cierre_de_la_aceptacion_parcial`,
    `bloque_aceptacion_parcial` y `bloque_dato_del_material`;
  - en `analizar`:
    - la parcial (por cualquiera de los dos caminos) va por la IA, con el dato;
    - el párrafo va arriba, con RE9801 y `accion_ia = ACEPTAR_PARCIAL`;
    - el reparto por dosis no pisa lo que aceptó el auditor;
    - con parcial no hay abstención, como antes con el botón;
  - las cifras de la parcial entran en `extras` de
    `_neutralizar_valores_inventados`.
- `app/api/routers/analizar.py`:
  - `_la_parcial_ya_trae_su_defensa` (nueva): si el papel ya la trae, no se
    reemplaza;
  - el valor del botón «◐ Aceptar parcial» se guarda como valor aceptado.
- `tests/test_services/test_la_parcial_lleva_su_defensa.py` (nueva).
