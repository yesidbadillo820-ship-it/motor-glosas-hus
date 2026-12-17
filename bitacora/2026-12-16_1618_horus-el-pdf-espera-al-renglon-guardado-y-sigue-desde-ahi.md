### Horus (FOMAG): el PDF espera a que el renglón quede guardado, y el robot sigue desde ahí (16-12)

**Qué pasó.** Hoy, 16-12-2026, a las 15:58, el robot radicó la HUS0000585876 (FOMAG,
GI-33-5883-2026) en Horus. Escogió RE9901 y escribió el escrito y la plata. Oprimió el ✓
del renglón, y Horus dijo «Respuesta a glosa guardada con exito!», pero todavía decía
«Procesando Información». El robot subió el PDF enseguida, y Horus contestó «Aun no
existe una respuesta!». Por eso el robot no oprimió GUARDAR RESPUESTA y dejó la factura
**dudosa** («⚠ No se sabe si quedó»). Así quedó en Horus: el renglón guardado (el ✓
cambió a la flecha de «Reiniciar glosa»), sin el PDF y sin GUARDAR RESPUESTA. La factura
seguía en PENDIENTES. Yesid lo vio en los pantallazos de las 3:54 y de las 4:01: «EL BOT
NO SUBE EL ARCHIVO… ASI NO GUARDO NADA Y DIJO QUE SI».

**Qué se arregló (de raíz, en `tools/radicar_glosas_fomag.py`):**

1. **El PDF espera a que Horus tenga guardado el renglón.** Después del ✓, el robot espera
   hasta 30 segundos a que el ✓ se vuelva «Reiniciar glosa» y a que se quite «Procesando
   Información». Después espera un segundo más y sube el PDF. Si Horus todavía contesta
   «Aun no existe una respuesta!», el robot espera a que se quite ese aviso y vuelve a
   subir el PDF, hasta 3 veces.
2. **Sigue desde el renglón que ya quedó guardado con lo del motor.** Antes, el robot
   paraba al ver un renglón con «Reiniciar glosa». Ahora compara lo guardado con lo del
   motor: el código de respuesta, lo aceptado, lo no aceptado y el escrito. Si todo es lo
   del motor, no lo reinicia ni escribe encima: sube el PDF y oprime GUARDAR RESPUESTA.
   Si algo es distinto, para sin tocar nada y dice qué no coincide, para que alguien lo
   mire en Horus. Un renglón contestado con otro código también para, como antes.

   En el pantallazo de las 4:01, la casilla «Cod. rta1» del renglón guardado casi no se
   ve (la columna es angosta), y puede que el robot no alcance a leer el código. En ese
   caso sigue solo si se cumplen las tres cosas:

   - lo guardado es el escrito del motor;
   - la plata es la del motor;
   - el cuadro del escrito dice «CÓDIGO RESPUESTA: RE9901».

   La razón: Horus no guarda un renglón sin código, y el robot solo oprime el ✓ con el
   código del motor escogido. Lo deja escrito en la consola. Si se lee otro código, para.
3. **Solo queda radicada con la prueba de Horus.** Que el formulario se cierre ya no
   basta. Después de GUARDAR RESPUESTA tiene que salir el aviso nuevo «Respuesta guardada
   con éxito.», y la factura tiene que salir de PENDIENTES. Si falta una de las dos, queda
   dudosa y dice cuál faltó.
4. **El ensayo sin guardar** dice cuando un renglón ya está guardado con la respuesta del
   motor. No lo toca y no lo cuenta como algo que el ensayo dejó guardado.

**Cómo se probó.** El Horus de mentira de las pruebas ahora se porta como el de verdad:

- el ✓ tarda 2,5 segundos en dejar guardado el renglón;
- un renglón guardado muestra su código, su plata y su escrito;
- contestada la factura, sale de PENDIENTES.

Hay pruebas nuevas para cada caso:

- el PDF espera al renglón guardado;
- el robot sigue desde el renglón guardado con lo del motor, también cuando no se lee el
  código pero el escrito y la plata son los del motor;
- el robot para si lo guardado tiene otro código, otra plata u otro escrito;
- sin el aviso de GUARDAR RESPUESTA no queda radicada;
- si la factura sigue en PENDIENTES no queda radicada;
- el ensayo no toca el renglón ya guardado.

Las 94 pruebas del robot pasan. Antes del arreglo, las 6 primeras pruebas nuevas fallaban
con el robot anterior: la del PDF, por el mismo motivo que hoy en Horus («Aun no existe
una respuesta!»).

#### PENDIENTE

- Fusionar el PR de esta rama y dejar que el autodespliegue lo pase al PC (o correr
  `.\tools\autodeploy_motor_local.cmd YA`, con el agente de bots cerrado).
- La HUS0000585876 está dudosa en el motor. Primero se oprime «No quedó» en la ventana de
  «Marcar radicada», y vuelve a la cola. Después se corre «🧪 Ensayo sin guardar», que debe
  decir que el renglón ya está guardado con la respuesta del motor. Por último, «🤖 Radicar
  en Horus» con GI-33-5883-2026: el robot sube el PDF, oprime GUARDAR RESPUESTA y mira que
  la factura salga de PENDIENTES.

#### LO QUE SIGUE

- SIMED: la HUS0000583503 (GI-33-5881-2026) con el robot.
- HUS0000582761: volver a analizar el CL0101 con la entidad DISPENSARIO MEDICO
  BUCARAMANGA, pegar los escritos y radicar en SIMED.

#### CHANGELOG

- `tools/radicar_glosas_fomag.py`:
  - `emparejar` ya no rechaza un renglón contestado si trae el código del motor, y sí lo
    rechaza si trae otro código.
  - Nuevos `ESPERA_DEL_RENGLON_S` (30), `ESPERA_DE_GUARDAR_RESPUESTA_S` (45) y
    `VECES_DEL_PDF` (3).
  - Nuevas funciones: `_renglon_guardado`, `_esperar_que_quede_guardado`,
    `mismo_escrito_guardado`, `_codigos_de_respuesta`, `el_escrito_dice_el_codigo`,
    `_pesos_de_la_casilla`, `_ya_guardado_con_lo_del_motor`, `_subir_el_pdf_del_renglon`
    y `_sigue_en_pendientes`.
  - `emparejar` solo para por un código RE distinto; si la casilla no deja leer ningún
    código, lo decide `_ya_guardado_con_lo_del_motor`.
  - El escrito guardado se lee del texto de la casilla, de un campo apagado o del letrero
    del ratón (`_JS_ESCRITO_DE_LA_CASILLA`).
  - `_guardar_la_respuesta` exige el formulario cerrado y el aviso nuevo «Respuesta
    guardada con éxito.».
  - `radicar()` sigue desde el renglón ya guardado y, al final, mira que la factura salga
    de PENDIENTES.
  - `ensayar()` no toca los renglones ya guardados con lo del motor.
- `tests/test_tools/test_radicar_glosas_fomag.py`:
  - en el Horus de mentira, nuevas opciones: `tardaEnGuardar`, `sinAvisoAlGuardar` y
    `sigueEnPendientes`;
  - el renglón guardado muestra su contenido, y la factura contestada sale de PENDIENTES;
  - 19 pruebas nuevas (contando cada caso).
