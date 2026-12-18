### El repositorio `motor-glosas-hus` es público, y el pedido del juego FIVE KINGDOMS (18-12, tarde)

**1. Lo que no cuadra: el repositorio no está en privada.** RF-02 (04-11-2026)
dejó los usuarios de portal en la ficha de entidades
(`tools/suite_cartera_hus/config/entidades.json`) porque Yesid dijo «EN GIT YA
TENGO LA REPO EN PRIVADA». El 18-12 GitHub contestó otra cosa:

- el repositorio es **público** (`private: false`, `visibility: public`);
- en su registro de eventos hay uno solo de «se hizo público», hecho por la cuenta
  dueña. **Lo más probable es que haya sido hoy, 18-12-2026, hacia las 11 a. m.**
  El evento trae la fecha 07-04-2026, pero eso no cuadra con su lugar en el
  registro: está entre eventos del 17 y del 18-12, y su número cae entre uno del
  17-12 a las 2:58 p. m. y otro del 18-12 a las 12:19 p. m. (hora de Colombia).
  Esto es deducción, no está comprobado. Si fue así, puede tener que ver con G-77
  (17-12), cuando se acabaron los minutos gratis de GitHub, porque en un
  repositorio público GitHub no los cobra. No se sabe si fue a propósito;
- la ficha de ese día trae **53 usuarios de portal** con valor, que hoy cualquiera
  en internet puede leer;
- **no se encontraron contraseñas** en la ficha de ese día: los 292 campos de clave
  están vacíos, y los 12 textos que dicen «contraseña:» traen algo de 3 caracteres
  sin números, que no parece una clave. Eso cuadra con G-43, que dice que la
  contraseña nunca estuvo en el repositorio. El historial completo **no se revisó**
  (el chat tenía una copia recortada).

Se contó sin imprimir ningún usuario ni texto: solo cuántos hay y su forma.

No se cambió nada en GitHub. Si sigue público o vuelve a privado, y si se cambian
los usuarios o las claves de los portales, lo decide Yesid. Quedó como **P-343** en
`docs/DECISIONES_DEL_AUDITOR.md` (sección 7, General), y RF-02 lleva una nota que
remite a ella.

Ojo si se vuelve privado: el autodespliegue del PC
(`tools/autodeploy_motor_local.cmd`) baja el código con `git fetch` sin poder
preguntar clave. Si ese PC no tiene guardado el acceso a GitHub, se queda con la
versión vieja y solo lo anota en su registro.

**2. El pedido del juego FIVE KINGDOMS: AGE OF DOMINATION.** Yesid pegó un encargo
grande para su juego de Godot 4 en `D:\five-kingdoms`. Es un proyecto aparte: no es
de este repositorio ni del mapa de proyectos. Desde la nube no se alcanza, por tres
razones que se comprobaron: el PC no está conectado a la sesión, no hay ninguna
carpeta compartida, y el juego no está en GitHub (la cuenta solo tiene
`motor-glosas-hus`, `franquicia-mimimores` e `invitacion-sara`). No se tocó nada
del juego, y no se armó uno aparte, porque el encargo pide trabajar solo sobre esa
carpeta y no rehacer lo que ya existe.

La salida que se le dio:

- **la recomendada:** una sesión de Claude Code en el PC donde está el juego (la
  app de escritorio, o `claude remote-control` en esa carpeta);
- **o** subir el juego a un repositorio **privado** nuevo, y engancharlo a una sesión
  de la nube. Nunca dentro de `motor-glosas-hus`, que es público.

El encargo habla de imágenes de referencia «en esta conversación», pero no llegó
ninguna.

#### PENDIENTE

- P-343: Yesid decide si `motor-glosas-hus` sigue público o vuelve a privado, y si
  se cambian los usuarios o las claves de los portales.
- Revisar el historial completo del repositorio por si alguna vez se subió una
  contraseña. Hace falta una copia completa, no la recortada de la nube.
- El juego: Yesid escoge entre la sesión en su PC y el repositorio privado nuevo.

#### LO QUE SIGUE

- Si Yesid vuelve privado el repositorio: confirmar ese mismo día que el
  autodespliegue del PC sigue bajando el código. Su registro no debe decir «NO SE
  PUDO CONSULTAR GITHUB».
