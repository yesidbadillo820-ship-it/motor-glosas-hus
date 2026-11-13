### Glosas ADRES: el valor aceptado con punto de miles (13-11)

Salió al quitarle lo aceptado a los detallados del paquete **31112**. En la
**HUS466438** (EQUIPO DE BOMBA DE INFUSIÓN), el gestor escribió «138.829» en el
valor aceptado, con el punto de miles de Colombia. La página guardó **$138,83**,
y la RTA GLOSA COMPLETA salió «POR VALOR $139». Yesid pidió arreglarlo en el
mismo chat («Haz esta tarea aquí»).

**La causa.** En la página de Glosas ADRES, la casilla del valor aceptado era
numérica (`type="number"`) y se leía con `parseFloat` (`gaValorAceptado()` en
`static/index.html`). Así:
- «138.829» quedaba en 138,829;
- «1.200.000» ni siquiera lo deja pasar el navegador, y se guardaba en **$0**.

La pantalla de Analizar glosa ya había tenido ese mismo problema y lo había
resuelto el 19-10 con `paLeerPesos()`.

**Lo que se hizo.**
- **La casilla ahora es de texto** y se lee con `paLeerPesos()`, como en
  Analizar glosa:
  - «138.829», «138829» y «$ 138.829» son $138.829;
  - «1.200.000» es un millón doscientos mil;
  - «85.000,50» lleva sus centavos;
  - vacía es cero.
- **Lo que no se deja leer sin dudas no se guarda.** Pasa con «12.5» (¿doce mil
  quinientos o doce con cincuenta?), con letras o con un negativo. Sale un
  aviso y la casilla vuelve a lo que estaba guardado.
- La casilla muestra lo guardado en ese mismo formato, así que el $138,83 de la
  HUS466438 se ve como «138,83».
- **La red del servidor** (`revisar_topes_del_renglon()`): un valor aceptado
  con milésimas se rechaza, y el aviso dice qué escribir: «No se entiende el
  valor aceptado 138.829: la plata no tiene milésimas. Si el punto era de miles,
  escriba 138829». Pasa lo que es igual a lo glosado, con la tolerancia del
  tope, porque es lo que manda la página al aceptar todo.
- El tope de lo glosado sigue igual: en la página y en el servidor.

#### PENDIENTE

- El valor ya guardado de la HUS466438 no se corrigió desde aquí: lo corrige el
  gestor en la página, escribiendo 138829. Los detallados del 31112 ya
  descuentan $138.829 (decisión de Yesid del 13-11).

#### LO QUE SIGUE

- Nada más en este frente. Las respuestas por factura del 31112 se sacan
  cuando la HUS466438 tenga su valor corregido.

#### CHANGELOG

- `static/index.html`:
  - `gaValorAceptado()` lee con `paLeerPesos()` y avisa lo que no entiende;
  - en `gaCeldaAceptado()`, la casilla `ga-val-<id>` pasa a ser de texto
    (`inputmode="decimal"`) y muestra lo guardado con `paPesosParaElCampo()`.
- `app/services/preauditoria_adres.py`: nueva función `_revisar_milesimas()`,
  llamada desde `revisar_topes_del_renglon()`.
- Pruebas:
  - `tests/test_frontend/test_glosas_adres_valor_aceptado.py` (9, nuevo): corre
    la `gaValorAceptado` de verdad con Node;
  - `TestLaPlataNoTieneMilesimas` (4) en
    `tests/test_services/test_adres_topes_del_renglon.py`;
  - una prueba de API en `tests/test_api/test_glosas_adres.py`;
  - a `tests/test_frontend/test_glosas_adres_cantidades.py` se le agregó
    `paPesosParaElCampo` a las funciones que saca del HTML.
  - Sin el arreglo, fallan 11.
