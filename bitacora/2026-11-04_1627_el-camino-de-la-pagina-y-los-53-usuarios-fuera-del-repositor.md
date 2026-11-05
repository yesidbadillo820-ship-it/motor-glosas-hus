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

#### Los 53 usuarios: una pregunta que ya estaba contestada

**Esta parte terminó deshecha, y vale más la lección que el trabajo.**

Al revisar la radicación se vio que
`tools/suite_cartera_hus/config/entidades.json` guardaba **53 usuarios de
portal**. Contraseñas no: ningún campo de clave traía valor, y las que alguien
había escrito dentro de una nota ya estaban tapadas por el importador. Se le
preguntó a Yesid y contestó «**Quítelos ya del archivo**». Se quitaron y se
fusionó (PR #1077).

**El problema: esa pregunta ya estaba contestada esa misma mañana.** Es
**RF-02**, sobre P-165: «**DEJALAS ES INFORMACION QUE EN GIT YA TENGO LA REPO
EN PRIVADA**». Claude miró la lista de pendientes, vio P-165 ahí, y no se fijó
en que **ya estaba resuelta** por otro chat el mismo día. Le hizo la misma
pregunta otra vez, sin decirle que él ya la había contestado — justo lo que
pidió el 14-10-2026 que no se repitiera.

Al descubrirlo, Yesid dijo: «**toma tú la mejor decisión**». Se devolvieron los
53 usuarios a la ficha. Por qué:

1. la respuesta de la mañana fue la informada; la de la tarde salió de una
   pregunta mal hecha;
2. quitarlos **rompió algo que funcionaba**: la Suite lee los usuarios de la
   ficha, y el archivo local no los tenía en el formato que ella entiende. De
   ahí salieron todos los tropiezos de la noche;
3. lo que de verdad abre un portal —la contraseña— nunca estuvo en el
   repositorio y sigue fuera.

La ficha quedó como la dejó RF-02: **53 usuarios, 146 entidades, 0
contraseñas.**

#### Tres veces el mismo error en un día

Las tres cosas que se botaron hoy fueron la misma falla:

| Lo que Claude escribió | Lo que el repositorio ya tenía |
|---|---|
| La barra de los tres pasos de radicar | La pantalla «Radicar facturas», con cuatro pasos y datos reales |
| Un patrón para detectar claves en el texto | `tiene_clave_escrita()` y `sin_claves()` |
| Un bot para sacar los usuarios a un archivo local | `separar_credenciales.py` y `importar_ficha_excel.py` |

**Antes de escribir una herramienta, mirar si el repositorio ya la tiene. Y
antes de preguntarle algo al auditor, mirar si ya está resuelta, no solo si
está en la lista de pendientes.**

#### Lo que sí quedó de todo esto

- **8 bots leían mal la salida de los comandos.** Ninguno decía que es UTF-8,
  así que en el PC de cartera Windows los lee en cp1252 y revientan con la
  primera tilde. Lo destapó Yesid corriendo uno de verdad. Arreglados los 8,
  entre ellos el `REVISAR_RAMAS` que él usa.
- **`.gitignore`** ahora protege las dos rutas del archivo de credenciales: un
  bot escribió por error en la de la raíz, que no estaba protegida.

#### PENDIENTE
- **La limpieza del menú** (PN-25): la hace el chat que está en `static/v2.html`.
- **El dashboard del Inicio**: hoy muestra «Lo que vence primero» ✔, pero le
  faltan «Facturas listas para radicar» y «el estado de los bots» (el dato de
  los bots ya existe: `/bots` y el latido de los agentes). Sobran tres bloques
  que él no pidió.
- Comprobar en el PC que el `.env` del motor tenga `AGENTE_LOTES_TOKEN`: sin
  esa llave **ningún bot del PC puede correr**. Salió en la foto del motor de
  prueba; en el de producción hay que mirarlo.

#### LO QUE SIGUE
- El ADRES: las 183 reclamaciones que no entraron al SIA ($1.176.659.867 las
  151 con valor) y las 34 que se reenvían en vano. Yesid pidió que las 7
  facturas con el número probablemente mal escrito se le pasen una por una.

#### CHANGELOG
- `tools/suite_cartera_hus/config/entidades.json`: **sin cambios al final**.
  Se le quitaron los 53 usuarios y se devolvieron: manda RF-02.
- **8 bots**: la salida de los comandos se lee en UTF-8, no en la codificación
  de la consola (`armar_gi_notificacion`, `dump_dg`, `empaquetar_skills_claude`,
  `excel_a_pdf`, `login_dg`, `responder_glosas_dgh`, `revisar_ramas_sin_fusionar`
  y `office_tools`).
- `.gitignore`: protegidas las dos rutas de `entidades.credenciales.json`.
- `docs/DECISIONES_DEL_AUDITOR.md`: G-42, G-44 y G-45. **G-43 queda anulada**,
  con el porqué.
