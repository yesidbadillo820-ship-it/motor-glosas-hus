### Los robots de Horus (FOMAG) y del SIMED (Dispensario): lo que falló hoy, arreglado (16-12)

Yesid, 16-12-2026, cuando se le dijo que radicara a mano: «NO VOY ACEPTAR QUE SIEMPRE
SE VAYA POR LAS SOLUCIONES MAS FACILES Y ME DEJE SIEMPRE LOS PROBLEMAS EN PENDIENTES».
Todo se radica por el portal, con el robot.

**1. Horus (FOMAG), HUS0000585876: «No pude dejar RE9901 en «Cod. rta1»».**
- **Causa.** En Horus, la casilla «Cod. rta1» es un autocompletar de Vuetify. Al
  abrirse pinta solo los primeros códigos de la lista; los demás salen al bajar o al
  escribir. El robot abría la lista, esperaba ver RE9901 y se rendía.
- El pantallazo que mandó Yesid lo confirma: la lista ni siquiera estaba abierta.
- El registro decía «Cod Rta2 RAT» porque el robot de rta1 usa la misma función que el
  de ratificadas. Ahora dice la casilla de verdad.
- **Arreglo.**
  - El robot escribe el código en la casilla, la lista lo trae y lo escoge.
  - Si Horus no ofrece el código para ese renglón, se detiene y dice qué códigos
    muestra la lista. Eso queda para que lo decida una persona.
  - Si la lista no muestra nada, también lo dice.
- **Prueba.** El Horus de mentira de las pruebas ahora puede tener la lista como la
  de verdad: 30 códigos, de los que pinta solo 8, con RE9901 al final.
  - Con el robot de antes falla con el mismo mensaje del PC.
  - Con el arreglo radica.

**2. SIMED (Dispensario), HUS0000583503: 16 objeciones en el SIMED y 13 renglones en el motor.**
- **Causa.** El robot solo radicaba si las dos cantidades eran iguales.
- **Arreglo.** Si el SIMED muestra más objeciones que renglones el motor, y los dos
  totales son iguales, el robot busca qué objeciones suman cada renglón. Cada parte
  lleva el escrito de su renglón.
  - Solo lo hace si hay una sola manera de repartirlas.
  - Dos renglones del mismo valor con el mismo escrito cuentan como uno.
  - Si no cuadra, se detiene y muestra las dos listas con su plata, para ver qué
    sobra. Puede ser otra glosa de la misma factura.
- **No está comprobado con la 583503**, porque no se ha visto la grilla del SIMED. El
  próximo ensayo dirá si eran partes (y radica) o si sobran objeciones (y las
  muestra).

#### PENDIENTE
- En el PC, después de fusionar y del autodespliegue:
  - el ensayo de Horus de la HUS0000585876 y, si sale bien, radicarla con el GI-33-5883-2026;
  - el ensayo del SIMED de la HUS0000583503 (GI-33-5881-2026) y de la HUS0000582761.

#### LO QUE SIGUE
- Si el ensayo del SIMED muestra objeciones que no son partes de los renglones, ver
  con esas dos listas de dónde salen.

#### CHANGELOG
- `tools/radicar_glosas_fomag.py`:
  - `_escoger_escribiendo` y `_opciones_a_la_vista` son nuevas;
  - `_elegir_codigo` escribe el código en el autocompletar antes del clic de antes;
  - si la lista no trae el código, `RequierePersona` con lo que ofrece.
- `tools/responder_glosas_fomag.py`: `_elegir_codigo_en_celda` recibe el nombre de la
  casilla para el registro (por defecto, el de antes).
- `tools/radicar_glosas_simed.py`:
  - `_emparejar_partidas` (con tope de búsqueda) y `_lado_a_lado` son nuevas;
  - `emparejar` las usa cuando las cantidades no son iguales.
- Pruebas:
  - `tests/test_tools/test_radicar_glosas_fomag.py`: la lista de Vuetify en el Horus de
    mentira y 2 pruebas;
  - `tests/test_tools/test_radicar_glosas_simed_escribe.py`: 5 pruebas de la
    repartición.
