### El SIMED del Dispensario se radica desde «Marcar radicada» de la Bandeja (03-12)

**Qué pidió Yesid (01-12).** Con la HUS0000568991, que vencía ese día, se le dio el comando
para subirla con el robot de respuestas y un Excel. Su respuesta: «no me mande a subir nada
a mano o desde otra parte que no sea en la bandeja del motor». Pidió conectar SIMED al botón
«Marcar radicada» «ya mismo», «desde principio a fin», y el PR solo cuando todo esté hecho.

**Qué se hizo (DS-31, y G-59 en `docs/DECISIONES_DEL_AUDITOR.md`).** Lo mismo que FOMAG
(27-11):
- **En el motor.** SIMED pasa a ser un portal donde el robot escribe la respuesta. En una
  glosa del Dispensario, «Marcar radicada» trae:
  - «🧪 Ensayo sin guardar»;
  - «🤖 Radicar en SIMED (Dispensario)».

  El robot recibe del motor un renglón por objeción con su escrito, su código y lo
  aceptado.
- **El robot** (`tools/radicar_glosas_simed.py`). Antes solo oprimía el botón verde de una
  respuesta cargada con el Excel. Ahora:
  1. revisa los renglones antes de tocar el SIMED;
  2. baja el PDF radicable del motor;
  3. abre la factura y lee de la grilla cada objeción: su número, su valor y si ya está
     contestada;
  4. empareja cada objeción con su renglón por el valor;
  5. avisa al motor y, en cada objeción, escribe el escrito (solo letras y números, como
     lo pide el SIMED) con aceptado 0, sube el PDF y confirma;
  6. oprime el botón verde y espera el «Registro completado».

  Usa las mismas piezas del robot de respuestas, que ya están probadas en el SIMED.
- **Lo que no radica solo** (queda para una persona, con el motivo, sin haber escrito nada
  en el SIMED):
  - una objeción que acepta plata, porque en el SIMED eso pide la nota crédito;
  - objeciones que no cuadran con los renglones del motor;
  - una objeción ya contestada;
  - un escrito de más de 4.000 letras;
  - una factura que ya no está pendiente.
- **El ensayo** llena la primera objeción, toma el pantallazo, cierra sin «Confirmar» y
  vuelve a mirar la grilla para comprobar que no quedó nada guardado.
- **Revisión antes de cerrar el PR (03-12).** Una objeción con otro valor en el SIMED, que
  no está en la grilla, o cuyo texto corta el portal, se cierra sin «Confirmar» y va
  directo a una persona con el motivo, sin reintentos.
- El PDF radicable se baja con una pieza que ahora comparten FOMAG y SIMED
  (`radicador_comun.bajar_pdf_radicable`).

Todo esto lo propuso Claude siguiendo lo que Yesid dijo; falta que confirme DS-31.

#### PENDIENTE

- Después de fusionar el PR y de que el PC se actualice, el ensayo en una glosa del
  Dispensario que esté respondida y sin radicar: «Marcar radicada» → GI → «🧪 Ensayo sin
  guardar». Después, el piloto con esa misma factura.
- La HUS0000568991 ya está radicada en el SIMED (01-12): no sirve de piloto. Falta marcarla
  radicada en la Bandeja con su pantallazo
  (`D:\USUARIO CARTERA\Documents\SIMED 01-12-2026\HUS568991_20261201_162947.png`).

#### LO QUE SIGUE

- Con el primer ensayo real, revisar que el SIMED lea igual la grilla: el número de la
  objeción (`FCTOBJSEC`), el «Vl Glosa Inicial» y si está contestada.

#### CHANGELOG

- `app/services/radicacion_eps.py`: SIMED en `PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`.
- `app/services/robot_desde_la_ventana.py`: el nombre del SIMED en la ventana y lo que hace
  la persona.
- `app/services/bots_hus.py`: `simed-radicar` dice lo que hace ahora y trae el ensayo
  (`--ensayo --factura`).
- `tools/radicar_glosas_simed.py`: `revisar_renglones`, `leer_objeciones`, `emparejar`,
  `radicar` que escribe, `ensayar` y `correr_el_ensayo`; corre con `avisa_el_bot=True`.
- `tools/radicador_comun.py`: `bajar_pdf_radicable`. `tools/radicar_glosas_fomag.py` la usa.
- `static/v2/v2-bandeja.js`: el comentario de la ventana nombra a SIMED.
- `docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`: lo que hace `simed-radicar` ahora.
- `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`: sección 4b.
- `tests/test_tools/test_radicar_glosas_simed_escribe.py`: 31 pruebas, con las pantallas
  del SIMED imitadas.
