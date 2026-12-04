### El robot de FOMAG radica en Horus desde el motor (27-11-2026) (Claude Code)

Yesid, 27-11-2026, con la FOMAG HUS0000580849 ($ 117.300, TA0201 del 890282) abierta
en Horus: «LA IDEA ES QUE DESDE EL MOTOR LO HAGAMOS PARA QUE QUEDE DE UNA VEZ EN EL
MOTOR», y después: «claro es que nunca dije que ibamos a poner a mano le dije desde
el motor hacer todo». Es G-59 («todo se radica desde el motor»), ahora para FOMAG.

**La clave de FOMAG quedó guardada en el PC.** Yesid preguntó dónde ponerla «para que
siempre la lleve». Va en su usuario de Windows: FOMAG_USER y FOMAG_PASSWORD. Se
guardó con un comando de PowerShell que la pide sin mostrarla y sin dejarla en el
historial. Salió «Clave guardada». No pasó por el chat ni por el repositorio.

**Cómo es Horus por dentro** (pantallazos del 27-11):
- Cuentas médicas → Auditoría → «Facturas prestador» → pestaña PENDIENTES;
- la factura se busca sin los ceros (HUS580849), y cada fila tiene «RESPUESTA GLOSA»;
- el formulario «Respuesta» tiene un renglón por servicio glosado: Cod. rta1, un lápiz
  para «Detalle rta1 prestador», «Vr. inicial acepta» y «no acepta», Archivo y el ✓;
- arriba está GUARDAR RESPUESTA.

**Lo que se hizo:**
- **FOMAG tiene robot** en «Radicar respuestas», como COOSALUD, SIMED y Mutual Ser.
  Antes salía «la radica una persona», por el captcha. Ahora el robot entra con la
  sesión que guarda su navegador. Si Horus pide «No soy un robot», abre la ventana con
  el usuario y la clave puestos y espera 4 minutos a que una persona lo marque.
- **En cada renglón el robot pone lo que está en el motor:**
  - el código de respuesta;
  - el escrito, igual al de «Copiar texto»: sin los avisos internos;
  - $ 0 aceptado (MG-25) y el resto como no aceptado;
  - el PDF radicable de la factura.

  Después da ✓ en cada renglón y GUARDAR RESPUESTA, toma el pantallazo, y la glosa
  queda radicada en el motor con esa prueba.
- **Antes de tocar nada, comprueba:**
  - que la factura esté en PENDIENTES;
  - que cada renglón de Horus sea uno del motor (código, valor y servicio);
  - que ninguno esté contestado ya;
  - que cada uno tenga escrito y código, y que el escrito quepa.

  Si algo no cuadra, no escribe nada y la deja para una persona, con el motivo.
- **El ensayo.** El botón «🧪 Ensayo sin guardar» de la pantalla hace esto:
  - llena el formulario de una factura y sale sin guardar;
  - deja el pantallazo y un archivo con lo que iría en cada renglón, con el escrito
    entero;
  - vuelve a abrir la factura para comprobar que Horus no guardó nada.

  Va antes del piloto de 1 factura.
- **Se encontró y se arregló un hueco de PN-82.** La factura contestada concepto por
  concepto guarda el letrero de la importación en la glosa del libro. Por eso el libro
  de radicación ni la ofrecía, y al mandarla decía «No tiene dictamen», aunque la
  Bandeja dijera LISTO. Para FOMAG ya cuenta con lo de sus conceptos, igual que el PDF
  radicable. Los frenos miran el escrito de cada concepto y su veredicto. En los otros
  portales sigue como estaba (P-261).
- **Las pruebas con un Horus de mentira**, armado con la pantalla de los pantallazos,
  encontraron dos errores del robot antes de llegar al Horus de verdad. Los dos ya
  están arreglados:
  - leía todas las opciones de la lista «Cod. rta1» y daba por contestado un renglón
    vacío;
  - una función del robot de RATIFICADAS daba por escogido el código sin escogerlo.

**El escrito de la HUS0000580849 estaba mal, y el arreglo quedó en el motor (G-62).**
Yesid pegó el escrito del 17-11, calificado «Listo para radicar». No se podía radicar:
- **se contradecía:** afirmaba que lo facturado «corresponde exactamente» al Acta 012
  con el −15 %, y en el mismo escrito citaba el −20 % del Acta «para los CUPS
  homologados». El 890282 sí está homologado (SOAT 39143);
- **la cuenta era falsa:** los $ 117.300 son la tarifa propia del HUS (Res. 054, 124
  y 283 de 2026). El SOAT 2026 del 39143 es $ 79.100 (6,53 UVB × $ 12.110), y el −15 %
  o el −20 % no está decidido (P-44);
- **llamaba CUPS al código propio del HUS:** 890282H;
- **hablaba de un documento que nadie pidió** (MG-29).

Con los frenos de hoy salía NO LISTO, pero su «LISTO» del 17-11 seguía guardado. Claude
le dio un texto corregido para pegar a mano, y Yesid contestó: «la idea es que todos
estos arreglos por entidad queden grabados en u buen pr donde se corrija todo porque
los gestores que van a trabajar como van a saber que efectivamente el escrito esta
mal». Desde ese momento eso es la regla G-62. Lo que entró al motor:
- **Nada sale con un escrito que hoy no pase los frenos.** Antes de que el robot
  radique o de que salga el correo, el escrito vuelve a pasar por los frenos de hoy,
  sin IA. Si no pasa, no sale y queda NO LISTO en la Bandeja, con el motivo
  (`frenos_de_hoy`).
- **La herramienta que recalifica** todo lo que la Bandeja tiene LISTO y no ha salido.
  Sin opciones solo lee y deja la lista en Excel; con `--piloto` cambia una, y con
  `--aplicar`, todas.
- **La tarifa de FOMAG la escribe el motor, sin IA**, cuando FOMAG objeta sin decir qué
  valor reconoce. Usa el texto que pasó los frenos ese día:
  - defiende todo (MG-25);
  - no afirma ninguna tarifa;
  - pide el desglose y la mesa de conciliación.

  La HUS0000580849 ya sale así, sin llamar a la IA.
- **El freno del descuento de FOMAG:** el escrito que afirma el −15 % o el −20 % queda NO
  LISTO mientras P-44 siga abierto.

#### PENDIENTE
- **La carpeta del GI cuando radica el robot, más de 50 renglones y los demás portales
  con respuestas por conceptos:** P-261.
- **Las 117 facturas de PENDIENTES en Horus**, con 107 a 128 días en rojo: P-262.
  Varias pueden ser la misma glosa de tarifa de consultas, que ahora escribe el motor.
- **Que Yesid confirme G-62**: los frenos de hoy, la herramienta y el texto de FOMAG.

#### LO QUE SIGUE
1. Yesid fusiona el PR. El motor del PC se pone al día solo, o enseguida con
   `tools\autodeploy_motor_local.cmd YA`.
2. Se corre la herramienta, primero sin opciones, después con `--piloto` y por último
   con `--aplicar`:
   `venv\Scripts\python.exe tools\recalificar_con_los_frenos_de_hoy.py`. Va desde
   `C:\motor-glosas\repo`, en sesión normal.
3. La HUS0000580849 se vuelve a analizar en el motor. Sale con el texto del motor,
   LISTO.
4. En el PC tiene que estar abierto el agente de bots (`tools\AGENTE_BOTS.cmd`, sesión
   normal).
5. En «Radicar respuestas», tarjeta FOMAG: «🧪 Ensayo sin guardar» con la
   HUS0000580849. Se revisan el pantallazo y el archivo «…_lo_que_va.txt».
6. Después se manda la factura al libro y va «▶ Radicar 1 de piloto». Se mira en Horus.
   Si quedó bien: «Radicar más…» con la casilla del piloto.

#### CHANGELOG
- `tools/radicar_glosas_fomag.py` (nuevo): el radicador de FOMAG sobre
  `radicador_comun`:
  - sesión con perfil persistente y captcha humano: si nadie marca el captcha, la glosa
    va a una persona; si se cae la red, vuelve a la cola;
  - la clave sale del entorno o del registro de Windows;
  - `emparejar` renglón por renglón, que levanta `RequierePersona` si no cuadra;
  - el llenado de Cod. rta1, del detalle (con `maxlength` y lectura de vuelta) y de
    los valores;
  - el PDF solo en la celda de su renglón, el ✓ con su aviso, GUARDAR RESPUESTA y los
    pantallazos;
  - `--ensayo --factura`, fuera de la cola;
  - la plata se lee y se escribe con `tools/_dinero.py`, el lector único de pesos. La
    batería se puso ROJA el 27-11 porque el robot traía su propio lector
    (`test_un_solo_lector_de_pesos`). En el motor, el escrito de FOMAG usa
    `parse_valor_cop` y `formatear_cop`.
- `tools/radicador_comun.py`:
  - `RequierePersona`;
  - `ColaMotor.pdf()` y `ColaMotor.ensayo()`;
  - `correr(..., avisa_el_bot=True)`: el bot avisa al motor justo antes del primer ✓.
    Lo que falla antes queda FALLIDA («No se envió nada») o para una persona. Lo que
    falla después queda dudoso, como siempre. Los otros tres robots no cambian.
- `app/services/radicacion_eps.py`:
  - FOMAG pasa a `PORTALES_AUTOMATIZABLES`;
  - `PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`;
  - `BOT_DEL_PORTAL["FOMAG"]`;
  - el escudo 14 (renglones completos);
  - la glosa contestada por conceptos cuenta en FOMAG: `_motivo_de_sus_conceptos` y
    `_motivo_del_escrito`;
  - `lo_que_lleva_el_robot` y `para_el_ensayo`;
  - `listas_para_radicar` la ofrece en la misma consulta.
- `app/services/respuesta_del_concepto.py`: `renglones_para_el_portal`,
  `motivo_de_los_renglones`, `lo_contestan_sus_conceptos` y
  `conceptos_y_sus_respuestas`.
- `app/api/routers/radicacion.py`: `GET /radicacion/portal/ensayo` y
  `GET /radicacion/portal/{glosa_id}/pdf`, con la llave del agente.
- `app/services/bots_hus.py`: `fomag-radicar`. `static/index.html`: la tarjeta FOMAG
  (Horus), el aviso del captcha, «🧪 Ensayo sin guardar» y la pregunta del piloto de
  FOMAG.
- `app/services/frenos_de_hoy.py` (nuevo):
  - `lo_que_frena`, que revisa con `escrito_cambiado.revisar`, sin IA, el escrito de
    la glosa o de cada concepto;
  - `guardar_no_listo`, que deja el veredicto NO LISTO con la huella del escrito
    guardado, sin tocar el texto;
  - `motivo_para_no_enviar`;
  - `las_listo_que_no_pasan` y `recalificar`, con su renglón en «Auditoría»
    (RECALIFICAR_FRENOS_DE_HOY).
- Escudo 15 en `radicacion_eps.motivo_no_radicable`, y el mismo freno en
  `envio_de_la_respuesta._lo_que_la_frena` (también al reenviar).
- `tools/recalificar_con_los_frenos_de_hoy.py` (nuevo): sin opciones, `--piloto`,
  `--aplicar`, `--entidad` y `--lista`.
- `app/services/tarifa_sin_valor_reconocido.py` (nuevo): el escrito de la tarifa de
  FOMAG sin el valor reconocido. Se engancha en `glosa_service` como el de Quemados
  (`_fomag_fijo`, DEFENDER_TOTAL, sin `_suavizar_tono`).
- `frenos_del_escrito.descuento_de_fomag_que_afirma`, con la marca y el motivo en
  `marcas_de_bloqueo`. Se vuelve a mirar en `escrito_cambiado`, y
  `_con_los_frenos_del_escrito` recibe la `eps`.
- Pruebas:
  - `tests/test_services/test_frenos_de_hoy.py` (15), con el escrito de verdad de la
    HUS0000580849 y el corregido;
  - `tests/test_services/test_la_tarifa_de_fomag_la_escribe_el_motor.py` (19), con
    el motor completo y la IA reemplazada;
  - `tests/test_api/test_robot_de_fomag_en_el_motor.py` (23);
  - `tests/test_tools/test_radicar_glosas_fomag.py` (48, con el Horus de mentira en
    Chromium);
  - se ajustaron las que daban a FOMAG como «a mano», que ahora usan NUEVA EPS o DGH;
  - el conteo de bots de cola pasa a 34.
- Docs:
  - `docs/ARQUITECTURA_V3_PILAR1_RPA.md` §12;
  - `tools/README_radicar_glosas_fomag.md`;
  - `docs/DECISIONES_DEL_AUDITOR.md`: G-59 para FOMAG, **G-62**, la nota de P-103,
    P-261 y P-262.
