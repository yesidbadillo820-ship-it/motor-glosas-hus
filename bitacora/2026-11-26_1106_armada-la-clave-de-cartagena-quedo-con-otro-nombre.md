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

#### PENDIENTE

- La salida del comando de la clave y la del piloto de la 277775.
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
