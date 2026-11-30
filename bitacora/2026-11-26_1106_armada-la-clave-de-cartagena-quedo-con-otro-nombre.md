### ARMADA: la clave de Cartagena quedó con otro nombre (26-11)

**Qué pasó (26-11-2026).** Yesid escribió: «yo me equivoque en la contraseña no
era para subir la nota a dispensario cartagena ya tengo la contraseña que es».
Se le pidió que no la escribiera en el chat, y no la escribió.

Claude le contestó que en el repositorio no había nada del Dispensario de
Cartagena. Le dio un comando para guardar la clave sin que se viera, en una
variable nueva, `SIMED_CARTAGENA_PASSWORD`. Ese nombre lo propuso Claude. Yesid
la guardó así.

**Eso estaba mal.** La copia de este chat estaba atrasada. En `motor-glosas` ya
estaba lo del 24-11 (el PR #1273 y el arreglo de la entrada, 78c2b38f):
- el robot sube las notas del Hospital Naval de Cartagena (tercero 901541021)
  al portal de la Armada, con `--portal armada` (AR-01);
- la clave la lee de `ARMADA_PASSWORD`, no de `SIMED_CARTAGENA_PASSWORD`. Si
  falta, la pregunta al arrancar, y también el usuario (`ARMADA_USER`).

Que el «dispensario cartagena» de Yesid sea el Hospital Naval es lo más
probable, pero no está confirmado. Es la única entidad de Cartagena del
repositorio, y su nota 277775 espera el piloto desde el 24-11: la NE 338135, del
acta 920, a la HUS0000551353, por $215.700.

**Lo que se le dio**, en PowerShell, con la sesión normal:
- un comando que pasa la clave a `ARMADA_PASSWORD` sin mostrarla y borra
  `SIMED_CARTAGENA_PASSWORD`. Si no la encuentra, no cambia nada;
- el piloto de la 277775:
  - busca en Documentos y Descargas la carpeta `NCDGH338135`, la que armó el
    chat del 24-11;
  - si encuentra una sola, corre el robot con `--portal armada --solo 338135
    --con-cabeza`. El robot pregunta el usuario al arrancar;
  - si encuentra ninguna o más de una, no corre nada.

**Lo que salió en el PC (26-11, 11:12 a 11:14).**
- La clave pasó a `ARMADA_PASSWORD`: «Listo: la clave quedó en
  ARMADA_PASSWORD».
- La carpeta está en `D:\USUARIO CARTERA\Documents\ARMADA NOTAS 24-11-2026\NOTAS\NCDGH338135`,
  y es la única.
- El robot tomó la clave de la variable y solo pidió el usuario. Yesid escribió
  el mismo usuario del SIMED de Bucaramanga.
- El Enter no entró, y el robot oprimió «Ingresar». El portal contestó «El
  usuario o la contraseña no es correcta», así que esta vez el robot sí mandó
  los datos: el defecto de la entrada del 24-11 ya no está.
- Quedó en SIN_INTENTAR, sin subir nada. El pantallazo es
  `debug_screenshots\111401_no_entro.png`.

Lo que se le dijo, sin comprobar desde aquí:
- lo más probable es el usuario. Según la bitácora del 24-11, el usuario y la
  clave de la Armada se los mandó SINAC por WhatsApp, y con ellos entró a mano
  ese día;
- también puede ser un error de dedo al guardar la clave, porque el comando
  la pedía una sola vez.

Se le pidió:
- probar a mano una sola vez en la página de entrada, porque estos portales
  suelen bloquear el usuario después de varios intentos fallidos;
- si entra, guardar el usuario y la clave con un comando que pide la clave dos
  veces y solo guarda si coinciden, y volver a correr el piloto con la carpeta
  ya conocida.

**Un aviso del robot que confunde.** `cargar_credenciales()` dice «No encontré
guardados el usuario y la clave» aunque solo falte uno de los dos. Hoy faltaba
el usuario y la clave sí estaba.

**Ya entró (26-11, 11:21).** Yesid volvió a guardar la clave con el comando que
la pide dos veces. La primera vez no coincidieron, y la segunda sí: lo más
probable es que la de la mañana tuviera un error de dedo. El usuario era el
mismo. Con eso el robot entró («Login OK»), escribió la nota y la guardó, pero
no subió los soportes. Eso sigue en
`bitacora/2026-11-26_1131_robot-de-notas-la-pagina-de-un-solo-campo-sube-con-iniciar-s.md`,
con el arreglo del robot y el del aviso de la clave.

**Enviada (26-11, antes de las 11:45).** Yesid escribió: «bueno eso ya se
envio». No dijo si la subió a mano o con el robot arreglado, ni si el portal
aceptó el número solo (338135) o pidió el completo (NCDGH338135). Se le pidió
guardar el pantallazo del mensaje final y contarlo.

#### PENDIENTE

- El pantallazo final de la 277775 (DS-19), y cómo se subió: a mano o con el
  robot, y con qué número. Con eso se sabe qué número va en la página de un
  solo campo de la Armada.
- Que Yesid confirme que el «dispensario cartagena» es el Hospital Naval. Si es
  otra entidad, hacen falta su portal, su usuario y su nota.
- Que la HUS0000551353 esté en «Facturas Conciliadas» del portal de la Armada.
  Si no está, el robot sale YA_PROCESADA sin tocar nada.

#### LO QUE SIGUE

- Con el reporte del piloto:
  - si salió OK, las demás notas del acta 920, si las hay;
  - si el portal tiene una pantalla distinta, ajustar el robot con lo que deje
    en `debug_screenshots\`.

#### CHANGELOG

Sin cambios de código.
