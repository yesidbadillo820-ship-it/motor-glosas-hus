### Horus y SIMED: el PDF confirmado, la #7 y la #8 en su orden, y el GI corregido (17-12)

**La HUS0000585876 (FOMAG) quedó radicada en Horus**, con el radicado FOMAG-17803868.
Primero corrió el ensayo (trabajo #72, 8:12), que reconoció el renglón guardado con la
respuesta del motor (RE9901, $0 aceptado, $89.900 no aceptado). Después el robot la
radicó (trabajo #73, 8:18-8:22): Horus dijo «Respuesta guardada con éxito.» y la
factura salió de PENDIENTES. Pero hubo tres cosas mal:

1. **Lo más probable es que el PDF no haya entrado.** En el primer intento, Horus
   contestó «Aun no existe una respuesta!», aunque el renglón estaba guardado desde el
   día anterior. El segundo intento no hizo nada: el robot puso en la casilla el mismo
   archivo, de la misma carpeta, y el navegador no lo cuenta como un cambio, así que
   Horus no se enteró. El robot creyó que no hubo aviso, siguió y oprimió GUARDAR
   RESPUESTA. El Horus de mentira de las pruebas repite ese log tal cual.
2. **Quedó con el GI equivocado.** En la ventana de «Marcar radicada» estaba el
   GI-33-5881-2026, que es el de la HUS0000583503 del Dispensario, y no el
   GI-33-5883-2026 que Yesid le dio a esta factura el 16-12. El motor la dejó con el
   5881 y armó la carpeta `D:\USUARIO CARTERA\Documents\GI-33-5881-2026` con sus
   archivos. Puede que el mensaje de Claude lo confundiera: puso los dos GI muy
   seguidos. A Horus no se le manda el GI.
3. **El motor anotó «Lo verificó <Yesid>… el robot no la pudo confirmar»**, y la radicó
   el robot. El «No quedó» de esa mañana dejaba a la persona como «verificado_por».

**El ensayo del SIMED de la HUS0000583503 (trabajo #74, 8:36) paró.** El SIMED muestra
16 objeciones y el motor tiene 13 renglones. La plata cuadra: el TA0801 de $16.152 son
las #12 a #15 ($4.038 cada una). Pero dos renglones valen lo mismo ($1.418.516, la #7
y la #8) y tienen escritos distintos, de servicios distintos. Por la plata había dos
maneras de repartir, y el robot no adivinó.

**Lo que se arregló:**

- **Robot de Horus (`tools/radicar_glosas_fomag.py`):**
  - cada reintento del PDF sube una copia con el mismo nombre desde otra carpeta, para
    que le llegue a Horus;
  - sin «Adjunto cargado con éxito!», no se oprime GUARDAR RESPUESTA y queda dudosa;
  - un «Aun no existe una respuesta!» que se queda en pantalla cuenta como rechazo;
  - con un renglón que venía guardado de otra corrida, el mensaje lo dice;
  - el ensayo ya no dice «Horus no tenía nada guardado» cuando el renglón venía guardado,
    y advierte lo del PDF.
- **Robot del SIMED (`tools/radicar_glosas_simed.py`):** si por la plata hay varias
  maneras de repartir, se usa la única que va en el orden del motor. Ese orden es el del
  detalle del DGH, y el bot de respuestas del SIMED ya usa que es el mismo del SIMED (se
  comprobó con la HUS557907 el 14-10-2026). Así quedan la #7 y la #8 de la HUS0000583503.
  Si no hay ninguna manera en ese orden, o hay más de una, sigue sin adivinar. Lo propuso
  Claude (G-75).
- **El motor (`app/services/radicacion_eps.py`):** «No quedó» ya no deja a la persona como
  quien la verificó. Lo dice el motivo de la fila: «Verificado a mano: no quedó radicada.
  Vuelve a la cola. Lo dijo … el … a las …». Si después la radica el robot, el motor dice
  «Radicada por el robot».
- **Herramienta nueva `tools/corregir_el_gi.py`:** pasa una factura ya radicada de un GI a
  otro, en el motor (número de la radicación, observación y «Auditoría») y en la carpeta
  del GI. Los archivos pasan de carpeta sin pisar ninguno, y se vuelven a armar los PDF
  de los dos GI. Nada se borra: si en la carpeta vieja no queda nada, su PDF se aparta como
  «(anterior …)». Sin `--aplicar`, solo muestra.

**Cómo se probó.** El Horus de mentira tiene ahora el aviso que se queda en pantalla, el
PDF que solo entra en la misma sesión y el primer PDF rechazado. Las pruebas nuevas
fallan con el robot de antes y pasan con el arreglo:

- 97 del robot de Horus;
- 38 del SIMED, con los valores reales de la HUS0000583503;
- 9 de la herramienta del GI;
- la del «No quedó» seguido del robot.

#### PENDIENTE

- **Fusionar el PR** y correr el autodespliegue. Después, en el PC, con la sesión normal
  (sin administrador):
  - el ensayo del SIMED de la HUS0000583503 y, si sale bien, «🤖 Radicar en SIMED» con el
    GI-33-5881-2026;
  - la corrección del GI de la HUS0000585876, primero sin `--aplicar` para ver qué hace:
    `venv\Scripts\python.exe tools\corregir_el_gi.py --factura HUS0000585876 --de GI-33-5881-2026 --a GI-33-5883-2026`.
- **El PDF de la HUS0000585876 en Horus:** Yesid tiene que mirar si la respuesta quedó con
  el PDF. Si no quedó, decide qué hacer con FOMAG. Desde PENDIENTES ya no se puede subir.
- **Un renglón guardado en otra sesión no recibe el PDF en Horus** («Aun no existe una
  respuesta!»). No se sabe cómo lo acepta Horus: falta verlo con un caso real. El robot
  ahora para ahí, sin mandar la respuesta.

#### LO QUE SIGUE

- HUS0000582761: volver a analizar el CL0101 con la entidad DISPENSARIO MEDICO
  BUCARAMANGA, pegar los escritos y radicar en SIMED.

#### CHANGELOG

- `tools/radicar_glosas_fomag.py`:
  - `_el_mismo_pdf_desde_otra_carpeta` es nueva;
  - en `_subir_el_pdf`, el rechazo que sigue a la vista cuenta;
  - en `radicar()`, SIN_AVISO para y el NO_LO_RECIBIO de un renglón que venía guardado
    tiene su mensaje;
  - `ensayar()` tiene su propio mensaje final cuando había renglones guardados.
- `tools/radicar_glosas_simed.py`: `MAXIMO_DE_MANERAS` y `_en_el_orden_del_motor`; en
  `_emparejar_partidas`, el desempate por el orden.
- `app/services/radicacion_eps.py`: `resolver_verificacion` con «No quedó» deja
  `verificado_por` y `verificado_en` vacíos y anota quién lo dijo en `ultimo_error`.
- `tools/corregir_el_gi.py` (nueva) y `tests/test_tools/test_corregir_el_gi.py`.
- Pruebas:
  - en el Horus de mentira, nuevas opciones: `avisoPersistente`,
    `pdfSoloEnLaMismaSesion` y `rechazaLosPrimerosPdf`;
  - 3 pruebas nuevas del SIMED, y la de «dos maneras» cambia: ahora la desempata el orden;
  - 1 prueba nueva en `test_el_robot_desde_la_ventana.py`.
- `tools/README_radicar_glosas_fomag.md` al día.
