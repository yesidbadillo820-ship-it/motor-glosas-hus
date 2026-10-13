### Mesa: eliminar mesas, frase del ratificado, «Motivo de la glosa» y «Por conciliar» a mano (13-10)

**Qué pidió Yesid.** Con la mesa de CLINICA CHICAMOCHA abierta (68 renglones)
y la lista de mesas a la vista (la de CHICAMOCHA estaba dos veces, #16 y #18,
y la de NUEVA EPS también, #15 y #17), pidió:
1. «Quiero tener la opción para eliminar actas que ya he subido.»
2. «Cuando se le dé ratificado salga una respuesta fija, que diga se ratifica
   y una frase corta que veas pertinente.»
3. «Que en donde dice SERVICIO salga MOTIVO DE LA GLOSA.»
4. «En Por conciliar se deje modificar el valor sin exceder el valor del ítem
   glosado.»

**Lo que se hizo:**
- **Eliminar una mesa.**
  - El botón «Eliminar esta mesa» pide confirmación y la quita de la lista.
  - No se borra nada: queda guardada con quién y cuándo.
  - En «Mesas eliminadas» se recupera con «Recuperar», como estaba: abierta,
    o cerrada si se había cerrado.
  - Mientras está eliminada no se abre, no se edita y no se descarga; no
    sirve de antecedente para la sugerencia del motor ni propone sus
    firmantes. Lo que una mesa cerrada ya enseñó al cerrarse (la
    tipificación) se conserva.
- **La frase del ratificado.** Si el hospital no acepta nada y la EPS no
  levanta nada, sale «EN CONCILIACION SE RATIFICA GLOSA, SIN ACUERDO ENTRE
  LAS PARTES» y la casilla no se escribe.
  - Tiene la forma de la de «EPS LEVANTA»: sin valor y sin punto final.
  - La escogió Claude, como pidió Yesid, y se cambia en una línea.
  - Las frases que ya había decidido no cambian.
  - Un renglón que se ratificó antes de este cambio, sin texto, sale con la
    frase en la pantalla y en el acta.
- **«Motivo de la glosa».** Así se llama ahora la columna que decía
  «Servicio»: muestra el motivo de la EPS. El buscador dice «Factura, código
  o motivo».
- **«Por conciliar» se escribe**, de $0 a lo glosado.
  - Lo glosado no cambia. Lo que no entra a la mesa queda como «aceptado en
    la glosa inicial», porque el acta no tiene otra casilla para eso y así
    cuadra (glosa = aceptado + por conciliar).
  - Si el renglón ya estaba decidido, el ratificado y la frase se recalculan.
  - Queda marcado «escrito a mano», y «Completar con la hoja» ya no lo
    cambia.
  - No se deja pasar de lo glosado ni escribir un negativo. Un texto sin
    números tampoco se toma como $0: así, toda la glosa habría pasado a
    «aceptado».

**La revisión en contra (agentes que buscan fallas) encontró, y se arregló:**
- **«Por conciliar» con un error de tecleo** («189.945,00.», «1O0.000»,
  «1e9») se leía como $0 o como otro valor, y pasaba la glosa a «aceptado».
  Ahora solo se acepta un valor escrito limpio en pesos («25.100»,
  «$ 25.100,50»); lo demás se rechaza y la casilla vuelve a lo que tenía.
- **Escribir el mismo valor ya no marca «escrito a mano».** Y si «Completar
  con la hoja» encuentra un renglón escrito a mano con otro aceptado en la
  hoja, lo dice en una lista; no lo descarta en silencio.
- **Guardar «Por conciliar» repintaba toda la tabla** y borraba lo que se
  estuviera escribiendo en otra casilla. Ahora solo cambia ese renglón.
- **Con centavos**, la casilla mostraba el valor redondeado (más de lo
  glosado) y no dejaba guardarlo. Ahora muestra los centavos.
- **Eliminar y recuperar quedan en la auditoría** (MESA_ELIMINAR,
  MESA_RESTAURAR), como quitar un soporte.
- **Quien seguía trabajando en una mesa ya eliminada** veía «Esa mesa no
  existe». Ahora le dice que se eliminó y dónde se recupera.
- **La fecha de «eliminada»** salía con un día de más después de las 7 p. m.
- **Una mesa eliminada ya no propone sus firmantes.** Lo que una mesa
  cerrada enseñó al cerrarse (la tipificación) se conserva, y la
  documentación lo dice así.

**Segunda tanda de la revisión, también arreglada:**
- **La frase podía contradecir las cifras.**
  - Un acta ratificada, cambiada en Excel a «acepta $1.000» y vuelta a
    subir, seguía diciendo «SE RATIFICA… SIN ACUERDO» en el texto y en la
    observación de la nota crédito.
  - Un renglón de esta mañana con el concepto suelto y todo ratificado
    imprimía el concepto.
  - Ahora la frase que se ve y la que sale en el acta se arma siempre con
    los valores; lo guardado solo da el concepto.
  - La revisión del acta marca «la frase no cuadra con los valores».
- **Guardar otra casilla** (Tipo, Refacturar) borraba de la pantalla la
  frase de un renglón ratificado antes. Ya no.
- **Un ratificado parcial** (de un acta empezada) ya no recibe «sin
  acuerdo» ni bloquea la casilla.
- **Lo escrito a mano no se pierde** debajo de la frase fija: si después se
  acepta algo, vuelve.
- **La frase sin la coma** se reconoce igual en el servidor y en la
  pantalla.
- **El botón «Eliminar esta mesa»** se veía aunque no hubiera mesa abierta
  (el estilo de los botones le ganaba a «escondido»).
- **«Recuperar» una mesa que no estaba eliminada** ya no deja un registro
  falso en la auditoría.
- **Una hoja sin la columna de lo aceptado** ya no avisa de más en
  «Completar».
- **Los centavos de «Por conciliar»** usan el formato único de la pantalla.
- **Los botones «… todo»** dicen el valor nuevo después de cambiar «Por
  conciliar».

**Comprobado con la hoja real de NUEVA EPS** (1.299 renglones), que no se
sube al repositorio:
- **TA0801 de la HUS0000363784** (glosa $189.945):
  - $189.946 → «no puede pasar de lo glosado en este renglón ($189.945)»;
  - en blanco → «Escriba el valor…»;
  - $150.000 → aceptado en la glosa inicial $39.945;
  - al aceptar los $150.000: «…ACEPTA GLOSA TOTAL POR EL VALOR DE $150.000
    POR CONCEPTO DE, MAYOR MVC.».
- **En el acta**, ese renglón sale con M = 150.000 y T = 39.945, y la
  revisión del acta no saca ningún hallazgo.
- **Ratifica todo** en la TA2301 da la frase fija, con la casilla bloqueada,
  en la pantalla y en el acta.
- **La mesa duplicada** se eliminó, dejó de salir en la lista, no abrió
  (404) y se recuperó con sus 1.299 renglones.
- **Pantallazo** de la mesa: la columna «MOTIVO DE LA GLOSA», «Por
  conciliar» como casilla con «escrito a mano», el renglón ratificado y los
  dos botones nuevos.

**Pruebas:** nuevas en `tests/test_api/test_mesa_eliminar_ratifica_y_por_conciliar.py`.
Se ajustó una prueba vieja que esperaba el texto escrito en un renglón todo
ratificado.

#### PENDIENTE

- Que Yesid despliegue y elimine las mesas repetidas o de prueba que no
  necesite. Se recuperan en «Mesas eliminadas».
- Que diga si la frase del ratificado le sirve así o prefiere otra.
- P-57: el renglón sin decidir sigue saliendo como el modelo, ratificado por
  la fórmula y sin texto.

#### LO QUE SIGUE

- Desplegar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin «Ejecutar como administrador»).

#### CHANGELOG

## Sesión 13-oct-2026 — Mesa: eliminar, ratificado, motivo y por conciliar

- **`models/db.py`:**
  - `MESA_ELIMINADA`;
  - en `mesas_conciliacion`, las columnas `eliminada_en` y `eliminada_por`;
  - en `mesa_conciliacion_lineas`, la columna `por_conciliar_a_mano`;
  - todas en `COLUMNAS_NUEVAS_MESA`.
- **`mesa_conciliacion.py`:**
  - `_mesa_viva()`: una eliminada cuenta como inexistente;
  - `eliminar()` y `restaurar()`;
  - `_leer_por_conciliar()` con `_PESOS_ESCRITOS` (solo pesos escritos
    limpios), y `guardar_linea` acepta `por_conciliar` (responde «invalido»
    si no sirve);
  - `firmantes_usados` sin las eliminadas;
  - `FRASE_RATIFICA`, `_FRASES_FIJAS` y `texto_del_acta()`, que usan `a_acta`
    y el JSON de la mesa;
  - `completar_con_hoja` respeta `por_conciliar_a_mano` y avisa en
    `a_mano` / `total_a_mano`.
- **Rutas:**
  - `DELETE /conciliaciones/mesa/{id}` y `POST /conciliaciones/mesa/{id}/restaurar`;
  - `GET /mesa` sin las eliminadas, salvo con `estado=ELIMINADA`;
  - `_mesa_o_404` da 404 para una eliminada;
  - `LineaMesaIn.por_conciliar` (estricto: `true` no es $1), con 422
    cuando no sirve;
  - auditoría `MESA_ELIMINAR` y `MESA_RESTAURAR`.
- **`static/index.html`:**
  - `mesaEliminar`, `mesaVerEliminadas`, `mesaRestaurar`,
    `mesaGuardarPorConciliar`, `mesaCeldaPrevio` y `mesaCeldaPorConciliar`;
  - `mesaGuardar` devuelve si guardó;
  - la columna «Motivo de la glosa»;
  - `mesaFraseArmada` con la frase del ratificado;
  - la guía al día.
- **Documentación:** `docs/CONCILIACION_MESA_Y_ACTA.md`; MC-07 a MC-10 en
  `docs/DECISIONES_DEL_AUDITOR.md`.
