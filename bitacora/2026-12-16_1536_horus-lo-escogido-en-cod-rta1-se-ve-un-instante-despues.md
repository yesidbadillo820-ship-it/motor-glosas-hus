### Horus: lo escogido en «Cod. rta1» se ve un instante después (16-12)

**Lo que dijo el ensayo de las 14:57** (HUS0000585876, FOMAG, GI-33-5883-2026), ya con el
#1540 en el PC:
- «lista «Cod. rta1» de Horus: 10 códigos». El robot sí leyó la lista desde su componente,
  y RE9901 estaba en ella. El menú de la lista no se pinta, pero la lista llegaba llena. La
  duda de la nota del 14:44 queda resuelta: Horus no la manda vacía.
- «La lista «Cod. rta1» de Horus trae RE9901, pero al escogerlo no quedó escogido (10
  códigos)». Horus no guardó nada.

**La causa.** El robot escogía RE9901 con `selectItem` y en ese mismo instante miraba qué
quedó escogido. Vuetify cambia el valor de la casilla en el acto (`internalValue`), pero
pasa lo escogido a `selectedItems` en el ciclo siguiente, cuando corre su vigilante. Leído
en el mismo instante, `selectedItems` seguía vacío y el robot paraba. En el Horus de mentira
esto no se veía, porque ahí lo escogido cambiaba en el acto.

**El arreglo.**
- El robot da por escogido el código si lo dice el valor de la casilla o si lo dice lo
  escogido. Si el valor es un número de Horus y no el código, busca en la lista cuál código
  tiene ese número.
- Después de escoger, vuelve a leer la casilla durante 3 segundos, hasta que lo escogido
  se ponga al día.

**Cómo se probó.**
- El Horus de mentira cambia ahora como Vuetify: el valor en el acto, y lo escogido y la
  casilla 60 milisegundos después.
- Se agregó el caso en que el valor de cada código es un número de Horus.
- Con el robot que estaba en `motor-glosas`, 5 de esas pruebas fallan con el mismo mensaje
  del PC («trae RE9901, pero al escogerlo no quedó escogido»).
- Con el arreglo pasan las 34 pruebas del robot con el Horus de mentira.

#### PENDIENTE
- El ensayo de la HUS0000585876 con este arreglo. Si deja RE9901, «🤖 Radicar en Horus» con
  el GI-33-5883-2026.
- Lo que viene después de «Cod. rta1» (los valores, el escrito, el ✓, el PDF y GUARDAR
  RESPUESTA) no ha corrido en este Horus desde el 27-11. Lo dirá el ensayo.

#### LO QUE SIGUE
- El ensayo en el PC apenas se fusione.

#### CHANGELOG
- `tools/radicar_glosas_fomag.py`:
  - `_JS_LISTA_VUE`: `escogido` cuenta también el valor de la casilla (`internalValue`), y
    si el valor es un número busca su código en la lista;
  - `_escoger_en_la_lista_vue`: después de `selectItem` vuelve a leer hasta 3 s.
- `tests/test_tools/test_radicar_glosas_fomag.py`:
  - `listaVue` cambia como Vuetify, y tiene la opción `conId`;
  - caso nuevo «el_valor_es_un_numero_de_horus».
