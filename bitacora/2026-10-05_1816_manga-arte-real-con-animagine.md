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

#### PENDIENTE
- **Los Doce Hermanos:** terminar las 12 fichas, probar 3 con imagen y
  pasarlas a la biblia (`02-generales-divinos.md`) y al taller.
- **Las decisiones de Catalina y de Khalid**, pasarlas también a la biblia
  (`01-comandantes-humanos.md`).
- **La «página viva» del capítulo 1:** página de manga con las ilustraciones
  reales, profundidad que se mueve con el celular, ceniza y sonido al
  tocar. Está en su segunda ronda de correcciones; falta mostrársela al
  autor.
- **Para decidir con el autor:** el manga hoy vive dentro del repositorio
  del Motor de Glosas. 796 imágenes pesan unos 250 MB, y conviene un
  repositorio aparte solo para el manga antes de subirlas.

#### LO QUE SIGUE
- **Piloto del capítulo 1 completo:** 35 viñetas. Las clave las genera el
  autor en el Space y el resto esta máquina. Se revisa cada imagen, se
  repiten las malas y se montan en el lector. El autor lo aprueba antes de
  lanzar las 80 horas.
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
- Sin cambios en `app/`, `tools/` ni pruebas del motor.
