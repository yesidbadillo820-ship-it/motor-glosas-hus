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

#### PENDIENTE
- **El escrito de la HUS0000580849.** Es del 17-11, de antes de los arreglos de esta
  semana, y no se ha revisado. Con los datos del motor:
  - los $ 117.300 son la tarifa propia del HUS para el 890282 (Res. 054, 124 y 283 de
    2026);
  - el contrato de FOMAG como lo tiene el motor (12076-359-2025, Acta 012) paga
    tarifa propia solo a lo que no tiene equivalente en el SOAT, y el 890282 sí lo
    tiene: el 39143, $ 79.100 en el SOAT 2026 (6,53 UVB × $ 12.110);
  - FOMAG puede tener razón en la diferencia. Por MG-25 el escrito defiende todo, pero
    no puede decir «tarifa pactada» ni hacer la cuenta del −15 % o del −20 % (P-44).

  El texto sale en el archivo del ensayo: ahí se revisa.
- **La carpeta del GI cuando radica el robot, más de 50 renglones y los demás portales
  con respuestas por conceptos:** P-261.
- **Las 117 facturas de PENDIENTES en Horus**, con 107 a 128 días en rojo: P-262.

#### LO QUE SIGUE
1. Yesid fusiona el PR. El motor del PC se pone al día solo, o enseguida con
   `tools\autodeploy_motor_local.cmd YA`.
2. En el PC tiene que estar abierto el agente de bots (`tools\AGENTE_BOTS.cmd`, sesión
   normal).
3. En «Radicar respuestas», tarjeta FOMAG: «🧪 Ensayo sin guardar» con la
   HUS0000580849. Se revisan el pantallazo y el archivo «…_lo_que_va.txt».
4. Si el escrito necesita cambios, se arregla en el motor («✍ Corregir a mano»).
   Después se manda la factura al libro y va «▶ Radicar 1 de piloto». Se mira en Horus.
5. Si quedó bien: «Radicar más…» con la casilla del piloto.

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
  - `--ensayo --factura`, fuera de la cola.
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
- Pruebas:
  - `tests/test_api/test_robot_de_fomag_en_el_motor.py` (23);
  - `tests/test_tools/test_radicar_glosas_fomag.py` (48, con el Horus de mentira en
    Chromium);
  - se ajustaron las que daban a FOMAG como «a mano», que ahora usan NUEVA EPS o DGH;
  - el conteo de bots de cola pasa a 34.
- Docs:
  - `docs/ARQUITECTURA_V3_PILAR1_RPA.md` §12;
  - `tools/README_radicar_glosas_fomag.md`;
  - `docs/DECISIONES_DEL_AUDITOR.md`: G-59 para FOMAG, P-261 y P-262.
