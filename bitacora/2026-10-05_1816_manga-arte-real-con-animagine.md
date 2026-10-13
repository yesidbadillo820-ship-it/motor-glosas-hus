### Frente 13 (manga): del dibujo hecho por código al arte de verdad con IA gratuita — el Taller de viñetas y las 130 viñetas clave (05-10, noche)

**Qué pidió el autor:** primero, hacer el manga «más visual, más inmersivo,
que se sienta cada golpe, cada voz». Al ver el primer tráiler de prueba lo
rechazó: «son dibujos hechos en PowerPoint por un niño de 7 años… quiero un
manga, la historieta viva, no un video». Después pidió «una IA totalmente
gratis» y buenas indicaciones para generar a los comandantes y a los dioses.

**Lo que se aprendió (comprobado):**
- El arte que dibuja el lector con código (siluetas en canvas) **no puede
  verse profesional**, por más efectos y sonido que se le pongan. Se dejó de
  pulir ese camino.
- El catálogo de complementos de Claude no tiene nada que genere voces,
  música o imágenes para esto. Lo que sí sirvió: el modelo gratuito de
  imagen **Animagine XL 4.0**, especializado en anime y manga.
- **Corre en este contenedor sin tarjeta gráfica**, pero lento: unos 6
  minutos por imagen. Las 796 viñetas serían unas 80 horas. El autor dijo
  que 80 horas le parece razonable, porque las imágenes «tienen más vida».
- **Corre gratis en internet** en el Space oficial
  (huggingface.co/spaces/Asahina2K/animagine-xl-4.0), en 10 a 13 segundos
  por imagen, con un cupo diario. El autor lo probó él mismo con Juana y
  funcionó.
- **Los tropiezos reales, y cómo se corrigieron:**
  - Alejandro salió **muchacha de anime** con la indicación de la biblia.
    Con el «blindaje» de género y edad salió hombre adulto en las 5 pruebas.
  - Juana salió **sexualizada y con lazos** cuando no había negativo, y con
    negativo salió **con cara de niña y heráldica**.
  - Zeus salió con la **piel negra** por la luz dramática.
  - Los nombres de personajes arrastran diseños de videojuegos.
  Todo eso quedó escrito en las indicaciones y en el README.

**Lo que se hizo:**
- **Indicaciones de los 45 personajes**: 20 comandantes, 3 secundarios, 20
  dioses, los Doce Hermanos (por ahora una entrada base) y Apeiron. Las
  escribieron agentes desde la biblia visual, otro las revisó, y se
  probaron con imagen Alejandro, Juana, Takeko, Catalina y Zeus.
- **Indicaciones de las 130 viñetas clave**: las 19 aperturas, las 24
  páginas completas, los 55 golpes más fuertes y las primeras apariciones.
  Cada viñeta trae qué debe verse y qué revisar antes de aceptarla, y
  cuatro validadores las revisaron contra el guion.
- **El Taller de viñetas**, una página publicada en claude.ai:
  https://claude.ai/artifact/32GHeTuLiYxm4B5xs1SSqV
  - Tiene botón de copiar por indicación, los pasos del Space casilla por
    casilla y el avance por capítulo.
  - **El autor puede subir ahí mismo la imagen que le guste.** Queda
    guardada en su cuenta, y Claude la toma de ahí para el manga.
  - Se probó que guarda y lee (un documento de prueba, borrado después).
- Todo quedó en `la-guerra-del-dios-creador/biblia-visual/animagine/`
  (`personajes.json`, `vinetas-clave.json`, el taller y un README que
  explica qué es cada cosa).

**Decisiones del autor (05-10):**
- **Catalina de Erauso va como mujer**, con su ropa de soldado. Se le quitó
  `androgynous` a la indicación.
- **A Khalid ibn al-Walid se le ve la cara.**
- **Los Doce Hermanos se inventan todos**, cada uno con su diseño. Al
  cerrar esta nota, el diseño estaba en curso.
- El plan de trabajo que eligió: **él genera en el Space las viñetas que
  más importan** con las indicaciones de cada una, la máquina genera el
  resto, y Claude las monta en el manga.

**Visto de paso:** las 8 ilustraciones que ya están en el lector
(`lector/assets/art/`) llevan en la esquina inferior derecha una estrellita
de cuatro puntas que parece la marca de agua de la herramienta con que se
hicieron. Conviene recortarla antes de publicar. Se le avisó al autor.

**Cuentas pendientes del 25-09:** el PR #816 (la edición coleccionista) se
fusionó el 25-09. La entrada vieja todavía lo daba como pendiente.

**Más tarde, la misma noche (05 al 06-10):**
- **Los Doce Hermanos, diseñados uno por uno**, como pidió el autor
  («inventarlos todos»). Hay una regla de familia: son leyes y no personas,
  sin cara, manos ni ropa. Cada uno se distingue por su forma, por su
  técnica de tinta y por lo que le hace al mundo alrededor, y tiene su
  escala: de 1,8 m (Nous) a 7 m (Ozymandias). Lo nuevo se inventó desde el
  códice y el guion: los cuatro sin clave (Ananke, Echos, Morphos, Nous) y
  todas las escalas. Quedó en la biblia (`02-generales-divinos.md`) y en
  `personajes.json`, que pasó de 45 a 56 entradas.
- **Probados con imagen en esta máquina**, dos rondas de tres Hermanos:
  - Kenoma funciona: un hueco blanco recortado, sin persona.
  - En Morphos y Kyklos la IA metió una persona en la primera ronda. Sin
    «standing» y «silhouette», Kyklos ya sale sin persona, pero los anillos
    salen como remolino. Morphos todavía trae una figurita.
  - Conclusión: con solo texto no alcanza para las formas geométricas;
    hace falta un esquema de composición.
- **La «página viva» del capítulo 1 quedó lista** (`la-guerra-del-dios-creador/lector/demo/pagina-viva-cap1.html`):
  dos páginas de manga con 12 viñetas para recorrer con el dedo. Tiene
  maqueta de mangaka, globos y onomatopeyas dibujadas, brasas, antorcha
  que parpadea, paralaje leve, y golpes y voces con un toque. Un agente
  editor la revisó tres veces. Su juicio final: ya no parece PowerPoint y
  la rotulación está casi a nivel profesional, pero **el arte es
  provisional**. Son recortes de las 6 ilustraciones del autor sobre un
  escenario pintado por código, sin poses nuevas y con mezcla de estilos.
  El arte de verdad sale del Taller de viñetas. Se probó en Chromium sin
  tarjeta gráfica: 0 errores; en celular simulado, 22 a 35 cuadros por
  segundo al desplazar, y el sonido sale en el mismo instante que el golpe.
- Las decisiones de Catalina y de Khalid ya están escritas en
  `01-comandantes-humanos.md`.
- El gate local del 05-10 salió **ROJO por una sola prueba**: la que revisa
  que el contenedor tenga LibreOffice completo, y a este le faltan los
  módulos de Word, Excel y PDF. Las otras 15.824 pasaron, junto con el
  formato y el juego dorado. Es un faltante de esta máquina, no del
  cambio, que solo tocó archivos del manga.

**06-10-2026:** el autor vio la página viva. «Me gusta. Lo único que
quitaría serían las voces: mejor no, solo el sonido y movimiento.»
Se quitaron el botón y el código de las voces, y también el audio de
voces que iba dentro del archivo (pasó de 1,6 MB a 1,3 MB). Siguen el
sonido de golpes y ambiente y todo el movimiento. Probado en celular y PC
simulados: 0 errores, sin botón de voces, el sonido arranca con un toque
y suenan los golpes VUUUM, TUM y KLIK.

**06-10-2026, decisiones del autor para el capítulo 1:**
- **Formato: páginas de libro**, como un manga impreso, y no tira vertical.
  Las 14 páginas del guion pasan a ser 14 páginas del libro, cada una con
  sus viñetas.
- **El cuenco de Tobías (pág. 6, viñeta 2) se incluye.**
- Arrancó el **piloto del capítulo 1 con arte de verdad**: las 10 viñetas
  clave se generan en esta máquina (unos 70 minutos), y un agente escribe
  las indicaciones de las otras 25. Después se generan esas 25 (unas 3
  horas), se revisa cada imagen, se repiten las malas y se arma la edición
  en páginas con globos, sonido y movimiento.

**06-10-2026, tarde: la máquina se reinició y quedó más lenta.** El autor
dijo: «el tiempo invertido no me importa, lo que me importa es que salga
una buena historieta».
- A las 13:12 el contenedor volvió con otro procesador (Xeon de 2,8 GHz, 4
  núcleos), sin la parte que aceleraba el dibujo (AMX). Comprobado con
  `lscpu`. La forma de antes pasó de unos 11 a 117 segundos por paso.
- Se paró la tanda de las 10 viñetas clave y se midieron otras formas.
  Cada medida es en segundos por paso, a 832x1216, con la máquina sola:

  | Forma | Segundos por paso | Memoria |
  |---|---|---|
  | La de antes (bf16) | 117,2 | 5,8 GB |
  | Mixta | 96,0 | 6,5 GB |
  | **Precisión completa (fp32), la escogida** | **42,5** | 10,6 GB |
  | OpenVINO fp16 | 34,2 | 13,3 GB (no cabe con lo demás) |
  | OpenVINO int8 | 27,3 | 8,4 GB |

- Se escogió fp32: una imagen de 28 pasos tarda unos **20,6 minutos**
  (28 × 42,5 s, más 48 s del paso final). OpenVINO int8 es un 36 % más
  rápido y en la comparación no se ve pérdida de línea
  (`cap1/gen/_bench/comparacion_fp32_vs_ovint8.png`, en el scratchpad).
  Pero no admite la cara de referencia ni el esquema de composición, que
  son justo lo que da calidad. Quedó listo para usarlo, si hace falta, en
  las viñetas que no los llevan.
- **Cuentas con esta máquina** (sacadas de los 20,6 minutos):
  - Capítulo 1: 12 retratos de referencia (unas 4 horas) más 35 viñetas con
    3 versiones cada una (unas 36 horas). Con las que haya que repetir,
    **unas 45 a 50 horas**.
  - El manga entero, con una sola versión por viñeta, ya no sale en 80
    horas sino en **unas 270** (796 × 20,6 min). Con tres versiones por
    viñeta, unas 820.
  - Si la máquina vuelve a tener AMX, todo se divide más o menos por diez.
    Eso no depende del proyecto.
- Se armó un generador nuevo (`cap1/gen/generador.py`, en el scratchpad).
  - Lee los pesos «(x:1.2)» como el Space.
  - Admite cara de referencia (IP-Adapter) y esquema de composición
    (ControlNet).
  - Dibuja varias versiones por viñeta, con una hoja para compararlas.
  - Retoma donde quedó y avisa cada paso que sigue vivo.
  Al cerrar esta nota estaba en pruebas.

**06-10-2026, 16:30 a 17:30: la máquina se apaga si Claude se queda quieto.**
- El generador quedó probado y arrancaron los retratos de Nerea, Tobías y
  Boudica, como proceso suelto. A los 3 minutos de que Claude terminó su
  turno, la máquina se apagó; volvió a las 17:03, recién arrancada
  (`uptime` en 0 minutos). Se perdió medio retrato.
- **Comprobado:** con una tarea que el sistema vigila (una espera en
  segundo plano lanzada por Claude), la máquina siguió viva 15 minutos sin
  nadie en el chat. Desde entonces las tandas corren sueltas y una tarea
  vigilada espera a que terminen. Esa espera se vence a las 2 horas y
  Claude la vuelve a armar.
- **Defecto del generador, corregido de raíz:** confundió el apagón con
  falta de memoria y pasó a Nerea al modo lento (bf16, una hora por
  imagen). Ahora la marca de «trabajo cortado» guarda el arranque de la
  máquina y el contador de cierres por memoria del sistema. Solo baja a
  bf16 si el contador subió en ese mismo arranque, y un cierre pedido
  (kill) no deja marca. Probado con los cuatro casos: reinicio, cierre
  sin falta de memoria, falta de memoria real y marca vieja.
- En esta máquina recién arrancada cada paso va a 64 segundos, no a 42.
  Una imagen tarda entonces unos 31 minutos. Cargar el modelo tardó 10
  minutos, porque el disco arranca en frío.
- La cola quedó así: los 12 retratos (unas 4 a 6 horas) y después,
  solas, 16 viñetas del capítulo 1 con 3 versiones cada una
  (`cap1/gen/trabajos_cap1_a.json`). Son las de Alejandro, Juana y
  Musashi, con la cara de las ilustraciones del autor, y las que no tienen
  personajes. Las otras 19 esperan a que el autor escoja las caras.
- En la prueba del generador, el «círculo de tiza brillante» salió como un
  disco blanco delante de Juana. Se corrigió la indicación de sus viñetas
  p5.2 y p4.1: ahora dice «luz fría que sube del suelo» y «líneas
  brillantes en el piso».

**06-10-2026, 17:30 a 20:50: qué mantiene viva la máquina (comprobado).**
- La espera vigilada **no bastó**: la máquina se apagó a las 17:52 igual.
  Un agente vigilante que revisaba cada 9 minutos **tampoco**: se apagó
  a las 18:45.
- En el historial del chat se vio que, en la mañana, con un agente
  trabajando sin parar, la máquina aguantó 101 minutos sin que Claude
  estuviera activo.
- **Lo que funciona:** un agente vigilante que hace algo cada 2 minutos y
  medio, con el modelo más económico, en vueltas de unas 2 horas. Desde
  las 18:45 la máquina no se ha reiniciado (`uptime` de 2 h 02 min a las
  20:48). Cuando termina una vuelta, Claude lanza la siguiente.
- Cada apagón costó unos 20 minutos de dibujo: lo que iba a medias más los
  10 minutos de volver a cargar el modelo. En el día se perdieron cerca
  de hora y media. Los latentes guardados antes del paso final salvaron
  un retrato.
- La velocidad cambia con cada máquina que toca: entre 34 y 64 segundos
  por paso, o sea entre 16 y 30 minutos por imagen.
- **Retratos a las 20:48:** Nerea 4 de 4, que ya se le mostraron al autor
  para que escoja (la 4103 es la que más se ajusta a la ficha; la 4104 se
  ve algo masculina). Tobías 3 de 4 y Boudica 0 de 4.

**06-10-2026, 20:50: decisión del autor.** «Me gusta la semilla 4103»: esa
es la cara de Nerea.
- Se guardó en el proyecto, en gris
  (`biblia-visual/animagine/referencias/nerea_s4103.webp`), y quedó anotada
  en `personajes.json` (`referencia_aprobada`) y en el README de esa
  carpeta.
- Sus 5 viñetas solas (p2.1, p2.3, p10.1, p10.2 y p12.3), con 3 versiones
  cada una y esa cara de referencia, quedaron en cola detrás de las 16
  viñetas (`cap1/gen/trabajos_cap1_b.json`, en el scratchpad).
- Ese cambio se fusionó como el PR #899. Los chequeos de GitHub no
  corrieron: la cuenta tiene un problema de pago, según la anotación de
  GitHub, y quedó explicado en el PR.
- Un vigilante, con el modelo más económico, hizo sus 48 revisiones todas
  a la vez en 7 minutos, y la máquina quedó sin cuidado. Desde entonces el
  vigilante usa un modelo intermedio, con la orden explícita de hacer una
  sola llamada por mensaje.

**06-10-2026, 21:50: decisión del autor.** «4204, me gusta esta»: esa es la
cara de Tobías (`referencias/tobias_s4204.webp`, anotada en
`personajes.json`). Su viñeta sola, p2.2, quedó en cola detrás de las de
Nerea (`cap1/gen/trabajos_cap1_c.json`).
Se fusionó como el PR #904.

**06-10-2026, 22:00: el autor delega la escogencia.** «No te detengas por
nada. Hasta ahora las recomendaciones que me has hecho de las imágenes son
las que me han gustado, así que confío en ti y en que escogerás las
mejores. Sigue trabajando, no importa el tiempo que demores.»
- Desde aquí Claude escoge la cara de Boudica y la mejor versión de cada
  viñeta, y deja anotado por qué en cada caso.
- Las tres dudas de guion que seguían abiertas se resolvieron con la
  opción por defecto, y quedan anotadas para que el autor las cambie si
  quiere:
  - Tobías sale más sereno en p6.2.
  - La espada de Musashi va envainada en p13.2.
  - Catalina está de pie en p11.1.
  - La lectura va de izquierda a derecha.
- Quedó en cola la tanda E (`cap1/gen/trabajos_cap1_e.json`): las 9
  viñetas «de varios personajes».
  - El guion ya resolvía casi todas con un personaje en foco y el otro
    fuera de cuadro o de espaldas. Por eso cada una lleva la cara de
    referencia del personaje en foco.
  - Solo p8.3, la del grupo, va sin referencia.
  - Las difíciles llevan 4 versiones en vez de 3.

**06-10-2026, 22:45: la cara de Boudica, escogida por Claude.** Salieron
las cuatro y se escogió la **1404**
(`referencias/boudica_s1404.webp`, anotada en `personajes.json`).
- Es la que más se ajusta a la ficha: cicatriz en la cara, pecas,
  mandíbula marcada, torque, broche del manto y ojos verdes. También es
  la que más aparenta los cuarenta y tantos años.
- Las otras se veían más jóvenes. La 1402 además resaltaba el pecho, que
  es justo lo que el negativo intenta evitar.
- En gris el pelo de la 1404 sale oscuro. A color sería castaño oscuro,
  no pelirrojo; en el manga en blanco y negro no se nota. La 1401 tiene el
  tono más rojizo, por si el autor prefiere esa.
- Sus 4 viñetas (p7.1, p7.2, p8.1 y p13.3) quedaron en cola al final
  (`cap1/gen/trabajos_cap1_d.json`).
- La cola completa, en orden: A (16 viñetas, empezó a las 22:45), B
  (Nerea), C (Tobías), E (varios personajes) y D (Boudica). Son 35
  viñetas y 109 versiones.
- Se fusionó como el PR #905.

**06-10-2026, noche: dos tropiezos de memoria, corregidos.**
- **p1.1 con esquema de composición no cupo.** El generador esperó 30
  minutos a que hubiera memoria para el ControlNet y la dejó pendiente.
  Con la UNet en fp32 cargada, el ControlNet se pasa por unos 0,1 GB.
  Queda la versión de la prueba (`c01_p1.1_s1001`, con el esquema), y al
  final de la cola van 3 versiones sin esquema (tanda F, id `c01_p1.1t`).
- **Tres viñetas iban al modo lento por un cálculo demasiado cauto.** p3.3
  (1024x1024), p9.2 y p13.2 (896x1152) quedaron en bf16, unas 9 horas en
  vez de 3. El cálculo decía que faltaban 0,02 a 0,04 GB, pero usaba 1,7
  GB para el IP-Adapter y lo medido es 1,57.
  - Se corrigió a 1,6 en el generador (`GB_IP`).
  - Esas tres van al final en fp32 (tanda A2).
  - Un vigía (`vigia_bf16.sh`) corta la tanda A justo antes de que empiece
    la parte en bf16.

**06-10-2026, noche: la maqueta de las 14 páginas, lista.** La armó un
agente, sin navegador, para no quitarle memoria al dibujo. Está en el
scratchpad, en `cap1/paginas/`.
- Formato libro B5 (1654x2339 px), lectura de izquierda a derecha.
- Lleva las 35 viñetas, 45 textos entre globos y cartelas (copiados del
  guion y revisados contra `guerra-data.json`), 10 onomatopeyas y el
  título del capítulo sobre la splash.
- `componer.py`, que solo usa Pillow, arma cada página con las imágenes
  escogidas (`escogidas.json`). Tiene una revisión automática: texto contra
  guion, globos montados, caras tapadas y orden de lectura.
- La página 1 ya está armada con la imagen real y se ve como un manga
  profesional.
- **Decisiones de puesta en escena que no están en el guion**, anotadas en
  `maqueta.json` y en el README de esa carpeta para que el autor las
  revise:
  - el título sobre la página 1;
  - parlamentos largos partidos en dos globos;
  - insertos en lugar de dos viñetas horizontales apiladas;
  - el lado desde donde habla Nerea fuera de cuadro en la página 5;
  - KACHIK en vez de KLIK.
- **Pendiente de esa parte:**
  - Ajustar los globos y el foco al escoger cada imagen (opción `--guias`).
  - La página 11 cae junto a la 10 al abrir el libro: es un tema de
    imprenta que decide el autor.
  - Para la página viva hay que embeber las imágenes y subir la letra en
    el teléfono.

**07-10-2026, 00:01: otro reinicio, pero con buena noticia.**
- La máquina se reinició aunque el vigilante estaba trabajando. Llevaba 5
  horas encendida. El vigilante ayuda, pero no lo evita siempre.
- Volvió en otro procesador (Xeon de 2,1 GHz) **con AMX**. El generador lo
  detecta solo y usa bf16:
  - **9 segundos por paso**, incluso con el esquema de composición; antes
    eran 42. Unos 5 minutos por imagen.
  - Usa unos 6,8 GB de memoria, así que ahora sí caben el ControlNet de
    p1.1 y el IP-Adapter juntos.
- Se relanzó toda la cola en una sola fila: A, B, C, E, D, F y A2.
  - Las versiones que ya estaban hechas en fp32 se conservan; el generador
    no las pisa.
  - Si la máquina mantiene el AMX, lo que falta del capítulo 1 son unas 9
    a 10 horas.

**07-10-2026, 00:30 a 04:40: revisión y escogencia de las primeras
viñetas.** Hubo otro reinicio a las 00:23. Desde ahí la máquina aguantó
más de 4 horas, con AMX, a 7-9 segundos por paso.
- **Escogidas o provisionales: 14 de 35.**
  - p1.1: la 1001, provisional.
  - p3.2: la 1006, provisional.
  - p3.3, p4.2, p5.2, p6.1, p9.1, p9.2, p12.1, p13.1, p13.2 y p14.1.
  - p4.1: la 1102, provisional.
  - p10.3: la versión con mapa 2128, provisional.
- Cada decisión, con las versiones vistas y la razón, queda en
  `cap1/decisiones_vinetas.json` (en el scratchpad). La imagen escogida va
  en `cap1/paginas/escogidas.json`.
- **La página 14 ya está armada** con arte real; quedó muy fuerte. Se le
  mandó al autor.
- **Escenas que la IA no resuelve solo con texto:** los veinte círculos
  separados (p1.1, p3.1, p10.3), las figuras de pie dentro de los
  círculos (p3.2) y los veinte resucitados en el anillo (p11.1).
  - Para cada una se armó un **mapa de profundidad por código**, en el
    scratchpad: `arte-local/profundidad_circulos.py`,
    `profundidad_siluetas.py` y `profundidad_grupo.py`.
  - Los 20 círculos ya salen separados. Con discos llenos se ven como
    agujeros o platos blancos; la versión 2 usa aros finos y un mapa más
    suave.
  - En p1.1, la versión con círculos (c s1102) cumple el guion pero le
    quita fuerza a la página de apertura. Por eso sigue la 1001 mientras
    llega la de aros finos.
- **Repetidas con la indicación reforzada:** p4.1, para que se mire las
  dos manos.
- En las tandas que faltan se agregó al negativo «split screen, multiple
  panels, border». La IA metía viñetas o marcos dentro de la imagen
  (5 de 39 versiones).
- La cola se reordenó para que las tandas con mapa vayan primero. Si hay
  reinicio, la fila es: lo que falte de A, después G, B, C, E, D y F.

**07-10-2026, 04:40 a 08:20: 24 de 35 viñetas con imagen y 7 páginas
armadas.** La máquina lleva casi 8 horas sin reiniciarse.
- **Acabado de noche** (`cap1/acabado/noche_brillo.py`, en el scratchpad).
  Con los mapas, los círculos salían bien dibujados pero grises, como de
  día. El acabado oscurece la imagen con una curva y le da resplandor solo
  a lo más claro; no toca el dibujo. Con eso p3.1 quedó como pide el
  guion: veinte círculos que arden en la oscuridad. Se usó también en
  p10.3 para que las dos viñetas rimen.
- **p1.1, decisión final: la versión con aros finos y control suave.**
  Armada en la página 1 junto a la otra, se lee mejor: la columna de humo
  sube recta desde el centro del ritual y el anillo se ve completo.
- **p3.2: siluetas en círculos que brillan en el suelo**, con el mapa más
  suave (0,35). Reemplaza a la de los halos.
- **p11.1:** la versión con la cámara más cerca metía una figura sobre la
  muralla que parecía un dios o un villano, y eso no está en el guion. Se
  quedó la de los veinte con sombras largas. Va un último intento con las
  épocas reforzadas.
- **Páginas armadas con arte real:** 1, 2, 3, 4, 5, 10 y 14 completas; la
  11 completa con la imagen provisional. Ninguna tiene avisos en la
  revisión automática: globos montados, caras tapadas, texto contra el
  guion. Se le mandaron al autor la 1, la 3, la 10 y la 14.
- Repeticiones en cola: p10.2, para que salga la hoja flotando, y p11.1
  con las épocas reforzadas.

**07-10-2026, 08:20 a 12:45: el piloto del capítulo 1, terminado.**
- **Las 35 viñetas tienen imagen escogida y las 14 páginas están
  armadas.** La revisión automática da 0 avisos.
  - Salieron 158 versiones de viñetas y 12 retratos.
  - La cola terminó a las 11:56. Desde las 00:23, la máquina aguantó más
    de 12 horas seguidas con el vigilante.
- **Las últimas repeticiones sirvieron:**
  - p11.1 ya muestra guerreros de épocas distintas: abrigo mongol,
    armadura medieval, túnica celta.
  - p8.3 quedó como una fila de caras iluminadas desde abajo. Con el plano
    general salían arquitectura, soles negros y agujeros negros.
  - p8.2 queda sin torres inventadas.
  - p10.2, con el libro deshaciéndose en hojas.
- **Al armar se movieron a mano los globos que tapaban caras** (páginas 6,
  7, 9 y 12). Desde la 6, cada página se revisa con `--guias` antes de
  darla por buena.
- **Guardado en el repositorio:** `la-guerra-del-dios-creador/lector/cap1-piloto/`,
  unos 17 MB.
  - Las 14 páginas y la hoja de miniaturas, en webp.
  - La viñeta escogida de cada id.
  - `decisiones_vinetas.json`, con la razón de cada escogencia.
  - La maqueta con `componer.py` y sus fuentes, con licencia OFL.
  - El generador, con los trabajos y los mapas de profundidad.
  - README que explica qué es, cómo se hizo, cómo se rehace y qué decide
    el autor.
- Se probó que la copia del repositorio vuelve a armar la página 3 igual
  que el original: diferencia media de 1,3 sobre 255, por la compresión.

**07-10-2026, 12:45 a 14:00: la versión viva del capítulo 1, publicada.**
- **Las 14 páginas se leen como un libro, con movimiento y sonido y sin
  voces.** En el computador salen a doble página y en el celular una a la
  vez, con una lupa para leer los globos.
  - Publicada en claude.ai para abrirla desde el celular (privada, solo la
    cuenta del autor): <https://claude.ai/artifact/VKERQeiYecNiuWAszJaauN>.
  - Guardada en `la-guerra-del-dios-creador/lector/cap1-piloto/viva/`.
- **Los globos caen exactamente donde están en las páginas impresas,**
  porque el lector usa las mismas funciones de `componer.py`. Se compararon
  61 piezas una por una, y ninguna se aparta más de 1 px de 1654.
- **Pruebas en Chromium, en computador y en un celular simulado:**
  - 0 errores.
  - Las 14 páginas se pasan tocando y deslizando.
  - Los 8 golpes de las onomatopeyas suenan en el mismo instante en que
    entra la imagen.
  - Falta probarlo en un teléfono de verdad.
- **El sonido viene apagado**, porque el navegador no deja sonar nada antes
  de que el lector toque algo. Suenan el viento y los golpes. El motor de
  sonido es el de la página viva aprobada: se comprobó que es idéntico.
- **Se volvió a armar desde la copia del repositorio**, y salió idéntica,
  byte por byte, a la publicada.
- **Un corte a la mitad, sin pérdida:** el programa de la sesión se
  reinició mientras el agente probaba (la máquina no). El agente se
  retomó y solo repitió la prueba que quedó a medias.
- **Defecto del vigilante, anotado para la próxima cola** (no se arregló,
  porque ya no hay cola):
  - Para saber si la cola seguía viva, buscaba el proceso con
    `pgrep -f "bash cola.sh"` dentro de `bash -c '...'`. Así se
    encontraba a sí mismo, y siempre decía «VIVA».
  - La próxima vez: buscar con `pgrep -f "^bash cola.sh"`, o guardar el
    número del proceso en un archivo y mirar ese.
  - Volvió a pasar el mismo día con `pkill -f "http.server 8765"`: el
    comando se mató a sí mismo, aunque el servidor también se cerró.
  - Y una tercera vez con `pkill -f "seq 1 20"`. **Regla:** el patrón de
    `pkill -f` o `pgrep -f` debe empezar con `^` y el nombre del programa
    (`^python3 -m http.server`), o hay que matar por número de proceso.

**07-10-2026, desde las 14:00: el autor revisó la versión viva.**
- **En el celular se ve bien.**
- **Algunos sonidos le suenan raros.** Todos salen de un motor que los
  fabrica con fórmulas, sin grabaciones.
- **El ¡GRAAAAH! ahora es un golpe sordo**, como él escogió. Ya está
  publicado en la misma dirección (versión 2).
  - Se probó: suenan los 8 golpes, con «GRAAAAH/golpe», y sin errores.
  - Está en `FAMILIA_SONIDO`, dentro de `viva/construir.py`.
- **Para los demás sonidos se buscan grabaciones reales de uso libre**
  (CC0), 3 por sonido, para que el autor escoja de oído. Claude no puede
  oír, así que con el sonido no escoge por él, como sí hizo con las
  imágenes.

**07-10-2026, 14:00 a 15:30: los sonidos que escogió el autor, en la
versión viva.**
- **Grabaciones reales encontradas:** un agente buscó 3 por sonido (21 en
  total) en Freesound y en los paquetes de Kenney. Todas son CC0: se usan
  sin pagar ni pedir permiso.
  - Se revisó la licencia en la página de origen de cinco de ellas, y
    todas decían CC0.
  - Se descartaron 21 por dudas de licencia, por tener ruido o por estar
    hechas con IA.
- **Probador de sonidos**, publicado en
  <https://claude.ai/artifact/Jb4SxQEe5ijfAxa7GdNU6E>:
  - Una ficha por sonido, con su viñeta, el sonido del motor y las 3
    grabaciones, todas al mismo volumen.
  - Lo que el autor marca se guarda en la página y Claude lo lee de ahí.
- **Lo que escogió el autor:**
  - Viento: grabación 1, del desierto de Atacama.
  - FWOOOM: grabación 2. TUM: el del motor. ¡GRAAAAH!: grabación 1.
  - VMMMMM: grabación 2. KACHIK: grabación 3. ZSH: grabación 3.
- **Ya están en la versión viva**, publicada en la misma dirección
  (versión 3):
  - Cada grabación suena igual de fuerte que el sonido al que reemplaza
    (medido en LUFS; quedan a 0,5 dB o menos).
  - Se probó: suenan los 8 golpes en el instante de su onomatopeya, sin
    errores, también en la copia sin internet.
- **Dónde quedó todo en el repositorio:**
  - las grabaciones y sus créditos, en `cap1-piloto/viva/sonidos/`;
  - el probador y el catálogo de candidatas, en
    `cap1-piloto/viva/probador_sonidos/`.
- **Una idea que no sirvió, anotada para no repetirla:** igualar el
  volumen midiendo cada archivo por separado da hasta 9 dB de diferencia
  con lo que se oye de verdad. El compresor del motor aplasta más los
  golpes cortos y secos. Hay que medir pasando el sonido por la misma
  cadena del lector, varias vueltas.

- **GitHub rechazó la subida** de este cambio (15:08) con «Internal Server
  Error», de su lado: también falló al subir solo lo que ya tiene el
  proyecto principal, y la página de estado de GitHub decía que todo
  funcionaba. También falló con otro nombre de rama, que el autor
  autorizó probar. Subió solo, a las 15:18, en un reintento automático.
  Si vuelve a pasar: guardar el cambio y reintentar cada pocos minutos.
- **Fusionado en el #914.** El autor oyó la versión viva con sus sonidos y
  dijo: «ya los oí, suenan bien». Con eso queda cerrado el frente del
  sonido del capítulo 1.

**07-10-2026, 15:45: tres decisiones del autor.**
- **Página 10:** los círculos se apagan uno a uno, como dice el guion. Hasta
  hoy respiraban.
- **Se corrigen las cinco viñetas que cumplían a medias:** 4.3, 8.2, 10.2,
  11.1 y 12.2. Se vuelven a dibujar con lo que pide el guion.
- **El manga sigue en este repositorio.** No se crea uno aparte para las
  imágenes.
- La máquina se reinició hacia las 14:55. El modelo y el entorno de dibujo
  siguen en el scratchpad (`arte-local/hf` y `arte-local/venv`). Python
  del sistema perdió torch, pero el generador usa el entorno guardado.

- **p10.3: los círculos ya se apagan uno a uno** en la versión viva (aún
  sin publicar; va junto con las viñetas corregidas).
  - Los 21 discos se encuentran en la misma imagen (`detectar_circulos`).
    Al primer intento, con la máscara de luz, salían solo 14 y partidos.
  - Cada uno titila, pierde la luz y se oscurece; el del centro va de
    último.
  - Probado en el navegador: 21 encendidos al primer segundo, 15 a los
    8 s, 8 a los 15 s y 0 a los 26 s, sin errores en PC ni en celular.

**07-10-2026, 15:50 a 19:25: las cinco viñetas, otra vez en el dibujo.**
- **Diseño** con un flujo de 10 agentes: un diseñador y un revisor
  adversarial por viñeta, contra el guion.
  - Cada viñeta tiene su mapa de composición hecho por código y su
    trabajo para el generador, en `scratchpad/cap1/gen/correccion/`.
  - Los revisores corrigieron, entre otras cosas, un globo que caía
    sobre la mano de Nerea en p4.3 y un «cielo vacío» que habría borrado
    el humo en p8.2.
- **Dibujo:** con AMX, unos 4,5 minutos por candidata. Hubo segundos
  intentos donde hizo falta.
- **Escogidas** (las razones están en `decisiones_vinetas.json` y en
  `correccion/revision_dibujo/notas.md`):
  - **p12.2: h s4343.** Nerea de espaldas en primer plano y Alejandro de
    frente.
  - **p8.2: h s4312.** Nerea diminuta ante el cielo negro y el humo.
  - **p4.3: i s4306.** Alejandro de espaldas en primer plano y Nerea
    anciana con las manos abiertas. En la tanda h, el moño de Nerea se le
    pasaba a la figura de espaldas.
  - **p10.2: i s4327.** Una sola hoja visible, flotando a su derecha. En
    la tanda h, la hoja salía como un parche de la túnica.
  - **p11.1: i s4335**, al tercer intento (tanda j). Alejandro distinto
    en el centro, de noche, con los guerreros dispersos. En la tanda h, el
    mejor Alejandro traía al fondo un edificio gótico con una figura sobre
    una tarima. En la j se bloquearon por negativo; tres de las cuatro le
    pegaban a Alejandro el moño de Musashi.
- **Ya armadas en sus páginas** (4, 8, 10 y 12), con 0 avisos:
  - Se movieron las zonas de no tapar a las caras nuevas.
  - Se corrieron dos textos: un globo en p4.3 y una cartela en p10.2.
  - En `maqueta.json` se editó solo cada bloque, para no reformatear el
    archivo entero.

**07-10-2026, 19:35 a 20:10: las cinco viñetas, en el libro y en la
versión viva.**
- **Las 14 páginas se armaron otra vez,** con 0 avisos en la revisión.
- **Se exportaron al repositorio** con `exportar_repo.py`:
  - las páginas 4, 8, 10, 11 y 12;
  - las cinco viñetas, la maqueta, `escogidas.json` y
    `decisiones_vinetas.json`;
  - el nuevo `generador/correccion/`, con los trabajos, los scripts de
    los mapas, los mapas en webp y las notas de revisión.
- **Una trampa del exportador, arreglada de raíz:** el exportador
  copiaba al repositorio versiones sin `ruff format` de siete `.py` y
  ensuciaba el diff solo con formato. Se pasaron las versiones
  formateadas al scratchpad y ahora exportar dos veces no cambia nada.
- **Versión viva:**
  - El polvo de p10.2 cae de las manos y de la hoja nueva.
  - En las pruebas: fidelidad de 1 px contra las páginas impresas,
    0 errores en PC y celular, y los círculos de p10.3 se siguen apagando
    21 → 15 → 8 → 0.
  - Publicada en la misma dirección (versión 4).

**07-10-2026, 20:15: el autor fusionó el PR #921 y dijo «SEGUIR».** Se
toman las tres pegas que quedaron anotadas en las corregidas. Se cambia
una sola cosa por viñeta, la que causa la pega (tanda k, 12 candidatas,
lanzada a las 20:27):
- **p12.2, el fondo parecía la pared de ladrillo de un cuarto.** El mapa
  ponía una muralla de 16 m que llenaba todo el fondo, y el prompt decía
  «stone wall».
  - Mapa nuevo, `mapa_p12.2k.py`: muralla de 5,5 m con almenas, como la
    de p11.1, y arriba una franja de cielo de noche donde va el globo.
  - En el prompt, «stone wall» pasa a «battlements, night sky».
  - Nerea y Alejandro quedan donde estaban.
- **p10.2, el fondo eran bloques y vigas.** El cielo vacío del mapa, con
  «fortaleza de piedra» en el prompt, invitaba a la IA a llenarlo de
  arquitectura.
  - En el prompt va ahora «fondo oscuro, noche, antorchas a lo lejos»
    (las antorchas salen del guion, pág. 9).
  - En el negativo entran arquitectura, vigas, bloques, columnas e
    interior.
  - El mapa no cambia.
- **p11.1, casi todos miraban a la cámara.** El bloque de Alejandro decía
  «facing viewer» («de frente a la cámara»), y en una imagen de grupo eso
  se les pega a todos.
  - Ahora dice «mirando a otro lado».
  - En el negativo entran «mirando a la cámara» y «multitud», contra los
    que sobran de veinte.
- **Herramienta nueva, `correccion/contar.py`:** cuenta las piezas del
  prompt y del negativo de cada trabajo. Encontró que en la p10.2 de la
  tanda i el negativo ocupaba 4 bloques y el prompt 3, la misma trampa que
  el revisor ya había corregido en p12.2. Esta vez se deja igual a
  propósito, porque con esa misma condición salió la buena 4327 y cambiar
  el negativo movería muchas cosas a la vez. Queda anotado en el trabajo.

**07-10-2026, 20:27 a 21:40: la tanda k, escogida, armada y publicada.**
Dibujó las 12 en una hora, a unos 4,5 minutos cada una. Escogidas (las
razones están en `decisiones_vinetas.json` y en
`correccion/notas_de_revision.md`; la anterior queda en `escogida_antes`):
- **p12.2: k s4363.** Patio de noche, muralla con almenas y resplandor de
  antorchas, sin pared de cuarto. Alejandro mira hacia abajo a Nerea, que
  está de espaldas.
- **p10.2: k s4354.** Noche con gradas de piedra, sin vigas. Nerea, de
  túnica clara, lee la hoja grande que flota a su lado. Las hojas de más
  quedan fuera del recorte o debajo del inserto p10.1.
- **p11.1: k s4356.** Unos veinte guerreros de épocas distintas, girados
  unos hacia otros. Alejandro, con melena castaña y manto negro, mira a un
  lado.
  - Tres de las cuatro candidatas le pusieron al del centro el moño de
    samurái de Musashi; ya había pasado en la tanda j.
  - La 4335 tenía un cielo más dramático, pero casi todos miraban a la
    cámara.

Detalles del cierre:
- **Retoque de noche:** p12.2 y p11.1 salieron grises, como de día. Se
  les aplicó `noche_brillo.py`, el mismo retoque de tono de p3.1, que no
  cambia el dibujo: gamma 1,4 a p12.2 y 1,8 a p11.1. Con 2,0, la cara de
  Alejandro quedaba en sombra.
- **Páginas 10, 11 y 12:** armadas de nuevo, con las zonas de no tapar
  movidas a las caras nuevas. Revisión: 0 avisos.
- **Versión viva:** publicada en la misma dirección (versión 5). Los
  datos y la página no cambiaron, solo las tres viñetas. En las pruebas:
  - 0 errores en PC y en celular;
  - los círculos de p10.3 se siguen apagando 21 → 15 → 8 → 0;
  - ninguna pieza se aparta más de 1 px de la página impresa.
- **Publicar:** antes de publicar encima, la plataforma pidió leer las
  tres viñetas publicadas. Se comprobó que eran idénticas a las del
  repositorio; nadie las había cambiado.

**07-10-2026, 21:50: el autor pidió el archivo HTML y «sigue con las
demás que hacen falta».**
- **El archivo:** se le mandó `capitulo1-vivo.html`, la copia de 13,4 MB
  que abre sin internet, ya con las viñetas de la tanda k.
- **«Las demás»** se tomó como el resto del manga, y se empezó por el
  capítulo 2, «Mil rostros, ninguna verdad»: 14 páginas, 40 viñetas.
- **Costo, avisado al autor antes de lanzar:**
  - capítulo 2: unas 120 imágenes, unas 9 horas de dibujo, más los
    reintentos y el armado;
  - capítulos 3 a 19: unas 760 viñetas más, a un ritmo parecido por
    capítulo.
- **Retratos de Catalina de Erauso** (protagonista del capítulo, todavía
  sin cara de referencia).
  - La primera ronda (2801-2806, cuatro con sombrero y dos sin él) no
    sirvió: la cicatriz salió en la mejilla y no sobre la ceja, y casi
    todas se leen como un muchacho. El autor decidió que va como mujer.
  - Segunda ronda (2807-2810, sin sombrero), con más peso a «mujer
    adulta» y a la cicatriz en la ceja.
- **Las 40 indicaciones**, en `scratchpad/cap2/gen_cap2.py`:
  - 4 claves de `vinetas-clave.json` y 36 nuevas, con lo aprendido en el
    capítulo 1 (escrito en el encabezado del programa).
  - Un revisor aparte las cotejó contra el guion y encontró unas 25 cosas.
    Se aplicaron casi todas; por ejemplo:
    - contradicciones entre el prompt y el negativo;
    - una etiqueta que podía dejar a los Cambiantes sin cara;
    - el moño de samurái en el amanecer final.
- **Decisión de puesta en escena, para el autor:** los Cambiantes son la
  figura calva, pálida y envuelta en tela gris de la p14.1 del capítulo 1,
  con la cara «genérica, casi bonita» que pide el guion del capítulo 2.
- **Cola:**
  - Tanda a: las 31 viñetas que no llevan la cara de Catalina, lanzada a
    las 22:21 detrás de los retratos.
  - Tanda b: sus 9 viñetas, cuando se escoja su cara.

**08-10-2026, 00:00 a 01:45: capítulo 2, primeras escogidas y un
reinicio de la máquina.**
- **Cara de Catalina: semilla 2810**, de la segunda ronda. Quedó en
  `biblia-visual/animagine/referencias/` y en `personajes.json`.
- **Escogidas de la tanda a** (las razones, en
  `scratchpad/cap2/decisiones_vinetas.json`):
  - 1.2 s2123, Tobías aterrado;
  - 3.2 s2182, Musashi en guardia;
  - 3.3 s2191, el falso Tobías con la sonrisa vacía;
  - 4.1 s2203, el grito de Tobías;
  - 4.2 s2211, Boudica cargando;
  - 4.3 s2222, el puño en el humo.
- **Las multitudes no salen solo con texto**, igual que en el capítulo 1:
  - 1.1 y 3.1: los Cambiantes que avanzan;
  - 5.1: las copias de Nerea, Alejandro y Boudica;
  - 1.3: el círculo 6.
  Se hicieron mapas de composición por código (`cap2/gen/mapas/`):
  - una multitud en filas, de cerca o de lejos;
  - una primera fila que alterna las tres siluetas copiadas;
  - un solo aro de tiza.
  Van como reintentos (tanda c), al final de la cola.
- **El armador de páginas sirve para cualquier capítulo:**
  - `componer.py --maqueta <ruta>` toma las rutas desde la carpeta de esa
    maqueta, y solo las fuentes de letra se comparten.
  - Con la maqueta del capítulo 1, las 14 páginas salen idénticas byte
    por byte (comprobado).
  - **Tropiezo, encontrado y arreglado en la misma hora:** la primera
    versión buscaba de respaldo cualquier ruta en la carpeta del capítulo
    1, y el capítulo 2 escribió sus páginas grises encima de las del 1.
    Se restauraron desde la copia guardada antes del cambio (iguales byte
    por byte) y ahora el respaldo solo vale para las fuentes.
- **Maqueta del capítulo 2, borrador** (`cap2/paginas/`):
  - las 14 páginas, con todos los textos idénticos al guion;
  - 12 onomatopeyas nuevas a pincel, con la P nueva para ¡PAM!.
- **La máquina se reinició a las 01:10 y volvió sin el acelerador AMX.**
  - No se perdió nada: el generador se saltó solo las 31 versiones ya
    hechas.
  - Sin AMX cada versión tarda unos 19 minutos, no 4,5. Terminar el
    capítulo 2 queda en unas 32 a 35 horas, en vez de 9.
  - Se le avisó al autor. Se ofreció bajar a 2 versiones por viñeta
    (unas 24 horas); sigue con 3 porque él dijo que el tiempo no le
    importa.

**08-10-2026, 02:15 a 08:20: dos trabas de memoria del generador en la
máquina sin AMX, arregladas de raíz.**
- **Qué pasaba:** sin AMX el generador trabaja en fp32, que pesa más, y el
  proceso se queda con la memoria de la viñeta anterior (la suelta, pero
  no la devuelve al sistema).
  - Antes de cada versión pedía memoria libre sin contar esa que ya
    tenía, y se quedaba esperándose a sí mismo: 28 minutos parado en
    c02_p5.2.
  - Lo mismo antes de cargar la cara de referencia: c02_p9.1.
- **Arreglo, en `cap1/gen/generador.py`:**
  - Al dibujar, la memoria que el proceso ya retiene cuenta como
    disponible, porque el cálculo la vuelve a usar. Probado en el caso
    real: cuatro versiones seguidas sin esperar.
  - Al cargar pesos (la cara de referencia o el mapa de composición), esa
    memoria no se reusa. Si no alcanza, el generador se reinicia solo: el
    modelo carga en 14 segundos y retoma donde iba, sin repetir nada.
    Antes esperaba 30 minutos y se rendía.
- **Otra lección**, en la 5.2 y la 5.3: al quitar «multiple views» del
  negativo para que dejara dibujar copias de un mismo personaje, dos de
  cada tres versiones salieron partidas en recuadros. Para otra vez: no
  quitarlo.
- **Escogidas en este tramo:**
  - 5.2 s2242, Alejandro entre sus copias;
  - 5.3 s2252, las dos Juanas;
  - 6.1 s2261, Juana quieta;
  - 6.2 s2271, la luz en la mano;
  - 6.3 s2281, la falsa Juana atravesada por la luz;
  - 8.3 s2342, la inseguridad del líder.
- **La 8.1 va a reintento:** el sombrero de Catalina se le pegó al líder.
  Se repite con el líder solo y ella fuera de cuadro.

**08-10-2026, 13:30 a 14:00: la versión viva sirve para cualquier capítulo,
y la maqueta del capítulo 2 ya tiene puestas las viñetas escogidas.**
- **Un solo armador de la versión viva para todos los capítulos**
  (`lector/cap1-piloto/viva/construir.py --capitulo <carpeta>`).
  - Lo propio de cada capítulo pasó a `puesta_en_escena.py`, en la carpeta
    `viva/` de ese capítulo: efectos, entradas de las onomatopeyas,
    grabaciones y viento.
  - El título, el número del capítulo y el de páginas ya no están escritos
    a mano en la plantilla: los pone el armador.
  - Comprobado con el capítulo 1: `datos.json`, las luces y las viñetas
    salen idénticos byte por byte. Solo cambia una línea del comentario de
    `index.html` («la maqueta del capítulo» en vez de «del piloto»).
- **Las escogidas del capítulo 2 pasan solas a la maqueta**
  (`cap2/paginas/taller/sincronizar_escogidas.py`). Lee
  `decisiones_vinetas.json` y escribe la ruta de cada imagen; avisa si
  falta alguna. Hoy pasan 15 viñetas.
- **Colocación sobre las imágenes de verdad (páginas 3 a 10):**
  - Las caras a no tapar se midieron sobre cada imagen con una cuadrícula
    (`taller/cuadricula.py`). Antes eran estimaciones.
  - Los globos partidos de un mismo parlamento quedaban en esquinas
    opuestas, y la línea que los une cruzaba las caras. Ahora van juntos.
    En 5.2 y 6.1 bajan a la armadura, porque arriba están todas las caras.
  - **Error del borrador, corregido:** en la 5.3 la cola apuntaba a la
    Juana de la izquierda, pero la falsa es la de la derecha, la que reza.
  - **Pega corregida:** el disco claro que parece una luna (5.3) queda
    fuera del recorte, con el foco más abajo.
  - En la 9.2 los dos pensamientos de Musashi van separados, cada uno con
    sus burbujitas. Con la línea que los unía, se tapaba el moño.
  - Los tres ZAS de la 9.3 suben por los arcos del corte hacia Musashi;
    antes caían sobre su cuerpo.
  - Resultado: ningún aviso en las viñetas que ya tienen imagen. Quedan 8,
    todos de viñetas sin dibujar.
- **10.2 escogida:** la 2391, Alejandro gritando con el dedo que señala.
  No trae el campo de batalla entero: la visión queda en la 10.1 y en el
  grito.
- **Tropiezo mío, a las 13:55: las pruebas completas mataron el dibujo.**
  - Corrí la batería de pruebas del repositorio con 2 núcleos mientras el
    generador dibujaba con 12,3 GB. El sistema se quedó sin memoria y mató
    el generador a mitad de la 10.3.
  - Se perdieron 3 minutos de dibujo. Pero la cola siguió con la tanda b y
    dejó 9 viñetas de la tanda a sin hacer; además, la b escogió el modo
    lento porque la memoria seguía ocupada.
  - Se relanzó la cola: primero lo que falta de la tanda a, luego la b y
    la c. Se apartó a mano la marca de corte de la 10.3, para que vuelva al
    modo rápido: esta vez la culpa no fue de la viñeta.
  - **Regla desde hoy: con el generador dibujando no se corre la batería
    completa.** Formato, errores y juego dorado sí, porque son livianos. La
    batería completa se corre cuando la cola para.
  - Algo que no cuadraba: `cola.sh` anotó «código 0» para el proceso que
    mató el sistema. **Explicado y arreglado a las 14:05.** En la línea
    que anota el código, `$?` se leía después del `$(date)` de esa misma
    línea, así que siempre daba el resultado de `date`: 0. La cola nunca
    pudo avisar de un corte.
    - Ahora el código se guarda apenas termina el generador.
    - Un 137 se anota como «lo cerró el sistema (casi siempre, falta de
      memoria)».
    - Probado: un proceso matado así devuelve 137.
    - El arreglo vale desde el próximo arranque de la cola. La que corre
      sigue con la copia vieja: se cambió el archivo con `mv`, sin
      editarlo encima mientras corre.

**08-10-2026, 14:05 a 16:10: página 10 completa, versión viva del
capítulo 2 probada, y la 11.1 a reintento.**
- **10.3 escogida:** la 2401, Boudica gira contra el Cambiante que le
  llegaba por la espalda. Es la única que lo muestra: las otras dos
  repetían el puñetazo de la 4.2.
  - Colocación: su pregunta arriba, sobre el pelo; ¡PAM! junto al golpe;
    Alejandro responde desde fuera del cuadro.
  - Con esto la página 10 queda completa y sin avisos.
- **La versión viva del capítulo 2 ya se arma**
  (`construir.py --capitulo`), probada en una carpeta aparte con las 17
  viñetas escogidas y marcadores grises en las demás.
  - Título, número de capítulo y «Páginas 6 y 7 de 14» salen bien, y el
    navegador no da errores.
  - El armador supone que todas las viñetas tienen imagen. No se cambió,
    porque el capítulo terminado las tendrá.
- **Puesta en escena del capítulo 2, borrador**
  (`cap2/viva/puesta_en_escena.py`):
  - la luz de la mano de Juana (6.2), que se enciende con SHIIING;
  - el haz de la 6.3;
  - el destello de la katana con los ZAS (9.3);
  - el aire que tiembla detrás de Alejandro (10.1);
  - el mismo viento grabado del capítulo 1, con sus créditos.
  - Las onomatopeyas suenan con el motor hasta que se escojan
    grabaciones.
- **11.1 a reintento** (tanda c, `p11.1r`). Las tres versiones salieron
  como bloques y rocas vistos desde arriba, sin el grupo.
  - La causa: «wide shot, from above» junto a «ancient ring-shaped stone
    fortress».
  - El reintento va con un mapa nuevo (`cap2/gen/mapas/mapa_p11.1.py`):
    los cinco de espaldas en media luna sobre el líder, cada uno con su
    silueta (capa, moño, sombrero).
  - En la indicación: «from behind» en vez de «from above» y el piso en
    vez de la fortaleza; rocas y vista aérea, al negativo.
- **Error mío, corregido antes de que hiciera daño:**
  `sincronizar_escogidas.py` buscaba las imágenes de los reintentos en una
  carpeta `c02_pX.Yr`. En realidad van en la carpeta de la viñeta
  original, con «r» en el nombre del archivo.

**08-10-2026, 16:10 a 23:00: termina la tanda a; dos escogidas más y
cinco viñetas a reintento.**
- **Escogidas:**
  - 12.1 s2443: el líder con los ojos en blanco y la sonrisa vacía.
    Trae una marca negra en la frente, como una grieta; el globo y su
    cola la tapan casi toda.
  - 13.2 s2482: Alejandro pensando, con la armadura y la capa a la vista.
    Sus dos pensamientos van abajo, sobre la armadura.
- **A reintento** (la tanda c ya tiene 12):
  - 11.2: el líder salía de espaldas o sin cara, y en esa viñeta habla.
  - 12.2: torres y caminos de piedra; ahora va el líder deshaciéndose en
    humo.
  - 12.3: el sombrero de Catalina se adueñó de la viñeta. Va con mapa.
  - 13.1: Nerea salió joven en dos de tres. La tercera (2473) la trae
    bien, pero Tobías sale como un bruto. Esa queda de respaldo.
  - 14.1: tres paisajes, sin el grupo. Va con mapa.
- **Lección del capítulo: la frase de la fortaleza** («ancient
  ring-shaped stone fortress») hace que la IA dibuje arquitectura o
  paisaje en vez de gente. Pasó en la 11.1, la 12.2, la 12.3 y la 14.1.
  - En los reintentos se cambió por «flat stone floor» o «low stone wall
    in the background».
  - Para los capítulos que vienen: en las viñetas de gente, no nombrar la
    fortaleza.
- **Lección de las viñetas de grupo:** sin mapa de composición no salió
  ninguna (11.1, 12.3, 14.1). Los mapas nuevos están en
  `cap2/gen/mapas/`: `mapa_p11.1.py`, `mapa_p12.3.py` y `mapa_p14.1.py`
  (el anillo con su muro, gente sentada y de pie).
- **El arreglo del reinicio por memoria, en caso real:** la cara de la
  13.1 cargó en 3 segundos, sin esperar ni reiniciarse. El reinicio no
  hizo falta, así que sigue sin probarse de verdad.
- A las 22:52 terminó la tanda a y arrancó la de Catalina: 9 viñetas en
  modo rápido, unas 9,3 horas.
- **Tercera traba de memoria, a las 22:57, arreglada a las 23:01:**
  - **Qué pasó:** con la tanda nueva, el generador arrancó en limpio. El
    modelo y la cara de referencia ya ocupaban 12,1 GB de un tope de
    13,36. Para dibujar la 2.1 (768x1344) pedía 1,07 GB más un margen de
    0,15, y había 1,22: se quedó esperando sin fin.
  - **Por qué antes no pasaba:** en la tanda a el proceso venía usado, y
    la memoria que ya tenía contaba como disponible.
  - **Qué dicen las medidas:** el cálculo no exagera. La 10.2, del mismo
    tamaño y con cara, llegó a 13,21 GB al decodificar la imagen y pasó
    tres veces con 0,15 GB de sobra. Si no se arreglaba, cada viñeta con
    cara iba a esperar 30 minutos y quedar pendiente: la tanda entera,
    unas 4,5 horas perdidas.
  - **Arreglo en `cap1/gen/generador.py`:** `MARGEN_GB` pasa de 0,15 a
    0,10, con la medida anotada en el código. No se achicaron los
    mosaicos de la decodificación: habrían cambiado un poco las imágenes
    respecto de la tanda a. Se relanzaron las tandas b y c, y la 2.1
    arrancó con 1,4 GB libres.
  - **Ojo desde ahora:** tras el reinicio de la sesión, mis comandos
    corren en otro grupo de memoria. El generador relanzado quedó en el
    mismo grupo que ellos. Mientras dibuje, nada pesado en la terminal:
    ni la batería de pruebas, ni el navegador de prueba.

**08 al 09-10-2026, 23:00 a 07:45: la tanda de Catalina, completa.**
- **Escogidas (8 de 9), cada una con su globo colocado sobre la imagen
  real:**
  - 2.1 s2143: se levanta entre humo y resplandor.
  - 2.2 s2152: evalúa la emboscada.
  - 2.3 s2161: avanza pidiendo un arma.
  - 7.2 s2302: la mirada fría.
  - 7.3 s2311: se lanza contra los Cambiantes.
  - 8.2 s2333: la ropera en alto frente al líder.
  - 11.3 s2431: la calma helada.
  - 13.3 s2492: limpia la ropera.
  - La página 2 quedó completa. En las tres viñetas Catalina lleva el
    mismo sombrero, el mismo jubón y las mismas botas.
- **La 7.1 va a reintento.** La cara de referencia de Catalina se pegó a
  todas las caras del fondo, y salió rodeada de copias de sí misma.
  - **Lección:** con cara de referencia, las caras de alrededor tienen que
    ir borrosas y sin rasgos («faceless background figures», «out of focus
    background»). Si no, todas salen con la cara del personaje.
  - **La 7.3 se corrigió antes de dibujarse**, en `gen_cap2.py` (cambio
    anotado en `clave(...)`): tenía el mismo riesgo, por «identical smiling
    figures, same face».
  - Se comprobó que solo cambiara ese trabajo: la tanda a salió idéntica
    byte por byte. Las tres versiones salieron sin copias de Catalina.
- **Cuarta traba de memoria, a las 07:40, arreglada:**
  - **Qué pasó:** al arrancar los reintentos, el primero con mapa de
    composición (1.1r) se quedó esperando para cargar el ControlNet. Pedía
    2,85 GB y había 2,8.
  - **La causa:** lo que gasta de más el ControlNet al dibujar era un
    estimado de 0,6 GB, nunca medido. Lo medido en c01_p1.1 (pico de
    12,77 GB) da 0,22.
  - **Arreglo:** en `gb_activaciones` de `cap1/gen/generador.py` quedó
    0,35, con la medida anotada. Relanzado, el ControlNet cargó con 1,9 GB
    libres y la 1.1r arrancó.
- **El contenedor se reinició a las 03:00.** El generador no se enteró:
  la 7.2 siguió dibujando. Solo se perdieron mi aviso y el relanzamiento
  programado, y se volvieron a armar.
- A las 07:41 arrancaron los 13 reintentos de la tanda c, todos en modo
  rápido: unas 14,5 horas.

**09-10-2026, 07:45 a 19:20: los reintentos de la tanda c; las «momias» y
la luna de la 9.1. Van 35 de 40.**
- **Escogidas (8 reintentos), cada una con su globo colocado sobre la
  imagen real:**
  - 1.1r s2115: la multitud de figuras calvas en filas que avanzan.
    Venía de día y va con el acabado de noche del capítulo 1.
  - 1.3r s2134: el aro de piedra con una luz que apenas se enciende. Va
    de noche, pero con el resplandor bajo (fuerza 0,35 en vez de 0,9),
    para que la luz siga débil, como pide el guion.
  - 5.1r s2235: filas de Cambiantes con la cara de otros (se repiten la
    anciana Nerea, un hombre de cara dura, mujeres de melena).
  - 8.1r s2325: el líder retrocede entre humo negro. Esta vez sin el
    sombrero de Catalina.
  - 9.1r s2354: Musashi entre los Cambiantes, de noche (ver la luna,
    abajo).
  - 11.2r s2424: el líder de frente, contra el pretil del borde del
    anillo, con los ojos encendidos.
  - 12.2r s2454: el líder se deshace en un remolino de humo negro.
  - 12.3r s2465: los guerreros de distintas épocas se miran sobre la
    piedra agrietada, con la multitud detrás. Nadie se distingue como
    Alejandro, Juana o Musashi: se lee como el grupo, que es lo que pide
    la viñeta.
  - Páginas completas: 1, 2, 4, 5, 6, 8, 9, 10 y 12. Faltan 3.1, 7.1,
    11.1, 13.1 y 14.1.
- **Las «momias»:** con mapa de composición, la 3.1r salió con maniquíes
  sin cara y el cuerpo a rayas, como vendas de momia.
  - **La causa:** el mapa se imponía. Tenía bordes escalonados y se
    seguía con fuerza 0,5 hasta el 60 % del dibujo. Además, «envueltos en
    tela gris» empujaba hacia las vendas.
  - **El arreglo:** se aplicó a los reintentos con mapa que aún no se
    dibujaban (5.1r, 9.1r, 11.1r, 12.3r y 14.1r). El mapa se suaviza y la
    fuerza baja a 0,4 hasta el 45 %. «Momia, vendas, rayas, maniquí, sin
    cara» pasan al negativo. Los mapas viejos quedaron respaldados.
  - **Resultado comprobado:** la 5.1r, la 9.1r y la 12.3r salieron sin
    momias.
- **La 3.1 y la 11.1 van a un segundo reintento (r2):**
  - 3.1r2: filas de calvos idénticos con la misma sonrisa en todas las
    cabezas. Lleva el mapa más suave, con la primera fila más lejos, y la
    fuerza en 0,35.
  - 11.1r2: la 11.1r salió con cilindros blancos y el sombrero de
    Catalina encima de uno. Cinco personajes en una viñeta son demasiado
    para la IA, así que ahora se cuenta solo con el líder: acorralado,
    visto desde arriba, con las hojas de todos apuntándole desde los
    bordes. Va sin mapa.
  - **Lección:** quitar «multiple views» del negativo parte la viñeta en
    franjas. Ese término se queda siempre.
- **La luna de la 9.1:** la imagen buena traía una luna en el cielo, y el
  guion no la tiene.
  - Ampliar la imagen para sacarla cortaba los Cambiantes de los lados.
  - Se escribió `cap2/acabado/tapar_luna.py`. Tapa el disco con el tono
    del mismo cielo, calculado columna por columna entre arriba y abajo
    de la luna, y le copia la textura de rayado de un pedazo de cielo
    vecino.
  - Las dos primeras versiones dejaban el disco a la vista; la tercera ya
    no.
  - La original sigue intacta (`..._gris.png`) y la retocada es
    `..._retoque.png`. `decisiones_vinetas.json` lo dice con
    `"acabado": "retoque"`.
- **Herramientas nuevas del capítulo 2:**
  - `paginas/taller/sincronizar_escogidas.py` pasa lo escogido en
    `decisiones_vinetas.json` a `escogidas.json`, con los reintentos (r,
    r2) y los acabados. Primero buscaba los reintentos en una carpeta
    aparte; se arregló, porque viven en la misma carpeta con «r» en el
    nombre.
  - `paginas/taller/cuadricula.py` pone una cuadrícula sobre la imagen
    escogida para medir a ojo dónde están las caras y dónde va el globo.
  - En `armar_maqueta_cap2.py`, `medida(...)` marca las zonas medidas
    sobre la imagen real. El armador ya no las avisa como «estimadas».
  - La puesta en escena de la versión viva del capítulo 2 está en
    `cap2/viva/puesta_en_escena.py`. Lleva:
    - en la 1.1, la marcha que avanza con arena;
    - en la 1.3, la luz débil y lenta;
    - en la 6.2 y la 6.3, la luz que respira;
    - en la 9.3, el destello de la katana;
    - en la 10.1, el aire caliente;
    - de fondo, el viento del capítulo 1.
- La revisión del armador da 1 aviso: el globo de la 7.1, que todavía no
  tiene imagen.
- **Lo que sigue dibujándose:** 13.1r (ahora), 14.1r, 7.1r, 3.1r2 y
  11.1r2. Son unas 6 horas y terminan hacia la 1 de la mañana.

**09 al 10-10-2026, 19:20 a 01:00: el capítulo 2 completo, 40 de 40, con su
versión viva.**
- **Las cinco que faltaban, escogidas y colocadas sobre la imagen real:**
  - 13.1r s2474: Nerea anciana, preocupada, con Tobías al lado. Tiene el
    mismo pelo y la misma bufanda que en la 1.2. Pega: la bufanda le tapa
    media cara a Tobías. Los dos globos de Nerea van juntos en el claro
    entre los dos, para que la unión entre ellos sea corta.
  - 14.1r s2506: el sol sale sobre el muro del anillo y los
    sobrevivientes lo miran sentados, entre las manchas de los Cambiantes
    deshechos. Pega: se ven de espaldas y son unos siete, no veinte. La
    cartela grande va arriba a la izquierda, para no tapar el sol.
  - 7.1r s2296: Catalina quieta y fría, con siluetas borrosas detrás. El
    fondo borroso funcionó: ya no salen copias de ella.
  - 3.1r2 s2178: filas sin fin de calvos idénticos con la misma cara lisa.
    El mapa más suave también funcionó: sin momias.
  - 11.1r2 s2419: el líder solo, con las espadas de todos cerrándose
    sobre él. Pega: los cinco no salen, solo sus armas.
- **Las 14 páginas, con 0 avisos.** Las caras a no tapar están medidas
  sobre cada imagen; quedaba una sola estimada (la 1.2), y se midió.
- **Un error mío, corregido:** en las seis escogidas de la noche le pasé
  a `decidir.py` la lista de versiones vistas en otro formato, y quedó
  como un solo texto. Ahora `decisiones_vinetas.json` lista exactamente
  las 165 versiones dibujadas, una por archivo, sin faltantes ni
  sobrantes. El respaldo de antes del arreglo quedó en el taller.
- **El contenedor se reinició a las 23:43, y esta vez sí mató al
  generador**, a segundos de terminar una candidata de la 11.1r2.
  - Se apartó la marca de caída, porque no era culpa de la viñeta, y se
    relanzó la cola en calidad completa.
  - Se perdieron unos 18 minutos.
- **La versión viva del capítulo 2** se armó con
  `construir.py --capitulo ../../cap2`. En la puesta en escena se
  sumaron dos efectos:
  - la multitud de la 3.1 que se acerca muy despacio;
  - el sol de la 14.1 que respira, con arena baja.
- **Pruebas** (las del capítulo 1, ya sin el generador corriendo):
  - 0 errores en PC y en celular;
  - ninguna pieza se aparta más de 2 px de la página impresa; la que
    llega a 2 es la onomatopeya girada de la 12.2;
  - 60 cuadros por segundo en el celular simulado;
  - el archivo de un solo clic abre desde el disco sin internet.
- **Publicada para el celular** en <https://claude.ai/artifact/7KejAV1ZWE3LiTARaDH2Ya>
  (privada). Se comprobó que están los 51 archivos: la página,
  `datos.json`, las 40 viñetas, las 4 fuentes, las 4 luces y el viento.
- **PR #945** (borrador), con el capítulo entero.
- **Exportado a `la-guerra-del-dios-creador/lector/cap2/`**, con su README
  (qué es, cómo se hizo y cómo se rehace, más las pegas para el autor).
  - Los programas del taller quedaron con el formato del repositorio.
  - Se comprobó que los trabajos, las indicaciones, la maqueta y los
    datos de la versión viva salieran idénticos byte por byte.
- **El control de calidad (`scripts/verificar.sh`):**
  - La primera corrida dio ROJO por una sola prueba, ajena al manga: tras
    el reinicio, el contenedor quedó con LibreOffice a medias, solo el
    ejecutable, sin Writer, Calc ni Draw.
  - Con `bash scripts/preparar_entorno_pruebas.sh`, el arreglo que trae el
    propio repositorio, quedó en VERDE: 17.606 pruebas pasan.

**10-10-2026, 02:00 a 02:20: arranca el capítulo 3, «El Rey que No Pidió
Corona».**
- **El PR #945 sigue abierto.** No hay comentarios ni conflictos. El
  semáforo de GitHub está rojo por el bloqueo de facturación, y ya quedó
  comentado. Se dejaron de programar revisiones: cualquier novedad del PR
  avisa sola.
- **Qué tiene el capítulo:** 14 páginas y 39 viñetas. Es de respiro: los
  veinte alrededor de una fogata, discutiendo quién manda. **Se presentan
  quince personajes**, cada uno con su viñeta.
- **El plan, para no gastar en retratos aparte:** la presentación escogida
  de cada uno es su cara.
  - Cinco vuelven a salir en el mismo capítulo: Gengis Kan, Espartaco,
    Vlad III, Ricardo I y Simo Häyhä.
  - Esas seis viñetas van en una tanda b, con la cara de su presentación
    como referencia.
  - La tanda a (33 viñetas) empieza por esas cinco presentaciones, para
    armar la b cuanto antes.
- **Las lecciones del capítulo 2, aplicadas desde el principio:**
  - es de día;
  - sin la frase de la fortaleza en las viñetas de gente;
  - fondos borrosos donde va una cara de referencia;
  - mapas de composición para los grupos (la fogata en p1.1, el corro
    sobre el mapa en p12.1 y la vista aérea de los cuatro grupos en
    p14.1), con fuerza 0,4.
  - Los mapas usan un módulo común nuevo, `cap3/gen/mapas/prim.py`.
- **Comprobado antes de lanzar:**
  - `contar.py`: en ninguna viñeta el negativo es más largo que la
    indicación;
  - `generador.py --revisar`: acepta los 33 trabajos.
- **Costo (avisado antes):** la tanda a son 99 candidatas, unas 34 horas,
  y la b unas 6 más. Con reintentos como los del capítulo 2, unos dos
  días y medio en total. Se lanzó a las 02:13.
- **Para el autor (anotado en cada viñeta):**
  - a Aníbal el guion le da una cicatriz en medio rostro y la ficha lo
    hace tuerto; van las dos;
  - Artemisia lleva el arco del guion, que su ficha no tiene;
  - Sargón va mesopotámico, según su ficha, aunque el guion dice
    «asiático»;
  - a Simo se le dejó la escarcha de su ficha, aunque esté en el
    desierto; quitarla es decisión del autor.
- **Dónde vive por ahora:** en el taller (`scratchpad/cap3/`: `gen_cap3.py`,
  `vinetas_cap3.json`, `gen/trabajos_cap3_a.json` y `gen/mapas/`). Pasa al
  repositorio al cerrar el capítulo, como el 2.

**10-10-2026, 02:20 a 18:50: capítulo 3, primera mitad de la tanda a. Van
16 de 39.**
- **Presentaciones escogidas.** Cada una es la cara del personaje para el
  resto del capítulo; las que se reusan quedaron anotadas en
  `refs_cap3.json`.
  - Gengis Kan (1.2, s3121): de pie, desde abajo, gorro de piel, trenzas.
  - Espartaco (2.1, s3133): brazos cruzados, cicatrices, mirada de
    desconfianza.
  - Vlad III (3.2, s3171): gorro con joyas, bigote caído, mirada fría.
  - Sargón (4.2, s3202).
  - Artemisia (4.3, s3211): la única de las tres con la piel curtida.
  - Yi Sun-sin (7.2, s3292). Pega: los rasgos se leen más europeos que
    coreanos.
- **Las demás escogidas:** 1.1 (la fogata con el mapa, s3113), 2.3, 3.1,
  3.3, 5.1, 5.3 y 6.3.
  - En la 1.1, la lección del capítulo 2 funcionó: con mapa y sin la
    frase de la fortaleza, salió la gente.
- **El diagrama de la 3.1, trazado encima.** La IA no sabe dibujar
  esquemas.
  - `cap3/acabado/diagrama_arena.py` le traza a Nerea, como surcos en la
    arena y en perspectiva, el punto (Apeiron), las doce líneas (los
    Hermanos) y los veinte puntos (los Generales).
  - El dibujo de la IA no cambia; la original sigue en `_gris`.
- **A reintento** (tanda c, `cap3/reintentos_cap3.py`):
  - Ricardo (10.1): ojos tapados como con antifaz, o un monje calvo. Se
    reintenta con la cara a la vista.
  - Simo (7.1): nunca salió detrás de la gente. Su cara (s3282) ya es la
    referencia, y se reintenta con un mapa de dos espaldas adelante y él
    al fondo.
  - Leónidas (4.1): casco de cuernos, como un vikingo, porque la IA no
    conoce el «casco corintio». Se le describe el casco griego.
  - La 6.1: siempre salen dos personas, no tres. Se reintenta con un mapa
    de tres sentados y a cada uno con su lugar en el cuadro.
- **Quinta traba de memoria del generador, arreglada de raíz a las 07:50.**
  - **Qué pasó:** de la 1.1 (con mapa) a la 2.3 (con cara), el generador
    cargaba la parte de la cara con la del mapa todavía en memoria. Las
    dos juntas no caben, y se quedó esperando sin fin.
  - **El arreglo:** en `cap1/gen/generador.py`, `soltar_lo_que_sobra()`
    suelta primero lo que el trabajo nuevo no usa, antes de cargar nada.
  - Se perdieron 5 minutos.
- Se juntaron las colas en una sola, con las tandas a, c y b en orden,
  para que la máquina no quede quieta.
- Hubo dos reinicios del contenedor (a las 23:43, ya anotado, y a las
  14:55). El segundo no afectó al generador.

**11-10-2026: capítulo 3, van 28 de 39 (aquí decía 32, por un error de
conteo; ver 12-10); por qué se caía la cola.**
- **La causa de dos caídas, comprobada.** A las 19:55 y a las 20:53 la
  máquina se apagó y volvió a arrancar de cero: la de las 21:55 llevaba
  81 segundos encendida.
  - El servicio recoge el contenedor cuando queda sin actividad unos
    minutos.
  - Mientras corre una tarea en segundo plano (el vigilante que espera
    cada hoja) eso no pasa. Por eso el generador aguantó días enteros.
  - El vigilante tiene un tope de 2 horas. Cuando lo alcanzó y no lo volví
    a armar, el contenedor se recogió a los ~5 minutos y mató al
    generador. Se perdieron unas 2 horas de dibujo.
  - **Arreglo:** el vigilante (`esperar_evento.sh`) ahora termina solo a
    los 105 minutos con «sin novedad; la cola sigue viva», y se vuelve a
    armar. Así siempre hay uno corriendo.
  - **Lección:** en esta máquina, nunca dejar el generador corriendo sin
    una tarea en segundo plano viva.
- **Escogidas desde el último registro** (con su razón en
  `decisiones_vinetas.json`):
  - 7.3: Nakano con su escuadrón detrás, del reintento con mapa.
  - 8.1: Aníbal tuerto, con la cicatriz de media cara. **Pega para el
    autor:** sale de piel clara y su ficha lo hace de piel oscura.
  - 6.1: los del fuego, del reintento con mapa.
  - 8.2: Shaka Zulu.
  - 8.3: Nerea señalando.
  - 9.1: Subotai, con la media sonrisa. Traía un recuadro dibujado
    adentro; se quitó con `acabado/quitar_recuadro.py`.
  - 9.2: Khalid.
  - 9.3: Pachacútec.
  - 10.1: Ricardo, del reintento. Su cara completó la tanda b.
  - 11.1 y 11.2: Alejandro. La 11.2 salió solo en el reintento, porque en
    la primera su cara se le pegaba a Nerea.
  - 11.3: el mapa de tela. Se le dibujaron encima, en tinta, montañas,
    río, caminos y poblados, con `acabado/simbolos_mapa.py`.
  - 12.1: el corro sobre el mapa, con el mapa de composición.
  - 12.3: Musashi.
  - 13.3: Catalina.
- **Un retoque que se probó y se descartó:** quitar por código la
  pincelada negra del centro de la 14.1. Dejaba manchones y aclaraba a las
  figuras paradas encima, así que va a reintento.
- **La 13.2 se corrigió antes de dibujarse.** Simo va solo; con Catalina
  al lado, la cara de él se le pegaría a ella, como pasó en la 11.2.
- **Siguen en cola:** la última candidata de Simo (7.1), Catalina (13.1),
  la vista aérea (14.1), Leónidas (4.1, segundo reintento: «espartano» lo
  volvía un soldado de videojuego) y la mano de Espartaco (12.2, segundo
  reintento). Después, la tanda b, con las 6 viñetas que reusan caras.

**12-10-2026: capítulo 3, van 32 de 39 viñetas escogidas, y la maqueta de
las 14 páginas armada.**
- **Corrección de un número que di mal.** El 11-10 anoté «32 de 39» y eran
  28: 22 de la tanda a y 6 reintentos. Conté de más al separar las de la
  tanda a de los reintentos aprobados.
- **Cuatro escogidas más** (con su razón en `decisiones_vinetas.json`):
  - 14.1, la vista desde arriba: la gente quedó en cuatro grupos
    separados, y del centro vacío salen grietas hacia cada uno. **Pegas
    para el autor:** se ven unas diez figuras, no veinte, y el mapa no se
    ve.
  - 4.1, Leónidas, en el segundo reintento: viejo, con cicatrices, la
    lanza y el casco de crin en la mano. Ya no tiene cuernos ni armadura
    de videojuego. **Pega para el autor:** no lleva coraza ni capa roja,
    sino el pecho descubierto con una hombrera. Después de tres tandas es
    lo más cerca que llegó la IA.
  - 12.2, la mano de Espartaco sobre el mapa con cuadrícula, con
    cicatrices viejas y sin grillete. Traía un marco dibujado y se le
    quitó con `acabado/quitar_recuadro.py`.
  - 7.1, Simo, chico y medio escondido entre dos figuras grandes. Asoma
    la cara, sin expresión. **Pegas para el autor:** el cielo es una
    explosión de tinta, el horizonte parece mar y el entintado es más
    negro (salió en el modo lento).
- **Un fallo de raíz en el lector del guion, arreglado.** `componer.py`
  no reconocía nombres con diéresis, así que las dos frases de «SIMO
  HÄYHÄ» (p7.1 y p13.2) se perdían enteras: no habrían salido en las
  páginas. Se agregaron Ä, Ë, Ï, Ö y Ü al patrón que reconoce quién
  habla. Comprobado: los capítulos 1, 2 y 4 se leen exactamente igual que
  antes, y el 3 gana las dos frases que faltaban.
- **La maqueta del capítulo 3, armada** (`lector/cap3/maqueta/`), con el
  mismo armador de los capítulos 1 y 2:
  - Los 39 textos van letra por letra del guion. El programa se detiene
    si un texto partido en dos globos no suma el original.
  - Las caras a no tapar están medidas sobre cada imagen en grande. Las
    primeras medidas, tomadas a ojo sobre miniaturas, estaban corridas
    hasta un cuarto del ancho, y se rehicieron todas.
  - El título va como portadilla, en el blanco de la página 1 junto a
    Gengis: la primera viñeta no tiene cielo donde ponerlo.
  - Las páginas 11 y 13 van en tres franjas a lo ancho. Las caras de
    Alejandro (11.1 y 11.2) son tan de cerca que, una al lado de la otra,
    no dejaban dónde poner sus globos sin taparlas.
  - Cuando los dos globos de un mismo personaje quedarían lejos, cada uno
    lleva su propia colita. Así la línea que los une nunca cruza una
    cara.
  - **La revisión automática da 0 avisos** en las 33 viñetas con imagen.
    Los únicos avisos que quedan son de las 6 viñetas que todavía no
    tienen dibujo (tanda b y la 13.1). Sus globos se acomodan cuando
    salgan las imágenes.
- **Guardado en el repositorio a medio camino**, por si el contenedor se
  reinicia: programas, decisiones, mapas de composición y la maqueta, en
  `lector/cap3/`. Las viñetas y las páginas se guardan al cerrar el
  capítulo.
- **Sigue en cola:** Catalina aparte (13.1, en el modo lento) y después la
  tanda b, unas 17 horas.

**12-10-2026, 04:30 a 11:45: capítulo 3, las 39 viñetas, las 14 páginas y la versión viva.**
- **Escogidas desde el último registro** (con su razón en `decisiones_vinetas.json`):
  - 5.2 y 6.2, Espartaco (los ojos entrecerrados; el gruñido con el puño cerrado);
  - 10.3, Ricardo, incómodo;
  - 13.2, Simo, mirando de lado a Catalina.
- **Tres van de respaldo** mientras se dibuja su reintento, en cola (unas 3 horas):
  - 2.2, Gengis: las tres salieron como varias viñetas pegadas dentro de una y la gente del fondo
    con su gorro. Va la mejor, recortada (`quitar_recuadro.py`), pero sin el gesto de encogerse de
    hombros. El reintento va sin gente al fondo.
  - 10.2, Vlad: ninguna tiene el bigote caído de su presentación ni la sonrisa. El reintento les da
    más peso y cambia «beard» por «full beard, chin beard» en el negativo. **Causa probable, sin
    comprobar:** su presentación tenía el mismo negativo y sí salió con bigote, así que pudo ser la
    semilla.
  - 13.1, Catalina aparte: salió en el modo lento, con un dibujo más plano y el sombrero en punta.
    El reintento va sin la cara de referencia (a esa distancia casi no se ve), para que vaya en el
    modo normal.
- **Las 14 páginas, armadas con las 39.** La revisión automática da 0 avisos. Ningún globo se
  sale de su viñeta (comprobado con un recorrido aparte).
- **La versión viva, armada** (`cap3/viva/`, con `construir.py --capitulo ../../cap3`). Efectos
  pocos y lentos, porque es un capítulo de conversación: la fogata y su humo (1.1 y 6.1), el sol
  que respira (8.3 y 14.1) y arena baja (3.1, 12.1, 13.1 y 14.1). Se comprobó encima de cada
  imagen que la luz cae en el fuego y en el sol. De fondo, el viento de los capítulos 1 y 2.
  **Faltan sus pruebas en el navegador:** se corren cuando el generador termine, porque juntos no
  caben en la memoria.
- **Un reinicio de la sesión a las 10:50.** La máquina no se apagó (llevaba casi 13 horas
  encendida) y el generador siguió dibujando: solo se cayó el vigilante, que se volvió a armar en
  seguida.
- **El exportador del capítulo** (`exportar_repo_cap3.py`, en el taller) copia al repositorio las
  viñetas, las páginas, la maqueta, los programas y la puesta en escena. Se probó dos veces y deja
  los programas igual que en el taller. Se corrió `ruff format` con la configuración del
  repositorio, para que el taller y el repositorio no se peleen por el formato.

**12-10-2026, 12:00 a 16:30: capítulo 3 cerrado, con la versión viva probada y publicada.**
- **Los tres reintentos del final:**
  - Vlad (10.2): el reintento trajo el bigote caído de su presentación y esa versión quedó.
  - Gengis (2.2): el reintento tenía el gesto (la palma abierta) pero perdió su cara: sin bigote
    ni barba y mucho más joven. Quedó la primera, recortada, que se reconoce pero no se encoge de
    hombros. Pesó más que se reconozca al personaje.
  - Catalina aparte (13.1): dos reintentos más no la mejoraron. **Un error mío, encontrado:** en
    uno salió una corona de rey sobre el sombrero porque el texto que le escribí decía «crown» (en
    inglés, la copa del sombrero, pero también «corona»). El tercero, sin esa palabra, ya no tuvo
    corona, pero tampoco mejoró. Quedó la del primer reintento.
- **Las 14 páginas, con 0 avisos.** De las 39 viñetas, 12 salieron de un reintento (la lista, en el
  README del capítulo).
- **Pruebas de la versión viva, todas bien:**
  - recorrido en PC, en celular y sobre el archivo de un solo clic: 0 errores;
  - cada página viva contra la impresa: ninguna pieza se aparta más de 1 px de 1654;
  - celular simulado: 60 cuadros por segundo en las páginas con más vida, también con el
    procesador frenado 4 veces; lupa, movimiento reducido y sin desborde.
- **`verificar.sh`: VERDE** (17.606 pruebas pasan, 55 se saltan).
- **Publicada:** <https://claude.ai/artifact/ChZk8HL6ehuY4kv5GC8y7A> (privada, 50 archivos). El
  archivo de un solo clic (14 MB) se le mandó al autor.
- **La cola quedó vacía a las 16:07.** No hay nada dibujándose.

**12-10-2026, 16:30: capítulo 4, «El Primer Frente», empieza el dibujo.**
- **Indicaciones de las 42 viñetas**, con `cap4/gen_cap4.py` (de plantilla, el del capítulo 3).
  Seis son viñetas clave.
- **Caras de referencia:**
  - Alejandro, Juana, Catalina, Nerea y Tobías llevan las de los capítulos 1 y 2.
  - Espartaco y Leónidas llevan la de su presentación en el capítulo 3. La de Leónidas, recortada a
    la cara de la p4.1 r2.
  - Zeus es nuevo: su primer plano (14.2) va primero en la tanda a y su cara se usa en 14.1 y 14.3
    (tanda b).
- **Lecciones aplicadas desde el principio:**
  - Leónidas sin casco corintio ni la palabra «spartan»; cuernos y vikingo al negativo.
  - Los soldados de bronce, con el casco cerrado: no tienen cara que copiar.
  - Donde hay dos personas y una lleva cara de referencia, la otra va de espaldas.
  - Mapas de composición para cinco viñetas de grupo.
  - En siete viñetas de paisaje el negativo ocupaba más que la indicación (`contar.py`); se
    alargaron.
- **Comprobado antes de lanzar:** `generador.py --revisar` acepta los 40 trabajos. Ninguno lleva
  cara de referencia y mapa a la vez, así que todos van en el modo normal.
- **Costo (avisado al lanzar):** la tanda a son 120 candidatas, unas 42 horas, más la tanda b y los
  reintentos. En total, unos tres días. Se lanzó a las 16:40.
- **En el repositorio desde ya:** `lector/cap4/` (`README.md`, `vinetas_cap4.json` y `generador/`
  con `gen_cap4.py`, `decidir.py`, los trabajos y los mapas).

**12 y 13-10-2026, 16:40 a 01:00: capítulo 4, primeras hojas; un defecto que se repetía, atajado.**
- **Escogidas:** Zeus (14.2, s5511: ojos de luz blanca, laurel, mármol agrietado; su cara pasó a
  `refs_cap4.json` y la tanda b quedó armada), Nerea mirando a los veinte (1.3), Alejandro tomando la
  palabra (2.1), Espartaco con sospecha (2.2) y Alejandro sin ofenderse (2.3).
- **A reintento:**
  - 1.1: la IA llenó el anillo de construcciones (una ciudad de chozas, un castillo). Va con un mapa
    de muro más bajo y «cuatro campamentos de carpas».
  - 1.2: no salen ni la piel ni el mapa. Va la piel lisa, y el mapa con la palabra «VELO» se dibujará
    encima con un retoque, como el diagrama de la arena del capítulo 3.
  - 3.1: montaje.
- **Un defecto de raíz, atajado para lo que faltaba.**
  - Las tres de Juana (3.1) y dos de Alejandro (2.1) salieron como montajes: varias viñetas
    pegadas en una, aunque «multiple views» está en el negativo.
  - En el capítulo 3 pasó lo mismo con Gengis (2.2) y Catalina (13.1).
  - Todas tenían lo mismo: «solo focus» con figuras de fondo.
  - El 13-10 a la 01:00 se pararon las colas (se perdieron 2 minutos de dibujo). Todas las viñetas
    que faltaban recibieron en el negativo «comic panels, panel border, split screen, inset»; p3.3 y
    p8.2 van solas, con el fondo borroso. Después se relanzaron.
  - Lo ya dibujado no cambia: `gen_cap4.py` lo deja fuera por nombre (`YA_DIBUJADAS`).
  - Se comprobó que los trabajos ya dibujados quedan idénticos y que ningún negativo ocupa más que
    su indicación.
- **Un descuido mío, sin consecuencias:** al encadenar la tanda b lancé dos colas iguales. Se paró
  una antes de que dibujara.
- **Un reinicio de la sesión a las 23:50:** la máquina no se apagó y el generador siguió; solo se
  cayó el vigilante, que se volvió a armar.

**13-10-2026, 01:00 a 01:20: capítulo 4, lo que se adelanta mientras se dibuja.**
- **Las ocho onomatopeyas, dibujadas a pincel:** TRAM TRAM (7.3, en dos piezas), ¡TAC! (8.3),
  BRUUUM (9.1), ¡HAAAAAH! (9.3), ZASS (10.1), FSHHH (10.2), ¡SHIIING! (10.3) y DOOOOOM (14.3). Salen
  de la dirección, porque el guion no trae ninguna. Se usó el pincel de los capítulos 1 y 2, con dos
  letras nuevas: la B y la D.
- **El mapa de Tobías en la piel (1.2):** un retoque que dibuja a carbón lo que pide el guion, porque
  la IA no sabe escribir una palabra. Son el anillo de Fortaleza Cero al centro, una línea ondulada
  más allá y «VELO» en letras temblorosas. La palabra se lee siempre de izquierda a derecha y nunca
  toca la línea. Se probó sobre una piel de prueba; se aplica cuando salga el reintento.
- **La maqueta, empezada:** las páginas 1 y 2 están armadas, con 0 avisos de `componer.py`.
  - Página 1: la fortaleza arriba, el mapa abajo a la izquierda con el título del capítulo debajo, y
    Nerea en una columna alta.
  - Página 2: Alejandro y Espartaco cara a cara arriba, y Alejandro de cerca en una franja ancha
    abajo.
  - Se cuidó que las líneas que unen los globos partidos no crucen ninguna cara: el último globo de
    2.3 va suelto, con su propia cola.
  - Las caras se midieron sobre las imágenes en grande, no en miniatura.
- Todo quedó en `lector/cap4/` (ver el CHANGELOG).

**13-10-2026, 01:20 a 06:50: capítulo 4, páginas 3 y 4.**
- **Escogidas:**
  - Leónidas apoyado en su lanza (3.2, s5181): la única con la media sonrisa seca que pide su frase.
    Va sin coraza, igual que en el capítulo 3.
  - Catalina se apunta (3.3, s5193) y Catalina al frente (4.3, s5222). En las dos lleva el mismo
    sombrero negro y el jubón oscuro. En 3.3 se descartó la que se ajustaba el cinto porque sacó un
    sombrero de paja, y Catalina sale en ocho viñetas más.
- **Provisionales, con reintento:**
  - 4.1, la viñeta grande de los cuatro que parten. Los que miran partir desde el muro salieron
    como pilares y jarrones. Quedó la 5203 (los cuatro en una loma, más allá del muro). El
    reintento lleva un mapa nuevo: dos de los que miran cerca, de cabeza y hombros, y los cuatro más
    grandes.
  - 4.2, la tierra cansada. La tierra salió bien, pero la IA no cuenta: dos figuras, un adulto con
    un niño, ocho. El reintento lleva un mapa con los cuatro en fila.
  - Los dos reintentos suman unas dos horas y media de dibujo, al final de la cola.
- **El montaje no se fue del todo:** una de las tres de 4.3 salió otra vez con la cara grande arriba
  y ella entera abajo, aunque ya llevaba el arreglo en el negativo y no tenía «solo focus». El
  arreglo bajó el defecto (de tres de tres a una de tres), pero no lo eliminó. Por ahora alcanza con
  escoger otra versión.
- **Maqueta:** páginas 3 y 4 armadas, con 0 avisos.
  - En la 3, Leónidas quedó dentro del área de la página, sin sangrar: con sangre, sus globos se
    salían de la zona segura o le tapaban la cara.
  - La 4 lleva la viñeta grande arriba, en dos tercios de la página.
- **Versión viva, empezada:** `puesta_en_escena.py`.
  - Sacuden fuerte BRUUUM, ¡HAAAAAH! y DOOOOOM.
  - Los sonidos los arma el lector hasta que el autor escoja grabaciones de oído.
  - De fondo, el viento de siempre.

**13-10-2026, 06:50 a 13:30: capítulo 4, páginas 5 y 6.**
- **Escogidas:**
  - Alejandro rompe el silencio (5.1, s5233).
  - Juana pregunta por la otra parte (5.2, s5241): mira de lado, sin juzgar, y deja libre la mitad
    izquierda para la respuesta larga de Alejandro.
  - El Olimpo Suspendido (6.1, s5263): una roca flotante entre columnas griegas.
  - Leónidas en voz baja (6.2, s5272): mira hacia arriba con la mano en la lanza.
  - Alejandro y el trono del cielo (6.3, s5283).
- **Provisional, con reintento: el Velo del Edén (5.3).** La IA leyó «cortina vertical de energía»
  como un rayo de luz que baja del cielo, o dibujó un planeta. El reintento lleva un mapa con una
  pared altísima que cruza todo el fondo y la cortina descrita de otra manera. Importa porque el Velo
  vuelve en seis viñetas más.
  - En 6.2 el Velo de fondo salió bien, como luz ondulante. Por eso no se tocaron las demás viñetas
    con el Velo (7.3, 8.1, 11.3, 12.1, 13.3), que van como algo que se cruza o que está detrás. La
    13.3 repite la frase «de lado a lado del horizonte»: hay que mirarla con cuidado cuando salga.
- **El montaje aparece también en los paisajes:** una de las tres de 6.1 salió en cuatro recuadros, y
  una de 5.1 con una cara fantasmal grande, aunque las dos llevaban el arreglo en el negativo. Van dos
  de cada tres sanas, así que por ahora alcanza con escoger otra.
- **Maqueta:**
  - La página 5 son tres franjas a lo ancho: Alejandro, Juana de cerca y el Velo.
  - En la 6, el Olimpo va en una columna alta a la izquierda; Leónidas (en globo de murmullo) y
    Alejandro (en nubes de pensamiento) van a la derecha.
  - Las seis primeras páginas dan 0 avisos.
- **Un reinicio de la sesión a las 12:46:** el generador siguió. Solo se cayó el vigilante, que se
  volvió a armar.

**13-10-2026, 13:34 a 13:45: el autor fusionó el PR #945 y pidió parar el dibujo.**
- **PR #945 fusionado** por el autor a las 13:34. Se comprobó que entró todo: el último commit del
  capítulo 4 (`26db1d76`) está en `motor-glosas`. La rama se reinició desde `motor-glosas`, con el
  mismo nombre; lo que sigue va en un PR nuevo.
- **«Parar» (13:40):** se pararon las tres colas y el generador, en ese orden (primero las de atrás,
  para que no arrancaran solas). El generador se detuvo limpio, sin marcar nada como cortado por
  memoria. Se apagó la revisión programada de cada 4 horas, que si encuentra la cola muerta la
  relanza.
  - Iban 19 de las 40 viñetas de la tanda a. Se perdió la primera versión de 7.1, a mitad de camino.
  - Faltan 21 viñetas de la tanda a, las dos de Zeus y los seis reintentos: unas 33 horas de dibujo.
- **Lo hecho, guardado en el repositorio** para que no se pierda si se recoge el contenedor: las 16
  escogidas (`lector/cap4/vinetas/`), la maqueta a medias y las páginas 1 a 6. Lo dibujado que no se
  escogió queda solo en el taller de esta sesión.
- **La verificación completa (`scripts/verificar.sh`) no se corrió** en los guardados de hoy: con el
  generador ocupando la memoria podía tumbar la máquina, y al parar no se lanzó nada nuevo. Los
  cambios son solo de `la-guerra-del-dios-creador/` y la bitácora; se pasaron formato y errores
  (`ruff`) sobre los archivos tocados.

**13-10-2026, 13:45 a 14:00: el autor cerró el proyecto del manga.**
- **Pedido del autor:** «dame lo que tengas al momento y cierra este proyecto».
- **Se le entregó:** `capitulo4-vivo.html`, la versión viva de las 6 páginas armadas del capítulo 4.
  - Las viñetas 1.1, 1.2 y 3.1 salen como recuadros «pendiente», porque sus reintentos no se
    alcanzaron a dibujar.
  - Se probó con `humo.js` en PC y en celular: 0 errores. Pasa las páginas («Pág. 1 de 6») y la lupa
    funciona.
  - Se armó desde una copia de `lector/cap4/` con esos tres marcadores, porque `construir.py` se
    detiene si una viñeta no tiene imagen. Un primer intento sobre la carpeta del repositorio falló
    por eso; lo que alcanzó a escribir en `cap4/viva/` se borró.
- **Quedó apagado:** el generador, las colas y el vigilante. La revisión programada
  `trig_01MTDK41po6L2CnmtHLGR833` quedó desactivada, no borrada.
- **Verificación completa (`scripts/verificar.sh`):** se corrió al cierre, ya con el generador
  parado: **VERDE**. Pasaron 17.619 pruebas y 55 quedaron omitidas, en 6 min 50 s de pytest; el
  juego dorado (297) y el formato y los errores de `ruff` pasaron también. Cubre los commits del
  capítulo 4 de hoy, que se habían guardado sin la verificación completa.

#### PENDIENTE
- **Morphos y Kyklos** (y probablemente Echos, Gestalt y Ananke) necesitan
  un esquema de composición (ControlNet) para salir bien. El entorno ya
  existe en esta máquina.
- **La página viva (aprobada, sin voces, en páginas de libro):** falta que
  el autor apruebe las decisiones de puesta en escena que no están en el
  guion.
- **Que el autor revise las cinco viñetas corregidas** en la versión viva
  (versión 5). Las tres pegas que quedaban (los fondos de 12.2 y 10.2 y
  las miradas de 11.1) se arreglaron en la tanda k. Lo que todavía se le
  puede pedir a la IA:
  - en p10.2, que no dibuje las hojas de más; en la página no se ven;
  - en p11.1, el cielo con humo de la versión anterior.
  Si prefiere la versión anterior de alguna, está en `escogida_antes`.

#### LO QUE SIGUE
- **Que el autor revise el capítulo 2** (`lector/cap2/`, versión viva en
  `cap2/viva/`). Las pegas que quedaron están en su README, y la razón de
  cada escogida, en `decisiones_vinetas.json`. Puede cambiar cualquiera.
- **Que el autor revise el capítulo 3** (`lector/cap3/`; versión viva publicada en
  <https://claude.ai/artifact/ChZk8HL6ehuY4kv5GC8y7A>). Las pegas están en su README y la razón de
  cada escogida en `decisiones_vinetas.json`.
- **Capítulo 4, «El Primer Frente»: CERRADO A MEDIAS por el autor** (13-10). Lo hecho está en
  `lector/cap4/`: 16 viñetas escogidas, las páginas 1 a 6 y la versión viva entregada. Solo si el
  autor lo pide de nuevo: hay que relanzar las tres colas (tanda a desde 7.1, después la b de Zeus y
  la c de reintentos; unas 33 horas) y volver a encender la revisión programada
  (`trig_01MTDK41po6L2CnmtHLGR833`, hoy desactivada). Si el taller de esta sesión ya no existe, hay
  que volver a armar el generador y el modelo antes. Lo que faltaría después:
  - revisar cada hoja y escoger con `cap4/decidir.py`, o mandar a reintento
    (`reintentos_cap4.py`);
  - aplicar `acabado/mapa_piel.py` al reintento de 1.2;
  - las páginas 3 a 14 en `armar_maqueta_cap4.py` (la 1 y la 2 ya están), con las onomatopeyas
    puestas;
  - la versión viva (`puesta_en_escena.py`), las pruebas y el exportador.
- **Que el autor abra la versión viva desde el celular** y diga qué
  cambia. Con eso queda probada en un teléfono de verdad, que es lo único
  que faltó probar.
- **Que el autor revise el piloto.** Puede cambiar cualquier viñeta: las
  razones están en `decisiones_vinetas.json` y las decisiones de puesta en
  escena en `maqueta/README.md`. Con su aprobación se decide si se lanzan
  los demás capítulos y en qué repositorio viven las imágenes.
- **Relanzar el vigilante cada 2 horas** mientras haya cola de dibujo,
  con el arreglo del `pgrep` anotado arriba. Si la máquina se apaga,
  relanzar la cola: el generador retoma solo.
  Alejandro, Juana y Musashi ya tienen ilustración del autor
  (`lector/assets/art/`).
- **Las 80 horas del resto del manga** se lanzan solo cuando el autor
  apruebe el piloto del capítulo 1.
- **Ir recogiendo las imágenes** que el autor suba al taller (con
  `ArtifactData`, colecciones `vinetas` y `personajes`; la imagen es el
  campo `imagen`, un id de asset) y guardarlas en el proyecto.
- Cuando el autor mande las fotos de los demás personajes, usarlas como
  referencia de cara.

#### CHANGELOG
- `la-guerra-del-dios-creador/biblia-visual/animagine/` (nuevo):
  `personajes.json` (45 personajes, sufijos, negativo común, ajustes y
  lecciones), `vinetas-clave.json` (130 viñetas), `taller/plantilla.html`
  + `taller/build.js`, que arma `taller/taller-vinetas.html` (página
  autónoma; publicada en claude.ai con capacidades `db` y `assets`), y
  `README.md`.
- 06-10: `animagine/referencias/nerea_s4103.webp` (nuevo, la cara aprobada
  de Nerea, 356 KB), campo `referencia_aprobada` en la entrada
  `archivista_nerea` de `personajes.json` y fila nueva en el README.
- 06-10: `animagine/referencias/tobias_s4204.webp` (nuevo, 300 KB) y campo
  `referencia_aprobada` en la entrada `tobias`.
- 06-10: `animagine/referencias/boudica_s1404.webp` (nuevo) y campo
  `referencia_aprobada` en la entrada `boudica`.
- 07-10: `la-guerra-del-dios-creador/lector/cap1-piloto/` (nuevo, 89
  archivos, unos 17 MB): `paginas/`, `vinetas/`, `decisiones_vinetas.json`,
  `maqueta/` (con `componer.py`, `maqueta.json`, `escogidas.json`, `sfx_cap1.json`
  y `fuentes/`) y `generador/` (con `generador.py`, `cola.sh`,
  `noche_brillo.py`, `trabajos_*.json` y `mapas/`, que lleva los
  `profundidad_*.py` y sus mapas en webp), más el README. Los `.py` se
  pasaron por `ruff format`; `ruff check --select F,W6` queda limpio.
- 07-10: `la-guerra-del-dios-creador/lector/cap1-piloto/viva/` (nuevo):
  - `index.html` (la página publicada) y `datos.json`.
  - `construir.py`, que arma todo desde la maqueta del piloto. Busca el
    piloto con una ruta relativa, en la carpeta de arriba.
  - `src/`: plantilla, estilo, lector y motor de sonido.
  - `fuentes/`, `luces/` y `vinetas/`.
  - `pruebas/`: las pruebas de Playwright, `comparar.py` y sus
    resultados en json.
  - `capturas/`: 7 capturas en webp.
  - `README.md` y un `.gitignore` para lo que se rehace solo: la copia
    autónoma, las capturas en png y las comparaciones.
  - También se tocaron `cap1-piloto/README.md` (estado y peso) y
    `maqueta/README.md` (nota de que la versión viva ya está hecha).
- 07-10, tarde: el ¡GRAAAAH! pasa a golpe sordo. En `viva/construir.py`
  va `FAMILIA_SONIDO` y el campo `familia` de cada onomatopeya en
  `datos.json`. En `viva/src/lector.js`, `mapaSonido()` le pasa esas
  familias al motor (`GuerraSFX.vivo({ mapa })`). También cambian
  `index.html`, el README y el resultado de `pruebas/sincronia.json`.
- 07-10, noche: cinco viñetas corregidas.
  - `cap1-piloto/vinetas/` (4.3, 8.2, 10.2, 11.1 y 12.2), `paginas/`
    (4, 8, 10, 11 y 12 y la hoja de miniaturas), `maqueta/maqueta.json`
    (zonas de no tapar y dos textos corridos) y `maqueta/escogidas.json`.
  - `decisiones_vinetas.json`, con el campo nuevo `escogida_antes` en las
    cinco.
  - `generador/trabajos_cap1_{h,i,j}.json` y `generador/correccion/`
    (nuevo).
  - `viva/construir.py` (polvo de p10.2), `viva/index.html` y
    `datos.json`.
  - README del piloto, del generador y de la versión viva.
- 07-10, tarde: sonidos grabados en la versión viva.
  - Nuevo `viva/sonidos/`: 8 mp3 y `CREDITOS.md`.
  - Nuevo `viva/probador_sonidos/`: plantilla, `armar_probador.py`,
    `medir.js` y `medir.py`, `catalogo.json`, `elecciones_autor.json` y
    README.
  - `viva/construir.py`: `GRABACIONES` y `AMBIENTE`, con ganancias
    medidas; el campo `grabacion` por onomatopeya y `ambiente` en
    `datos.json`; las grabaciones van en base64 en la copia autónoma.
  - `viva/src/lector.js`: `cargarGrabaciones`, `iniciarViento`,
    `bajarViento` y `tocarGrabacion`. Si una grabación no carga, suena la
    del motor.
  - Nuevos `viva/pruebas/medir_volumen.js` y `medir_volumen.py`, con el
    resultado en `volumen_grabaciones.json`. `sincronia.js` espera las
    grabaciones y baja el viento grabado.
  - También cambian el README, `index.html` y `datos.json`.
- 07-10, noche: tanda k (fondos de 12.2 y 10.2 y miradas de 11.1).
  - Nuevos: `generador/trabajos_cap1_k.json`,
    `generador/correccion/trabajo_c01_p{12.2,10.2,11.1}k.json`,
    `correccion/mapas/mapa_p12.2k.py` con su mapa en webp y
    `correccion/contar.py`.
  - Cambian:
    - las viñetas 10.2, 11.1 y 12.2 (también en `viva/vinetas/`);
    - las páginas 10, 11 y 12 y la hoja de miniaturas;
    - `maqueta/maqueta.json` (solo las zonas de no tapar de las tres) y
      `maqueta/escogidas.json`;
    - `decisiones_vinetas.json` y `notas_de_revision.md`;
    - un comentario en `viva/construir.py` (las zonas de polvo de p10.2
      no cambian);
    - el README del piloto y el del generador.
  - En `mapa_p12.2_vista.webp` solo cambian las zonas de la maqueta,
    dibujadas encima para revisar.
  - El exportador del scratchpad ahora copia también los `.py` de
    `correccion/`.
- 08-10: un solo armador de la versión viva para todos los capítulos.
  - `cap1-piloto/viva/construir.py`, con el argumento `--capitulo`. Escribe
    en `<capítulo>/viva/` y usa el `componer.py` del capítulo o, si no hay,
    el del piloto (fija `C.BASE` y `C.SFX_ARCHIVO`).
  - Nuevo `cap1-piloto/viva/puesta_en_escena.py`, con `EFECTOS`,
    `ENTRADA_SIN_IMPACTO`, `FUERTES`, `FAMILIA_SONIDO`, `GRABACIONES`,
    `AMBIENTE` y `FECHA`, sacados tal cual de `construir.py`.
  - En `viva/src/plantilla.html`, marcas `__TITULO__`, `__CAPITULO__`,
    `__PAGINAS__`, `__FECHA__` y `__RUTA_MAQUETA__`. En
    `viva/src/lector.js`, la marca `__ARCHIVO_VIVO__`.
  - `cap1-piloto/maqueta/componer.py` pasa a la versión general
    (`--maqueta`, `BASE`, `SFX_ARCHIVO`, prefijo `cNN_`).
  - Cambian también `viva/index.html` (una línea de comentario), el README
    de la versión viva, `sonidos/CREDITOS.md` y
    `pruebas/medir_volumen.py` (dónde están las ganancias).
- 08-10, 14:05: `cap1-piloto/generador/cola.sh` guarda el código de
  salida del generador en `rc` antes de anotarlo. Antes anotaba el de
  `$(date)`, siempre 0. Si es 137, lo explica.
- 10-10: el capítulo 2 completo, en `la-guerra-del-dios-creador/lector/cap2/`
  (nuevo).
  - `vinetas/` (40 webp), `paginas/` (14 y la hoja de miniaturas) y
    `README.md`.
  - `decisiones_vinetas.json` y `vinetas_cap2.json`.
  - `maqueta/`: `maqueta.json`, `escogidas.json`, `sfx_cap2.json` y
    `taller/` (`armar_maqueta_cap2.py`, `sfx_cap2.py`,
    `sincronizar_escogidas.py` y `cuadricula.py`).
  - `generador/`:
    - `trabajos_cap2_{a,b,c}.json`;
    - `gen_cap2.py`, `reintentos.py`, `decidir.py` y `catalina_ref.json`;
    - `mapas/` (los `.py` y los mapas en webp);
    - `acabado/tapar_luna.py`.
  - `viva/`:
    - `index.html`, `datos.json`, viñetas, fuentes, luces y sonidos;
    - `puesta_en_escena.py`;
    - dos capturas;
    - `.gitignore` (el archivo autónomo no se guarda).
  - `cap1-piloto/generador/generador.py` lleva los arreglos de memoria:
    - `MARGEN_GB` a 0,10;
    - el ControlNet medido en 0,35;
    - `falta()` descuenta lo que el proceso ya retiene;
    - el reinicio con `os.execv`.
- 12-10: `cap1-piloto/maqueta/componer.py`, `RX_HABLA` con Ä, Ë, Ï, Ö y Ü
  (antes «SIMO HÄYHÄ» no se reconocía como quien habla). Comprobado: los
  guiones de los capítulos 1, 2 y 4 dan el mismo resultado.
- 12-10: nuevo `la-guerra-del-dios-creador/lector/cap3/`, a medio camino.
  - `README.md`, `decisiones_vinetas.json` y `vinetas_cap3.json`.
  - `generador/`:
    - `gen_cap3.py`, `reintentos_cap3.py`, `decidir.py` y
      `refs_cap3.json`;
    - `trabajos_cap3_{a,b,c}.json`;
    - `mapas/` (`prim.py`, los `mapa_*.py` y los mapas en webp);
    - `acabado/` (`diagrama_arena.py`, `quitar_recuadro.py` y
      `simbolos_mapa.py`).
  - `maqueta/`: `maqueta.json`, `escogidas.json` y `taller/`
    (`armar_maqueta_cap3.py`, `sincronizar_escogidas.py` y
    `cuadricula.py`). El armador busca `componer.py` en el taller o en
    `cap1-piloto/maqueta/`, así que también corre desde el repositorio
    (comprobado: da la misma maqueta).
- 12-10, mediodía: `lector/cap3/` completo, salvo las pruebas de la versión viva.
  - Nuevos: `vinetas/` (39 webp), `paginas/` (14 y la hoja de miniaturas) y
    `viva/` (`index.html`, `datos.json`, viñetas, fuentes, luces,
    `puesta_en_escena.py`, `sonidos/` con su `CREDITOS.md`, y un
    `.gitignore` para el archivo autónomo de 14 MB).
  - Cambian: `decisiones_vinetas.json`, `maqueta/` (`maqueta.json`,
    `escogidas.json` con rutas a `../vinetas/`, `armar_maqueta_cap3.py`),
    `generador/reintentos_cap3.py` y `trabajos_cap3_c.json` (tres
    reintentos más: 13.1r2, 2.2r y 10.2r), `README.md`.
  - `cap1-piloto/generador/generador.py`: `soltar_lo_que_sobra()`, el
    arreglo de memoria del 10-10, que hasta hoy estaba solo en el taller.
- 12-10, tarde: `lector/cap3/` cerrado.
  - Cambian: `decisiones_vinetas.json` (decisión final de 2.2, 10.2 y 13.1), `maqueta/`
    (`maqueta.json`, `escogidas.json`, `armar_maqueta_cap3.py`), `generador/reintentos_cap3.py`
    y `trabajos_cap3_c.json` (p13.1r3), las viñetas y páginas de 10.2, `viva/datos.json` y
    `README.md` (estado, pruebas y enlace publicado).
  - Nuevo: `viva/capturas/` con dos capturas en webp.
- 12-10, 16:40: nuevo `lector/cap4/` (`README.md`, `vinetas_cap4.json`, `generador/gen_cap4.py`,
  `decidir.py`, `trabajos_cap4_a.json` y `mapas/` con `prim.py`, cinco `mapa_*.py` y sus webp).
- 13-10, 01:00: `lector/cap4/`.
  - Cambia `generador/gen_cap4.py`: `MONTAJE` y `YA_DIBUJADAS`, y p3.3, p8.2 y p7.3 retocadas.
  - Cambia `trabajos_cap4_a.json`.
  - Nuevos: `generador/reintentos_cap4.py`, `refs_cap4.json`, `trabajos_cap4_b.json` y
    `trabajos_cap4_c.json`, `mapas/mapa_p1.1r.py` (con su webp) y `decisiones_vinetas.json`.
- 13-10, 01:20: `lector/cap4/`.
  - Nuevos: `maqueta/taller/` (`armar_maqueta_cap4.py` con las páginas 1 y 2, `sfx_cap4.py`,
    `sincronizar_escogidas.py` y `cuadricula.py`), `maqueta/sfx_cap4.json` y
    `generador/acabado/mapa_piel.py`.
  - Cambia `README.md` (estado y qué hay en la carpeta).
- 13-10, 06:50: `lector/cap4/`.
  - Cambian: `maqueta/taller/armar_maqueta_cap4.py` (páginas 3 y 4), `decisiones_vinetas.json`,
    `generador/reintentos_cap4.py` y `trabajos_cap4_c.json` (reintentos 4.1r y 4.2r), `README.md`.
  - Nuevos: `generador/mapas/mapa_p4.1r.py` y `mapa_p4.2r.py` (con sus webp), y `viva/`
    (`puesta_en_escena.py` y `sonidos/` con el viento y sus créditos).
- 13-10, 13:30: `lector/cap4/`.
  - Cambian `maqueta/taller/armar_maqueta_cap4.py` (páginas 5 y 6) y `decisiones_vinetas.json`.
  - Cambian `generador/reintentos_cap4.py` y `trabajos_cap4_c.json` (el reintento 5.3r).
  - Nuevos `generador/mapas/mapa_p5.3r.py` y su webp.
  - Cambia `README.md`.
- 13-10, 13:45: `lector/cap4/`.
  - Nuevos: `vinetas/` (16 webp), `paginas/` (páginas 1 a 6, webp), `maqueta/maqueta.json` (a
    medias) y `maqueta/escogidas.json` (rutas a `../vinetas/`, con `_origen`).
  - Cambia `README.md` (en pausa: qué falta y cómo se retoma).
- 13-10, 14:00: `lector/cap4/README.md`, cierre: lo entregado y cómo se arma la versión viva con
  marcadores.
- Sin cambios en `app/`, `tools/` ni pruebas del motor.
