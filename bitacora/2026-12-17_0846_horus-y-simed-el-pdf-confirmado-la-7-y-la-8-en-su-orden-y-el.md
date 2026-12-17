### Horus y SIMED: el PDF una sola vez, la #7 y la #8 en su orden, y el GI corregido (17-12)

**La HUS0000585876 (FOMAG) quedó radicada en Horus**, con el radicado FOMAG-17803868.
- **Ensayo (trabajo #72, 8:12):** reconoció el renglón guardado con la respuesta del motor
  (RE9901, $0 aceptado, $89.900 no aceptado).
- **Radicación (trabajo #73, 8:18-8:22):** Horus contestó «Aun no existe una respuesta!»
  al PDF. El robot lo volvió a subir, y ese segundo intento no hizo nada: era el mismo
  archivo, de la misma carpeta, y el navegador no lo cuenta como un cambio. El robot
  siguió con GUARDAR RESPUESTA. Horus dijo «Respuesta guardada con éxito.» y la factura
  salió de PENDIENTES.
- **El PDF sí quedó.** Claude dijo primero que lo más probable era que no hubiera entrado,
  y se equivocó. Yesid lo miró en Horus: «el pdf es el mismo que enviamos del motor».
  Con el renglón guardado, «Aun no existe una respuesta!» no quiere decir que el PDF no
  entró.

Dos cosas sí quedaron mal:
1. **El GI.** En la ventana de «Marcar radicada» estaba el GI-33-5881-2026, que es el de
   la HUS0000583503 del Dispensario. El de esta factura es el GI-33-5883-2026, el que Yesid
   le dio el 16-12. El motor la dejó con el 5881 y armó la carpeta
   `D:\USUARIO CARTERA\Documents\GI-33-5881-2026` con sus archivos. Puede que el mensaje
   de Claude lo confundiera, porque puso los dos GI muy seguidos. A Horus no se le manda el
   GI.
2. **La anotación.** El motor anotó «Lo verificó <Yesid>… el robot no la pudo confirmar»,
   y la radicó el robot. Fue porque el «No quedó» de esa mañana dejaba a la persona como
   «verificado_por».

**El ensayo del SIMED de la HUS0000583503 (trabajo #74, 8:36) paró.** El SIMED muestra
16 objeciones y el motor tiene 13 renglones. La plata cuadra: el TA0801 de $16.152 son
las #12 a #15, de $4.038 cada una. Pero la #7 y la #8 valen lo mismo ($1.418.516) y sus
renglones tienen escritos distintos, de servicios distintos. Por la plata había dos
maneras de repartir, y el robot no adivinó.

**Lo que se arregló:**

- **Robot de Horus** (`tools/radicar_glosas_fomag.py`):
  - el PDF se sube una sola vez, para no dejarlo dos veces;
  - si Horus dice «Aun no existe una respuesta!» con el renglón guardado, el robot lo
    anota, deja el pantallazo y sigue, como pasó el 17-12;
  - el reintento del 16-12 (#1543) no hacía nada y se quitó;
  - el ensayo ya no dice «Horus no tenía nada guardado» cuando el renglón venía guardado.
- **Robot del SIMED** (`tools/radicar_glosas_simed.py`): si por la plata hay varias maneras
  de repartir, se usa la única que va en el orden del motor. Así quedan la #7 y la #8 de la
  HUS0000583503. Si ninguna va en ese orden, o van más de una, sigue sin adivinar.
  - Ese orden es el del detalle del DGH. El bot de respuestas del SIMED ya da por hecho que
    es el mismo del SIMED; se comprobó con la HUS557907 el 14-10-2026.
  - Lo propuso Claude (G-75).
- **El motor** (`app/services/radicacion_eps.py`): «No quedó» ya no deja a la persona como
  quien la verificó. Lo dice el motivo de la fila: «Verificado a mano: no quedó radicada.
  Vuelve a la cola. Lo dijo … el … a las …». Si después la radica el robot, el motor dice
  «Radicada por el robot».
- **Herramienta nueva** (`tools/corregir_el_gi.py`): pasa una factura ya radicada de un GI
  a otro.
  - En el motor cambia el número de la radicación, la observación y «Auditoría».
  - En la carpeta del GI pasa los archivos sin pisar ninguno y vuelve a armar los PDF de
    los dos GI.
  - Nada se borra: si en la carpeta vieja no queda nada, su PDF se aparta como
    «(anterior …)».
  - Sin `--aplicar`, solo muestra lo que haría.

**Cómo se probó.**
- **Horus.** El Horus de mentira ahora dice «Aun no existe una respuesta!» y guarda el PDF
  igual. Con el robot anterior, el segundo intento del Horus de mentira repite el log del
  trabajo #73.
- **SIMED.** Una prueba usa los 16 valores reales de la HUS0000583503. Falla con el robot
  anterior, igual que el ensayo #74, y pasa con el arreglo.
- **Resultado.** Pasan 96 pruebas del robot de Horus, 38 del SIMED, 9 de la herramienta
  del GI y la del «No quedó» seguido del robot.

#### PENDIENTE

- **Fusionar el PR y correr el autodespliegue.** Después, en el PC, con la sesión normal
  (sin administrador):
  - el ensayo del SIMED de la HUS0000583503 y, si sale bien, «🤖 Radicar en SIMED» con el
    GI-33-5881-2026;
  - la corrección del GI de la HUS0000585876, primero sin `--aplicar` para ver qué hace:
    `venv\Scripts\python.exe tools\corregir_el_gi.py --factura HUS0000585876 --de GI-33-5881-2026 --a GI-33-5883-2026`.

#### LO QUE SIGUE

- HUS0000582761: volver a analizar el CL0101 con la entidad DISPENSARIO MEDICO
  BUCARAMANGA, pegar los escritos y radicar en SIMED.

#### CHANGELOG

- `tools/radicar_glosas_fomag.py`:
  - `_subir_el_pdf_del_renglon` sube una sola vez; sin `VECES_DEL_PDF`;
  - en `radicar()`, «Aun no existe una respuesta!» con el renglón guardado es un aviso y
    deja el pantallazo `…_aun_no_existe`;
  - en `ensayar()`, el mensaje final con renglones ya guardados.
- `tools/radicar_glosas_simed.py`: nuevos `MAXIMO_DE_MANERAS` y `_en_el_orden_del_motor`;
  en `_emparejar_partidas`, el desempate por el orden.
- `app/services/radicacion_eps.py`: con «No quedó», `resolver_verificacion` deja vacíos
  `verificado_por` y `verificado_en`, y anota quién lo dijo en `ultimo_error`.
- `tools/corregir_el_gi.py` (nueva) y `tests/test_tools/test_corregir_el_gi.py`.
- Pruebas:
  - Horus de mentira con la opción `aunNoExistePeroLoGuarda`;
  - 2 pruebas nuevas del robot de Horus;
  - 3 del SIMED, y la de «dos maneras» cambia (ahora la desempata el orden);
  - 1 en `test_el_robot_desde_la_ventana.py`.
- `tools/README_radicar_glosas_fomag.md` al día.
