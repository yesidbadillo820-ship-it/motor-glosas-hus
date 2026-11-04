### El camino que Yesid quiere en la página, y 53 usuarios fuera del repositorio (04-11)

**Lo que dijo Yesid, y hay que leerlo entero.** Después de un día en que este
chat hizo tres PR de bots y documentos: «veo que **cada toque es un PR y no veo
cambios ni realmente el camino que quiero plasmar en la pagina**». Tenía razón:
ninguno de los tres se veía en pantalla, y la regla del propio proyecto dice
que cada cambio se nota o deja el sistema demostrablemente más firme.

Pidió que se le formularan las preguntas pendientes. Esto es lo que contestó.

#### Su recorrido de un día (sus palabras)

> «Llego, reviso facturas pendientes de radicar, armo paquetes de envío, luego
> reviso glosas próximas a vencer y genero respuestas/soportes.»

- **Al abrir la página quiere:** «Un dashboard limpio y centralizado. Solo lo
  urgente y accionable: **Facturas listas para radicar, Glosas por vencer, y el
  estado de los bots**.»
- **Qué usa:** «Uso **Radicar, Glosas y Vencimientos**. Oculta sin piedad cosas
  como Calculadora, Biblioteca Gold, Delivery, etc.»
- **Qué forma quiere:** «Quiero un **flujo único, tipo pipeline**. Que la
  página me lleve de un paso al siguiente lógico sin tener que saltar entre 25
  secciones sueltas.»
- **Y una cosa que todavía vive en Excel:** «El control de radicados del Excel
  (RADICAR FACTURAS ENTIDADES) debe vivir **dentro de la página**,
  actualizándose solo.»

#### Lo que se encontró al mirar la página de verdad

**1. Sus tres cosas estaban repartidas en seis entradas con nombres parecidos.**

| Lo que usa | Dónde estaba |
|---|---|
| Radicar | «Radicación y plazos» (menú), «Radicación ante entidades» y «Radicar en portales» (abajo) |
| Glosas | «Bandeja de glosas» (menú) y «Mis glosas» (abajo) |
| Vencimientos | **solo abajo**, enterrado en «Más herramientas» |

De sus tres, **Vencimientos ni siquiera estaba en el menú**.

**2. Las tres pantallas de radicar no eran duplicados: eran un camino.** Se le
mostraron las tres con fotos del motor de prueba, y cada una se describe sola:
«Radicación ante entidades» prepara el paquete, «Radicar en portales» lo manda
con el robot (piloto obligatorio de 1 factura) y «Radicación y plazos» mira qué
venció. Eso es exactamente su recorrido, en orden.

**3. Lo de hoy contradecía una decisión suya del 30-10.** Ese día, con el menú
en la mano, dijo «ME GUSTARIA QUE ESTOS BOTONES ESTEN EN» el menú, y por eso
subieron Glosas ADRES y Normatividad (PN-20). Se le avisó antes de tocar nada.

#### Por qué este chat NO hizo el cambio de la página

Se alcanzó a armar el camino encadenado con una entrada única «Radicar», con
sus pruebas y sus fotos funcionando. **Y se botó.** Yesid mostró que en otro
chat se estaba haciendo **lo mismo y mejor**: la pantalla «Radicar facturas»,
con **cuatro** pasos y datos reales, en la rama
`claude/fix-import-audit-issues-xRJw7` (commit `9207756e`, RF-10 y RF-11).

Los dos tocaban `static/v2.html`. Subir lo de aquí habría dejado **dos caminos
de radicar compitiendo** en la misma página — justo el problema que él quería
resolver. Él decidió: botar la barra de aquí y dejar solo la limpieza del menú,
apuntando «Radicar» a la pantalla del otro chat, cuando esa se fusione.

**Lo que queda por hacer, y no es de este chat:** el menú sigue con **13
entradas** (el otro chat le agregó una más). La limpieza que Yesid pidió —su
recorrido arriba, lo demás a «Más herramientas», Vencimientos subido— **no está
hecha**. Queda escrita acá y en el registro de decisiones (PN-25) para que la
haga el chat que ya está dentro de esos archivos.

#### Los 53 usuarios de portal que estaban en el repositorio

Al revisar la radicación apareció esto en
`tools/suite_cartera_hus/config/entidades.json`:

| | |
|---|---|
| `usuario` con valor | **53** |
| `contrasena` / `clave` / `credenciales` con valor | **0** |
| Claves escritas dentro de una nota, sin tapar | **0** |

El commit que la subió decía «sin claves», y era cierto. Pero la regla del
proyecto prohíbe **también los usuarios**. Yesid: «**Quítelos ya del archivo**».

**Un error de Claude, y hay que dejarlo escrito.** El primer barrido reportó
«15 notas con la clave escrita en el texto». **Eran falsas.** Las 15 ya estaban
tapadas por el importador del otro chat, y lo que el patrón de Claude veía era
el propio marcador de ellos, `[en el archivo local de claves]`, que lleva la
palabra «claves» dentro. Se le alcanzó a decir a Yesid antes de comprobarlo.
La causa de fondo: Claude escribió **su propio patrón** en vez de usar el que
ya existía en el repositorio (`tiene_clave_escrita` y `sin_claves`, de
`tools/suite_cartera_hus/herramientas/importar_ficha_excel.py`). Y ese ya tenía
su prueba, que el cambio rompió: así se destapó.

La lección, otra vez la misma del día: **antes de escribir una herramienta,
mirar si el repositorio ya la tiene.**

Hecho: la ficha queda con lo que no es secreto (entidad, NIT, canal, enlace,
teléfono, contacto) y **146 entidades completas**, y lo único que se le quitó
son los 53 usuarios. Queda `tools/rescatar_usuarios_entidades.py`, que los saca
del commit anterior y los deja en `config/entidades.credenciales.json` —el
archivo local que no se versiona— sin escribir un solo valor en pantalla.

**Lo que esto NO arregla, y hay que decirlo:** quitarlos del archivo de hoy
**no los borra del historial de git**. Siguen en los commits viejos. Limpiar el
historial es otra operación, que reescribe todo y rompe las copias de los
demás. La decide Yesid aparte.

#### PENDIENTE
- **La limpieza del menú** (PN-25): la hace el chat que está en `static/v2.html`.
- **El dashboard del Inicio**: hoy muestra «Lo que vence primero» ✔, pero le
  faltan «Facturas listas para radicar» y «el estado de los bots» (el dato de
  los bots ya existe: `/bots` y el latido de los agentes). Sobran tres bloques
  que él no pidió.
- **Decidir si se limpia el historial de git** por los 53 usuarios.
- Comprobar en el PC que el `.env` del motor tenga `AGENTE_LOTES_TOKEN`: sin
  esa llave **ningún bot del PC puede correr**. Salió en la foto del motor de
  prueba; en el de producción hay que mirarlo.

#### LO QUE SIGUE
- El ADRES: las 183 reclamaciones que no entraron al SIA ($1.176.659.867 las
  151 con valor) y las 34 que se reenvían en vano. Yesid pidió que las 7
  facturas con el número probablemente mal escrito se le pasen una por una.

#### CHANGELOG
- `tools/suite_cartera_hus/config/entidades.json`: fuera los 53 usuarios y las
  15 notas con la clave escrita. Las 146 entidades, intactas.
- `tools/rescatar_usuarios_entidades.py` (nuevo) y
  `tests/test_tools/test_rescatar_usuarios_entidades.py` (6 pruebas), una de
  ellas la que faltaba: que la ficha **no pueda** volver a guardar un usuario.
- `docs/DECISIONES_DEL_AUDITOR.md`: PN-25, G-42 y G-43.
